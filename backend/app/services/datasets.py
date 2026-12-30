import re
import uuid
from pathlib import PurePosixPath, PureWindowsPath

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.errors import ApiError
from app.models import Dataset, DatasetColumn, User
from app.services import storage
from core.convert import ACCEPTED, to_csv
from core.loader import CsvError, CsvMeta, read_csv_bytes, read_csv_with_meta
from core.profiler import profile_dataframe
from core.runner import run_plan
from core.schema import ColumnSchema

_CTRL = re.compile(r"[\x00-\x1f\x7f]")


def _clean_filename(filename: str | None) -> str:
    base = PureWindowsPath(PurePosixPath(filename or "").name).name  # strip any directory parts
    return _CTRL.sub("", base).strip()[:255]


def create_dataset(db: Session, user: User, filename: str | None, name: str | None, raw: bytes) -> Dataset:
    s = get_settings()
    clean = _clean_filename(filename)
    suffix = "." + clean.rsplit(".", 1)[-1].lower() if "." in clean else ""
    if suffix not in ACCEPTED:
        raise ApiError(422, "unsupported_file_type", "Supported files: .csv, .tsv, .xlsx (Excel) and .json / .jsonl.")
    if db.scalar(select(func.count()).select_from(Dataset).where(Dataset.user_id == user.id)) >= s.max_datasets_per_user:
        raise ApiError(409, "dataset_limit", f"You can store at most {s.max_datasets_per_user} datasets. Delete one first.")

    try:
        csv_bytes, source = to_csv(raw, suffix, s.max_rows, s.max_columns)  # everything becomes CSV from here on
        df, meta = read_csv_bytes(csv_bytes, s.max_rows, s.max_columns)
        prof = profile_dataframe(df)
    except CsvError as e:
        raise ApiError(422, e.code, e.message) from None

    ds_id = uuid.uuid4()
    display = (name or clean.rsplit(".", 1)[0]).strip()[:255] or "dataset"
    ds = Dataset(
        id=ds_id, user_id=user.id, name=display, original_filename=clean, file_path="",
        size_bytes=len(raw), row_count=prof.row_count, col_count=len(prof.columns),
        profile={**source, "encoding": meta.encoding, "delimiter": meta.delimiter,
                 "duplicate_rows": prof.duplicate_rows, "missing_cells": prof.missing_cells},
    )
    ds.columns = [
        DatasetColumn(name=c.name, position=c.position, inferred_type=c.inferred_type,
                      null_count=c.null_count, unique_count=c.unique_count, stats=c.stats)
        for c in prof.columns
    ]
    ds.file_path = storage.save_file(ds_id, csv_bytes)
    db.add(ds)
    try:
        db.commit()
    except Exception:
        db.rollback()
        storage.delete_file(ds.file_path)
        raise
    return ds


def get_owned(db: Session, user: User, dataset_id: uuid.UUID) -> Dataset:
    ds = db.scalar(select(Dataset).where(Dataset.id == dataset_id, Dataset.user_id == user.id))
    if ds is None:  # same response for "missing" and "someone else's": no existence oracle
        raise ApiError(404, "not_found", "Dataset not found.")
    return ds


def delete_dataset(db: Session, ds: Dataset) -> None:
    path = ds.file_path
    db.delete(ds)
    db.commit()
    storage.delete_file(path)


def load_raw_frame(ds: Dataset):
    s = get_settings()
    meta = CsvMeta(ds.profile["encoding"], ds.profile["delimiter"])
    return read_csv_with_meta(storage.read_file(ds.file_path), meta, s.max_rows, s.max_columns)


def column_schema(ds: Dataset) -> list[ColumnSchema]:
    return [ColumnSchema(c.name, c.inferred_type, bool(c.stats.get("dayfirst", False))) for c in ds.columns]


def run_analysis(ds: Dataset, plan_data: dict) -> dict:
    """Deterministic pipeline for one dataset: re-read the stored CSV, validate, execute, pick a chart.
    Raises core.plan.PlanValidationError (LLM-fixable) or core.executor.ExecutionError (data problem)."""
    return run_plan(load_raw_frame(ds), column_schema(ds), plan_data)
