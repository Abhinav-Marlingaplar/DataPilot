"""Dataset file storage on the persistent data volume. Paths are server-generated (uuid), never user-derived."""
import logging
import os
import uuid
from pathlib import Path

from app.config import get_settings

log = logging.getLogger("datapilot.storage")


def _root() -> Path:
    root = Path(get_settings().data_dir).resolve() / "datasets"
    root.mkdir(parents=True, exist_ok=True)
    return root


def save_file(dataset_id: uuid.UUID, raw: bytes) -> str:
    """Atomic write; returns the path relative to DATA_DIR."""
    rel = f"datasets/{dataset_id}.csv"
    target = _root() / f"{dataset_id}.csv"
    tmp = target.with_suffix(".tmp")
    tmp.write_bytes(raw)
    os.replace(tmp, target)
    return rel


def resolve(rel_path: str) -> Path:
    base = Path(get_settings().data_dir).resolve()
    p = (base / rel_path).resolve()
    if base not in p.parents:  # defence in depth against a tampered DB value
        raise ValueError("path escapes data directory")
    return p


def read_file(rel_path: str) -> bytes:
    return resolve(rel_path).read_bytes()


def delete_file(rel_path: str) -> None:
    try:
        resolve(rel_path).unlink(missing_ok=True)
    except (OSError, ValueError):
        log.exception("could not delete dataset file %s", rel_path)
