"""Plain-language summary built from the computed result with fixed templates (no LLM call, no extra tokens)."""


def _fmt(v) -> str:
    return f"{v:,.2f}".rstrip("0").rstrip(".") if isinstance(v, float) else f"{v:,}" if isinstance(v, int) else str(v)


def explain(result: dict) -> str:
    kind, t, s = result["kind"], result["table"], result["stats"]
    rows, cols = t["rows"], t["columns"]
    used, total = s["rows_after_filters"], s["rows_total"]
    scope = f"{used:,} of {total:,} rows" if used != total else f"{total:,} rows"
    if not rows:
        return f"No rows matched, so there is nothing to show (checked {total:,} rows)."
    if kind in ("aggregate", "top_n") and (s.get("grouped") or s.get("mode") == "groups") and len(cols) >= 2:
        key, val = cols[0], cols[-1]
        ranked = sorted((r for r in rows if r[-1] is not None), key=lambda r: r[-1])
        if ranked:
            return (f"Computed {val} for each {key} across {scope}. "
                    f"Highest: {_fmt(ranked[-1][0])} ({_fmt(ranked[-1][-1])}); lowest: {_fmt(ranked[0][0])} ({_fmt(ranked[0][-1])}).")
    if kind == "aggregate":
        return f"Computed {', '.join(cols)} over {scope}: " + ", ".join(f"{c} = {_fmt(v)}" for c, v in zip(cols, rows[0])) + "."
    if kind == "top_n":
        return f"Top {len(rows)} rows ranked by {s.get('ranked_by')} (from {scope})."
    if kind == "value_counts":
        top = rows[0]
        return f"{s['unique']:,} distinct values among {s['non_null']:,} non-missing entries. Most common: {_fmt(top[0])} ({_fmt(top[1])}, {top[2]}%)."
    if kind == "time_trend":
        peak = s["peak"]
        change = f" Change from first to last period: {s['change_pct']}%." if s.get("change_pct") is not None else ""
        return f"{s['periods']} periods from {s['first_period']} to {s['last_period']}. Peak: {peak['period']} ({_fmt(peak['value'])}).{change}" if peak else f"{s['periods']} periods."
    if kind == "correlation":
        pairs = s["strongest_pairs"]
        if pairs:
            p = pairs[0]
            return f"Strongest {s['method']} correlation: {p['a']} and {p['b']} (r = {p['r']}) over {s['observations']:,} complete rows."
        return "No correlation could be computed (the columns are constant)."
    if kind == "missing_values":
        return f"{s['total_missing_cells']:,} missing cells in {s['columns_with_missing']} column(s) across {scope}."
    if kind == "filter":
        return f"{s['matched_rows']:,} matching rows; showing {s['returned_rows']:,}."
    return f"Summary statistics for {s['columns_described']} column(s) over {scope}."
