import pytest

from core.plan import PlanValidationError, parse_plan
from core.schema import ColumnSchema as C
from core.validator import validate_plan

COLS = [C("region", "categorical"), C("units", "numeric"), C("price", "numeric"), C("sold", "datetime"),
        C("active", "boolean"), C("Sales", "numeric"), C("sales", "numeric")]


def v(d):
    return validate_plan(parse_plan(d), COLS)


def issues(d):
    with pytest.raises(PlanValidationError) as e:
        v(d)
    return e.value.issues


def test_structural_rejections():
    bad = ["not a dict", {}, {"operation": "drop_table"}, {"operation": "describe", "sql": "select 1"},
           {"operation": "top_n", "metric": {"func": "sum", "column": "x"}, "n": 1000},
           {"operation": "aggregate", "metrics": []}, {"operation": "aggregate", "metrics": [{"func": "std", "column": "u"}]},
           {"operation": "describe", "filters": [{"column": "units", "op": "==", "value": 1}] * 6},
           {"operation": "time_trend", "date_column": "sold", "frequency": "H", "metric": {"func": "count"}}]
    for b in bad:
        with pytest.raises(PlanValidationError):
            parse_plan(b)
    with pytest.raises(PlanValidationError, match="Supported"):
        parse_plan({"operation": "pivot"})


def test_column_names_are_canonicalised_and_ambiguity_rejected():
    p = v({"operation": "aggregate", "group_by": ["REGION"], "metrics": [{"func": "sum", "column": " u-nits "}]})
    assert p.group_by == ["region"] and p.metrics[0].column == "units"
    assert v({"operation": "value_counts", "column": "sales"}).column == "sales"  # exact match wins
    assert issues({"operation": "value_counts", "column": "SALES"})[0].code == "unknown_column"  # ambiguous
    msg = issues({"operation": "value_counts", "column": "regio"})[0].message
    assert "'region'" in msg and "Available columns" in msg  # fed back to the LLM repair call


def test_semantic_rejections_and_all_issues_collected():
    F = lambda col, op, val=None: {"operation": "describe", "filters": [{"column": col, "op": op, "value": val}]}
    cases = [
        ({"operation": "aggregate", "metrics": [{"func": "mean", "column": "region"}]}, "wrong_type"),
        ({"operation": "aggregate", "metrics": [{"func": "sum"}]}, "missing_column"),
        ({"operation": "aggregate", "group_by": ["sold"], "metrics": [{"func": "count"}]}, "wrong_type"),
        ({"operation": "aggregate", "metrics": [{"func": "count"}, {"func": "count"}]}, "duplicate_metric"),
        ({"operation": "aggregate", "metrics": [{"func": "count"}], "sort": {"column": "nope"}}, "unknown_column"),
        ({"operation": "time_trend", "date_column": "units", "metric": {"func": "count"}}, "wrong_type"),
        ({"operation": "correlation", "columns": ["units", "region"]}, "wrong_type"),
        ({"operation": "top_n", "metric": {"func": "sum", "column": "region"}}, "wrong_type"),
        (F("region", ">", "a"), "wrong_type"), (F("units", "contains", "a"), "wrong_type"),
        (F("units", "==", "abc"), "bad_value"), (F("units", "==", True), "bad_value"),
        (F("sold", ">", "not a date"), "bad_value"), (F("active", "==", "maybe"), "bad_value"),
        (F("units", "between", [1]), "bad_value"), (F("units", "in", []), "bad_value"),
    ]
    for plan, code in cases:
        assert code in {i.code for i in issues(plan)}, plan
    two = issues({"operation": "aggregate", "group_by": ["nope"], "metrics": [{"func": "mean", "column": "region"}]})
    assert len(two) == 2 and all(i.path for i in two)


def test_filter_values_are_coerced_and_input_is_not_mutated():
    raw = parse_plan({"operation": "describe", "filters": [
        {"column": "units", "op": ">", "value": "$1,200"}, {"column": "active", "op": "==", "value": "Yes"},
        {"column": "sold", "op": "between", "value": ["2024-03-01", "2024-01-01"]},
        {"column": "region", "op": "==", "value": 5}, {"column": "region", "op": "in", "value": "North"}]})
    f = validate_plan(raw, COLS).filters
    assert f[0].value == 1200.0 and f[1].value is True and f[3].value == "5" and f[4].value == ["North"]
    assert f[2].value == ["2024-01-01T00:00:00", "2024-03-01T00:00:00"]  # swapped into order
    assert raw.filters[0].value == "$1,200"  # original untouched
    assert v({"operation": "correlation"}).columns == ["units", "price", "Sales", "sales"]  # default: all numeric
