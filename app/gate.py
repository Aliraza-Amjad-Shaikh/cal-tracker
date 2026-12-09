"""Food gate: decides whether user input is a food before any search happens."""

from langchain_core.messages import HumanMessage, SystemMessage

from app.llm import get_llm
from app.prompts import GATE_SYSTEM_PROMPT
from app.schemas import FoodCheck

MAX_INPUT_CHARS = 100


def check_food(user_input: str) -> FoodCheck:
    """Return a FoodCheck for the given input.

    Empty or oversized input is rejected without calling the LLM.
    LLM or validation failures propagate; the pipeline handles them.
    """
    text = " ".join(user_input.split())  # trim and collapse whitespace

    if not text:
        return FoodCheck(
            is_food=False,
            normalized_name=None,
            reason="No input was given. Please enter a food name.",
        )
    if len(text) > MAX_INPUT_CHARS:
        return FoodCheck(
            is_food=False,
            normalized_name=None,
            reason=f"Input is too long ({MAX_INPUT_CHARS} characters max). "
            "Please enter just the food name.",
        )

    checker = get_llm().with_structured_output(FoodCheck)
    return checker.invoke(
        [
            SystemMessage(content=GATE_SYSTEM_PROMPT),
            HumanMessage(content=f"<input>{text}</input>"),
        ]
    )