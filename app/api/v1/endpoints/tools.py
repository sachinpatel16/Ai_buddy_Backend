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
            description="Searches the live web using Tavily AI Search (with DuckDuckGo fallback) for up-to-date news, stock info, and facts.",
            parameters={"query": "str", "max_results": "int"},
        ),
        ToolInfo(
            name="fetch_webpage",
            description="Reads full webpage text from a URL when search snippets need deeper details.",
            parameters={"url": "str"},
        ),
        ToolInfo(
            name="get_current_datetime",
            description="Returns the exact live current date, day of week, and time in IST/UTC.",
            parameters={"timezone_name": "str"},
        ),
    ]
    return tools
