"""Worker process: claim a job, run it, record the outcome. Postgres is the queue."""
import logging
import os
import signal
import socket
import threading
import time

from app.config import get_settings
from app.db import SessionLocal
from core.executor import ExecutionError
from core.llm.errors import LlmError, LlmTransientError, Unsupported
from core.plan import PlanValidationError
from worker import jobs, pipeline

log = logging.getLogger("datapilot.worker")
stop = threading.Event()
WORKER_ID = f"{socket.gethostname()}-{os.getpid()}"


def _heartbeat_loop(job: dict, done: threading.Event, interval: float) -> None:
    while not done.wait(interval):
        with SessionLocal() as db:
            if not jobs.heartbeat(db, job):
                log.warning("job %s: ownership lost", job["id"])
                return


def _failure(exc: Exception) -> tuple[str, str, bool]:
    """Maps an exception to (error_code, user-facing message, retryable)."""
    if isinstance(exc, Unsupported):
        return "unsupported", str(exc), False
    if isinstance(exc, PlanValidationError):
        return "invalid_plan", "The analysis plan was not valid: " + "; ".join(f"{i.path}: {i.message}" for i in exc.issues)[:800], False
    if isinstance(exc, ExecutionError):
        return "execution_failed", exc.message, False
    if isinstance(exc, pipeline.DatasetGone):
        return "dataset_missing", "The dataset no longer exists.", False
    if isinstance(exc, LlmTransientError):
        return "llm_unavailable", str(exc), True
    if isinstance(exc, LlmError):
        return "llm_error", str(exc), False
    log.exception("unexpected error")
    return "internal_error", "An unexpected error occurred.", True  # retried, bounded by max_attempts


def process_one(worker_id: str = WORKER_ID) -> bool:
    """Claims and processes at most one job. Returns False if the queue was empty."""
    s = get_settings()
    with SessionLocal() as db:
        job = jobs.claim(db, worker_id)
    if job is None:
        return False
    log.info("job %s: started (attempt %s/%s)", job["id"], job["attempts"], job["max_attempts"])
    done = threading.Event()
    threading.Thread(target=_heartbeat_loop, args=(job, done, s.job_heartbeat_seconds), daemon=True).start()
    try:
        out = pipeline.run(job)
        with SessionLocal() as db:
            ok = jobs.complete(db, job, **out)
        log.info("job %s: %s", job["id"], "completed" if ok else "result discarded (ownership lost)")
    except Exception as exc:
        code, message, retryable = _failure(exc)
        with SessionLocal() as db:
            status = jobs.fail(db, job, code, message, retryable, s.job_backoff_base_seconds)
        log.info("job %s: %s (%s)", job["id"], status or "failure discarded (ownership lost)", code)
    finally:
        done.set()
    return True


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    s = get_settings()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    log.info("worker %s started (mode=%s)", WORKER_ID, f"groq:{s.groq_model}" if s.ai_enabled else "no AI key (auto-insights only)")
    last_reap = 0.0
    while not stop.is_set():
        if time.monotonic() - last_reap > 15:
            with SessionLocal() as db:
                if n := jobs.requeue_stale(db, s.job_stale_seconds):
                    log.warning("recovered %d stale job(s)", n)
            last_reap = time.monotonic()
        if not process_one():
            stop.wait(1.0)
    log.info("worker stopped")


if __name__ == "__main__":
    main()
