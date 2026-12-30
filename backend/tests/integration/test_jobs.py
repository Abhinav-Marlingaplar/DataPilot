from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import text

from app.config import get_settings
from app.db import SessionLocal, engine
from app.models import AnalysisJob
from core.llm.errors import LlmTransientError, Unsupported
from tests.unit.helpers import SALES
from worker import jobs, main, pipeline

PAYLOAD = dict(plan={}, result={"x": 1}, explanation="ok", model="auto-insight", tokens_in=0, tokens_out=0, duration_ms=1)
PRESET = {"operation": "aggregate", "group_by": ["region"], "metrics": [{"func": "mean", "column": "units"}]}


def upload_sales(client, headers) -> str:
    return client.post("/api/v1/datasets", headers=headers, files={"file": ("s.csv", SALES, "text/csv")}).json()["id"]


def make_job(client, headers) -> str:
    """Exactly one queued job with a preset plan (inserted directly, so tests control how many jobs exist)."""
    ds_id, user = upload_sales(client, headers), client.get("/api/v1/auth/me", headers=headers).json()
    with SessionLocal() as db:
        job = AnalysisJob(user_id=user["id"], dataset_id=ds_id, question="Average units by region", mode="insight", preset_plan=PRESET)
        db.add(job)
        db.commit()
        return str(job.id)


def sql(q: str):
    with engine.begin() as c:
        r = c.execute(text(q))
        return r.scalar() if r.returns_rows else None


def claim(worker: str):
    with SessionLocal() as db:
        return jobs.claim(db, worker)


def test_claim_is_exclusive_and_a_stale_worker_cannot_overwrite_the_new_owner(client, auth):
    make_job(client, auth())
    with ThreadPoolExecutor(4) as ex:  # four workers race for one job
        won = [c for c in ex.map(claim, ["w1", "w2", "w3", "w4"]) if c]
    assert len(won) == 1
    old = won[0]

    sql("UPDATE analysis_jobs SET heartbeat_at = now() - interval '10 minutes'")  # worker 'dies'
    with SessionLocal() as db:
        assert jobs.requeue_stale(db, 60) == 1
    new = claim("w-new")
    assert new["attempts"] == 2 and new["lock_token"] != old["lock_token"]

    with SessionLocal() as db:  # the old worker wakes up and tries to finish / fail the job
        assert jobs.complete(db, old, **PAYLOAD) is False
        assert jobs.fail(db, old, "x", "m", True, 1.0) is None
    assert sql("SELECT status FROM analysis_jobs") == "PROCESSING" and sql("SELECT count(*) FROM analysis_results") == 0
    with SessionLocal() as db:
        assert jobs.complete(db, new, **PAYLOAD) is True
        assert jobs.complete(db, new, **PAYLOAD) is False  # duplicate completion is a no-op
    assert sql("SELECT status FROM analysis_jobs") == "COMPLETED" and sql("SELECT count(*) FROM analysis_results") == 1


def test_retries_backoff_and_permanent_failures(client, auth, monkeypatch):
    h = auth()
    s, job_id = get_settings(), make_job(client, h)

    def planner_raises(exc):
        monkeypatch.setattr(pipeline, "make_plan", lambda *a, **k: (_ for _ in ()).throw(exc))

    state = lambda: sql("SELECT status || '/' || attempts || '/' || coalesce(error_code, '') FROM analysis_jobs")
    planner_raises(LlmTransientError("rate limited"))
    monkeypatch.setattr(s, "job_backoff_base_seconds", 100.0)
    assert main.process_one() and state() == "QUEUED/1/llm_unavailable"
    assert sql("SELECT run_after > now() + interval '90 seconds' FROM analysis_jobs")  # exponential backoff scheduled
    assert main.process_one() is False  # not due yet

    monkeypatch.setattr(s, "job_backoff_base_seconds", 0.0)  # retries until max_attempts, then FAILED
    for expected in ("QUEUED/2/llm_unavailable", "FAILED/3/llm_unavailable"):
        sql("UPDATE analysis_jobs SET run_after = now()")
        assert main.process_one() and state() == expected

    planner_raises(Unsupported("no such thing"))  # not retryable: fails on the first attempt
    client.post(f"/api/v1/jobs/{job_id}/retry", headers=h)  # also exercises the retry endpoint
    assert state() == "QUEUED/0/" and main.process_one()
    assert state() == "FAILED/1/unsupported" and sql("SELECT last_error FROM analysis_jobs") == "no such thing"

    sql("UPDATE analysis_jobs SET status='PROCESSING', attempts=max_attempts, lock_token=gen_random_uuid(), "
        "heartbeat_at = now() - interval '5 minutes'")  # crashed on its last attempt
    with SessionLocal() as db:
        jobs.requeue_stale(db, 60)
    assert state() == "FAILED/3/worker_lost"


def test_job_api_end_to_end_auto_insights_and_questions(client, auth, monkeypatch):
    a, b = auth("a@example.com"), auth("b@example.com")
    meta = client.get("/api/v1/meta").json()
    assert meta["ai_enabled"] is False and ".xlsx" in meta["accepted_extensions"] and meta["max_upload_mb"] == 5
    ds_id = upload_sales(client, a)

    # typed questions need a Groq key; auto-insights do not
    r = client.post("/api/v1/jobs", headers=a, json={"dataset_id": ds_id, "question": "average units by region"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "ai_not_configured"
    created = client.post("/api/v1/jobs/auto-insights", headers=a, json={"dataset_id": ds_id}).json()
    assert 3 <= len(created) <= 6
    assert all(j["status"] == "QUEUED" and j["mode"] == "insight" and j["dataset_name"] == "s" for j in created)
    job_id = created[0]["id"]
    assert client.get(f"/api/v1/jobs/{job_id}/result", headers=a).status_code == 409  # not ready yet

    while main.process_one():  # the worker handles every queued insight
        pass
    listed = client.get(f"/api/v1/jobs?dataset_id={ds_id}", headers=a).json()
    assert len(listed) == len(created) and {j["status"] for j in listed} == {"COMPLETED"}
    results = [client.get(f"/api/v1/jobs/{j['id']}/result", headers=a).json() for j in created]
    assert all(r["model"] == "auto-insight" and r["explanation"] for r in results)
    assert any(r["chart"] for r in results)  # at least some insights come with a chart

    # with a key configured, a typed question is queued as an LLM job; isolation and the per-user cap still hold
    monkeypatch.setattr(get_settings(), "groq_api_key", "test-key")
    q = client.post("/api/v1/jobs", headers=a, json={"dataset_id": ds_id, "question": "which region sold most?"})
    assert q.status_code == 202 and q.json()["mode"] == "llm"
    for path in ("", "/result"):
        assert client.get(f"/api/v1/jobs/{job_id}{path}", headers=b).status_code == 404
    assert client.get("/api/v1/jobs", headers=b).json() == []
    assert client.post("/api/v1/jobs", headers=b, json={"dataset_id": ds_id, "question": "summary"}).status_code == 404
    monkeypatch.setattr(get_settings(), "max_active_jobs_per_user", 1)
    assert client.post("/api/v1/jobs/auto-insights", headers=a, json={"dataset_id": ds_id}).status_code == 429
