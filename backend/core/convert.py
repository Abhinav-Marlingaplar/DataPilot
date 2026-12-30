"""Turns any supported upload (CSV, TSV, Excel, JSON, JSON Lines) into ONE canonical form: CSV bytes.
Everything downstream (profiler, executor, storage) only ever deals with CSV."""
import csv
import io
import json
import zipfile
from datetime import date, datetime, time

import pandas as pd

from core.loader import CsvError

CSV_TYPES = (".csv", ".tsv")
ACCEPTED = CSV_TYPES + (".xlsx", ".json", ".jsonl")
MAX_UNZIPPED_BYTES = 60 * 1024 * 1024  # an .xlsx is a zip archive: refuse "zip bombs"


def _cell(v) -> str:
    """One value -> the text a CSV would hold (so the profiler types it exactly like any other CSV)."""
    if v is None or (isinstance(v, float) and v != v):
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, datetime):
        return v.date().isoformat() if v.time() == time(0) else v.isoformat(sep=" ")
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else repr(v)
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    return str(v)


def _csv_bytes(rows: list[list]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    for r in rows:
        writer.writerow([_cell(c) for c in r])
    return buf.getvalue().encode("utf-8")


def _excel_rows(raw: bytes, max_rows: int, max_cols: int) -> tuple[str, list[list]]:
    """First visible sheet that has data; values only (formulas use their last saved result)."""
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED_BYTES:
                raise CsvError("file_too_large", "The spreadsheet expands to too much data.")
    except zipfile.BadZipFile:
        raise CsvError("bad_spreadsheet", "This is not a valid .xlsx file.") from None

    from openpyxl import load_workbook  # imported lazily: only needed for spreadsheets
    try:
        wb = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    except Exception:
        raise CsvError("bad_spreadsheet", "The spreadsheet could not be read.") from None
    try:
        for ws in wb.worksheets:
            if ws.sheet_state != "visible":
                continue
            rows: list[list] = []
            for r in ws.iter_rows(values_only=True, max_col=max_cols + 1):
                if any(c not in (None, "") for c in r):
                    rows.append(list(r))
                if len(rows) > max_rows + 1:  # enough for the loader to report "too many rows"
                    break
            if rows:
                width = max(max(i for i, c in enumerate(r) if c not in (None, "")) for r in rows) + 1
                return ws.title, [(r + [None] * width)[:width] for r in rows]
    except CsvError:
        raise
    except Exception:
        raise CsvError("bad_spreadsheet", "The spreadsheet could not be read.") from None
    finally:
        wb.close()
    raise CsvError("empty_file", "The spreadsheet has no data.")


def _json_rows(raw: bytes, suffix: str) -> list[list]:
    """An array of objects, an object wrapping one such array, or JSON Lines. Nested objects become dotted columns."""
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise CsvError("bad_encoding", "JSON files must be UTF-8.") from None
    try:
        data = [json.loads(ln) for ln in text.splitlines() if ln.strip()] if suffix == ".jsonl" else json.loads(text)
    except json.JSONDecodeError as e:
        raise CsvError("bad_json", f"Invalid JSON: {e.msg} (line {e.lineno}).") from None
    if isinstance(data, dict):
        lists = [v for v in data.values() if isinstance(v, list)]
        data = lists[0] if len(lists) == 1 else [data]
    if not isinstance(data, list) or not data:
        raise CsvError("bad_json", "Expected a JSON array of objects.")
    if not all(isinstance(r, dict) for r in data):
        if any(isinstance(r, (dict, list)) for r in data):
            raise CsvError("bad_json", "Every item in the JSON array must be an object.")
        data = [{"value": r} for r in data]  # a plain list of values becomes one column
    df = pd.json_normalize(data, sep=".", max_level=2)
    return [list(df.columns)] + df.astype(object).values.tolist()


def to_csv(raw: bytes, suffix: str, max_rows: int, max_cols: int) -> tuple[bytes, dict]:
    """Returns (csv_bytes, source_info). CSV/TSV pass through untouched."""
    suffix = suffix.lower()
    if suffix in CSV_TYPES:
        return raw, {"source_format": suffix.lstrip(".")}
    if suffix == ".xlsx":
        sheet, rows = _excel_rows(raw, max_rows, max_cols)
        return _csv_bytes(rows), {"source_format": "xlsx", "sheet": sheet}
    if suffix in (".json", ".jsonl"):
        return _csv_bytes(_json_rows(raw, suffix)), {"source_format": suffix.lstrip(".")}
    raise CsvError("unsupported_file_type", "Unsupported file type.")
