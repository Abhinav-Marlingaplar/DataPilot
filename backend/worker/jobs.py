"""All job-queue SQL in one place. Every write made by a worker is 'fenced': it only applies if the job is still
PROCESSING *and* still owned by this claim (lock_token). A worker that lost its job (e.g. it stalled and the job was
re-queued) therefore changes nothing."""
import json
import random
import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session

FENCE = "id = :id AND lock_token = :token AND status = 'PROCESSING'"

CLAIM = text("""
UPDATE analysis_jobs
SET status = 'PROCESSING', locked_by = :worker, lock_token = :token, heartbeat_at = now(),
    started_at = COALESCE(started_at, now()), attempts = attempts + 1
WHERE id = (SELECT id FROM analysis_jobs WHERE status = 'QUEUED' AND run_after <= now()
            ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1)
RETURNING id, dataset_id, question, preset_plan, attempts, max_attempts, lock_token
""")


def claim(db: Session, worker_id: str) -> dict | None:
    """Atomically takes one due QUEUED job. SKIP LOCKED means concurrent workers never get the same job."""
    row = db.execute(CLAIM, {"worker": worker_id, "token": uuid.uuid4()}).mappings().first()
    db.commit()
    return dict(row) if row else None


def heartbeat(db: Session, job: dict) -> bool:
    n = db.execute(text(f"UPDATE analysis_jobs SET heartbeat_at = now() WHERE {FENCE}"),
                   {"id": job["id"], "token": job["lock_token"]}).rowcount
    db.commit()
    return n == 1


def complete(db: Session, job: dict, plan: dict, result: dict, explanation: str, model: str,
             tokens_in: int, tokens_out: int, duration_ms: int) -> bool:
    """Marks the job COMPLETED and stores the result in ONE transaction. False if this worker no longer owns the job."""
    n = db.execute(text(
        "UPDATE analysis_jobs SET status = 'COMPLETED', finished_at = now(), last_error = NULL, error_code = NULL, "
        f"locked_by = NULL, lock_token = NULL WHERE {FENCE}"), {"id": job["id"], "token": job["lock_token"]}).rowcount
    if n == 0:
        db.rollback()
        return False
    db.execute(text(
        "INSERT INTO analysis_results (id, job_id, plan, result, explanation, model, tokens_in, tokens_out, duration_ms) "
        "VALUES (gen_random_uuid(), :id, CAST(:plan AS jsonb), CAST(:result AS jsonb), :expl, :model, :ti, :to, :ms) "
        "ON CONFLICT (job_id) DO NOTHING"),
        {"id": job["id"], "plan": json.dumps(plan), "result": json.dumps(result, allow_nan=False),
         "expl": explanation, "model": model, "ti": tokens_in, "to": tokens_out, "ms": duration_ms})
    db.commit()
    return True


def fail(db: Session, job: dict, code: str, message: str, retryable: bool, backoff_base: float) -> str | None:
    """Retry later with exponential backoff (QUEUED) if allowed and attempts remain, otherwise FAILED.
    Returns the new status, or None if this worker no longer owns the job."""
    retry = retryable and job["attempts"] < job["max_attempts"]
    delay = backoff_base * 2 ** (job["attempts"] - 1) + random.uniform(0, backoff_base)
    status = "QUEUED" if retry else "FAILED"
    n = db.execute(text(
        "UPDATE analysis_jobs SET status = :status, error_code = :code, last_error = :msg, locked_by = NULL, "
        "lock_token = NULL, heartbeat_at = NULL, run_after = now() + make_interval(secs => :delay), "
        f"finished_at = CASE WHEN :failed THEN now() END WHERE {FENCE}"),
        {"id": job["id"], "token": job["lock_token"], "status": status, "failed": not retry, "code": code, "msg": message[:1000],
         "delay": delay if retry else 0}).rowcount
    db.commit()
    return status if n == 1 else None


def requeue_stale(db: Session, stale_seconds: float) -> int:
    """Recovers jobs whose worker stopped heart-beating: re-queue if attempts remain, otherwise FAILED."""
    n = db.execute(text("""
        UPDATE analysis_jobs SET
            status = CASE WHEN attempts < max_attempts THEN 'QUEUED' ELSE 'FAILED' END,
            finished_at = CASE WHEN attempts < max_attempts THEN NULL ELSE now() END,
            error_code = 'worker_lost', last_error = 'The worker stopped responding.',
            locked_by = NULL, lock_token = NULL, heartbeat_at = NULL, run_after = now()
        WHERE status = 'PROCESSING' AND heartbeat_at < now() - make_interval(secs => :s)"""),
        {"s": stale_seconds}).rowcount
    db.commit()
    return n
