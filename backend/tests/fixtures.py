"""CSV fixtures from unrelated domains and with awkward formatting. Deterministic (seeded)."""
import numpy as np


def _rng():
    return np.random.default_rng(42)


def healthcare() -> bytes:
    r, n = _rng(), 60
    lines = ["patient_id,age,sex,systolic_bp,diagnosis,admitted,smoker"]
    for i in range(n):
        bp = "" if i % 10 == 0 else f"{r.normal(125, 15):.1f}"
        lines.append(
            f"P{i:04d},{r.integers(18, 90)},{r.choice(['F', 'M'])},{bp},"
            f"{r.choice(['Hypertension', 'Diabetes', 'Asthma', 'Healthy'])},"
            f"2024-{r.integers(1, 13):02d}-{r.integers(1, 29):02d},{r.choice(['Yes', 'No'])}"
        )
    return "\n".join(lines).encode()


def sports() -> bytes:  # semicolon-delimited, dd/mm/yyyy, percent strings
    r, n = _rng(), 40
    lines = ["player;team;goals;minutes;win_rate;match_date"]
    for i in range(n):
        lines.append(
            f"Player {i};{r.choice(['Lions', 'Tigers', 'Bears', 'Wolves'])};{r.integers(0, 30)};"
            f"{r.integers(100, 3000)};{r.integers(20, 90)}%;{r.integers(13, 29):02d}/{r.integers(1, 13):02d}/2023"
        )
    return "\n".join(lines).encode()


def iot_tsv() -> bytes:
    r, n = _rng(), 50
    lines = ["sensor_id\ttimestamp\ttemperature_c\tbattery_pct\tonline"]
    for i in range(n):
        lines.append(
            f"S{r.integers(1, 6)}\t2024-03-01 {i % 24:02d}:{i % 60:02d}:00\t{r.normal(21, 3):.2f}\t"
            f"{r.integers(5, 100)}\t{r.choice(['true', 'false'])}"
        )
    return "\n".join(lines).encode()


def network_logs() -> bytes:  # quoted thousands, ISO-Z timestamps, free text
    r, n = _rng(), 50
    lines = ["ts,src_ip,bytes,status_code,blocked,notes"]
    for i in range(n):
        b = int(r.integers(500, 5_000_000))
        lines.append(
            f'2024-05-0{1 + i % 9}T10:{i % 60:02d}:00Z,10.0.{i % 7}.{i},"{b:,}",{r.choice([200, 404, 500])},'
            f'{r.choice(["TRUE", "FALSE"])},"request {i}: a rather long free text description of the event, number {i * 7}, '
            f'with commas and unique wording {r.integers(0, 10**9)}"'
        )
    return "\n".join(lines).encode()


def employees_dirty() -> bytes:  # cp1252 accents, currency, accounting negatives, NA tokens, dup + blank headers
    rows = [
        'Name,Salary,Dept,Dept,,Zip,Start',
        'José,"$85,000",Eng,A,x,02134,2020-01-15',
        'Zoë,"$72,500",Eng,B,x,02134,2019-06-01',
        'Renée,(500),Ops,A,y,10001,2021-03-20',
        'Åsa,N/A,Ops,B,y,10001,2018-11-11',
        'Müller,"$91,000.50",Sales,A,x,94105,2022-02-02',
        'Zoë,"$72,500",Eng,B,x,02134,2019-06-01',
        'Chloé,"$66,000",Sales,B,y,94105,2020-09-09',
        'Søren,"$70,000",Eng,A,x,02134,2023-01-01',
        'Anaïs,"$58,000",Ops,A,y,10001,2017-05-05',
        'Bjørn,"$99,000",Sales,B,x,94105,2016-12-12',
    ]
    return "\n".join(rows).encode("cp1252")


def unicode_headers() -> bytes:
    return "température (°C),humidité %,ville\n21.5,40,Zürich\n19.0,55,München\n23.1,38,Genève\n".encode("utf-8-sig")


def single_column() -> bytes:
    return b"value\n1\n2\n3\n4\n5\n"


def all_null_column() -> bytes:
    return b"a,b,c\n1,,x\n2,NA,y\n3,null,x\n4,-,y\n"


def single_row() -> bytes:
    return b"a,b\n1,hello\n"


def numeric_with_noise() -> bytes:  # 1 bad cell in 40 stays numeric (>=95%) and is reported as invalid
    vals = [str(i) for i in range(39)] + ["oops"]
    return ("score\n" + "\n".join(vals)).encode()
