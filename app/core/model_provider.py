# app/core/model_provider.py

import logging
import os
from dotenv import load_dotenv
from langchain.chat_models import init_chat_model

from app.core.config import settings

load_dotenv()

logger = logging.getLogger(__name__)

_PLACEHOLDER_KEYS = {
    "",
    "your_gemini_api_key_here",
    "your_openai_api_key_here",
    "your_openrouter_api_key_here",
}


def _clean_secret(value: str | None) -> str | None:
    if not value:
        return None
    stripped = value.strip()
    if stripped in _PLACEHOLDER_KEYS:
        return None
    return stripped


def extract_message_text(content) -> str:
    """Extracts plain text from string or structured Gemini/multimodal content blocks."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                if block.get("type") in (None, "text"):
                    text_val = block.get("text")
                    if isinstance(text_val, str) and text_val:
                        parts.append(text_val)
        return "".join(parts)
    if isinstance(content, dict):
        if content.get("type") in (None, "text") and isinstance(content.get("text"), str):
            return content["text"]
        return ""
    return str(content)


class ModelProvider:
    """
    Factory class to instantiate and provide the configured LLM.
    Prioritizes Google Gemini (`google_genai`), with optional OpenRouter and OpenAI support.
    """

    @staticmethod
    def _resolve_gemini_api_key() -> str | None:
        return (
            _clean_secret(settings.GEMINI_API_KEY)
            or _clean_secret(settings.GOOGLE_API_KEY)
            or _clean_secret(os.environ.get("GEMINI_API_KEY"))
            or _clean_secret(os.environ.get("GOOGLE_API_KEY"))
        )

    @staticmethod
    def get_model(model_id: str | None = None):
        """
        Returns a configured LangChain ChatModel.
        :param model_id: Optional string in format 'provider:model_name' or 'provider/model_name'.
                         Defaults to settings.DEFAULT_MODEL (Gemini primary).
        """
        if model_id is None or not str(model_id).strip():
            model_id = settings.DEFAULT_MODEL

        # Determine provider & model_name (Gemini is primary default)
        model_str = str(model_id).strip()
        lower_str = model_str.lower()
        if lower_str.startswith("gemini:"):
            provider = "google_genai"
            model_name = model_str[len("gemini:"):]
        elif lower_str.startswith("google_genai:"):
            provider = "google_genai"
            model_name = model_str[len("google_genai:"):]
        elif lower_str.startswith("openrouter:"):
            provider = "openrouter"
            model_name = model_str[len("openrouter:"):]
        elif lower_str.startswith("openai:"):
            provider = "openai"
            model_name = model_str[len("openai:"):]
        elif lower_str in {"auto", "openrouter/auto"}:
            provider = "openrouter"
            model_name = "auto"
        elif "/" in model_str:
            # Models with slashes (e.g. nvidia/nemotron-3-ultra-550b-a55b:free) route to OpenRouter
            provider = "openrouter"
            model_name = model_str
        elif ":" in model_str:
            provider, model_name = model_str.split(":", 1)
        else:
            provider = "google_genai"
            model_name = model_str

        log_msg = f"🤖 [MODEL PROVIDER] Initializing LLM | Provider: '{provider}' | Model: '{model_name}' | Temp: {settings.TEMPERATURE}"
        logger.info(log_msg)
        print(f"\n{log_msg}")

        # Propagate API keys to env variables
        gemini_key = ModelProvider._resolve_gemini_api_key()
        if gemini_key:
            os.environ["GEMINI_API_KEY"] = gemini_key
            os.environ["GOOGLE_API_KEY"] = gemini_key

        openrouter_key = _clean_secret(settings.OPENROUTER_API_KEY) or _clean_secret(
            os.environ.get("OPENROUTER_API_KEY")
        )
        if openrouter_key:
            os.environ["OPENROUTER_API_KEY"] = openrouter_key

        openai_key = _clean_secret(settings.OPENAI_API_KEY) or _clean_secret(
            os.environ.get("OPENAI_API_KEY")
        )
        if openai_key:
            os.environ["OPENAI_API_KEY"] = openai_key

        # LangSmith Observability
        langsmith_key = settings.LANGSMITH_API_KEY or settings.LANGCHAIN_API_KEY
        if langsmith_key:
            project_name = settings.LANGSMITH_PROJECT or settings.LANGCHAIN_PROJECT or "deep"
            endpoint_url = (
                settings.LANGSMITH_ENDPOINT
                or settings.LANGCHAIN_ENDPOINT
                or "https://api.smith.langchain.com"
            )
            os.environ["LANGSMITH_TRACING"] = "true"
            os.environ["LANGCHAIN_TRACING_V2"] = "true"
            os.environ["LANGSMITH_API_KEY"] = langsmith_key
            os.environ["LANGCHAIN_API_KEY"] = langsmith_key
            os.environ["LANGSMITH_PROJECT"] = project_name
            os.environ["LANGCHAIN_PROJECT"] = project_name
            os.environ["LANGSMITH_ENDPOINT"] = endpoint_url
            os.environ["LANGCHAIN_ENDPOINT"] = endpoint_url

        if provider == "google_genai" and not gemini_key:
            raise ValueError(
                "GEMINI_API_KEY (or GOOGLE_API_KEY) is missing. "
                "Please set GEMINI_API_KEY in Backend/.env to use Gemini models."
            )

        # OpenRouter Provider Logic
        if provider.lower() == "openrouter":
            headers = {
                "HTTP-Referer": "https://localhost",
                "X-Title": "Dark Gravity API",
            }
            try:
                from langchain_openrouter import ChatOpenRouter

                return ChatOpenRouter(
                    model=model_name,
                    api_key=openrouter_key,
                    temperature=settings.TEMPERATURE,
                    max_tokens=settings.MAX_TOKENS,
                    default_headers=headers,
                )
            except ImportError:
                from langchain_openai import ChatOpenAI

                return ChatOpenAI(
                    model=model_name,
                    openai_api_key=openrouter_key,
                    openai_api_base="https://openrouter.ai/api/v1",
                    temperature=settings.TEMPERATURE,
                    max_tokens=settings.MAX_TOKENS,
                    default_headers=headers,
                )

        # Base kwargs for init_chat_model (Gemini / OpenAI)
        kwargs = {
            "model": model_name,
            "model_provider": provider,
            "temperature": settings.TEMPERATURE,
        }
        if settings.MAX_TOKENS is not None:
            kwargs["max_tokens"] = settings.MAX_TOKENS

        return init_chat_model(**kwargs)
