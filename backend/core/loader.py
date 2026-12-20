"""Safe, deterministic CSV reading. Everything is read as strings first; typing happens in profiler.apply_types.

The same function is used at upload time (profiling) and at execution time, so column names
and values are guaranteed identical in both places."""
import io
import re
from dataclasses import dataclass

import pandas as pd

NA_TOKENS = frozenset({"", "na", "n/a", "#n/a", "nan", "null", "none", "nil", "-", "--", "?"})
_CTRL = re.compile(r"[\x00-\x1f\x7f]")
MAX_NAME_LEN = 255


class CsvError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


@dataclass(frozen=True)
class CsvMeta:
    encoding: str
    delimiter: str


def decode_bytes(raw: bytes) -> tuple[str, str]:
    if not raw.strip():
        raise CsvError("empty_file", "The file is empty.")
    if b"\x00" in raw:
        raise CsvError("not_csv", "The file looks binary, not like a text CSV.")
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    raise CsvError("bad_encoding", "Could not decode the file.")  # unreachable: latin-1 decodes anything


def sniff_delimiter(text: str) -> str:
    lines = [ln for ln in text[:16384].splitlines()[:25] if ln.strip()]
    best, best_score = ",", (False, 0)
    for d in (",", ";", "\t", "|"):
        counts = [ln.count(d) for ln in lines]
        if not counts or min(counts) == 0:
            continue
        score = (len(set(counts)) == 1, min(counts))
        if score > best_score:
            best, best_score = d, score
    return best


def normalize_names(names: list) -> list[str]:
    out, seen = [], set()
    for i, raw in enumerate(names):
        base = _CTRL.sub(" ", "" if pd.isna(raw) else str(raw)).strip()[:MAX_NAME_LEN] or f"column_{i + 1}"
        name, n = base, 2
        while name.lower() in seen:
            suffix = f"_{n}"
            name, n = base[: MAX_NAME_LEN - len(suffix)] + suffix, n + 1
        seen.add(name.lower())
        out.append(name)
    return out


def parse_text(text: str, delimiter: str, max_rows: int, max_cols: int) -> pd.DataFrame:
    """Returns an all-string DataFrame with normalised unique column names and NA tokens as NaN."""
    try:
        df = pd.read_csv(
            io.StringIO(text), sep=delimiter, header=None, dtype=str, keep_default_na=False,
            na_values=[], nrows=max_rows + 2, index_col=False, on_bad_lines="error", engine="c",
        )
    except pd.errors.EmptyDataError:
        raise CsvError("empty_file", "The file has no content.") from None
    except (pd.errors.ParserError, ValueError) as e:
        raise CsvError("malformed_csv", f"The CSV could not be parsed: {str(e)[:200]}") from None
    if df.shape[1] > max_cols:
        raise CsvError("too_many_columns", f"The file has {df.shape[1]} columns; the limit is {max_cols}.")
    header, body = df.iloc[0].tolist(), df.iloc[1:].reset_index(drop=True)
    if len(body) == 0:
        raise CsvError("no_rows", "The file has a header but no data rows.")
    if len(body) > max_rows:
        raise CsvError("too_many_rows", f"The file has more than {max_rows} rows.")
    body.columns = normalize_names(header)
    for col in body.columns:
        s = body[col].str.strip()
        body[col] = s.mask(s.str.lower().isin(NA_TOKENS))
    return body


def read_csv_bytes(raw: bytes, max_rows: int, max_cols: int) -> tuple[pd.DataFrame, CsvMeta]:
    text, enc = decode_bytes(raw)
    delim = sniff_delimiter(text)
    return parse_text(text, delim, max_rows, max_cols), CsvMeta(enc, delim)


def read_csv_with_meta(raw: bytes, meta: CsvMeta, max_rows: int, max_cols: int) -> pd.DataFrame:
    """Re-read using the encoding/delimiter recorded at upload time (execution path)."""
    return parse_text(raw.decode(meta.encoding), meta.delimiter, max_rows, max_cols)
