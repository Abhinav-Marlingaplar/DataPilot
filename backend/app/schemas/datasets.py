import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ColumnOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: str
    position: int
    inferred_type: str
    null_count: int
    unique_count: int
    stats: dict


class DatasetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    original_filename: str
    size_bytes: int
    row_count: int
    col_count: int
    missing_cells: int
    duplicate_rows: int
    created_at: datetime


class DatasetDetail(DatasetOut):
    profile: dict
    columns: list[ColumnOut]


class PreviewOut(BaseModel):
    columns: list[str]
    rows: list[list]
    total_rows: int
    limit: int
    offset: int
