from core.loader import read_csv_bytes
from core.profiler import profile_dataframe
from core.runner import run_plan
from core.schema import ColumnSchema

SALES = b"""region,product,units,price,sold,active
North,A,10,2.5,2024-01-05,yes
North,B,5,4.0,2024-01-20,no
South,A,7,2.5,2024-02-03,yes
South,B,,4.0,2024-02-14,yes
East,A,3,2.5,2024-04-01,no
East,B,8,4.0,2024-04-09,yes
"""


def run(raw: bytes, plan: dict) -> dict:
    df, _ = read_csv_bytes(raw, 100_000, 100)
    cols = [ColumnSchema(c.name, c.inferred_type, bool(c.stats.get("dayfirst"))) for c in profile_dataframe(df).columns]
    return run_plan(df, cols, plan)


def rows(res: dict) -> list[list]:
    return res["table"]["rows"]


def M(func, column=None):
    return {"func": func, "column": column}
