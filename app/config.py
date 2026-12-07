"""Central configuration for Cal Tracker.

This is the ONLY module that reads environment variables / .env.
Every other module imports settings from here.
"""

import logging
import os
from dataclasses import dataclass
from functools import lru_cache

from dotenv import load_dotenv

logger = logging.getLogger(__name__)

# Reads the .env file and puts its values into os.environ.
load_dotenv()

SUPPORTED_PROVIDERS = ("openai",)


class ConfigError(Exception):
    """Raised when configuration is missing or invalid."""


@dataclass(frozen=True)
class Settings:
    llm_provider: str
    openai_model: str
    openai_api_key: str | None
    tavily_api_key: str | None
    llm_temperature: float
    llm_timeout: int
    llm_max_retries: int


def _env_number(name: str, default, cast):
    """Read a numeric env var, falling back to a default if it isn't set."""
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return cast(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a number, got '{raw}'.")


def load_settings() -> Settings:
    """Read the environment, validate it, and return a Settings object."""
    provider = os.getenv("LLM_PROVIDER", "openai").strip().lower()
    if provider not in SUPPORTED_PROVIDERS:
        raise ConfigError(
            f"Unsupported LLM_PROVIDER '{provider}'. "
            f"Supported: {', '.join(SUPPORTED_PROVIDERS)}."
        )

    openai_api_key = os.getenv("OPENAI_API_KEY", "").strip() or None
    if provider == "openai" and openai_api_key is None:
        raise ConfigError("OPENAI_API_KEY is missing. Add it to your .env file.")

    tavily_api_key = os.getenv("TAVILY_API_KEY", "").strip() or None
    if tavily_api_key is None:
        logger.warning("TAVILY_API_KEY is not set. Using the fallback search only.")

    return Settings(
        llm_provider=provider,
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini").strip(),
        openai_api_key=openai_api_key,
        tavily_api_key=tavily_api_key,
        llm_temperature=_env_number("LLM_TEMPERATURE", 0.0, float),
        llm_timeout=_env_number("LLM_TIMEOUT", 30, int),
        llm_max_retries=_env_number("LLM_MAX_RETRIES", 2, int),
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load settings once and reuse them everywhere."""
    return load_settings()