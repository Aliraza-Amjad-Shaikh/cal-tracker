"""LLM factory.

The rest of the app calls get_llm() and never needs to know which
provider is behind it. Adding a new provider means adding one branch here.
"""

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import ChatOpenAI

from app.config import Settings, get_settings
from app.errors import ConfigError

def get_llm(settings: Settings | None = None) -> BaseChatModel:
    """Build and return a chat model for the configured provider."""
    settings = settings or get_settings()

    if settings.llm_provider == "openai":
        return ChatOpenAI(
            model=settings.openai_model,
            api_key=settings.openai_api_key,
            temperature=settings.llm_temperature,
            timeout=settings.llm_timeout,
            max_retries=settings.llm_max_retries,
        )

    raise ConfigError(f"LLM provider '{settings.llm_provider}' is not supported yet.")