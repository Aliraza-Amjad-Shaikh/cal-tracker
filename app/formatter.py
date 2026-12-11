"""Presentation of pipeline results: a rich table for people, JSON for programs.

This module builds what to show and never prints. main.py does the printing.
"""

import json

from rich.console import Group, RenderableType
from rich.table import Table
from rich.text import Text

from app.pipeline import PipelineResult
from app.schemas import NutritionInfo

_CONFIDENCE_STYLE = {"high": "green", "medium": "yellow", "low": "red"}


def _amount(value: float | None, unit: str) -> Text:
    """Format a nutrient amount, or 'not stated' when the source gave none."""
    if value is None:
        return Text("not stated", style="dim")
    return Text(f"{value:g} {unit}")


def build_table(info: NutritionInfo) -> Table:
    """Nutrient table for one food."""
    title = Text.assemble((info.food, "bold"), f" - {info.serving_size}")
    table = Table(title=title, title_justify="left")
    table.add_column("Nutrient")
    table.add_column("Amount", justify="right")

    rows = (
        ("Calories", info.calories, "kcal"),
        ("Protein", info.protein_g, "g"),
        ("Carbs", info.carbs_g, "g"),
        ("Fat", info.fat_g, "g"),
        ("Fiber", info.fiber_g, "g"),
        ("Sugar", info.sugar_g, "g"),
        ("Sodium", info.sodium_mg, "mg"),
    )
    for name, value, unit in rows:
        table.add_row(name, _amount(value, unit))
    return table


def _details(info: NutritionInfo) -> list[Text]:
    """Lines shown under the table: confidence, weight, assumptions, sources."""
    lines = [
        Text.assemble(
            ("Confidence: ", "bold"),
            (info.confidence, _CONFIDENCE_STYLE[info.confidence]),
            ("  (estimate)" if info.is_estimate else "", "yellow"),
        )
    ]
    if info.serving_grams is not None:
        lines.append(
            Text.assemble(("Serving weight: ", "bold"), f"{info.serving_grams:g} g")
        )
    if info.assumptions:
        lines.append(Text.assemble(("Assumptions: ", "bold"), info.assumptions))
    if info.sources:
        lines.append(Text("Sources:", style="bold"))
        lines.extend(Text(f"  - {url}") for url in info.sources)
    return lines


def build_display(info: NutritionInfo) -> RenderableType:
    """The table plus its detail lines, as one renderable."""
    return Group(build_table(info), Text(), *_details(info))


def render_result(result: PipelineResult) -> RenderableType:
    """Human-readable output for any PipelineResult."""
    if result.status == "ok":
        return build_display(result.data)
    if result.status == "not_food":
        return Text(result.message, style="yellow")
    return Text.assemble(("Error: ", "bold red"), result.message)


def result_to_json(result: PipelineResult) -> str:
    """JSON for any PipelineResult, with the same envelope on success and failure."""
    payload = {
        "status": result.status,
        "error_code": result.error_code,
        "message": result.message,
        "data": result.data.model_dump(mode="json") if result.data else None,
    }
    return json.dumps(payload, indent=2)