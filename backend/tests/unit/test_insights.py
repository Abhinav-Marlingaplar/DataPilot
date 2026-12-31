import json

from core.insights import MAX_INSIGHTS, suggest_insights
from core.loader import read_csv_bytes
from core.profiler import profile_dataframe
from core.runner import run_plan
from core.schema import ColumnSchema
from tests import fixtures as fx


def profile(raw: bytes):
    df, _ = read_csv_bytes(raw, 10_000, 100)
    prof = profile_dataframe(df)
    cols = [{"name": c.name, "inferred_type": c.inferred_type, "null_count": c.null_count,
             "unique_count": c.unique_count, "stats": c.stats} for c in prof.columns]
    schema = [ColumnSchema(c.name, c.inferred_type, bool(c.stats.get("dayfirst"))) for c in prof.columns]
    return df, cols, schema, prof.row_count


def test_auto_insights_are_valid_runnable_and_visual_on_any_dataset():
    charts_seen = set()
    for make in (fx.healthcare, fx.sports, fx.iot_tsv, fx.network_logs, fx.employees_dirty):
        df, cols, schema, rows = profile(make())
        insights = suggest_insights(cols, rows)
        assert 1 <= len(insights) <= MAX_INSIGHTS
        for ins in insights:  # every generated plan passes the real validator + executor and is strict JSON
            out = run_plan(df, schema, ins["plan"])
            json.dumps(out, allow_nan=False)
            if out["chart"]:
                charts_seen.add(out["chart"]["type"])
    assert {"bar", "line", "histogram"} <= charts_seen  # insights are chart-heavy, not just tables

    # sparse columns that never share a row (debit vs credit) must not be proposed for correlation
    rows = "\n".join(f"{i},{i * 2 if i % 2 else ''},{'' if i % 2 else i * 3},{i % 7}" for i in range(1, 41))
    _, cols, _, n = profile(("a,debit,credit,z\n" + rows + "\n").encode())
    corr = [i["plan"] for i in suggest_insights(cols, n) if i["plan"]["operation"] == "correlation"]
    assert all(not {"debit", "credit"} <= set(p["columns"]) for p in corr)

    # tiny datasets only get what makes sense, and ID-like numeric columns are never analysed
    _, cols, _, rows = profile(b"id,v\n1,a\n2,b\n3,a\n")
    assert [i["plan"]["operation"] for i in suggest_insights(cols, rows)] == ["value_counts", "describe"]
