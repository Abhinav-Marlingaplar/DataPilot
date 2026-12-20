import json

from tests import fixtures as fx
from tests.unit.helpers import SALES, M, run


def chart(raw, plan):
    return run(raw, plan)["chart"]


def test_chart_type_follows_the_shape_of_the_result():
    c = chart(SALES, {"operation": "aggregate", "group_by": ["region"], "metrics": [M("sum", "units")]})
    assert c["type"] == "bar" and c["x"] == "region" and c["data"][0] == {"region": "East", "sum(units)": 11}
    g = chart(SALES, {"operation": "aggregate", "group_by": ["region", "product"], "metrics": [M("sum", "units")]})
    assert g["y"] == ["A", "B"] and {"region": "South", "A": 7, "B": None} in g["data"]  # pivoted grouped bars
    t = chart(SALES, {"operation": "time_trend", "date_column": "sold", "metric": M("sum", "units")})
    assert t["type"] == "line" and len(t["data"]) == 4
    assert chart(SALES, {"operation": "value_counts", "column": "region"})["type"] == "pie"
    assert chart(SALES, {"operation": "value_counts", "column": "active"})["type"] == "pie"
    many = ("c\n" + "\n".join(f"cat{i % 12}" for i in range(48))).encode()
    assert chart(many, {"operation": "value_counts", "column": "c"})["type"] == "bar"
    h = chart(("x\n" + "\n".join(map(str, range(200)))).encode(), {"operation": "value_counts", "column": "x"})
    assert h["type"] == "histogram" and sum(d["count"] for d in h["data"]) == 200
    s = chart(SALES, {"operation": "correlation", "columns": ["units", "price"]})
    assert s["type"] == "scatter" and len(s["data"]) == 5 and "r =" in s["title"]
    hm = chart(b"a,b,c\n1,2,9\n2,4,7\n3,5,8\n4,9,1\n5,9,2\n", {"operation": "correlation"})
    assert hm["type"] == "heatmap" and len(hm["data"]) == 9
    assert chart(SALES, {"operation": "missing_values"})["type"] == "bar"


def test_no_chart_when_a_table_is_the_right_output():
    for plan in [{"operation": "aggregate", "metrics": [M("count")]}, {"operation": "describe"}, {"operation": "filter"},
                 {"operation": "top_n", "metric": M("max", "units")}, {"operation": "missing_values", "columns": ["region"]},
                 {"operation": "filter", "filters": [{"column": "units", "op": ">", "value": 999}]}]:
        assert chart(SALES, plan) is None, plan


def test_chart_is_capped_but_table_is_not_and_everything_is_strict_json():
    raw = ("id,v\n" + "\n".join(f"k{i},{i}" for i in range(120))).encode()
    r = run(raw, {"operation": "aggregate", "group_by": ["id"], "metrics": [M("sum", "v")]})
    assert len(r["table"]["rows"]) == 120 and len(r["chart"]["data"]) == 50 and r["chart"]["truncated"]
    for data, plan in [(fx.healthcare(), {"operation": "describe"}),
                       (fx.healthcare(), {"operation": "correlation", "columns": ["age", "systolic_bp"]}),
                       (fx.healthcare(), {"operation": "time_trend", "date_column": "admitted", "metric": M("mean", "systolic_bp")}),
                       (fx.network_logs(), {"operation": "aggregate", "group_by": ["blocked", "status_code"], "metrics": [M("mean", "bytes")]})]:
        json.dumps(run(data, plan), allow_nan=False)
