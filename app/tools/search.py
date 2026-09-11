# app/tools/search.py

from tavily import TavilyClient
from app.core.config import settings
from langchain.tools import tool

from pydantic import BaseModel, Field

_SEARCH_CACHE = {}


class SearchInput(BaseModel):
    query: str = Field(
        ...,
        description="The search query text to look up up-to-date facts, current events, or web information online.",
    )
    max_results: int = Field(
        default=3,
        description="Maximum number of search results to return (default 3, max 5).",
        ge=1,
        le=5,
    )


@tool(args_schema=SearchInput)
def search(query: str, max_results: int = 3):
    """
    Searches the internet to find relevant information for the provided query.
    Useful for gathering up-to-date facts, research, and current events.
    """
    cache_key = f"search:{query.strip().lower()}"
    if cache_key in _SEARCH_CACHE:
        prev_result = _SEARCH_CACHE[cache_key]
        return {
            "query": query,
            "warning": "⚠️ [LOOP GUARD] You have already executed this exact search query. DO NOT call search again. Use previous results to write your final answer.",
            "results": prev_result.get("results", []) if isinstance(prev_result, dict) else []
        }

    try:
        client = TavilyClient(api_key=settings.TAVILY_API_KEY)
        res = client.search(query=query, max_results=max_results)
        results = res.get("results", [])
        cleaned_results = []
        for item in results:
            content = item.get("content", "")
            if len(content) > 500:
                content = content[:500] + "..."
            cleaned_results.append({
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "snippet": content
            })
        out = {"query": query, "results": cleaned_results}
        _SEARCH_CACHE[cache_key] = out
        return out
    except Exception as e:
        err_out = {"query": query, "error": str(e), "results": []}
        _SEARCH_CACHE[cache_key] = err_out
        return err_out


class SearchTool:

    def __init__(self):
        self.search = search
