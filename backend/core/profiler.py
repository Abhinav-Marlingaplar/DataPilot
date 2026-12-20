"""Dynamic type inference, typed conversion and per-column statistics. No column names or domains are assumed."""
import math
import re
import warnings
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np
import pandas as pd

NUMERIC, CATEGORICAL, BOOLEAN, DATETIME, TEXT = "numeric", "categorical", "boolean", "datetime", "text"
TRUE_TOKENS = frozenset({"true", "t", "yes", "y"})
FALSE_TOKENS = frozenset({"false", "f", "no", "n"})
BOOL_TOKENS = TRUE_TOKENS | FALSE_TOKENS

_NUM = re.compile(r"[-+]?(\d+(\.\d+)?|\.\d+)([eE][-+]?\d+)?")
_THOUSANDS = r"[-+]?\d{1,3}(,\d{3})+(\.\d+)?"
_LEADING_ZERO = r"[-+]?0\d+"
_DATE_LIKE = re.compile(
    r"\d{4}[-/.]\d{1,2}[-/.]\d{1,2}([T ]\d{1,2}:\d{2}(:\d{2}(\.\d+)?)?\s?(Z|[+-]\d{2}:?\d{2})?)?"
    r"|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}([T ]\d{1,2}:\d{2}(:\d{2})?)?"
    r"|\d{1,2}[ -][A-Za-z]{3,9}[ -,]*\d{2,4}"
    r"|[A-Za-z]{3,9}\.? \d{1,2},? \d{4}"
)
_DMY = re.compile(r"(\d{1,2})[-/.](\d{1,2})[-/.]\d{2,4}")

MIN_PARSE_RATIO = 0.95
TOP_N = 10


@dataclass
class ColumnProfile:
    name: str
    position: int
    inferred_type: str
    null_count: int
    unique_count: int
    stats: dict = field(default_factory=dict)


@dataclass
class DatasetProfile:
    row_count: int
    duplicate_rows: int
    missing_cells: int
    columns: list[ColumnProfile]

    def specs(self) -> dict[str, dict]:
        """Typing instructions persisted per column and replayed by apply_types at execution time."""
        return {
            c.name: {"type": c.inferred_type, "dayfirst": bool(c.stats.get("dayfirst", False))}
            for c in self.columns
        }


def _py(x):
    if x is None or x is pd.NaT:
        return None
    if isinstance(x, (np.bool_, bool)):
        return bool(x)
    if isinstance(x, (np.integer, int)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if (math.isnan(x) or math.isinf(x)) else float(x)
    if isinstance(x, (pd.Timestamp, datetime)):
        return x.isoformat()
    return x


# ---------- typed conversion ----------

def _numeric_candidates(s: pd.Series) -> pd.Series:
    """Cleans currency/percent/accounting/thousands formatting; returns floats (NaN where not numeric)."""
    t = s.str.replace(r"^\(([^)]*)\)$", r"-\1", regex=True)
    t = t.str.replace(r"^([-+]?)[$€£¥]\s*", r"\1", regex=True)
    t = t.str.replace(r"\s*%$", "", regex=True)
    thousands = t.str.fullmatch(_THOUSANDS, na=False)
    t = t.mask(thousands, t.str.replace(",", "", regex=False))
    ok = t.str.fullmatch(_NUM.pattern, na=False) & ~t.str.fullmatch(_LEADING_ZERO, na=False)
    return pd.to_numeric(t.where(ok), errors="coerce")


def _to_datetime(s: pd.Series, dayfirst: bool) -> pd.Series:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        out = pd.to_datetime(s, errors="coerce", dayfirst=dayfirst, format="mixed", utc=True)
    return out.dt.tz_localize(None)


def apply_types(df: pd.DataFrame, specs: dict[str, dict]) -> pd.DataFrame:
    out = df.copy()
    for name, spec in specs.items():
        if name not in out.columns:
            continue
        t, s = spec["type"], out[name]
        if t == NUMERIC:
            out[name] = _numeric_candidates(s)
        elif t == BOOLEAN:
            low = s.str.lower()
            out[name] = pd.Series(
                np.where(low.isin(TRUE_TOKENS), True, np.where(low.isin(FALSE_TOKENS), False, None)),
                index=s.index, dtype="boolean",
            )
        elif t == DATETIME:
            out[name] = _to_datetime(s, spec.get("dayfirst", False))
    return out


# ---------- inference ----------

def _detect_dayfirst(values: pd.Series) -> tuple[bool, bool]:
    """Returns (dayfirst, ambiguous). Only decides from the data itself."""
    m = values.str.extract(_DMY)
    if m.isna().all().all():
        return False, False
    a, b = pd.to_numeric(m[0], errors="coerce"), pd.to_numeric(m[1], errors="coerce")
    if (a > 12).any():
        return True, False
    if (b > 12).any():
        return False, False
    return False, True


def infer_type(v: pd.Series) -> tuple[str, dict]:
    """v: non-null string values. Returns (type, extra_info)."""
    n = len(v)
    if n == 0:
        return TEXT, {}
    low = v.str.lower()
    if low.isin(BOOL_TOKENS).all():
        return BOOLEAN, {}
    if _numeric_candidates(v).notna().mean() >= MIN_PARSE_RATIO:
        return NUMERIC, {}
    sample = v.iloc[:: max(1, n // 500)]
    if sample.str.fullmatch(_DATE_LIKE.pattern, na=False).mean() >= MIN_PARSE_RATIO:
        dayfirst, ambiguous = _detect_dayfirst(sample)
        if _to_datetime(sample, dayfirst).notna().mean() >= MIN_PARSE_RATIO:
            return DATETIME, {"dayfirst": dayfirst, "ambiguous_day_month": ambiguous}
    nunique = v.nunique()
    if v.str.len().mean() <= 50 and (nunique <= 20 or (nunique <= 100 and nunique / n <= 0.2)):
        return CATEGORICAL, {}
    return TEXT, {}


# ---------- statistics ----------

def _top_values(s: pd.Series, k: int) -> list[dict]:
    vc = s.value_counts().head(k)
    return [{"value": _py(i), "count": int(c)} for i, c in vc.items()]


def _column_stats(typed: pd.Series, raw: pd.Series, t: str, extra: dict) -> dict:
    nn = typed.dropna()
    if t == NUMERIC:
        n = len(nn)
        qs = nn.quantile([0.25, 0.5, 0.75]) if n else None
        return {
            "min": _py(nn.min()) if n else None, "max": _py(nn.max()) if n else None,
            "mean": _py(nn.mean()) if n else None, "median": _py(qs[0.5]) if n else None,
            "std": _py(nn.std()) if n > 1 else None,
            "q25": _py(qs[0.25]) if n else None, "q75": _py(qs[0.75]) if n else None,
            "zeros": int((nn == 0).sum()), "negatives": int((nn < 0).sum()),
            "integer_like": bool(n and (nn % 1 == 0).all()),
            "invalid_count": int(raw.notna().sum() - n),  # values present but not parseable as numbers
        }
    if t == BOOLEAN:
        return {"true_count": int(nn.sum()), "false_count": int((~nn.astype(bool)).sum())}
    if t == DATETIME:
        span = (nn.max() - nn.min()).days if len(nn) else None
        return {
            "min": _py(nn.min()) if len(nn) else None, "max": _py(nn.max()) if len(nn) else None,
            "span_days": _py(span), "invalid_count": int(raw.notna().sum() - len(nn)), **extra,
        }
    if t == CATEGORICAL:
        return {"top_values": _top_values(nn, TOP_N)}
    lens = nn.str.len() if len(nn) else pd.Series([], dtype=int)
    return {
        "avg_length": _py(lens.mean()) if len(lens) else None,
        "max_length": _py(lens.max()) if len(lens) else None,
        "examples": [str(x)[:100] for x in nn.head(3)],
    }


def profile_dataframe(df: pd.DataFrame) -> DatasetProfile:
    cols: list[ColumnProfile] = []
    for i, name in enumerate(df.columns):
        raw = df[name]
        t, extra = infer_type(raw.dropna())
        typed = apply_types(df[[name]], {name: {"type": t, **extra}})[name]
        cols.append(ColumnProfile(
            name=name, position=i, inferred_type=t,
            null_count=int(raw.isna().sum()),  # truly missing; unparseable values are reported as invalid_count
            unique_count=int(typed.nunique(dropna=True)),
            stats=_column_stats(typed, raw, t, extra),
        ))
    return DatasetProfile(
        row_count=len(df), duplicate_rows=int(df.duplicated().sum()),
        missing_cells=int(df.isna().sum().sum()), columns=cols,
    )


# ---------- scalar parsing (used by the plan validator to coerce filter values) ----------

def parse_number(text: str) -> float | None:
    v = _numeric_candidates(pd.Series([str(text).strip()], dtype=object)).iloc[0]
    return None if pd.isna(v) else float(v)


def parse_datetime(text: str, dayfirst: bool = False) -> pd.Timestamp | None:
    v = _to_datetime(pd.Series([str(text).strip()], dtype=object), dayfirst).iloc[0]
    return None if pd.isna(v) else v
