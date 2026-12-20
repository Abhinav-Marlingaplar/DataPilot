from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import text

from app.config import get_settings
from app.db import SessionLocal, engine
from core.llm.errors import LlmTransientError, Unsupported
from tests.unit.helpers import SALES
from worker import jobs, main, pipeline

PAYLOAD = dict(plan={}, result={"x": 1}, explanation="ok", model="demo", tokens_in=0, tokens_out=0, duration_ms=1)


def make_job(client, headers, question="average units by region") -> str:
    ds = client.post("/api/v1/datasets", headers=headers, files={"file": ("s.csv", SALES, "text/csv")}).json()
    return client.post("/api/v1/jobs", headers=headers, json={"dataset_id": ds["id"], "question": question}).json()["id"]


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


def test_job_api_end_to_end_in_demo_mode(client, auth, monkeypatch):
    a, b = auth("a@example.com"), auth("b@example.com")
    job_id = make_job(client, a)
    assert client.get(f"/api/v1/jobs/{job_id}", headers=a).json()["status"] == "QUEUED"
    assert client.get(f"/api/v1/jobs/{job_id}/result", headers=a).status_code == 409  # not ready

    assert main.process_one() is True and main.process_one() is False  # worker handles it; queue now empty
    job = client.get(f"/api/v1/jobs/{job_id}", headers=a).json()
    assert job["status"] == "COMPLETED" and job["mode"] == "demo" and job["attempts"] == 1
    r = client.get(f"/api/v1/jobs/{job_id}/result", headers=a).json()
    assert r["model"] == "demo" and r["plan"]["operation"] == "aggregate" and r["kind"] == "aggregate"
    assert r["table"]["rows"] == [["East", 5.5], ["North", 7.5], ["South", 7.0]] and r["chart"]["type"] == "bar"
    assert "Highest: North" in r["explanation"]
    assert [j["id"] for j in client.get("/api/v1/jobs", headers=a).json()] == [job_id]

    for path in ("", "/result"):  # another user sees nothing
        assert client.get(f"/api/v1/jobs/{job_id}{path}", headers=b).status_code == 404
    assert client.get("/api/v1/jobs", headers=b).json() == []
    ds_id = client.get("/api/v1/datasets", headers=a).json()[0]["id"]
    assert client.post("/api/v1/jobs", headers=b, json={"dataset_id": ds_id, "question": "summary"}).status_code == 404

    monkeypatch.setattr(get_settings(), "max_active_jobs_per_user", 1)  # per-user active job cap
    body = {"dataset_id": ds_id, "question": "give me a summary"}
    assert client.post("/api/v1/jobs", headers=a, json=body).status_code == 202
    assert client.post("/api/v1/jobs", headers=a, json=body).status_code == 429
