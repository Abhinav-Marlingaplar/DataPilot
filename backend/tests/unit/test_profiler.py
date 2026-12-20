import json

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


def test_types_across_unrelated_domains():
    h = types(fx.healthcare())
    assert h == {"patient_id": "text", "age": "numeric", "sex": "categorical", "systolic_bp": "numeric",
                 "diagnosis": "categorical", "admitted": "datetime", "smoker": "boolean"}
    _, meta, sp = prof(fx.sports())  # ';' delimiter, '45%' strings, dd/mm/yyyy
    t = {c.name: c for c in sp.columns}
    assert meta.delimiter == ";" and t["win_rate"].inferred_type == "numeric"
    assert t["match_date"].inferred_type == "datetime" and t["match_date"].stats["dayfirst"] is True
    _, meta, _ = prof(fx.iot_tsv())
    assert meta.delimiter == "\t" and types(fx.iot_tsv())["online"] == "boolean"
    n = types(fx.network_logs())  # quoted thousands, ISO-Z timestamps, long free text
    assert (n["ts"], n["bytes"], n["blocked"], n["notes"]) == ("datetime", "numeric", "boolean", "text")


def test_dirty_data_is_handled():
    df, meta, p = prof(fx.employees_dirty())
    assert meta.encoding == "cp1252" and "José" in df["Name"].tolist()
    assert list(df.columns) == ["Name", "Salary", "Dept", "Dept_2", "column_5", "Zip", "Start"]
    t = {c.name: c for c in p.columns}
    assert t["Salary"].inferred_type == "numeric" and t["Salary"].null_count == 1
    assert t["Zip"].inferred_type == "categorical" and df["Zip"].iloc[0] == "02134"  # leading zero kept
    typed = apply_types(df, {n: {"type": c.inferred_type} for n, c in t.items()})
    assert typed["Salary"].iloc[2] == -500 and typed["Salary"].iloc[4] == 91000.5  # (500) and $91,000.50
    assert p.duplicate_rows == 1


def test_edge_shapes_and_noise():
    assert list(prof(fx.unicode_headers())[0].columns) == ["température (°C)", "humidité %", "ville"]
    assert types(fx.single_column()) == {"value": "numeric"}
    c = {c.name: c for c in prof(fx.all_null_column())[2].columns}
    assert c["b"].null_count == 4 and c["b"].unique_count == 0
    assert prof(fx.single_row())[2].row_count == 1
    noisy = prof(fx.numeric_with_noise())[2].columns[0]
    assert noisy.inferred_type == "numeric" and noisy.stats["invalid_count"] == 1


def test_profiles_are_strict_json():
    for f in (fx.healthcare, fx.sports, fx.iot_tsv, fx.network_logs, fx.employees_dirty, fx.all_null_column):
        json.dumps([c.stats for c in prof(f())[2].columns], allow_nan=False)


def test_bad_input_and_limits_are_rejected():
    for raw, code in [(b"", "empty_file"), (b"a,b,c\n", "no_rows"), (b"\x00\x01binary", "not_csv"),
                      (b"a,b\n1,2,3\n4,5,6,7\n", "malformed_csv")]:
        with pytest.raises(CsvError) as e:
            read_csv_bytes(raw, **LIM)
        assert e.value.code == code
    with pytest.raises(CsvError, match="more than"):
        parse_text("a\n" + "1\n" * 11, ",", max_rows=10, max_cols=5)
    with pytest.raises(CsvError, match="columns"):
        parse_text("a,b,c,d,e,f\n1,2,3,4,5,6", ",", max_rows=10, max_cols=5)
