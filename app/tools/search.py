# app/tools/search.py

from langchain.tools import tool
from pydantic import BaseModel, Field
import logging

logger = logging.getLogger(__name__)

_SEARCH_CACHE = {}

# Resilient search import handlers
_HAS_COMMUNITY_DDG = False
_HAS_DIRECT_DDGS = False

try:
    from langchain_community.utilities import DuckDuckGoSearchAPIWrapper
    _HAS_COMMUNITY_DDG = True
except ImportError:
    DuckDuckGoSearchAPIWrapper = None

try:
    from duckduckgo_search import DDGS
    _HAS_DIRECT_DDGS = True
except ImportError:
    DDGS = None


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


def _perform_ddg_search(query: str, max_results: int = 3):
    """Executes DuckDuckGo search using whatever package is available."""
    # 1. Prefer LangChain Community wrapper if available
    if _HAS_COMMUNITY_DDG and DuckDuckGoSearchAPIWrapper is not None:
        wrapper = DuckDuckGoSearchAPIWrapper(max_results=max_results)
        raw = wrapper.results(query, max_results=max_results)
        cleaned = []
        for item in raw:
            snippet = item.get("snippet", "")
            if len(snippet) > 250:
                snippet = snippet[:250] + "..."
            cleaned.append({
                "title": item.get("title", ""),
                "url": item.get("link", ""),
                "snippet": snippet,
            })
        return cleaned

    # 2. Directly use duckduckgo_search DDGS if available
    if _HAS_DIRECT_DDGS and DDGS is not None:
        cleaned = []
        with DDGS() as ddgs:
            raw = list(ddgs.text(query, max_results=max_results))
            for item in raw:
                snippet = item.get("body", "")
                if len(snippet) > 250:
                    snippet = snippet[:250] + "..."
                cleaned.append({
                    "title": item.get("title", ""),
                    "url": item.get("href", ""),
                    "snippet": snippet,
                })
        return cleaned

    # 3. Fallback to Tavily if installed and configured
    try:
        from tavily import TavilyClient
        import os
        api_key = os.getenv("TAVILY_API_KEY", "")
        if api_key:
            client = TavilyClient(api_key=api_key)
            response = client.search(query=query, max_results=max_results)
            cleaned = []
            for item in response.get("results", []):
                snippet = item.get("content", "")
                if len(snippet) > 250:
                    snippet = snippet[:250] + "..."
                cleaned.append({
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "snippet": snippet,
                })
            return cleaned
    except Exception:
        pass

    logger.warning("No search provider available (neither langchain-community, duckduckgo-search, nor Tavily configured).")
    return [{
        "title": "Search Unavailable",
        "url": "",
        "snippet": f"Web search could not be executed because neither 'langchain-community' nor 'duckduckgo-search' is installed in this container.",
    }]


@tool(args_schema=SearchInput)
def search(query: str, max_results: int = 3):
    """
    Searches the internet using DuckDuckGo to find relevant, concise information for the query.
    Useful for gathering up-to-date facts, news, recipes, and trivia without heavy token usage.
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
        cleaned_results = _perform_ddg_search(query, max_results=max_results)
        out = {"query": query, "results": cleaned_results}
        _SEARCH_CACHE[cache_key] = out
        return out
    except Exception as e:
        logger.warning(f"DuckDuckGo search error for query '{query}': {e}")
        err_out = {"query": query, "error": str(e), "results": []}
        _SEARCH_CACHE[cache_key] = err_out
        return err_out


class SearchTool:

    def __init__(self):
        self.search = search

