"""Pipeline: food gate -> research agent -> structuring.

run_pipeline() is the single entry point for every interface (the CLI now;
an API and a bot later).
"""

from dataclasses import dataclass, field
from typing import Literal

from app.agent import find_nutrition_facts, structure_findings
from app.gate import check_food
from app.schemas import NutritionInfo


@dataclass(frozen=True)
class PipelineResult:
    """Outcome of one lookup. Callers branch on `status`."""

    status: Literal["ok", "not_food", "error"]
    message: str                              # friendly text for the user
    data: NutritionInfo | None = None         # set when status == "ok"
    error_code: str | None = None             # stable code, e.g. "NO_RESULTS"
    exception: Exception | None = field(default=None, repr=False)  # for --debug


def run_pipeline(user_input: str) -> PipelineResult:
    """Look up nutrition facts for a food name."""
    check = check_food(user_input)
    if not check.is_food:
        return PipelineResult(
            status="not_food", message=check.reason, error_code="NOT_FOOD"
        )

    findings = find_nutrition_facts(check.normalized_name)
    info = structure_findings(findings)
    return PipelineResult(
        status="ok", message=f"Nutrition facts for {info.food}.", data=info
    )