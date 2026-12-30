"""The analysis plan: the only thing the LLM (or the auto-insights generator) produces. Pure data, never code.

Eight operations. Every plan may carry up to 5 row filters that are applied before the operation."""
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictFloat, StrictInt, StrictStr, TypeAdapter, ValidationError

Scalar = Union[StrictBool, StrictInt, StrictFloat, StrictStr]
FilterOp = Literal["==", "!=", ">", ">=", "<", "<=", "in", "not_in", "between", "contains", "is_null", "not_null"]
AggFunc = Literal["sum", "mean", "median", "min", "max", "count", "nunique"]

MAX_FILTERS, MAX_GROUP_BY, MAX_METRICS, MAX_COLUMNS_LIST, MAX_RESULT_ROWS = 5, 3, 5, 50, 1000
OPERATIONS = ("describe", "filter", "aggregate", "top_n", "value_counts", "correlation", "missing_values", "time_trend")


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Filter(_M):
    column: str
    op: FilterOp
    value: Scalar | list[Scalar] | None = None


class Metric(_M):
    func: AggFunc
    column: str | None = None  # None only valid for func="count" (row count)


class SortKey(_M):
    column: str
    descending: bool = True


class _Base(_M):
    filters: list[Filter] = Field(default_factory=list, max_length=MAX_FILTERS)


class DescribePlan(_Base):
    operation: Literal["describe"]
    columns: list[str] | None = Field(None, max_length=MAX_COLUMNS_LIST)


class FilterPlan(_Base):
    """Return matching rows (optionally selected columns, sorted, limited)."""
    operation: Literal["filter"]
    columns: list[str] | None = Field(None, max_length=MAX_COLUMNS_LIST)
    sort: list[SortKey] = Field(default_factory=list, max_length=3)
    limit: int = Field(100, ge=1, le=MAX_RESULT_ROWS)


class AggregatePlan(_Base):
    operation: Literal["aggregate"]
    group_by: list[str] = Field(default_factory=list, max_length=MAX_GROUP_BY)
    metrics: list[Metric] = Field(min_length=1, max_length=MAX_METRICS)
    sort: SortKey | None = None  # column must be a group column or an output metric name
    limit: int = Field(MAX_RESULT_ROWS, ge=1, le=MAX_RESULT_ROWS)


class TopNPlan(_Base):
    """group_by set: rank groups by the metric. group_by null: rank rows by metric.column."""
    operation: Literal["top_n"]
    group_by: str | None = None
    metric: Metric
    n: int = Field(10, ge=1, le=100)
    ascending: bool = False
    columns: list[str] | None = Field(None, max_length=MAX_COLUMNS_LIST)  # row mode only


class ValueCountsPlan(_Base):
    operation: Literal["value_counts"]
    column: str
    n: int = Field(20, ge=1, le=100)


class CorrelationPlan(_Base):
    operation: Literal["correlation"]
    columns: list[str] | None = Field(None, max_length=20)  # None = all numeric columns
    method: Literal["pearson", "spearman"] = "pearson"


class MissingValuesPlan(_Base):
    operation: Literal["missing_values"]
    columns: list[str] | None = Field(None, max_length=MAX_COLUMNS_LIST)


class TimeTrendPlan(_Base):
    operation: Literal["time_trend"]
    date_column: str
    frequency: Literal["D", "W", "M", "Q", "Y"] = "M"
    metric: Metric


Plan = Annotated[
    Union[DescribePlan, FilterPlan, AggregatePlan, TopNPlan, ValueCountsPlan, CorrelationPlan, MissingValuesPlan, TimeTrendPlan],
    Field(discriminator="operation"),
]
_adapter = TypeAdapter(Plan)


def metric_name(m: Metric) -> str:
    """Deterministic output-column name for a metric."""
    return "count" if m.column is None else f"{m.func}({m.column})"


class Issue(BaseModel):
    path: str
    code: str
    message: str


class PlanValidationError(ValueError):
    def __init__(self, issues: list[Issue]):
        self.issues = issues
        super().__init__("; ".join(f"{i.path}: {i.message}" for i in issues))

    def to_list(self) -> list[dict]:
        return [i.model_dump() for i in self.issues]


def parse_plan(data: object):
    """Structural validation only (shape, enums, bounds). Semantic checks live in validator.py."""
    if not isinstance(data, dict):
        raise PlanValidationError([Issue(path="$", code="schema", message="A plan must be a JSON object.")])
    try:
        return _adapter.validate_python(data)
    except ValidationError as e:
        issues = []
        for err in e.errors():
            loc = [str(p) for p in err["loc"] if p not in OPERATIONS]
            msg = err["msg"]
            if err["type"] == "union_tag_invalid":
                msg = f"Unknown operation. Supported: {', '.join(OPERATIONS)}."
            elif err["type"] == "union_tag_not_found":
                msg = "Missing 'operation'."
            issues.append(Issue(path=".".join(loc) or "operation", code="schema", message=msg))
        raise PlanValidationError(issues) from None
