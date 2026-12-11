# app/schemas/common.py
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = Field(default="ok", description="Server health status.")
    app_name: str = Field(..., description="Name of the application.")
    default_model: str = Field(..., description="Default model string configured.")
    langsmith_tracing: bool = Field(default=False, description="Whether LangSmith observability is enabled.")
    details: Optional[Dict[str, Any]] = Field(default=None, description="Additional server metrics and runtime details.")


class ErrorResponse(BaseModel):
    error: str = Field(..., description="Error message or error code.")
    detail: Optional[str] = Field(default=None, description="Detailed explanation of the error.")
