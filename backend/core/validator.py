"""Semantic plan validation against the dataset's actual schema.

Resolves column names to their canonical spelling, checks type compatibility, coerces filter values to
the column type, and collects *all* problems (the issue list is what the LLM repair call receives)."""
import difflib
import re

from core.plan import (
    Issue, Metric, PlanValidationError, metric_name,
)
from core.profiler import TRUE_TOKENS, FALSE_TOKENS, parse_datetime, parse_number
from core.schema import ColumnSchema

NUM, CAT, BOOL, DT, TEXT = "numeric", "categorical", "boolean", "datetime", "text"
ORDERED = (NUM, DT)
GROUPABLE = (NUM, CAT, BOOL, TEXT)
MAX_IN_VALUES = 100


def _norm(s: str) -> str:
    return re.sub(r"[^0-9a-z]", "", s.casefold())


class _Validator:
    def __init__(self, columns: list[ColumnSchema]):
        self.columns = columns
        self.exact = {c.name: c for c in columns}
        self.issues: list[Issue] = []

    # ---- helpers ----
    def issue(self, path: str, code: str, message: str) -> None:
        self.issues.append(Issue(path=path, code=code, message=message))

    def _resolve(self, name: str) -> ColumnSchema | None:
        if name in self.exact:
            return self.exact[name]
        for key in (lambda s: s.strip(), lambda s: s.strip().casefold(), _norm):
            hits = [c for c in self.columns if key(c.name) == key(name)]
            if len(hits) == 1 and key(name):
                return hits[0]
        return None

    def col(self, name: str, path: str, types: tuple | None = None, need: str = "") -> ColumnSchema | None:
        c = self._resolve(name)
        if c is None:
            close = difflib.get_close_matches(name, [x.name for x in self.columns], n=3, cutoff=0.5)
            hint = f" Did you mean: {', '.join(repr(x) for x in close)}?" if close else ""
            avail = ", ".join(repr(x.name) for x in self.columns[:60])
            self.issue(path, "unknown_column", f"Column {name!r} does not exist.{hint} Available columns: {avail}.")
            return None
        if types and c.type not in types:
            self.issue(path, "wrong_type",
                       f"Column {c.name!r} is {c.type}; {need or 'this operation'} requires {' or '.join(types)}.")
            return None
        return c

    def cols(self, names: list[str] | None, path: str, types: tuple | None = None, need: str = "") -> list[str] | None:
        if names is None:
            return None
        out: list[str] = []
        for i, n in enumerate(names):
            c = self.col(n, f"{path}[{i}]", types, need)
            if c and c.name not in out:
                out.append(c.name)
        return out

    # ---- value coercion ----
    def coerce(self, v, c: ColumnSchema, path: str):
        if c.type == NUM:
            if isinstance(v, bool):
                self.issue(path, "bad_value", f"{v!r} is not a number (column {c.name!r} is numeric).")
                return None
            if isinstance(v, (int, float)):
                return v
            n = parse_number(v)
            if n is None:
                self.issue(path, "bad_value", f"{v!r} is not a number (column {c.name!r} is numeric).")
            return n
        if c.type == DT:
            ts = parse_datetime(v, c.dayfirst) if isinstance(v, str) else None
            if ts is None:
                self.issue(path, "bad_value", f"{v!r} is not a date (column {c.name!r} is datetime). Use e.g. 2024-01-31.")
                return None
            return ts.isoformat()
        if c.type == BOOL:
            if isinstance(v, bool):
                return v
            low = str(v).strip().lower()
            if low in TRUE_TOKENS:
                return True
            if low in FALSE_TOKENS:
                return False
            self.issue(path, "bad_value", f"{v!r} is not a boolean (column {c.name!r} is boolean).")
            return None
        return str(v).strip()  # categorical / text

    def filter(self, f, path: str) -> None:
        c = self.col(f.column, f"{path}.column")
        if c is None:
            return
        f.column = c.name
        if f.op in ("is_null", "not_null"):
            f.value = None
            return
        if f.op in (">", ">=", "<", "<=", "between") and c.type not in ORDERED:
            self.issue(path, "wrong_type", f"Operator {f.op!r} needs a numeric or datetime column; {c.name!r} is {c.type}.")
            return
        if f.op == "contains" and c.type not in (CAT, TEXT):
            self.issue(path, "wrong_type", f"'contains' needs a categorical or text column; {c.name!r} is {c.type}.")
            return
        vp = f"{path}.value"
        if f.op in ("in", "not_in", "between"):
            vals = f.value if isinstance(f.value, list) else ([] if f.value is None else [f.value])
            if f.op == "between":
                if len(vals) != 2:
                    self.issue(vp, "bad_value", "'between' needs exactly two values [low, high].")
                    return
            elif not vals or len(vals) > MAX_IN_VALUES:
                self.issue(vp, "bad_value", f"{f.op!r} needs between 1 and {MAX_IN_VALUES} values.")
                return
            out = [self.coerce(x, c, vp) for x in vals]
            if any(x is None for x in out):
                return
            if f.op == "between" and out[0] > out[1]:
                out = [out[1], out[0]]
            f.value = out
            return
        if isinstance(f.value, list) or f.value is None:
            self.issue(vp, "bad_value", f"Operator {f.op!r} needs a single value.")
            return
        if f.op == "contains" and not isinstance(f.value, str):
            self.issue(vp, "bad_value", "'contains' needs a text value.")
            return
        v = self.coerce(f.value, c, vp)
        if v is not None:
            f.value = v

    def metric(self, m: Metric, path: str) -> None:
        if m.column is None:
            if m.func != "count":
                self.issue(path, "missing_column", f"Metric {m.func!r} needs a column (only 'count' may omit it).")
            return
        types = {"sum": (NUM,), "mean": (NUM,), "median": (NUM,), "min": ORDERED, "max": ORDERED}.get(m.func)
        c = self.col(m.column, f"{path}.column", types, f"{m.func!r}")
        if c:
            m.column = c.name

    def group_cols(self, names: list[str], path: str) -> list[str]:
        out = []
        for i, n in enumerate(names):
            c = self.col(n, f"{path}[{i}]")
            if c is None:
                continue
            if c.type == DT:
                self.issue(f"{path}[{i}]", "wrong_type",
                           f"Cannot group by datetime column {c.name!r}; use operation 'time_trend' for trends over time.")
            elif c.name not in out:
                out.append(c.name)
        return out

    # ---- per-operation ----
    def run(self, plan):
        for i, f in enumerate(plan.filters):
            self.filter(f, f"filters[{i}]")
        op = plan.operation
        if op in ("describe", "missing_values"):
            plan.columns = self.cols(plan.columns, "columns")
        elif op == "filter":
            plan.columns = self.cols(plan.columns, "columns")
            for i, s in enumerate(plan.sort):
                c = self.col(s.column, f"sort[{i}].column")
                if c:
                    s.column = c.name
        elif op == "aggregate":
            plan.group_by = self.group_cols(plan.group_by, "group_by")
            names = []
            for i, m in enumerate(plan.metrics):
                self.metric(m, f"metrics[{i}]")
                names.append(metric_name(m))
            if len(set(names)) != len(names):
                self.issue("metrics", "duplicate_metric", "The same metric appears more than once.")
            clash = set(names) & set(plan.group_by)
            if clash:
                self.issue("metrics", "name_conflict", f"Metric output name conflicts with group column: {sorted(clash)}.")
            if plan.sort:
                outputs = list(plan.group_by) + names
                hit = next((o for o in outputs if o == plan.sort.column), None) or next(
                    (o for o in outputs if _norm(o) == _norm(plan.sort.column)), None)
                if hit is None:
                    self.issue("sort.column", "unknown_column",
                               f"Sort column {plan.sort.column!r} must be one of the output columns: {outputs}.")
                else:
                    plan.sort.column = hit
        elif op == "top_n":
            if plan.group_by is not None:
                g = self.group_cols([plan.group_by], "group_by")
                plan.group_by = g[0] if g else plan.group_by
                self.metric(plan.metric, "metric")
                if plan.columns:
                    self.issue("columns", "unexpected", "'columns' applies only when group_by is null (ranking rows).")
            else:
                if plan.metric.column is None:
                    self.issue("metric.column", "missing_column", "Ranking rows needs metric.column (a numeric or datetime column).")
                else:
                    c = self.col(plan.metric.column, "metric.column", ORDERED, "ranking rows")
                    if c:
                        plan.metric.column = c.name
                plan.columns = self.cols(plan.columns, "columns")
        elif op == "value_counts":
            c = self.col(plan.column, "column")
            if c:
                plan.column = c.name
        elif op == "correlation":
            if plan.columns is None:
                nums = [c.name for c in self.columns if c.type == NUM][:20]
                if len(nums) < 2:
                    self.issue("columns", "not_enough_columns", "Correlation needs at least two numeric columns; the dataset has fewer.")
                plan.columns = nums
            else:
                plan.columns = self.cols(plan.columns, "columns", (NUM,), "correlation")
                if len(plan.columns) < 2 and not self.issues:
                    self.issue("columns", "not_enough_columns", "Correlation needs at least two distinct numeric columns.")
        elif op == "time_trend":
            c = self.col(plan.date_column, "date_column", (DT,), "a time trend")
            if c:
                plan.date_column = c.name
            self.metric(plan.metric, "metric")
        return plan


def validate_plan(plan, columns: list[ColumnSchema]):
    """Returns a canonicalised deep copy of the plan or raises PlanValidationError with every issue found."""
    v = _Validator(columns)
    out = v.run(plan.model_copy(deep=True))
    if v.issues:
        raise PlanValidationError(v.issues)
    return out
