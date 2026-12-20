import json

import pytest
from sqlalchemy import select

from app.db import SessionLocal
from app.models import Dataset
from app.services.datasets import run_analysis
from core.plan import PlanValidationError
from tests import fixtures as fx


def test_uploaded_dataset_runs_through_the_full_pipeline(client, auth):
    h = auth()
    d = client.post("/api/v1/datasets", headers=h, files={"file": ("p.csv", fx.healthcare(), "text/csv")}).json()
    with SessionLocal() as db:
        ds = db.scalar(select(Dataset).where(Dataset.id == d["id"]))
        out = run_analysis(ds, {"operation": "aggregate", "group_by": ["Diagnosis"],
                                "metrics": [{"func": "mean", "column": "AGE"}, {"func": "count"}]})
        assert out["table"]["columns"] == ["diagnosis", "mean(age)", "count"] and out["chart"]["type"] == "bar"
        assert sum(r[2] for r in out["table"]["rows"]) == 60
        json.dumps(out, allow_nan=False)
        with pytest.raises(PlanValidationError, match="Available columns"):
            run_analysis(ds, {"operation": "aggregate", "metrics": [{"func": "sum", "column": "revenue"}]})
