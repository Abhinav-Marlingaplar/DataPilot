"""Auto-insights: a handful of analysis plans chosen purely from a dataset's column types and statistics.
There is no question text and no domain knowledge here: the same rules apply to any dataset."""

MAX_INSIGHTS = 6
MIN_ROWS = 5  # below this, trends/distributions/correlations say nothing


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def _frequency(span_days: float) -> str:
    return "D" if span_days <= 92 else "M" if span_days <= 1100 else "Q" if span_days <= 4400 else "Y"


def _correlatable(nums: list[dict], row_count: int, limit: int = 8) -> list[dict]:
    """Numeric columns that can really be correlated together. A correlation needs rows where ALL chosen columns
    have values, and sparse columns often never overlap (a debit/credit pair, or fields that belong to different
    event types). Only null counts are known, so use the guaranteed minimum overlap: sum(non-null) - (k-1) * rows."""
    need = max(3, int(0.05 * row_count))
    chosen: list[dict] = []
    for c in sorted(nums, key=lambda c: c["null_count"]):
        group = chosen + [c]
        if sum(row_count - g["null_count"] for g in group) - (len(group) - 1) * row_count >= need:
            chosen = group
        if len(chosen) == limit:
            break
    return chosen


def suggest_insights(columns: list[dict], row_count: int) -> list[dict]:
    """columns: dicts with name, inferred_type, null_count, unique_count, stats (as stored by the profiler).
    Returns up to MAX_INSIGHTS {"title", "plan"} items, most informative first."""
    nums = [c for c in columns if c["inferred_type"] == "numeric" and c["unique_count"] > 1
            and not (c["unique_count"] == row_count and c["stats"].get("integer_like"))]  # skip ID-like columns
    cats = [c for c in columns if c["inferred_type"] in ("categorical", "boolean") and c["unique_count"] >= 2]
    dates = [c for c in columns if c["inferred_type"] == "datetime" and c["unique_count"] >= 4]
    cat = next((c for c in cats if c["unique_count"] <= 12), cats[0] if cats else None)
    enough = row_count >= MIN_ROWS
    out: list[dict] = []

    if dates and nums and enough:
        d, n = dates[0], nums[0]["name"]
        freq = _frequency(d["stats"].get("span_days") or 0)
        out.append({"title": _cap(f"{n} over time"), "plan": {
            "operation": "time_trend", "date_column": d["name"], "frequency": freq,
            "metric": {"func": "mean", "column": n}}})
    if cat and nums:
        n = nums[0]["name"]
        out.append({"title": f"Average {n} by {cat['name']}", "plan": {
            "operation": "aggregate", "group_by": [cat["name"]], "metrics": [{"func": "mean", "column": n}],
            "sort": {"column": f"mean({n})", "descending": True}, "limit": 12}})
    if nums and enough:
        n = nums[1 if len(nums) > 1 else 0]["name"]
        out.append({"title": f"Distribution of {n}", "plan": {"operation": "value_counts", "column": n, "n": 20}})
    if cat:
        out.append({"title": f"Breakdown of {cat['name']}", "plan": {"operation": "value_counts", "column": cat["name"], "n": 8}})
    related = _correlatable(nums, row_count)
    if len(related) >= 2 and enough:
        out.append({"title": "How the numeric columns relate", "plan": {
            "operation": "correlation", "columns": [c["name"] for c in related]}})
    if any(c["null_count"] > 0 for c in columns):
        out.append({"title": "Missing values by column", "plan": {"operation": "missing_values"}})
    out.append({"title": "Summary of every column", "plan": {"operation": "describe"}})
    return out[:MAX_INSIGHTS]
