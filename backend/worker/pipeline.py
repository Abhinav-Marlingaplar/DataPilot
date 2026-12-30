"""Runs one claimed job: load dataset -> plan (preset auto-insight, or Groq) -> validate + execute -> explanation."""
import time

from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.models import Dataset
from app.services.datasets import column_schema, load_raw_frame
from core.llm.errors import LlmError
from core.llm.explain import explain
from core.llm.groq_planner import GroqClient, build_prompt, plan_question
from core.plan import parse_plan
from core.runner import run_plan
from core.validator import validate_plan


class DatasetGone(Exception):
    pass


def make_plan(question: str, columns, column_dicts: list[dict], row_count: int, preset: dict | None = None) -> tuple[dict, str, int, int]:
    """Returns (plan, model_label, tokens_in, tokens_out). Raises Unsupported / PlanValidationError / LlmError."""
    if preset:  # an auto-insight: the plan was generated from the dataset's columns, no LLM involved
        return preset, "auto-insight", 0, 0
    s = get_settings()
    if not s.ai_enabled:
        raise LlmError("No Groq API key is configured, so typed questions can't be answered.")
    prompt = build_prompt(question, column_dicts, row_count, s.send_sample_values)
    client = GroqClient(s.groq_api_key, s.groq_model, s.llm_timeout_seconds)
    plan, ti, to = plan_question(client, prompt, lambda p: validate_plan(parse_plan(p), columns))
    return plan, s.groq_model, ti, to


def run(job: dict) -> dict:
    t0 = time.monotonic()
    with SessionLocal() as db:  # load everything, then release the DB connection before any slow LLM call
        ds = db.scalar(select(Dataset).where(Dataset.id == job["dataset_id"]))
        if ds is None:
            raise DatasetGone()
        columns = column_schema(ds)
        column_dicts = [{"name": c.name, "inferred_type": c.inferred_type, "null_count": c.null_count,
                         "unique_count": c.unique_count, "stats": c.stats} for c in ds.columns]
        row_count, raw_df = ds.row_count, load_raw_frame(ds)
    plan, model, ti, to = make_plan(job["question"], columns, column_dicts, row_count, job.get("preset_plan"))
    out = run_plan(raw_df, columns, plan)
    result = {k: out[k] for k in ("kind", "table", "stats", "chart")}
    return {"plan": out["plan"], "result": result, "explanation": explain(result), "model": model,
            "tokens_in": ti, "tokens_out": to, "duration_ms": int((time.monotonic() - t0) * 1000)}

