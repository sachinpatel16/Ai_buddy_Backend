# app/api/v1/endpoints/health.py

from fastapi import APIRouter
from app.core.config import settings
from app.schemas.common import HealthResponse

router = APIRouter()


@router.get("/", response_model=HealthResponse, summary="Server and agent health check")
def health_check():
    """
    Returns server operational status, application name, and active LLM configuration.
    """
    return HealthResponse(
        status="ok",
        app_name=settings.APP_NAME,
        default_model=settings.DEFAULT_MODEL,
        langsmith_tracing=bool(settings.LANGSMITH_TRACING),
        details={
            "debug": settings.DEBUG,
            "agent_timeout": settings.AGENT_TIMEOUT,
            "recursion_limit": settings.RECURSION_LIMIT,
            "long_term_memory": settings.ENABLE_LONG_TERM_MEMORY,
        },
    )
