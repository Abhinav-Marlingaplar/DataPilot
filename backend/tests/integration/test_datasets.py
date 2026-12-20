import uuid
from pathlib import Path

from app.config import get_settings
from tests import fixtures as fx

URL = "/api/v1/datasets"


def upload(client, headers, raw: bytes, filename="data.csv", **form):
    return client.post(URL, headers=headers, files={"file": (filename, raw, "text/csv")}, data=form)


def files_on_disk() -> list[str]:
    return [p.name for p in (Path(get_settings().data_dir) / "datasets").glob("*")]


def test_dataset_lifecycle(client, auth):
    h = auth()
    d = upload(client, h, fx.healthcare(), "patients.csv").json()
    assert d["name"] == "patients" and d["row_count"] == 60 and d["col_count"] == 7
    cols = {c["name"]: c for c in d["columns"]}
    assert cols["smoker"]["inferred_type"] == "boolean" and cols["systolic_bp"]["null_count"] == 6
    assert "file_path" not in d and files_on_disk() == [f"{d['id']}.csv"]

    assert [x["id"] for x in client.get(URL, headers=h).json()] == [d["id"]]
    p = client.get(f"{URL}/{d['id']}/preview?limit=5&offset=2", headers=h).json()
    assert len(p["rows"]) == 5 and p["rows"][0][0] == "P0002" and p["total_rows"] == 60
    assert client.get(f"{URL}/{d['id']}/preview?limit=1", headers=h).json()["rows"][0][3] is None  # blank -> null
    assert client.get(f"{URL}/{d['id']}/preview?limit=1000", headers=h).status_code == 422

    assert client.delete(f"{URL}/{d['id']}", headers=h).status_code == 204
    assert files_on_disk() == [] and client.get(f"{URL}/{d['id']}", headers=h).status_code == 404


def test_other_formats_and_schemas_upload(client, auth):
    h = auth()
    for maker, name, ncols in [(fx.sports, "s.csv", 6), (fx.iot_tsv, "i.tsv", 5), (fx.employees_dirty, "e.csv", 7)]:
        d = upload(client, h, maker(), name).json()
        assert d["col_count"] == ncols
        assert len(client.get(f"{URL}/{d['id']}/preview", headers=h).json()["columns"]) == ncols


def test_isolation_and_auth(client, auth):
    a, b = auth("a@example.com"), auth("b@example.com")
    d = upload(client, a, fx.single_column()).json()
    assert client.get(URL, headers=b).json() == []
    for method, path in [("get", ""), ("get", "/preview"), ("delete", "")]:
        assert getattr(client, method)(f"{URL}/{d['id']}{path}", headers=b).status_code == 404
    assert client.get(f"{URL}/{d['id']}", headers=a).status_code == 200
    assert client.get(URL).status_code == 401 and client.get(f"{URL}/{uuid.uuid4()}").status_code == 401


def test_invalid_uploads_are_rejected_and_leave_nothing_behind(client, auth):
    h = auth()
    cases = [(b"", "a.csv", 422, "empty_file"), (b"a,b\n", "a.csv", 422, "no_rows"),
             (b"\x00\x01\x02", "a.csv", 422, "not_csv"), (b"a,b\n1,2,3\n4,5,6,7\n", "a.csv", 422, "malformed_csv"),
             (b"a\n1\n", "evil.csv.exe", 422, "unsupported_file_type")]
    for raw, name, status, code in cases:
        r = upload(client, h, raw, name)
        assert (r.status_code, r.json()["error"]["code"]) == (status, code), name
    assert client.get(URL, headers=h).json() == [] and files_on_disk() == []


def test_resource_limits(client, auth, monkeypatch):
    h, s = auth(), get_settings()
    monkeypatch.setattr(s, "max_upload_mb", 1)
    assert upload(client, h, b"a\n" + b"1\n" * (1024 * 1024)).status_code == 413
    monkeypatch.setattr(s, "max_rows", 5)
    assert upload(client, h, b"a\n" + b"1\n" * 6).json()["error"]["code"] == "too_many_rows"
    monkeypatch.setattr(s, "max_columns", 2)
    assert upload(client, h, b"a,b,c\n1,2,3\n").json()["error"]["code"] == "too_many_columns"
    monkeypatch.setattr(s, "max_columns", 100)
    monkeypatch.setattr(s, "max_datasets_per_user", 1)
    assert upload(client, h, b"a\n1\n").status_code == 201
    assert upload(client, h, b"a\n1\n").json()["error"]["code"] == "dataset_limit"


def test_filename_never_reaches_the_filesystem(client, auth):
    d = upload(client, auth(), b"a\n1\n", "../../etc/passwd.csv").json()
    assert d["original_filename"] == "passwd.csv" and files_on_disk() == [f"{d['id']}.csv"]
