import json

import numpy as np
import pytest

from core.executor import ExecutionError
from core.plan import PlanValidationError
from tests import fixtures as fx
from tests.unit.helpers import SALES, M, rows, run


def agg(group_by, metrics, **kw):
    return {"operation": "aggregate", "group_by": group_by, "metrics": metrics, **kw}


def flt(col, op, value=None):
    return {"column": col, "op": op, "value": value}


def test_aggregate():
    r = run(SALES, agg(["region"], [M("sum", "units")]))
    assert r["table"]["columns"] == ["region", "sum(units)"] and rows(r) == [["East", 11], ["North", 15], ["South", 7]]
    a, b = rows(run(SALES, agg(["product"], [M("mean", "units"), M("count", "units"), M("count")])))
    assert a[1] == pytest.approx(20 / 3, abs=1e-4) and a[2:] == [3, 3] and b[1:] == [6.5, 2, 3]  # null skipped
    r = run(SALES, agg([], [M("sum", "units"), M("median", "price"), M("min", "sold"), M("max", "units"), M("nunique", "region")]))
    assert rows(r) == [[33, 3.25, "2024-01-05T00:00:00", 10, 3]]
    r = run(SALES, agg(["region", "product"], [M("sum", "units")], sort={"column": "sum(units)"}, limit=2))
    assert rows(r) == [["North", "A", 10], ["East", "B", 8]] and r["stats"]["groups"] == 6
    r = run(b"g,v\na,1\na,2\nb,\nb,\n", agg(["g"], [M("sum", "v"), M("count", "v")]))
    assert rows(r) == [["a", 3, 2], ["b", None, 0]]  # all-missing group: null, not a misleading 0
    dirty = b"dept,v\nSales,1\nsales ,2\nSALES,3\nSales,4\nOps,10\nops,20\n"  # one value spelled several ways
    assert rows(run(dirty, agg(["dept"], [M("sum", "v")]))) == [["Ops", 30], ["Sales", 10]]  # merged, most common spelling
    assert rows(run(dirty, {"operation": "value_counts", "column": "dept"})) == [["Sales", 4, 66.67], ["Ops", 2, 33.33]]


def test_top_n():
    top = {"operation": "top_n", "group_by": "region", "metric": M("sum", "units")}
    assert rows(run(SALES, {**top, "n": 2})) == [["North", 15], ["East", 11]]
    assert rows(run(SALES, {**top, "n": 1, "ascending": True})) == [["South", 7]]
    r = run(SALES, {"operation": "top_n", "metric": M("max", "units"), "n": 2, "columns": ["region"]})
    assert r["table"]["columns"] == ["region", "units"] and rows(r) == [["North", 10], ["East", 8]]


def test_filters():
    cases = [([flt("units", ">", 6)], 3), ([flt("units", "!=", 10)], 4),  # != excludes the null row
             ([flt("units", "between", [5, 8])], 3), ([flt("units", "not_in", [3, 10])], 3),
             ([flt("units", "is_null")], 1), ([flt("region", "==", "NORTH")], 2),
             ([flt("region", "in", ["north", " SOUTH "])], 4), ([flt("region", "contains", "ou")], 2),
             ([flt("active", "==", "yes")], 4), ([flt("active", "==", False)], 2),
             ([flt("sold", "between", ["2024-01-01", "2024-02-28"])], 4), ([flt("sold", ">=", "2024-02-01")], 4),
             ([flt("units", ">", 4), flt("active", "==", False)], 1), ([flt("units", ">", 1000)], 0)]
    for filters, expected in cases:
        got = run(SALES, {"operation": "filter", "filters": filters})["stats"]["matched_rows"]
        assert got == expected, filters
    r = run(SALES, {"operation": "filter", "columns": ["units"], "sort": [{"column": "units", "descending": False}]})
    assert [x[0] for x in rows(r)] == [3, 5, 7, 8, 10, None]  # nulls last
    r = run(b"name\nfoo.bar\nfooxbar\nabc\nzzz\nqqq\nrrr\n", {"operation": "filter", "filters": [flt("name", "contains", "o.b")]})
    assert [x[0] for x in rows(r)] == ["foo.bar"]  # literal match, not a regex


def test_value_counts():
    r = run(SALES, {"operation": "value_counts", "column": "region", "n": 2})
    assert rows(r) == [["East", 2, 33.33], ["North", 2, 33.33]] and r["stats"]["other_count"] == 2  # ties: alphabetical
    r = run(("x\n" + "\n".join(map(str, range(100)))).encode(), {"operation": "value_counts", "column": "x"})
    assert r["stats"]["binned"] and sum(x[1] for x in rows(r)) == 100


def test_correlation():
    r = run(SALES, {"operation": "correlation", "columns": ["units", "price"]})
    expected = float(np.corrcoef([10, 5, 7, 3, 8], [2.5, 4, 2.5, 2.5, 4])[0, 1])
    assert rows(r)[0][2] == pytest.approx(expected, abs=1e-4) and r["stats"]["observations"] == 5
    sp = run(b"a,b\n1,1\n2,4\n3,9\n4,16\n5,25\n", {"operation": "correlation", "method": "spearman"})
    assert sp["stats"]["strongest_pairs"][0]["r"] == 1.0
    const = run(b"a,b\n1,5\n2,5\n3,5\n4,5\n", {"operation": "correlation"})
    assert rows(const)[0][2] is None
    json.dumps(const, allow_nan=False)  # NaN never reaches JSON
    with pytest.raises(ExecutionError, match="Fewer than 3"):
        run(SALES, {"operation": "correlation", "columns": ["units", "price"], "filters": [flt("units", ">", 9)]})


def test_missing_values_and_describe():
    r = run(SALES, {"operation": "missing_values"})
    assert rows(r)[0] == ["units", 1, 16.67, 5] and r["stats"]["total_missing_cells"] == 1
    d = run(SALES, {"operation": "describe"})
    by = {row[0]: dict(zip(d["table"]["columns"], row)) for row in rows(d)}
    assert (by["units"]["count"], by["units"]["missing"], by["units"]["mean"], by["units"]["median"]) == (5, 1, 6.6, 7)
    assert by["sold"]["max"].startswith("2024-04-09") and by["region"]["top_freq"] == 2


def test_time_trend():
    base = {"operation": "time_trend", "date_column": "sold"}
    r = run(SALES, {**base, "frequency": "M", "metric": M("sum", "units")})
    assert rows(r) == [["2024-01", 15], ["2024-02", 7], ["2024-03", 0], ["2024-04", 11]]  # empty March = 0
    assert r["stats"]["total"] == 33 and r["stats"]["change_pct"] == pytest.approx(-26.67, abs=0.01)
    assert rows(run(SALES, {**base, "frequency": "Q", "metric": M("count")})) == [["2024-Q1", 4], ["2024-Q2", 2]]
    assert rows(run(SALES, {**base, "metric": M("mean", "price")}))[2] == ["2024-03", None]
    assert rows(run(SALES, {**base, "frequency": "W", "metric": M("count")}))[0][0] == "2024-01-01"  # Monday
    wide = b"d\n2000-01-01\n2024-01-01\n2024-01-02\n2024-01-03\n2024-01-04\n2024-01-05\n"
    with pytest.raises(ExecutionError, match="coarser"):
        run(wide, {"operation": "time_trend", "date_column": "d", "frequency": "D", "metric": M("count")})


def test_empty_results_are_handled_without_crashing():
    f = [flt("units", ">", 1000)]
    assert rows(run(SALES, agg(["region"], [M("sum", "units")], filters=f))) == []
    assert rows(run(SALES, agg([], [M("count"), M("sum", "units")], filters=f))) == [[0, None]]
    assert rows(run(SALES, {"operation": "top_n", "group_by": "region", "metric": M("sum", "units"), "filters": f})) == []
    for bad in ({"operation": "value_counts", "column": "region"}, {"operation": "time_trend", "date_column": "sold", "metric": M("count")}):
        with pytest.raises(ExecutionError) as e:
            run(SALES, {**bad, "filters": f})
        assert e.value.code == "no_data"
    big = ("x\n" + "\n".join(map(str, range(1500)))).encode()
    r = run(big, {"operation": "filter", "limit": 1000})
    assert len(rows(r)) == 1000 and r["stats"]["matched_rows"] == 1500


def test_engine_is_schema_independent():
    for raw, plan in [
        (fx.healthcare(), agg(["diagnosis"], [M("mean", "age"), M("count")])),
        (fx.sports(), agg(["team"], [M("sum", "goals")])),
        (fx.iot_tsv(), {"operation": "time_trend", "date_column": "timestamp", "frequency": "D", "metric": M("mean", "temperature_c")}),
        (fx.network_logs(), agg(["status_code"], [M("sum", "bytes")])),
        (fx.employees_dirty(), {"operation": "top_n", "group_by": "Dept", "metric": M("mean", "Salary"), "n": 2}),
    ]:
        out = run(raw, plan)
        assert out["table"]["rows"]
        json.dumps(out, allow_nan=False)
    renamed = SALES.replace(b"region,product,units,price,sold,active", b"zq 1,B-2,x_3,\xc3\xa9t\xc3\xa9,w w,v!")
    a = run(SALES, agg(["region"], [M("sum", "units")]))
    b = run(renamed, agg(["zq 1"], [M("sum", "x_3")]))
    assert [r[1] for r in rows(a)] == [r[1] for r in rows(b)]
    odd = run(b"a b; c,x'y\"z\n1,2\n4,5\n", agg([], [M("sum", "a b; c"), M("max", "x'y\"z")]))
    assert rows(odd) == [[5, 5]]


def test_hostile_strings_are_inert():
    evils = ["'; DROP TABLE users; --", "__import__('os').system('echo pwned')", "region == 'North' or 1==1", "(?i).*", "../../etc/passwd"]
    for evil in evils:
        for op in ("==", "contains"):  # as filter values: literal data
            assert run(SALES, {"operation": "filter", "filters": [flt("region", op, evil)]})["stats"]["matched_rows"] == 0
        with pytest.raises(PlanValidationError):  # as column names: simply unknown
            run(SALES, {"operation": "value_counts", "column": evil})
        with pytest.raises(PlanValidationError):
            run(SALES, agg([evil], [M("count")]))
