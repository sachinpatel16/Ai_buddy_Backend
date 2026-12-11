# app/core/config.py

import warnings
warnings.filterwarnings("ignore", message=".*Core Pydantic V1 functionality isn't compatible with Python 3.14.*")

from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    """
    Central configuration for the application.
    Reads from .env file and environment variables.
    """

    # ========================
    # 🔐 API KEYS
    # ========================
    OPENAI_API_KEY: str | None = None
    OPENROUTER_API_KEY: str | None = None
    TAVILY_API_KEY: str | None = None
    GEMINI_API_KEY: str | None = None
    GOOGLE_API_KEY: str | None = None

    # ========================
    # 🔍 LANGSMITH OBSERVABILITY
    # ========================
    LANGSMITH_TRACING: bool | None = True
    LANGSMITH_ENDPOINT: str | None = "https://api.smith.langchain.com"
    LANGSMITH_API_KEY: str | None = None
    LANGSMITH_PROJECT: str | None = "deep"
    LANGCHAIN_TRACING_V2: bool = True
    LANGCHAIN_API_KEY: str | None = None
    LANGCHAIN_PROJECT: str = "deep"
    LANGCHAIN_ENDPOINT: str = "https://api.smith.langchain.com"

    # ========================
    # 🤖 MODEL CONFIG (Gemini Primary)
    # ========================
    DEFAULT_MODEL: str = "gemini:gemini-3.5-flash-lite"  # Format: provider:model_name
    # DEFAULT_MODEL: str = "gemini:gemini-2.5-flash"
    # DEFAULT_MODEL: str = "gemini:gemini-2.5-pro"
    # DEFAULT_MODEL: str = "openrouter:auto"
    # DEFAULT_MODEL: str = "openai:gpt-4o"
    TEMPERATURE: float = 0.2
    MAX_TOKENS: int | None = None

    # ========================
    # ⏱️ AGENT CONFIG
    # ========================
    AGENT_TIMEOUT: int = 120
    AGENT_MAX_RETRIES: int = 3
    RECURSION_LIMIT: int = 10000

    # ========================
    # 🧠 MEMORY / BACKEND
    # ========================
    ENABLE_LONG_TERM_MEMORY: bool = False

    # ========================
    # 🌐 APP CONFIG
    # ========================
    APP_NAME: str = "Dark Gravity API"
    DEBUG: bool = True

    # ========================
    # 🗂️ FILE STORAGE
    # ========================
    STORAGE_PATH: str = "./data"

    # ========================
    # 🗄️ DATABASE CONFIG
    # ========================
    REDIS_URL: str | None = None
    DATABASE_URL: str = "sqlite:///./data/app.db"


    # ========================
    # 📝 LOGGING CONFIG
    # ========================
    LOG_LEVEL: str = "INFO"
    LOG_DIR: str = "./logs"
    LOG_MAX_BYTES: int = 10 * 1024 * 1024  # 10MB
    LOG_BACKUP_COUNT: int = 5

    # ========================
    # ⚙️ Pydantic Config
    # ========================
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


# ✅ Singleton config (important for performance)
@lru_cache
def get_settings() -> Settings:
    return Settings()


# ✅ Easy import
settings = get_settings()