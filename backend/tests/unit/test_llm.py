import httpx
import pytest
import groq

from core.llm.demo_planner import demo_plan
from core.llm.errors import LlmError, LlmTransientError, Unsupported
from core.llm.groq_planner import WIRE_SCHEMA, GroqClient, build_prompt, plan_question, wire_to_plan
from core.plan import PlanValidationError, parse_plan
from core.schema import ColumnSchema as C
from core.validator import validate_plan

COLS = [C("region", "categorical"), C("units", "numeric"), C("price", "numeric"), C("sold", "datetime"), C("active", "boolean")]


def test_demo_planner_maps_common_questions():
    cases = {
        "What is the average units by region?": ("aggregate", {"group_by": ["region"], "metrics": [{"func": "mean", "column": "units"}]}),
        "total units": ("aggregate", {"group_by": [], "metrics": [{"func": "sum", "column": "units"}]}),
        "How many rows per region": ("aggregate", {"group_by": ["region"], "metrics": [{"func": "count", "column": None}]}),
        "Top 3 regions by units": ("top_n", {"group_by": "region", "n": 3, "metric": {"func": "sum", "column": "units"}}),
        "lowest price": ("top_n", {"group_by": None, "ascending": True}),
        "distribution of region": ("value_counts", {"column": "region"}),
        "monthly trend of units": ("time_trend", {"date_column": "sold", "frequency": "M"}),
        "weekly trend": ("time_trend", {"frequency": "W", "metric": {"func": "count", "column": None}}),
        "correlation between units and price": ("correlation", {"columns": ["units", "price"]}),
        "any missing values?": ("missing_values", {"columns": None}),
        "give me a summary": ("describe", {"columns": None}),
    }
    for question, (op, expected) in cases.items():
        plan = demo_plan(question, COLS)
        assert plan["operation"] == op and expected.items() <= plan.items(), question
        validate_plan(parse_plan(plan), COLS)  # every demo plan must also pass the real validator
    with pytest.raises(Unsupported, match="demo mode"):
        demo_plan("what is the meaning of life", COLS)
    with pytest.raises(Unsupported, match="date column"):
        demo_plan("trend over time", [C("a", "numeric")])


class Fake:
    def __init__(self, *replies):
        self.replies, self.prompts = list(replies), []

    def complete(self, prompt):
        self.prompts.append(prompt)
        return self.replies.pop(0), 100, 20


def check(plan):
    validate_plan(parse_plan(plan), COLS)


def test_groq_planner():
    # --- strict schema, metadata-only prompt, wire -> plan conversion
    def strict_ok(node):  # Groq strict mode: every object lists all properties as required and forbids extras
        if node.get("type") == "object":
            assert node["additionalProperties"] is False and node["required"] == list(node["properties"])
            [strict_ok(v) for v in node["properties"].values()]
        if "items" in node:
            strict_ok(node["items"])
    strict_ok(WIRE_SCHEMA)

    cols = [{"name": "city", "inferred_type": "categorical", "null_count": 0, "unique_count": 2,
             "stats": {"top_values": [{"value": "Oslo", "count": 3}]}},
            {"name": "temp", "inferred_type": "numeric", "null_count": 1, "unique_count": 5,
             "stats": {"min": -3, "max": 30, "mean": 12.5}}]
    off, on = build_prompt("q?", cols, 10, False), build_prompt("q?", cols, 10, True)
    assert "Oslo" not in off and "Oslo" in on and '"max": 30' in off and "Question: q?" in off  # labels are opt-in

    w = {"operation": "top_n", "filters": [{"column": "temp", "op": "between", "values": ["1", "9"]}],
         "group_by": ["city"], "metrics": [{"func": "mean", "column": "temp"}], "limit": 3, "ascending": True}
    plan = wire_to_plan(w)
    assert plan["group_by"] == "city" and plan["n"] == 3 and plan["metric"]["func"] == "mean"
    assert plan["filters"] == [{"column": "temp", "op": "between", "value": ["1", "9"]}]
    validate_plan(parse_plan(plan), [C("city", "categorical"), C("temp", "numeric")])
    with pytest.raises(Unsupported, match="no way"):
        wire_to_plan({"operation": "unsupported", "unsupported_reason": "no way"})

    # --- one repair call, then give up
    bad = '{"operation": "value_counts", "column": "nope", "filters": []}'
    good = '{"operation": "value_counts", "column": "region", "filters": []}'
    fake = Fake(bad, good)
    plan, ti, to = plan_question(fake, "PROMPT", check)
    assert plan["column"] == "region" and (ti, to) == (200, 40) and len(fake.prompts) == 2
    assert "Column 'nope' does not exist" in fake.prompts[1] and bad in fake.prompts[1]  # errors fed back
    with pytest.raises(PlanValidationError):  # second failure is final: no endless loop
        plan_question(Fake(bad, "not json"), "PROMPT", check)

    # --- transient vs permanent API errors
    req = httpx.Request("POST", "https://api.groq.com")

    def boom(exc):
        class C:
            class chat:
                class completions:
                    @staticmethod
                    def create(**_):
                        raise exc
        return GroqClient("k", "openai/gpt-oss-120b", client=C)

    resp = lambda code: httpx.Response(code, request=req)
    for exc in (groq.RateLimitError("x", response=resp(429), body=None), groq.InternalServerError("x", response=resp(503), body=None),
                groq.APIConnectionError(request=req), groq.APITimeoutError(request=req)):
        with pytest.raises(LlmTransientError):
            boom(exc).complete("p")
    with pytest.raises(LlmError) as e:
        boom(groq.AuthenticationError("x", response=resp(401), body=None)).complete("p")
    assert not isinstance(e.value, LlmTransientError) and "API key" in str(e.value)
