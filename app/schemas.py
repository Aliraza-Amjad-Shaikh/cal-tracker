"""Pydantic schemas for Cal Tracker.

FoodCheck     - output of the food gate (is this input a food?)
NutritionInfo - final nutrition result for one food
"""
import html
import re

from urllib.parse import urlparse

import math
from typing import Literal

from pydantic import BaseModel, Field, ValidationInfo, field_validator, model_validator

# --- Sanity bounds (per stated serving) -------------------------------------
# They catch unit mix-ups (kJ instead of kcal, per-kg instead of per-serving).
_LIMITS = {
    "calories": 5000,
    "protein_g": 500,
    "carbs_g": 500,
    "fat_g": 500,
    "fiber_g": 500,
    "sugar_g": 500,
    "sodium_mg": 20000,
    "serving_grams": 5000,
}

# --- Macro / calorie consistency (D9 + S4) ----------------------------------
_MISMATCH_RELATIVE = 0.25   # more than 25% off the stated calories...
_MISMATCH_ABSOLUTE = 30.0   # ...AND more than 30 kcal off

_CONFIDENCE_RANK = {"low": 0, "medium": 1, "high": 2}
_MAX_SERVING_CHARS = 60


def _lower_confidence(current: str, ceiling: str) -> str:
    """Return the lower of two confidence levels. Never raises confidence."""
    if _CONFIDENCE_RANK[ceiling] < _CONFIDENCE_RANK[current]:
        return ceiling
    return current

def _site(url: str) -> str:
    """Hostname of a URL without common prefixes, for counting distinct websites."""
    host = (urlparse(url).hostname or "").lower()
    for prefix in ("www.", "m.", "mobile."):
        if host.startswith(prefix):
            host = host[len(prefix):]
    return host

class FoodCheck(BaseModel):
    """Result of the food gate."""

    is_food: bool = Field(
        description="True if the input is a food, dish, or drink that people eat or drink."
    )
    normalized_name: str | None = Field(
        default=None,
        description=(
            "Clean English name of the food, e.g. 'vada paav' -> 'Vada Pav'. "
            "Null if the input is not a food."
        ),
    )
    reason: str = Field(
        description="One short sentence explaining the decision, shown to the user if not food."
    )

    @model_validator(mode="after")
    def _check_consistency(self):
        name = (self.normalized_name or "").strip()
        if self.is_food:
            if not name:
                raise ValueError("normalized_name is required when is_food is true")
            self.normalized_name = name
        else:
            self.normalized_name = None
        return self


class NutritionInfo(BaseModel):
    """Nutrition facts for one food, for the serving stated in serving_size."""

    food: str = Field(description="Name of the food, in English.")
    serving_size: str = Field(
        description=(
            "Serving basis as a SHORT quantity only (max 60 characters), e.g. "
            "'1 plate (350 g)' or '100 g'. No commentary. "
            "Every number below must be for THIS serving."
        )
    )
    serving_grams: float | None = Field(
        default=None,
        description="Serving weight in grams if known, otherwise null.",
    )
    calories: float = Field(description="Energy in kcal (not kJ) for the stated serving.")
    protein_g: float = Field(description="Protein in grams for the stated serving.")
    carbs_g: float = Field(description="Carbohydrates in grams for the stated serving.")
    fat_g: float = Field(description="Fat in grams for the stated serving.")
    fiber_g: float | None = Field(
        default=None, description="Fiber in grams. Null if the sources do not state it."
    )
    sugar_g: float | None = Field(
        default=None, description="Sugar in grams. Null if the sources do not state it."
    )
    sodium_mg: float | None = Field(
        default=None, description="Sodium in milligrams. Null if the sources do not state it."
    )
    sources: list[str] = Field(
        description="URLs the numbers came from. Empty list only if there are none."
    )
    confidence: Literal["high", "medium", "low"] = Field(
        description=(
            "'high' = numbers stated explicitly by a source for this exact food and serving. "
            "'medium' = close match or sources partly agree. "
            "'low' = weak match, conflicting sources, or mostly guessed."
        )
    )
    is_estimate: bool = Field(
        description="True if the numbers were estimated rather than read directly from a source."
    )
    assumptions: str | None = Field(
        default=None,
        description=(
            "Assumptions made about the dish variant or serving, e.g. 'Assumed chicken dum biryani'. "
            "Null if none. Do not write '[Auto-check]' notes; code adds those."
        ),
    )

    # --- Field-level checks (S2) --------------------------------------------
    @field_validator("food", "serving_size")
    @classmethod
    def _not_blank(cls, value: str, info: ValidationInfo) -> str:
        value = value.strip()
        if not value:
            raise ValueError(f"{info.field_name} must not be empty")
        return value

    @field_validator("serving_size")
    @classmethod
    def _serving_size_short(cls, value: str) -> str:
        if len(value) > _MAX_SERVING_CHARS:
            raise ValueError(
                f"serving_size must be a short quantity of at most "
                f"{_MAX_SERVING_CHARS} characters (put commentary in assumptions), "
                f"got {len(value)}"
            )
        return value

    @field_validator(
        "calories", "protein_g", "carbs_g", "fat_g",
        "fiber_g", "sugar_g", "sodium_mg", "serving_grams",
    )
    @classmethod
    def _check_range(cls, value: float | None, info: ValidationInfo) -> float | None:
        if value is None:
            return value
        name = info.field_name
        if not math.isfinite(value):
            raise ValueError(f"{name} must be a finite number")
        limit = _LIMITS[name]
        if value < 0 or value > limit:
            raise ValueError(f"{name} must be between 0 and {limit}, got {value}")
        return value

    @field_validator("serving_grams")
    @classmethod
    def _serving_grams_positive(cls, value: float | None) -> float | None:
        if value is not None and value == 0:
            raise ValueError(f"serving_grams must be greater than 0, got {value}")
        return value

    @field_validator("sources")
    @classmethod
    def _clean_sources(cls, urls: list[str]) -> list[str]:
        """Unescape HTML entities, drop blanks and duplicates, keep order."""
        cleaned: list[str] = []
        for url in urls:
            url = html.unescape(url).strip()
            url = re.sub(r"&amp%3b", "&", url, flags=re.IGNORECASE)  # e.g. '&amp%3B'
            if url and url not in cleaned:
                cleaned.append(url)
        return cleaned

    # --- Whole-object checks: confidence rules (S3, S4, S5) -----------------
    @model_validator(mode="after")
    def _apply_confidence_rules(self):
        notes: list[str] = []

        # Rule 1 (D9 + S4): calories should roughly equal 4P + 4C + 9F.
        computed = 4 * self.protein_g + 4 * self.carbs_g + 9 * self.fat_g
        gap = abs(computed - self.calories)
        relative_gap = gap / self.calories if self.calories > 0 else float("inf")
        if gap > _MISMATCH_ABSOLUTE and relative_gap > _MISMATCH_RELATIVE:
            self.confidence = _lower_confidence(self.confidence, "low")
            notes.append(
                f"Stated calories ({self.calories:.0f}) differ from "
                f"macro-computed calories ({computed:.0f})."
            )

        # Rule 2: an estimate cannot claim 'high' confidence.
        if self.is_estimate:
            self.confidence = _lower_confidence(self.confidence, "medium")

        # Rule 3: a claimed fact with no source is suspicious.
        if not self.sources and not self.is_estimate:
            self.confidence = _lower_confidence(self.confidence, "low")
            notes.append("No source URL provided for a non-estimated result.")

        # Rule 4: one website is not enough for 'high' confidence.
        sites = {_site(url) for url in self.sources if _site(url)}
        if len(sites) < 2:
            capped = _lower_confidence(self.confidence, "medium")
            if capped != self.confidence:
                self.confidence = capped
                notes.append(
                    "Only one website was used, so confidence is capped at medium."
                )

        for note in notes:
            self._append_note(note)
        return self

    def _append_note(self, note: str) -> None:
        """Append a code-written note to assumptions (safe to run twice)."""
        tagged = f"[Auto-check] {note}"
        if self.assumptions is None:
            self.assumptions = tagged
        elif tagged not in self.assumptions:
            self.assumptions = f"{self.assumptions} {tagged}"