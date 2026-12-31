"""Deterministic Pandas/NumPy execution of a *validated* plan. No eval/query/SQL, no string-built code:
column names are only ever used as dict/column keys."""
import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from core.plan import MAX_RESULT_ROWS, metric_name
from core.profiler import _py
from core.schema import ColumnSchema

MAX_PERIODS = 1000
MAX_SCATTER_POINTS = 500
BIN_THRESHOLD = 20  # numeric value_counts with more distinct values than this is binned (histogram)


class ExecutionError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


@dataclass
class ExecutionResult:
    kind: str  # the operation name
    table: dict  # {"columns": [...], "rows": [[...]], "total_rows": int, "truncated": bool}
    stats: dict = field(default_factory=dict)
    extras: dict = field(default_factory=dict)  # chart-only data (e.g. scatter points); not persisted as table


# ---------- helpers ----------

def _cell(v):
    if isinstance(v, (list, dict)):
        return v
    return _py(None if (v is None or (not isinstance(v, str) and pd.isna(v))) else v)


def make_table(df: pd.DataFrame, cap: int = MAX_RESULT_ROWS) -> dict:
    total = len(df)
    head = df.head(cap)
    rows = [[_cell(v) for v in row] for row in head.astype(object).itertuples(index=False, name=None)]
    return {"columns": [str(c) for c in head.columns], "rows": rows, "total_rows": total, "truncated": total > cap}


def _tidy_keys(df: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    """Integral float group keys (3.0) display as ints (3)."""
    for k in keys:
        s = df[k]
        if pd.api.types.is_float_dtype(s) and s.dropna().map(float.is_integer).all():
            df[k] = s.astype("Int64")
    return df


def _merge_spellings(s: pd.Series) -> pd.Series:
    """Real data spells the same value many ways ('Sales', 'sales ', 'SALES'). For grouping, values that differ only
    by case or surrounding spaces are one group, shown under their most common spelling."""
    raw = s.dropna().astype(str).str.strip()
    counts = raw.value_counts()  # most frequent spelling first
    spellings = pd.DataFrame({"spelling": counts.index, "key": counts.index.str.casefold()}).drop_duplicates("key").set_index("key")["spelling"]
    out = s.copy()
    out.loc[raw.index] = raw.str.casefold().map(spellings)
    return out


def _round(x, nd=4):
    x = _py(x)
    return round(x, nd) if isinstance(x, float) else x


_FUNCS = {"sum", "mean", "median", "min", "max", "count", "nunique"}


def _agg_group(gb, m):
    if m.column is None:
        return gb.size()
    if m.func not in _FUNCS:
        raise ExecutionError("bad_metric", f"Unsupported function {m.func!r}.")
    if m.func == "sum":  # all-missing group -> null (not a misleading 0)
        return gb[m.column].sum(min_count=1)
    return getattr(gb[m.column], m.func)()


def _agg_scalar(df: pd.DataFrame, m):
    if m.column is None:
        return len(df)
    s = df[m.column]
    return s.sum(min_count=1) if m.func == "sum" else getattr(s, m.func)()


# ---------- filtering ----------

def _mask(df: pd.DataFrame, f, ctype: str) -> pd.Series:
    s = df[f.column]
    if f.op == "is_null":
        return s.isna()
    if f.op == "not_null":
        return s.notna()
    if ctype in ("categorical", "text"):
        cmp = s.astype("string").str.strip().str.casefold()  # text matching is case/space-insensitive
        low = lambda v: str(v).strip().casefold()
        if f.op == "==":
            m = cmp == low(f.value)
        elif f.op == "!=":
            m = (cmp != low(f.value)) & s.notna()
        elif f.op == "in":
            m = cmp.isin([low(v) for v in f.value])
        elif f.op == "not_in":
            m = ~cmp.isin([low(v) for v in f.value]) & s.notna()
        elif f.op == "contains":
            m = s.astype("string").str.contains(str(f.value), case=False, regex=False, na=False)
        else:
            raise ExecutionError("bad_filter", f"Operator {f.op!r} is not valid for {ctype} columns.")
    else:
        conv = (lambda v: pd.Timestamp(v)) if ctype == "datetime" else (lambda v: v)
        if f.op in ("between",):
            lo, hi = conv(f.value[0]), conv(f.value[1])
            m = (s >= lo) & (s <= hi)
        elif f.op in ("in", "not_in"):
            vals = [conv(v) for v in f.value]
            m = s.isin(vals) if f.op == "in" else (~s.isin(vals) & s.notna())
        else:
            v = conv(f.value)
            ops = {"==": s.__eq__, "!=": s.__ne__, ">": s.__gt__, ">=": s.__ge__, "<": s.__lt__, "<=": s.__le__}
            if f.op not in ops:
                raise ExecutionError("bad_filter", f"Operator {f.op!r} is not valid for {ctype} columns.")
            m = ops[f.op](v)
            if f.op == "!=":
                m = m & s.notna()
    return m.fillna(False).astype(bool)


def apply_filters(df: pd.DataFrame, filters, ctypes: dict[str, str]) -> pd.DataFrame:
    for f in filters:
        df = df[_mask(df, f, ctypes[f.column])]
    return df


# ---------- operations ----------

def _describe(plan, df, ctypes) -> ExecutionResult:
    cols = plan.columns or list(df.columns)
    out = []
    for c in cols:
        s, t = df[c], ctypes[c]
        nn = s.dropna()
        row = {"column": c, "type": t, "count": len(nn), "missing": int(s.isna().sum()), "unique": int(nn.nunique())}
        if t == "numeric" and len(nn):
            q = nn.quantile([0.25, 0.5, 0.75])
            row.update(mean=nn.mean(), std=nn.std() if len(nn) > 1 else None, min=nn.min(), q25=q[0.25],
                       median=q[0.5], q75=q[0.75], max=nn.max())
        elif t == "datetime" and len(nn):
            row.update(min=nn.min(), max=nn.max())
        elif len(nn):
            vc = nn.value_counts()
            row.update(top=vc.index[0], top_freq=int(vc.iloc[0]))
        out.append(row)
    order = ["column", "type", "count", "missing", "unique", "mean", "std", "min", "q25", "median", "q75", "max", "top", "top_freq"]
    t = pd.DataFrame(out).reindex(columns=order)
    t = t.drop(columns=[c for c in ("mean", "std", "q25", "median", "q75", "top", "top_freq") if t[c].isna().all()])
    for c in t.columns:
        if t[c].dtype == float:
            t[c] = t[c].map(lambda x: _round(x))
    return ExecutionResult("describe", make_table(t), {"columns_described": len(cols), "rows": len(df)})


def _filter_rows(plan, df, ctypes) -> ExecutionResult:
    out = df
    if plan.sort:
        out = out.sort_values([s.column for s in plan.sort], ascending=[not s.descending for s in plan.sort],
                              kind="mergesort", na_position="last")
    matched = len(out)
    out = out.head(plan.limit)
    if plan.columns:
        out = out[plan.columns]
    return ExecutionResult("filter", make_table(out), {"matched_rows": matched, "returned_rows": len(out)})


def _aggregate_frame(df: pd.DataFrame, group_by: list[str], metrics, ctypes: dict[str, str]) -> pd.DataFrame:
    if group_by:
        df = df.assign(**{g: _merge_spellings(df[g]) for g in group_by if ctypes[g] in ("categorical", "text")})
        gb = df.groupby(group_by, dropna=True, observed=True, sort=True)
        parts = {metric_name(m): _agg_group(gb, m) for m in metrics}
        out = pd.concat(parts, axis=1).reset_index()
        return _tidy_keys(out, group_by)
    return pd.DataFrame([{metric_name(m): _agg_scalar(df, m) for m in metrics}])


def _aggregate(plan, df, ctypes) -> ExecutionResult:
    out = _aggregate_frame(df, plan.group_by, plan.metrics, ctypes)
    total_groups = len(out)
    if plan.sort:
        out = out.sort_values(plan.sort.column, ascending=not plan.sort.descending, kind="mergesort", na_position="last")
    out = out.head(plan.limit)
    for m in plan.metrics:
        n = metric_name(m)
        if out[n].dtype == float:
            out[n] = out[n].map(_round)
    return ExecutionResult("aggregate", make_table(out), {"groups": total_groups, "grouped": bool(plan.group_by)})


def _top_n(plan, df, ctypes) -> ExecutionResult:
    if plan.group_by is not None:
        out = _aggregate_frame(df, [plan.group_by], [plan.metric], ctypes)
        name = metric_name(plan.metric)
        total = len(out)
        out = out.sort_values(name, ascending=plan.ascending, kind="mergesort", na_position="last").head(plan.n)
        if out[name].dtype == float:
            out[name] = out[name].map(_round)
        return ExecutionResult("top_n", make_table(out), {"groups": total, "n": plan.n, "mode": "groups"})
    col = plan.metric.column
    out = df.dropna(subset=[col]).sort_values(col, ascending=plan.ascending, kind="mergesort").head(plan.n)
    if plan.columns:
        keep = list(dict.fromkeys([*plan.columns, col]))
        out = out[keep]
    return ExecutionResult("top_n", make_table(out), {"n": plan.n, "mode": "rows", "ranked_by": col})


def _value_counts(plan, df, ctypes) -> ExecutionResult:
    s = df[plan.column]
    if ctypes[plan.column] in ("categorical", "text"):
        s = _merge_spellings(s)
    nn = s.dropna()
    total = len(nn)
    stats = {"non_null": total, "missing": int(s.isna().sum()), "unique": int(nn.nunique())}
    if total == 0:
        raise ExecutionError("no_data", f"Column {plan.column!r} has no values after filtering.")
    if ctypes[plan.column] == "numeric" and stats["unique"] > BIN_THRESHOLD:
        nbins = int(min(20, max(5, math.ceil(math.log2(total) + 1))))
        counts, edges = np.histogram(nn.astype(float), bins=nbins)
        tbl = pd.DataFrame({
            "bin": [f"{edges[i]:.4g} – {edges[i + 1]:.4g}" for i in range(nbins)],
            "count": counts.astype(int),
            "percent": np.round(counts / total * 100, 2),
            "bin_start": np.round(edges[:-1], 6), "bin_end": np.round(edges[1:], 6),
        })
        return ExecutionResult("value_counts", make_table(tbl), {**stats, "binned": True, "bins": nbins})
    vc = nn.value_counts()
    vc = vc.iloc[np.lexsort((vc.index.astype(str), -vc.values))]  # count desc, then value asc: deterministic
    top = vc.head(plan.n)
    tbl = pd.DataFrame({"value": top.index, "count": top.values.astype(int),
                        "percent": np.round(top.values / total * 100, 2)})
    return ExecutionResult("value_counts", make_table(tbl),
                           {**stats, "binned": False, "other_count": int(total - top.sum())})


def _correlation(plan, df, ctypes) -> ExecutionResult:
    cols = plan.columns
    sub = df[cols].astype(float)
    if sub.dropna(how="any").shape[0] < 3:
        raise ExecutionError("insufficient_data", "Fewer than 3 rows have values in all selected columns.")
    corr = sub.corr(method=plan.method)
    tbl = corr.round(4).reset_index().rename(columns={"index": "column"})
    tbl.columns = ["column", *cols]
    pairs = []
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            r = corr.loc[a, b]
            if not pd.isna(r):
                pairs.append({"a": a, "b": b, "r": round(float(r), 4)})
    pairs.sort(key=lambda p: (-abs(p["r"]), p["a"], p["b"]))
    stats = {"method": plan.method, "observations": int(sub.dropna().shape[0]), "strongest_pairs": pairs[:5]}
    extras = {}
    if len(cols) == 2:
        pts = sub.dropna()
        if len(pts) > MAX_SCATTER_POINTS:
            pts = pts.iloc[np.linspace(0, len(pts) - 1, MAX_SCATTER_POINTS).astype(int)]
        extras["scatter"] = {"x": cols[0], "y": cols[1],
                             "points": [{"x": _py(a), "y": _py(b)} for a, b in pts.itertuples(index=False, name=None)]}
    return ExecutionResult("correlation", make_table(tbl), stats, extras)


def _missing_values(plan, df, ctypes) -> ExecutionResult:
    cols = plan.columns or list(df.columns)
    n = len(df)
    rows = [{"column": c, "missing": int(df[c].isna().sum()), "present": int(df[c].notna().sum())} for c in cols]
    t = pd.DataFrame(rows)
    t["missing_pct"] = np.round(t["missing"] / n * 100, 2) if n else 0.0
    t = t.sort_values(["missing", "column"], ascending=[False, True], kind="mergesort")
    return ExecutionResult("missing_values", make_table(t[["column", "missing", "missing_pct", "present"]]),
                           {"rows": n, "columns_with_missing": int((t["missing"] > 0).sum()),
                            "total_missing_cells": int(t["missing"].sum())})


def _period_label(p: pd.Period, freq: str) -> str:
    if freq in ("D", "W"):
        return p.start_time.date().isoformat()
    if freq == "M":
        return f"{p.year}-{p.month:02d}"
    if freq == "Q":
        return f"{p.year}-Q{p.quarter}"
    return str(p.year)


def _time_trend(plan, df, ctypes) -> ExecutionResult:
    dc, m = plan.date_column, plan.metric
    cols = [dc] + ([m.column] if m.column else [])
    d = df[cols].dropna(subset=[dc])
    if d.empty:
        raise ExecutionError("no_data", f"No rows with a valid {dc!r} after filtering.")
    per = d[dc].dt.to_period(plan.frequency)
    n_periods = (per.max() - per.min()).n + 1
    if n_periods > MAX_PERIODS:
        raise ExecutionError("too_many_periods",
                             f"The range spans {n_periods} periods; use a coarser frequency (W, M, Q or Y).")
    gb = d.groupby(per)
    vals = _agg_group(gb, m).reindex(pd.period_range(per.min(), per.max(), freq=plan.frequency))
    if m.func in ("sum", "count", "nunique") or m.column is None:
        # periods with no rows at all are genuinely zero; periods whose rows are all-missing stay null for sums
        vals = vals.mask(gb.size().reindex(vals.index).isna(), 0)
    name = metric_name(m)
    tbl = pd.DataFrame({"period": [_period_label(p, plan.frequency) for p in vals.index], name: vals.values})
    if tbl[name].dtype == float:
        tbl[name] = tbl[name].map(_round)
    series = tbl[name].astype(float)
    peak = series.idxmax() if series.notna().any() else None
    first, last = series.iloc[0], series.iloc[-1]
    stats = {
        "periods": len(tbl), "frequency": plan.frequency,
        "first_period": tbl["period"].iloc[0], "last_period": tbl["period"].iloc[-1],
        "peak": {"period": tbl["period"].iloc[peak], "value": _round(series.iloc[peak])} if peak is not None else None,
        "change_pct": _round((last - first) / abs(first) * 100, 2) if first and not pd.isna(first) and not pd.isna(last) else None,
    }
    if m.func in ("sum", "count"):
        stats["total"] = _round(series.sum())
    return ExecutionResult("time_trend", make_table(tbl), stats)


_OPS = {
    "describe": _describe, "filter": _filter_rows, "aggregate": _aggregate, "top_n": _top_n,
    "value_counts": _value_counts, "correlation": _correlation, "missing_values": _missing_values,
    "time_trend": _time_trend,
}


def execute(plan, typed_df: pd.DataFrame, columns: list[ColumnSchema]) -> ExecutionResult:
    """plan must already have passed validate_plan (canonical names, coerced filter values)."""
    ctypes = {c.name: c.type for c in columns}
    total = len(typed_df)
    df = apply_filters(typed_df, plan.filters, ctypes)
    res = _OPS[plan.operation](plan, df, ctypes)
    res.stats = {"rows_total": total, "rows_after_filters": len(df), **res.stats}
    return res
