# app/core/model_provider.py

import os
import logging
from langchain.chat_models import init_chat_model
from app.core.config import settings
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

class ModelProvider:
    """
    Factory class to instantiate and provide the correct LLM
    based on the application configuration.
    Supports OpenRouter, Ollama, OpenAI, Gemini, etc.
    """

    @staticmethod
    def get_model(model_id: str = None):
        """
        Returns a configured LangChain ChatModel.
        :param model_id: Optional string in format 'provider:model_name' or 'provider/model_name'.
                         Falls back to settings.DEFAULT_MODEL
        """
        if model_id is None or not str(model_id).strip():
            model_id = settings.DEFAULT_MODEL

        # Determine provider & model_name
        model_str = str(model_id).strip()
        if model_str.lower().startswith("openrouter:"):
            provider = "openrouter"
            model_name = model_str[len("openrouter:"):]
        elif model_str.lower().startswith("ollama:"):
            provider = "ollama"
            model_name = model_str[len("ollama:"):]
        elif model_str.lower().startswith("openai:"):
            provider = "openai"
            model_name = model_str[len("openai:"):]
        elif model_str.lower().startswith("gemini:"):
            provider = "google_genai"
            model_name = model_str[len("gemini:"):]
        elif model_str.lower() in ["auto", "openrouter/auto"]:
            provider = "openrouter"
            model_name = "auto"
        elif "/" in model_str:
            # Models with slashes (e.g. nvidia/nemotron-3-ultra-550b-a55b:free) default to openrouter
            provider = "openrouter"
            model_name = model_str
        elif ":" in model_str:
            provider, model_name = model_str.split(":", 1)
        else:
            provider = "ollama"
            model_name = model_str

        log_msg = f"🤖 [MODEL PROVIDER] Initializing LLM | Provider: '{provider}' | Model: '{model_name}' | Temp: {settings.TEMPERATURE}"
        logger.info(log_msg)
        print(f"\n{log_msg}")

        # Propagate API keys to env variables
        openrouter_key = settings.OPENROUTER_API_KEY or os.environ.get("OPENROUTER_API_KEY")
        if openrouter_key:
            os.environ["OPENROUTER_API_KEY"] = openrouter_key

        if settings.OPENAI_API_KEY:
            os.environ["OPENAI_API_KEY"] = settings.OPENAI_API_KEY
        if settings.GEMINI_API_KEY:
            os.environ["GOOGLE_API_KEY"] = settings.GEMINI_API_KEY

        # LangSmith Observability
        langsmith_key = settings.LANGSMITH_API_KEY or settings.LANGCHAIN_API_KEY
        if langsmith_key:
            project_name = settings.LANGSMITH_PROJECT or settings.LANGCHAIN_PROJECT or "deep"
            endpoint_url = settings.LANGSMITH_ENDPOINT or settings.LANGCHAIN_ENDPOINT or "https://api.smith.langchain.com"
            os.environ["LANGSMITH_TRACING"] = "true"
            os.environ["LANGCHAIN_TRACING_V2"] = "true"
            os.environ["LANGSMITH_API_KEY"] = langsmith_key
            os.environ["LANGCHAIN_API_KEY"] = langsmith_key
            os.environ["LANGSMITH_PROJECT"] = project_name
            os.environ["LANGCHAIN_PROJECT"] = project_name
            os.environ["LANGSMITH_ENDPOINT"] = endpoint_url
            os.environ["LANGCHAIN_ENDPOINT"] = endpoint_url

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

        # Normalize Gemini provider naming
        if provider == "gemini":
            provider = "google_genai"

        # Base kwargs for init_chat_model
        kwargs = {
            "model": model_name,
            "model_provider": provider,
            "temperature": settings.TEMPERATURE,
            "max_tokens": settings.MAX_TOKENS,
        }

        # Handle specific provider edge-cases
        if provider == "ollama":
            kwargs["base_url"] = settings.OLLAMA_BASE_URL

        # LangChain's native initialization
        return init_chat_model(**kwargs)

