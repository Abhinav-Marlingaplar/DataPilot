import uuid
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, select, update

from app.config import get_settings
from app.deps import CurrentUser, DbSession
from app.errors import ApiError
from app.models import AnalysisJob, AnalysisResult
from app.schemas.jobs import JobCreate, JobOut, JobResultOut
from app.services import datasets as datasets_svc

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _owned_job(db, user, job_id: uuid.UUID) -> AnalysisJob:
    job = db.scalar(select(AnalysisJob).where(AnalysisJob.id == job_id, AnalysisJob.user_id == user.id))
    if job is None:
        raise ApiError(404, "not_found", "Job not found.")
    return job


@router.post("", response_model=JobOut, status_code=202)
def create_job(body: JobCreate, user: CurrentUser, db: DbSession):
    s = get_settings()
    ds = datasets_svc.get_owned(db, user, body.dataset_id)
    active = db.scalar(select(func.count()).select_from(AnalysisJob).where(
        AnalysisJob.user_id == user.id, AnalysisJob.status.in_(("QUEUED", "PROCESSING"))))
    if active >= s.max_active_jobs_per_user:
        raise ApiError(429, "too_many_jobs", f"You already have {active} jobs running. Wait for one to finish.")
    job = AnalysisJob(user_id=user.id, dataset_id=ds.id, question=body.question.strip(),
                      max_attempts=s.job_max_attempts, mode="demo" if s.demo_mode else "llm")
    db.add(job)
    db.commit()
    return job


@router.get("", response_model=list[JobOut])
def list_jobs(user: CurrentUser, db: DbSession, limit: Annotated[int, Query(ge=1, le=200)] = 50):
    return db.scalars(select(AnalysisJob).where(AnalysisJob.user_id == user.id)
                      .order_by(AnalysisJob.created_at.desc()).limit(limit)).all()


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
