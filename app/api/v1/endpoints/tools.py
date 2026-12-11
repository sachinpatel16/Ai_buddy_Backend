# app/api/v1/endpoints/tools.py

from typing import List
from fastapi import APIRouter
from app.schemas.agent import ToolInfo

router = APIRouter()


@router.get("/", response_model=List[ToolInfo], summary="List all available agent tools")
def list_tools():
    """
    Returns the catalog of tools available to the master orchestrator and subagents.
    """
    tools = [
        ToolInfo(
            name="search",
            description="Searches the web via Tavily API for up-to-date information, news, and external sources.",
            parameters={"query": "str"},
        ),
    ]
    return tools
