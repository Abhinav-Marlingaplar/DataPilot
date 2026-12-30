import uuid
from typing import Annotated

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Query
from sqlalchemy import func, select, update

from app.config import get_settings
from app.deps import CurrentUser, DbSession
from app.errors import ApiError
from app.models import AnalysisJob, AnalysisResult
from app.schemas.jobs import AutoInsightsRequest, JobCreate, JobOut, JobResultOut
from app.services import datasets as datasets_svc
from core.insights import suggest_insights

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _owned_job(db, user, job_id: uuid.UUID) -> AnalysisJob:
    job = db.scalar(select(AnalysisJob).where(AnalysisJob.id == job_id, AnalysisJob.user_id == user.id))
    if job is None:
        raise ApiError(404, "not_found", "Job not found.")
    return job


def _check_capacity(db, user, adding: int) -> None:
    active = db.scalar(select(func.count()).select_from(AnalysisJob).where(
        AnalysisJob.user_id == user.id, AnalysisJob.status.in_(("QUEUED", "PROCESSING"))))
    if active + adding > get_settings().max_active_jobs_per_user:
        raise ApiError(429, "too_many_jobs", f"You already have {active} analyses running. Wait for them to finish.")


@router.post("", response_model=JobOut, status_code=202)
def create_job(body: JobCreate, user: CurrentUser, db: DbSession):
    """Ask a question in plain English. Needs a Groq key (auto-insights do not)."""
    s = get_settings()
    ds = datasets_svc.get_owned(db, user, body.dataset_id)
    if not s.ai_enabled:
        raise ApiError(409, "ai_not_configured", "Typed questions need a Groq API key. Auto-insights work without one.")
    _check_capacity(db, user, 1)
    job = AnalysisJob(user_id=user.id, dataset_id=ds.id, question=body.question.strip(),
                      max_attempts=s.job_max_attempts, mode="llm")
    db.add(job)
    db.commit()
    return job


@router.post("/auto-insights", response_model=list[JobOut], status_code=202)
def create_auto_insights(body: AutoInsightsRequest, user: CurrentUser, db: DbSession):
    """Queue a handful of analyses chosen from the dataset's own columns. No AI key needed."""
    ds = datasets_svc.get_owned(db, user, body.dataset_id)
    columns = [{"name": c.name, "inferred_type": c.inferred_type, "null_count": c.null_count,
                "unique_count": c.unique_count, "stats": c.stats} for c in ds.columns]
    insights = suggest_insights(columns, ds.row_count)
    _check_capacity(db, user, len(insights))
    now = datetime.now(UTC)  # staggered so lists (newest first) show the most informative insight on top
    jobs = [AnalysisJob(user_id=user.id, dataset_id=ds.id, question=i["title"], preset_plan=i["plan"], mode="insight",
                        max_attempts=get_settings().job_max_attempts, created_at=now - timedelta(milliseconds=n))
            for n, i in enumerate(insights)]
    db.add_all(jobs)
    db.commit()
    return jobs


@router.get("", response_model=list[JobOut])
def list_jobs(user: CurrentUser, db: DbSession, limit: Annotated[int, Query(ge=1, le=200)] = 50,
              dataset_id: uuid.UUID | None = None):
    q = select(AnalysisJob).where(AnalysisJob.user_id == user.id)
    if dataset_id:
        q = q.where(AnalysisJob.dataset_id == dataset_id)
    return db.scalars(q.order_by(AnalysisJob.created_at.desc()).limit(limit)).all()


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return _owned_job(db, user, job_id)


@router.get("/{job_id}/result", response_model=JobResultOut)
def get_result(job_id: uuid.UUID, user: CurrentUser, db: DbSession):
    job = _owned_job(db, user, job_id)
    res = db.scalar(select(AnalysisResult).where(AnalysisResult.job_id == job.id))
    if res is None:
        raise ApiError(409, "result_not_ready", f"The job is {job.status}; there is no result yet.")
    r = res.result
    return JobResultOut(job=job, plan=res.plan, explanation=res.explanation, kind=r["kind"], table=r["table"],
                        stats=r["stats"], chart=r["chart"], model=res.model, duration_ms=res.duration_ms)


@router.post("/{job_id}/retry", response_model=JobOut, status_code=202)
def retry_job(job_id: uuid.UUID, user: CurrentUser, db: DbSession):
    job = _owned_job(db, user, job_id)
    if job.status != "FAILED":
        raise ApiError(409, "not_failed", "Only failed jobs can be retried.")
    db.execute(update(AnalysisJob).where(AnalysisJob.id == job.id, AnalysisJob.status == "FAILED").values(
        status="QUEUED", attempts=0, run_after=func.now(), finished_at=None, error_code=None, last_error=None))
    db.commit()
    db.refresh(job)
    return job
