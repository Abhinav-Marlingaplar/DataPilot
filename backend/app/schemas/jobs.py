import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class JobCreate(BaseModel):
    dataset_id: uuid.UUID
    question: str = Field(min_length=3, max_length=500)


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    dataset_id: uuid.UUID
    dataset_name: str | None
    question: str
    status: str
    attempts: int
    max_attempts: int
    mode: str
    error_code: str | None
    last_error: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class AutoInsightsRequest(BaseModel):
    dataset_id: uuid.UUID


class JobResultOut(BaseModel):
    job: JobOut
    plan: dict
    explanation: str
    kind: str
    table: dict
    stats: dict
    chart: dict | None
    model: str | None
    duration_ms: int | None
