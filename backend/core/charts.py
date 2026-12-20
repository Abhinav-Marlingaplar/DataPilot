"""Deterministic chart selection from the plan + result shape (never from the LLM).

Spec: {type, title, x, y:[keys], data:[{...}], x_label, y_label, horizontal, truncated}
type is one of: bar | line | pie | histogram | scatter | heatmap. select_chart returns None when a table is the right output."""
from core.executor import ExecutionResult
from core.plan import metric_name

MAX_BAR_POINTS = 50
MAX_LINE_POINTS = 500
MAX_PIE_SLICES = 8
MAX_SERIES = 8


def _records(table: dict, limit: int) -> tuple[list[dict], bool]:
    cols = table["columns"]
    rows = table["rows"][:limit]
    return [dict(zip(cols, r)) for r in rows], len(table["rows"]) > limit


def _label(v) -> str:
    return "∅" if v is None else str(v)


def _spec(type_: str, title: str, x: str, y: list[str], data: list[dict], truncated: bool = False, **extra) -> dict:
    return {"type": type_, "title": title, "x": x, "y": y, "data": data, "truncated": truncated,
            "x_label": extra.pop("x_label", x), "y_label": extra.pop("y_label", ", ".join(y)),
            "horizontal": extra.pop("horizontal", False), **extra}


def _is_horizontal(data: list[dict], x: str) -> bool:
    return len(data) > 8 or any(len(str(d[x])) > 12 for d in data)


def _bar_groups(plan, res: ExecutionResult, group_by: list[str], names: list[str], title: str) -> dict | None:
    t = res.table
    if not t["rows"] or len(group_by) not in (1, 2):
        return None
    if len(group_by) == 1:
        g = group_by[0]
        data, trunc = _records(t, MAX_BAR_POINTS)
        for d in data:
            d[g] = _label(d[g])
        return _spec("bar", title, g, names[:4], data, trunc, horizontal=_is_horizontal(data, g), x_label=g)
    g0, g1 = group_by
    recs, _ = _records(t, len(t["rows"]))
    cats0 = list(dict.fromkeys(_label(r[g0]) for r in recs))
    cats1 = list(dict.fromkeys(_label(r[g1]) for r in recs))
    if len(names) == 1 and len(cats1) <= MAX_SERIES and len(cats0) <= 30:  # grouped bars: pivot to wide form
        wide: dict[str, dict] = {c: {g0: c} for c in cats0}
        for r in recs:
            wide[_label(r[g0])][_label(r[g1])] = r[names[0]]
        return _spec("bar", title, g0, cats1, list(wide.values()), False, y_label=names[0], x_label=g0,
                     horizontal=_is_horizontal(list(wide.values()), g0))
    combo = [{"group": f"{_label(r[g0])} · {_label(r[g1])}", names[0]: r[names[0]]} for r in recs[:MAX_BAR_POINTS]]
    return _spec("bar", title, "group", [names[0]], combo, len(recs) > MAX_BAR_POINTS, x_label=f"{g0} · {g1}", horizontal=True)


def select_chart(plan, res: ExecutionResult, ctypes: dict[str, str]) -> dict | None:
    t = res.table
    if not t["rows"]:
        return None
    op = plan.operation

    if op == "aggregate":
        names = [metric_name(m) for m in plan.metrics]
        if not plan.group_by:
            return None
        return _bar_groups(plan, res, plan.group_by, names, f"{', '.join(names)} by {' & '.join(plan.group_by)}")

    if op == "top_n":
        if plan.group_by is None:
            return None
        name = metric_name(plan.metric)
        return _bar_groups(plan, res, [plan.group_by], [name], f"Top {len(t['rows'])} {plan.group_by} by {name}")

    if op == "time_trend":
        name = metric_name(plan.metric)
        data, trunc = _records(t, MAX_LINE_POINTS)
        return _spec("line", f"{name} per {dict(D='day', W='week', M='month', Q='quarter', Y='year')[plan.frequency]}",
                     "period", [name], data, trunc, x_label=plan.date_column)

    if op == "value_counts":
        c = plan.column
        if res.stats.get("binned"):
            data, _ = _records(t, MAX_BAR_POINTS)
            return _spec("histogram", f"Distribution of {c}", "bin", ["count"],
                         [{"bin": d["bin"], "count": d["count"]} for d in data], False, x_label=c, y_label="count")
        data, trunc = _records(t, MAX_BAR_POINTS)
        for d in data:
            d["value"] = _label(d["value"])
        if len(data) <= MAX_PIE_SLICES and ctypes.get(c) in ("categorical", "boolean") and len(data) >= 2:
            return _spec("pie", f"Share of {c}", "value", ["count"],
                         [{"value": d["value"], "count": d["count"]} for d in data], False, x_label=c)
        return _spec("bar", f"Most frequent values of {c}", "value", ["count"],
                     [{"value": d["value"], "count": d["count"]} for d in data], trunc,
                     horizontal=_is_horizontal(data, "value"), x_label=c, y_label="count")

    if op == "correlation":
        sc = res.extras.get("scatter")
        if sc and sc["points"]:
            r = res.stats["strongest_pairs"][0]["r"] if res.stats["strongest_pairs"] else None
            title = f"{sc['y']} vs {sc['x']}" + (f" (r = {r})" if r is not None else "")
            return _spec("scatter", title, "x", ["y"], sc["points"], False, x_label=sc["x"], y_label=sc["y"])
        cols = plan.columns
        data = [{"x": a, "y": row[0], "value": row[i + 1]} for row in t["rows"] for i, a in enumerate(cols)]
        return _spec("heatmap", f"{plan.method.title()} correlation", "x", ["y"], data, False,
                     categories=cols, x_label="", y_label="")

    if op == "missing_values":
        data = [d for d in _records(t, MAX_BAR_POINTS)[0] if d["missing"] > 0]
        if not data:
            return None
        return _spec("bar", "Missing values by column (%)", "column", ["missing_pct"],
                     [{"column": d["column"], "missing_pct": d["missing_pct"]} for d in data], False,
                     horizontal=True, x_label="column", y_label="% missing")

    return None  # describe, filter: tables
