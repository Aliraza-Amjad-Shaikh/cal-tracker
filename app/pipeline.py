"""Pipeline: food gate -> research agent -> structuring.

run_pipeline() is the single entry point for every interface (the CLI now;
an API and a bot later). It never raises for expected failures. It always
returns a PipelineResult.
"""

import logging
from dataclasses import dataclass, field
from typing import Literal

from langchain_core.exceptions import OutputParserException
from langgraph.errors import GraphRecursionError
from openai import (
    APIConnectionError,
    APIStatusError,
    AuthenticationError,
    BadRequestError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitError,
)
from pydantic import ValidationError

from app.agent import find_nutrition_facts, structure_findings
from app.errors import NoResultsError, NoSearchPerformedError, SearchError
from app.gate import check_food
from app.schemas import NutritionInfo

logger = logging.getLogger(__name__)

MAX_FEEDBACK_CHARS = 800

# Raised when the model's output fails our schema or can't be parsed.
_BAD_OUTPUT_ERRORS = (ValidationError, OutputParserException)

# (exception types, error code, user message). The first match wins, so
# specific OpenAI errors must come before the general APIStatusError.
_FAILURES = (
    ((NoResultsError,), "NO_RESULTS",
     "I couldn't find nutrition data for '{food}'. "
     "Try a more common name or a different spelling."),
    ((SearchError,), "SEARCH_UNAVAILABLE",
     "Web search is unavailable right now. Please try again in a moment."),
    ((NoSearchPerformedError,), "NO_SEARCH",
     "The assistant didn't look this up properly. Please try again."),
    ((GraphRecursionError,), "AGENT_STUCK",
     "The lookup took too many steps and was stopped. "
     "Please try again or use a simpler name."),
    ((AuthenticationError, PermissionDeniedError, NotFoundError), "LLM_AUTH",
     "OpenAI rejected the request. Check OPENAI_API_KEY and OPENAI_MODEL "
     "in your .env file."),
    ((BadRequestError,), "LLM_BAD_REQUEST",
     "OpenAI rejected the request as invalid. This usually means OPENAI_MODEL "
     "doesn't support a feature the app uses (tools or structured output). "
     "Try a different model in your .env, or run with --debug for details."),
    ((RateLimitError, APIConnectionError, APIStatusError), "LLM_UNAVAILABLE",
     "OpenAI is unavailable (rate limit, no credits, or a connection problem). "
     "Check your credits and internet connection, then try again."),
    (_BAD_OUTPUT_ERRORS, "BAD_MODEL_OUTPUT",
     "The AI returned data that failed validation, even after a retry. "
     "Please try again."),
)


@dataclass(frozen=True)
class PipelineResult:
    """Outcome of one lookup. Callers branch on `status`."""

    status: Literal["ok", "not_food", "error"]
    message: str                              # friendly text for the user
    data: NutritionInfo | None = None         # set when status == "ok"
    error_code: str | None = None             # stable code, e.g. "NO_RESULTS"
    exception: Exception | None = field(default=None, repr=False)  # for --debug


def _structure_with_retry(findings: str) -> NutritionInfo:
    """Structure the findings, retrying once if validation fails.

    The retry sends the validation error back to the model. It runs no new
    searches, so it costs no search credits.
    """
    try:
        return structure_findings(findings)
    except _BAD_OUTPUT_ERRORS as exc:
        logger.debug("Structuring failed validation; retrying once: %s", exc)
        return structure_findings(findings, feedback=str(exc)[:MAX_FEEDBACK_CHARS])


def _failure(exc: Exception, food: str) -> PipelineResult:
    """Turn an exception into an error PipelineResult."""
    for types, code, template in _FAILURES:
        if isinstance(exc, types):
            logger.debug("Pipeline failed (%s): %s", code, exc, exc_info=exc)
            return PipelineResult(
                status="error",
                message=template.format(food=food),
                error_code=code,
                exception=exc,
            )

    # Not a failure we know about: probably a bug. Keep the full traceback.
    logger.error("Unexpected pipeline error", exc_info=exc)
    return PipelineResult(
        status="error",
        message="Something unexpected went wrong. Run with --debug for details.",
        error_code="INTERNAL_ERROR",
        exception=exc,
    )


def run_pipeline(user_input: str) -> PipelineResult:
    """Look up nutrition facts for a food name."""
    food = user_input.strip()
    try:
        check = check_food(user_input)
        if not check.is_food:
            return PipelineResult(
                status="not_food", message=check.reason, error_code="NOT_FOOD"
            )

        food = check.normalized_name
        findings = find_nutrition_facts(food)
        info = _structure_with_retry(findings)
    except Exception as exc:  # the one boundary where everything is caught
        return _failure(exc, food)

    return PipelineResult(
        status="ok", message=f"Nutrition facts for {info.food}.", data=info
    )