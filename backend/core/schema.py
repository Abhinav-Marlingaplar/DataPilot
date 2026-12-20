from dataclasses import dataclass


@dataclass(frozen=True)
class ColumnSchema:
    name: str
    type: str  # numeric | categorical | boolean | datetime | text
    dayfirst: bool = False


def specs_from(columns: list[ColumnSchema]) -> dict[str, dict]:
    """Typing instructions for profiler.apply_types."""
    return {c.name: {"type": c.type, "dayfirst": c.dayfirst} for c in columns}
