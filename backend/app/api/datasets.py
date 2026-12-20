import uuid
from typing import Annotated

from fastapi import APIRouter, File, Form, Query, UploadFile
from sqlalchemy import select

from app.config import get_settings
from app.deps import CurrentUser, DbSession
from app.errors import ApiError
from app.models import Dataset
from app.schemas.datasets import DatasetDetail, DatasetOut, PreviewOut
from app.services import datasets as svc
from core.loader import CsvError

router = APIRouter(prefix="/datasets", tags=["datasets"])
CHUNK = 64 * 1024
MAX_PREVIEW = 200


def _read_limited(file: UploadFile, limit: int) -> bytes:
    buf = bytearray()
    while chunk := file.file.read(CHUNK):
        buf += chunk
        if len(buf) > limit:
            raise ApiError(413, "file_too_large", f"The file exceeds the {limit // (1024 * 1024)} MB limit.")
    return bytes(buf)


@router.post("", response_model=DatasetDetail, status_code=201)
def upload_dataset(
    user: CurrentUser, db: DbSession,
    file: Annotated[UploadFile, File()], name: Annotated[str | None, Form(max_length=255)] = None,
):
    raw = _read_limited(file, get_settings().max_upload_mb * 1024 * 1024)
    return svc.create_dataset(db, user, file.filename, name, raw)


@router.get("", response_model=list[DatasetOut])
def list_datasets(user: CurrentUser, db: DbSession):
    return db.scalars(select(Dataset).where(Dataset.user_id == user.id).order_by(Dataset.created_at.desc())).all()


@router.get("/{dataset_id}", response_model=DatasetDetail)
def get_dataset(dataset_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return svc.get_owned(db, user, dataset_id)


@router.delete("/{dataset_id}", status_code=204)
def delete_dataset(dataset_id: uuid.UUID, user: CurrentUser, db: DbSession):
    svc.delete_dataset(db, svc.get_owned(db, user, dataset_id))


@router.get("/{dataset_id}/preview", response_model=PreviewOut)
def preview_dataset(
    dataset_id: uuid.UUID, user: CurrentUser, db: DbSession,
    limit: Annotated[int, Query(ge=1, le=MAX_PREVIEW)] = 50, offset: Annotated[int, Query(ge=0)] = 0,
):
    ds = svc.get_owned(db, user, dataset_id)
    try:
        df = svc.load_raw_frame(ds)
    except (CsvError, FileNotFoundError):
        raise ApiError(500, "dataset_unreadable", "The stored dataset file could not be read.") from None
    page = df.iloc[offset: offset + limit]
    rows = page.astype(object).where(page.notna(), None).values.tolist()
    return PreviewOut(columns=list(df.columns), rows=rows, total_rows=len(df), limit=limit, offset=offset)
