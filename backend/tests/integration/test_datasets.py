import uuid
from pathlib import Path

import pytest

from app.config import get_settings
from tests import fixtures as fx

URL = "/api/v1/datasets"


def upload(client, headers, raw: bytes, filename="data.csv", **form):
    return client.post(URL, headers=headers, files={"file": (filename, raw, "text/csv")}, data=form)


def test_upload_profile_list_detail_preview_delete(client, auth):
    h = auth()
    r = upload(client, h, fx.healthcare(), "patients.csv")
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["name"] == "patients" and d["row_count"] == 60 and d["col_count"] == 7
    cols = {c["name"]: c for c in d["columns"]}
    assert cols["smoker"]["inferred_type"] == "boolean" and cols["systolic_bp"]["null_count"] == 6
    assert [c["position"] for c in d["columns"]] == list(range(7))
    assert d["profile"]["delimiter"] == "," and "file_path" not in d

    stored = Path(get_settings().data_dir) / "datasets" / f"{d['id']}.csv"
    assert stored.exists() and stored.read_bytes() == fx.healthcare()

    assert [x["id"] for x in client.get(URL, headers=h).json()] == [d["id"]]
    assert client.get(f"{URL}/{d['id']}", headers=h).json()["columns"][0]["name"] == "patient_id"

    p = client.get(f"{URL}/{d['id']}/preview?limit=5&offset=2", headers=h).json()
    assert p["columns"][0] == "patient_id" and len(p["rows"]) == 5 and p["total_rows"] == 60
    assert p["rows"][0][0] == "P0002"
    # missing value (row 0 has blank systolic_bp) comes back as null, not NaN
    p0 = client.get(f"{URL}/{d['id']}/preview?limit=1", headers=h).json()
    assert p0["rows"][0][3] is None

    assert client.delete(f"{URL}/{d['id']}", headers=h).status_code == 204
    assert not stored.exists()
    assert client.get(f"{URL}/{d['id']}", headers=h).status_code == 404
    assert client.get(URL, headers=h).json() == []


@pytest.mark.parametrize("maker,name,ncols", [
    (fx.sports, "sports.csv", 6), (fx.iot_tsv, "iot.tsv", 5), (fx.network_logs, "net.csv", 6),
    (fx.employees_dirty, "emp.csv", 7), (fx.unicode_headers, "u.csv", 3), (fx.single_column, "s.csv", 1),
])
def test_varied_schemas_upload_and_preview(client, auth, maker, name, ncols):
    h = auth()
    d = upload(client, h, maker(), name).json()
    assert d["col_count"] == ncols
    p = client.get(f"{URL}/{d['id']}/preview", headers=h)
    assert p.status_code == 200 and len(p.json()["columns"]) == ncols


def test_datasets_are_isolated_between_users(client, auth):
    a, b = auth("a@example.com"), auth("b@example.com")
    d = upload(client, a, fx.single_column()).json()
    assert client.get(URL, headers=b).json() == []
    for method, path in [("get", ""), ("get", "/preview"), ("delete", "")]:
        r = getattr(client, method)(f"{URL}/{d['id']}{path}", headers=b)
        assert r.status_code == 404, (method, path)
    assert client.get(f"{URL}/{d['id']}", headers=a).status_code == 200  # untouched


def test_requires_auth(client):
    assert client.get(URL).status_code == 401
    assert client.post(URL, files={"file": ("a.csv", b"a\n1", "text/csv")}).status_code == 401
    assert client.get(f"{URL}/{uuid.uuid4()}").status_code == 401


@pytest.mark.parametrize("raw,filename,status,code", [
    (b"", "a.csv", 422, "empty_file"),
    (b"a,b\n", "a.csv", 422, "no_rows"),
    (b"\x00\x01\x02", "a.csv", 422, "not_csv"),
    (b"a,b\n1,2,3\n4,5,6,7\n", "a.csv", 422, "malformed_csv"),
    (b"a\n1\n", "notes.txt", 422, "unsupported_file_type"),
    (b"a\n1\n", "evil.csv.exe", 422, "unsupported_file_type"),
])
def test_invalid_uploads_rejected_and_nothing_stored(client, auth, raw, filename, status, code):
    h = auth()
    r = upload(client, h, raw, filename)
    assert r.status_code == status and r.json()["error"]["code"] == code
    assert client.get(URL, headers=h).json() == []
    assert not list((Path(get_settings().data_dir) / "datasets").glob("*"))


def test_size_limit_enforced(client, auth, monkeypatch):
    h = auth()
    monkeypatch.setattr(get_settings(), "max_upload_mb", 1)
    big = b"a\n" + b"1\n" * (1024 * 1024)  # ~2 MB
    r = upload(client, h, big)
    assert r.status_code == 413 and r.json()["error"]["code"] == "file_too_large"
    # a file under the limit still works
    assert upload(client, h, b"a\n" + b"1\n" * 1000).status_code == 201


def test_row_column_and_dataset_count_limits(client, auth, monkeypatch):
    h = auth()
    s = get_settings()
    monkeypatch.setattr(s, "max_rows", 5)
    assert upload(client, h, b"a\n" + b"1\n" * 6).json()["error"]["code"] == "too_many_rows"
    monkeypatch.setattr(s, "max_columns", 2)
    assert upload(client, h, b"a,b,c\n1,2,3\n").json()["error"]["code"] == "too_many_columns"
    monkeypatch.setattr(s, "max_columns", 100)
    monkeypatch.setattr(s, "max_rows", 100)
    monkeypatch.setattr(s, "max_datasets_per_user", 2)
    assert upload(client, h, b"a\n1\n").status_code == 201
    assert upload(client, h, b"a\n1\n").status_code == 201
    r = upload(client, h, b"a\n1\n")
    assert r.status_code == 409 and r.json()["error"]["code"] == "dataset_limit"


def test_filename_is_sanitised_and_never_used_on_disk(client, auth):
    h = auth()
    d = upload(client, h, b"a\n1\n", "../../etc/passwd.csv").json()
    assert d["original_filename"] == "passwd.csv"
    files = [p.name for p in (Path(get_settings().data_dir) / "datasets").iterdir()]
    assert files == [f"{d['id']}.csv"]
    d2 = upload(client, h, b"a\n1\n", "x.csv", name="My <b>Data</b>").json()
    assert d2["name"] == "My <b>Data</b>"  # stored verbatim; the frontend must render as text (React does)


def test_preview_validation(client, auth):
    h = auth()
    d = upload(client, h, fx.single_column()).json()
    assert client.get(f"{URL}/{d['id']}/preview?limit=0", headers=h).status_code == 422
    assert client.get(f"{URL}/{d['id']}/preview?limit=1000", headers=h).status_code == 422
    assert client.get(f"{URL}/{d['id']}/preview?offset=-1", headers=h).status_code == 422
    assert client.get(f"{URL}/{d['id']}/preview?offset=999", headers=h).json()["rows"] == []
    assert client.get(f"{URL}/not-a-uuid", headers=h).status_code == 422
