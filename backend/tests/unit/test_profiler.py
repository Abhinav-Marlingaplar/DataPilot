import pytest

from core.loader import CsvError, parse_text, read_csv_bytes
from core.profiler import apply_types, profile_dataframe
from tests import fixtures as fx

LIM = dict(max_rows=1000, max_cols=100)


def prof(raw: bytes):
    df, meta = read_csv_bytes(raw, **LIM)
    return df, meta, profile_dataframe(df)


def types(raw: bytes) -> dict:
    return {c.name: c.inferred_type for c in prof(raw)[2].columns}


def test_healthcare_types_and_missing():
    p = prof(fx.healthcare())[2]
    t = {c.name: c for c in p.columns}
    assert t["patient_id"].inferred_type == "text"
    assert t["age"].inferred_type == "numeric" and t["age"].stats["integer_like"]
    assert t["sex"].inferred_type == "categorical"
    assert t["systolic_bp"].inferred_type == "numeric" and t["systolic_bp"].null_count == 6
    assert t["admitted"].inferred_type == "datetime"
    assert t["smoker"].inferred_type == "boolean"
    assert p.row_count == 60


def test_sports_semicolon_percent_and_dayfirst():
    df, meta, p = prof(fx.sports())
    assert meta.delimiter == ";"
    t = {c.name: c for c in p.columns}
    assert t["win_rate"].inferred_type == "numeric"
    assert t["match_date"].inferred_type == "datetime" and t["match_date"].stats["dayfirst"] is True
    assert t["team"].inferred_type == "categorical"


def test_iot_tab_delimited():
    df, meta, p = prof(fx.iot_tsv())
    assert meta.delimiter == "\t"
    t = {c.name: c.inferred_type for c in p.columns}
    assert t == {"sensor_id": "categorical", "timestamp": "datetime", "temperature_c": "numeric",
                 "battery_pct": "numeric", "online": "boolean"}


def test_network_logs_thousands_and_free_text():
    t = types(fx.network_logs())
    assert t["ts"] == "datetime" and t["bytes"] == "numeric" and t["blocked"] == "boolean"
    assert t["status_code"] == "numeric" and t["notes"] == "text" and t["src_ip"] == "text"


def test_dirty_employees():
    df, meta, p = prof(fx.employees_dirty())
    assert meta.encoding == "cp1252"
    assert list(df.columns) == ["Name", "Salary", "Dept", "Dept_2", "column_5", "Zip", "Start"]
    t = {c.name: c for c in p.columns}
    assert t["Salary"].inferred_type == "numeric" and t["Salary"].null_count == 1
    assert t["Zip"].inferred_type == "categorical"  # leading zeros preserved, not numeric
    assert df["Zip"].iloc[0] == "02134"
    assert "José" in df["Name"].tolist()
    assert p.duplicate_rows == 1
    typed = apply_types(df, {n: {"type": c.inferred_type} for n, c in t.items()})
    assert typed["Salary"].iloc[2] == -500  # accounting negative
    assert typed["Salary"].iloc[4] == 91000.5


def test_unicode_headers_and_bom():
    df, _, _ = prof(fx.unicode_headers())
    assert list(df.columns) == ["température (°C)", "humidité %", "ville"]


def test_edge_shapes():
    assert types(fx.single_column()) == {"value": "numeric"}
    p = prof(fx.all_null_column())[2]
    c = {c.name: c for c in p.columns}
    assert c["b"].null_count == 4 and c["b"].unique_count == 0 and c["c"].inferred_type == "categorical"
    p1 = prof(fx.single_row())[2]
    assert p1.row_count == 1 and p1.columns[1].inferred_type == "categorical"


def test_numeric_with_noise_reports_invalid():
    c = prof(fx.numeric_with_noise())[2].columns[0]
    assert c.inferred_type == "numeric" and c.stats["invalid_count"] == 1 and c.stats["max"] == 38


def test_stats_are_json_serialisable():
    import json
    for f in (fx.healthcare, fx.sports, fx.iot_tsv, fx.network_logs, fx.employees_dirty, fx.all_null_column):
        p = prof(f())[2]
        json.dumps([c.stats for c in p.columns], allow_nan=False)  # no NaN/inf/numpy types


@pytest.mark.parametrize("raw,code", [
    (b"", "empty_file"), (b"   \n  ", "empty_file"), (b"a,b,c\n", "no_rows"),
    (b"\x00\x01\x02binary", "not_csv"), (b"a,b\n1,2,3\n4,5,6,7\n", "malformed_csv"),
])
def test_rejects_bad_input(raw, code):
    with pytest.raises(CsvError) as e:
        read_csv_bytes(raw, **LIM)
    assert e.value.code == code


def test_limits_enforced():
    with pytest.raises(CsvError) as e:
        parse_text("a\n" + "\n".join("1" for _ in range(11)), ",", max_rows=10, max_cols=5)
    assert e.value.code == "too_many_rows"
    with pytest.raises(CsvError) as e:
        parse_text(",".join("abcdef") + "\n" + ",".join("123456"), ",", max_rows=10, max_cols=5)
    assert e.value.code == "too_many_columns"


