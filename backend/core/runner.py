"""One entry point for the whole deterministic pipeline: parse -> validate -> type -> execute -> chart.
The worker (Day 4) calls this with the plan produced by the LLM or by auto-insights."""
import pandas as pd

from core.charts import select_chart
from core.executor import execute
from core.plan import parse_plan
from core.profiler import apply_types
from core.schema import ColumnSchema, specs_from
from core.validator import validate_plan


def run_plan(raw_df: pd.DataFrame, columns: list[ColumnSchema], plan_data: dict) -> dict:
    """Raises PlanValidationError (fixable by the LLM) or ExecutionError (data problem)."""
    plan = validate_plan(parse_plan(plan_data), columns)
    typed = apply_types(raw_df, specs_from(columns))
    res = execute(plan, typed, columns)
    chart = select_chart(plan, res, {c.name: c.type for c in columns})
    return {"plan": plan.model_dump(), "kind": res.kind, "table": res.table, "stats": res.stats, "chart": chart}
