"""Turns a question into a plan with Groq. The model only *plans*; it never sees raw rows or computes anything.

Flow: build prompt (metadata only) -> Groq call with a strict JSON schema -> convert to a plan -> validate.
If the plan is rejected, ONE repair call is made with the validation errors."""
import json

from core.llm.errors import LlmError, LlmTransientError, Unsupported
from core.plan import OPERATIONS, Issue, PlanValidationError

FILTER_OPS = ["==", "!=", ">", ">=", "<", "<=", "in", "not_in", "between", "contains", "is_null", "not_null"]
FUNCS = ["sum", "mean", "median", "min", "max", "count", "nunique"]
_STR_OR_NULL = {"type": ["string", "null"]}


def _obj(props: dict) -> dict:  # strict mode: every property required, no extras
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


WIRE_SCHEMA = _obj({
    "operation": {"type": "string", "enum": [*OPERATIONS, "unsupported"]},
    "unsupported_reason": _STR_OR_NULL,
    "filters": {"type": "array", "items": _obj({
        "column": {"type": "string"}, "op": {"type": "string", "enum": FILTER_OPS},
        "values": {"type": "array", "items": {"type": "string"}}})},
    "columns": {"type": ["array", "null"], "items": {"type": "string"}},
    "column": _STR_OR_NULL,
    "group_by": {"type": "array", "items": {"type": "string"}},
    "metrics": {"type": "array", "items": _obj({
        "func": {"type": "string", "enum": FUNCS}, "column": _STR_OR_NULL})},
    "date_column": _STR_OR_NULL,
    "frequency": {"type": ["string", "null"], "enum": ["D", "W", "M", "Q", "Y", None]},
    "method": {"type": ["string", "null"], "enum": ["pearson", "spearman", None]},
    "sort_by": _STR_OR_NULL,
    "descending": {"type": "boolean"},
    "ascending": {"type": "boolean"},
    "limit": {"type": ["integer", "null"]},
})

INSTRUCTIONS = """You turn a question about a tabular dataset into a JSON analysis plan. You never compute results.
Rules:
- Use ONLY the exact column names listed below. Pick exactly one operation.
- "filters" narrow the rows first. Filter values are strings: numbers as "5", dates as "2024-01-31", booleans as "true".
  Use values with 1 item for ==, !=, >, >=, <, <=, contains; several for in/not_in; exactly 2 [low, high] for between; none for is_null/not_null.
- If the question cannot be answered with these operations, set operation to "unsupported" and explain in unsupported_reason.
- Set every unused field to null (or [] for lists, false for booleans).
Operations:
- describe: summary statistics (columns: optional list)
- filter: list matching rows (columns optional, sort_by + descending, limit)
- aggregate: group_by (0-3 columns) + metrics (func: sum|mean|median|min|max|count|nunique; count may have column null); optional sort_by (an output name like "sum(units)" or a group column), limit
- top_n: ranks groups: group_by=[one column], metrics=[one metric], limit=N, ascending. With group_by=[] it ranks rows by metrics[0].column
- value_counts: column, limit
- correlation: columns (numeric, at least 2, or null for all numeric), method
- missing_values: columns (optional)
- time_trend: date_column, frequency D|W|M|Q|Y, metrics=[one metric]
"""


def column_context(c: dict, send_values: bool) -> dict:
    """Metadata for one column. Raw rows are never included; category labels only if send_values is on."""
    s, d = c["stats"], {"name": c["name"], "type": c["inferred_type"], "missing": c["null_count"], "unique": c["unique_count"]}
    if c["inferred_type"] == "numeric":
        d.update({k: s.get(k) for k in ("min", "max", "mean")})
    elif c["inferred_type"] == "datetime":
        d.update(min=(s.get("min") or "")[:10], max=(s.get("max") or "")[:10])
    elif c["inferred_type"] == "categorical" and send_values:
        d["values"] = [v["value"] for v in s.get("top_values", [])]
    return d


def build_prompt(question: str, columns: list[dict], row_count: int, send_values: bool) -> str:
    cols = json.dumps([column_context(c, send_values) for c in columns], ensure_ascii=False)
    return f"{INSTRUCTIONS}\nDataset: {row_count} rows.\nColumns: {cols}\n\nQuestion: {question}"


def _value(f: dict):
    vals = f.get("values") or []
    if f["op"] in ("in", "not_in", "between"):
        return vals
    return None if f["op"] in ("is_null", "not_null") or not vals else vals[0]


def wire_to_plan(w: dict) -> dict:
    """Flat model output -> the plan format. Raises Unsupported if the model declined."""
    op = w.get("operation")
    if op == "unsupported":
        raise Unsupported(w.get("unsupported_reason") or "This question can't be answered with the supported operations.")
    metrics = w.get("metrics") or []
    sort = [{"column": w["sort_by"], "descending": bool(w.get("descending", True))}] if w.get("sort_by") else []
    plan = {"operation": op, "filters": [{"column": f["column"], "op": f["op"], "value": _value(f)} for f in w.get("filters") or []]}
    limit = w.get("limit")
    if op in ("describe", "missing_values"):
        plan["columns"] = w.get("columns")
    elif op == "filter":
        plan.update(columns=w.get("columns"), sort=sort, limit=limit or 100)
    elif op == "aggregate":
        plan.update(group_by=w.get("group_by") or [], metrics=metrics, limit=limit or 1000)
        if sort:
            plan["sort"] = sort[0]
    elif op == "top_n":
        group = w.get("group_by") or []
        plan.update(group_by=group[0] if group else None, metric=metrics[0] if metrics else None,
                    n=limit or 10, ascending=bool(w.get("ascending")), columns=w.get("columns"))
    elif op == "value_counts":
        plan.update(column=w.get("column"), n=limit or 20)
    elif op == "correlation":
        plan.update(columns=w.get("columns"), method=w.get("method") or "pearson")
    elif op == "time_trend":
        plan.update(date_column=w.get("date_column"), frequency=w.get("frequency") or "M", metric=metrics[0] if metrics else None)
    return plan


class GroqClient:
    def __init__(self, api_key: str, model: str, timeout: float = 60, client=None):
        import groq  # imported lazily: the SDK is only needed when a question is asked
        self._groq, self.model, self.timeout = groq, model, timeout
        self._client = client or groq.Groq(api_key=api_key, max_retries=0)

    def complete(self, prompt: str) -> tuple[str, int, int]:
        g = self._groq
        extra = {"reasoning_effort": "low"} if self.model.startswith("openai/gpt-oss") else {}
        try:
            r = self._client.chat.completions.create(
                model=self.model, messages=[{"role": "user", "content": prompt}], temperature=0.2,
                max_completion_tokens=4096, timeout=self.timeout, **extra,
                response_format={"type": "json_schema", "json_schema": {"name": "analysis_plan", "strict": True, "schema": WIRE_SCHEMA}},
            )
        except (g.RateLimitError, g.APIConnectionError, g.InternalServerError) as e:  # APITimeoutError is a connection error
            raise LlmTransientError(f"Groq temporarily unavailable: {type(e).__name__}") from e
        except g.AuthenticationError as e:
            raise LlmError("Groq rejected the API key.") from e
        except g.APIStatusError as e:
            detail = (getattr(e, "message", "") or "")[:160]  # Groq's own explanation, e.g. why a request was refused
            raise LlmError(f"Groq rejected the request (HTTP {e.status_code}){': ' + detail if detail else '.'}") from e
        text = r.choices[0].message.content or ""
        usage = r.usage
        return text, getattr(usage, "prompt_tokens", 0) or 0, getattr(usage, "completion_tokens", 0) or 0


def _parse(text: str) -> dict:
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        raise PlanValidationError([Issue(path="$", code="schema", message="The response was not valid JSON.")]) from None
    if not isinstance(data, dict):
        raise PlanValidationError([Issue(path="$", code="schema", message="The response must be a JSON object.")])
    return data


def plan_question(client, prompt: str, check) -> tuple[dict, int, int]:
    """check(plan) must raise PlanValidationError if the plan is not usable. Returns (plan, tokens_in, tokens_out)."""
    tokens_in = tokens_out = 0
    p, issues = prompt, []
    for attempt in range(2):  # the original call + one repair
        text, ti, to = client.complete(p)
        tokens_in, tokens_out = tokens_in + ti, tokens_out + to
        try:
            plan = wire_to_plan(_parse(text))
            check(plan)
            return plan, tokens_in, tokens_out
        except PlanValidationError as e:
            issues = e.issues
            p = (f"{prompt}\n\nYour previous answer was rejected:\n{text}\nProblems:\n"
                 + "\n".join(f"- {i.path}: {i.message}" for i in issues) + "\nReturn a corrected plan.")
    raise PlanValidationError(issues)
