"""Deterministic, keyword-based planner used when no Groq key is set. Same output format as the LLM path.
Handles common question shapes only; filters are not supported here."""
import re

from core.llm.errors import Unsupported
from core.schema import ColumnSchema

HELP = ("Demo mode understands questions like: 'average <number column> by <category column>', 'top 5 <category> by <number>', "
        "'distribution of <column>', 'trend of <number> per month', 'correlation', 'missing values', 'summary of the data'.")


def _words(text: str) -> list[str]:
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in re.findall(r"[a-z0-9]+", text.lower())]


def _mentioned(question: str, columns: list[ColumnSchema]) -> list[ColumnSchema]:
    qw = _words(question)
    hits = []
    for c in columns:
        cw = _words(c.name)
        if cw and all(w in qw for w in cw):
            hits.append((qw.index(cw[0]), c))
    return [c for _, c in sorted(hits, key=lambda h: h[0])]


def _has(q: str, pattern: str) -> bool:
    return re.search(pattern, q) is not None


def _agg_func(q: str) -> str | None:
    for func, pattern in (("mean", r"average|\bmean\b|\bavg\b"), ("median", r"median"), ("sum", r"total|\bsum\b"),
                          ("max", r"maximum|\bmax\b"), ("min", r"minimum|\bmin\b"), ("count", r"how many|\bcount\b|number of")):
        if _has(q, pattern):
            return func
    return None


def demo_plan(question: str, columns: list[ColumnSchema]) -> dict:
    q = question.lower()
    found = _mentioned(question, columns)
    nums = [c for c in found if c.type == "numeric"]
    cats = [c for c in found if c.type in ("categorical", "text", "boolean")]
    dates = [c for c in columns if c.type == "datetime"]
    names = [c.name for c in found]

    if _has(q, r"missing|null|empty|blank|incomplete"):
        return {"operation": "missing_values", "columns": names or None}
    if _has(q, r"correlat|relationship|related"):
        return {"operation": "correlation", "columns": [c.name for c in nums] if len(nums) >= 2 else None}
    if _has(q, r"trend|over time|monthly|weekly|daily|yearly|quarterly|(per|by) (day|week|month|quarter|year)"):
        if not dates:
            raise Unsupported("There is no date column in this dataset, so a trend over time isn't possible.")
        date_col = next((c for c in found if c.type == "datetime"), dates[0])
        freq = next((f for f, p in (("D", r"daily|day"), ("W", r"weekly|week"), ("Q", r"quarter"), ("Y", r"yearly|year")) if _has(q, p)), "M")
        func = _agg_func(q)
        metric = {"func": "mean" if func == "mean" else "sum", "column": nums[0].name} if nums else {"func": "count", "column": None}
        return {"operation": "time_trend", "date_column": date_col.name, "frequency": freq, "metric": metric}
    if _has(q, r"\btop\b|bottom|highest|lowest|best|worst|\bmost\b|least|largest|smallest"):
        m = re.search(r"(?:top|bottom|first)\s+(\d+)", q)
        n = min(100, max(1, int(m.group(1)))) if m else 5
        asc = _has(q, r"bottom|lowest|worst|least|smallest")
        if cats:
            metric = {"func": "mean" if _agg_func(q) == "mean" else "sum", "column": nums[0].name} if nums else {"func": "count", "column": None}
            return {"operation": "top_n", "group_by": cats[0].name, "metric": metric, "n": n, "ascending": asc}
        if nums:
            return {"operation": "top_n", "group_by": None, "metric": {"func": "max", "column": nums[0].name}, "n": n, "ascending": asc}
        raise Unsupported(f"Name the column to rank by. {HELP}")
    if _has(q, r"summar|describe|overview|statistic|\bstats\b|profile"):
        return {"operation": "describe", "columns": names or None}
    if _has(q, r"distribution|breakdown|frequency|histogram") and (cats or nums):
        return {"operation": "value_counts", "column": (cats or nums)[0].name}
    func = _agg_func(q)
    if func and (nums or func == "count"):
        metric = {"func": func, "column": nums[0].name if nums else None}
        return {"operation": "aggregate", "group_by": [cats[0].name] if cats else [], "metrics": [metric]}
    raise Unsupported(f"I couldn't map that question to an analysis in demo mode. {HELP}")
