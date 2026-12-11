# app/tools/search.py

from datetime import datetime, timezone
from html.parser import HTMLParser
import logging
import os
import re
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

from langchain.tools import tool
from pydantic import BaseModel, Field

from app.core.config import settings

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
    from ddgs import DDGS
    _HAS_DIRECT_DDGS = True
except ImportError:
    try:
        from duckduckgo_search import DDGS
        _HAS_DIRECT_DDGS = True
    except ImportError:
        DDGS = None


class _HTMLTextExtractor(HTMLParser):
    """Lightweight stdlib HTML-to-text extractor that ignores scripts/styles."""

    _SKIP_TAGS = {"script", "style", "noscript", "svg", "head"}

    def __init__(self):
        super().__init__()
        self._skip_depth = 0
        self._chunks: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() in self._SKIP_TAGS:
            self._skip_depth += 1

    def handle_endtag(self, tag):
        if tag.lower() in self._SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data):
        if self._skip_depth == 0:
            stripped = data.strip()
            if stripped:
                self._chunks.append(stripped)

    def get_text(self) -> str:
        raw = " ".join(self._chunks)
        return re.sub(r"\s+", " ", raw).strip()


def _get_tavily_key() -> str:
    key = (os.getenv("TAVILY_API_KEY") or settings.TAVILY_API_KEY or "").strip()
    if key == "your_tavily_api_key_here":
        return ""
    return key


def _truncate_text(text: str, limit: int = 1200) -> str:
    text = (text or "").strip()
    if len(text) > limit:
        return text[:limit] + "..."
    return text


def _clean_url(url: str) -> str:
    url = (url or "").strip()
    if url.startswith("//"):
        url = "https:" + url
    if "duckduckgo.com/l/?" in url:
        parsed = urllib.parse.urlparse(url)
        qs = urllib.parse.parse_qs(parsed.query)
        if "uddg" in qs and qs["uddg"]:
            return qs["uddg"][0]
    return url


def _perform_web_search(query: str, max_results: int = 5) -> dict:
    """Executes AI-grade web search: Tavily primary, with DDG fallbacks."""
    errors = []

    # 1. Primary: Tavily Search (AI-optimized snippets, clean URLs, direct answer)
    api_key = _get_tavily_key()
    if api_key:
        try:
            from tavily import TavilyClient

            client = TavilyClient(api_key=api_key)
            response = client.search(
                query=query,
                max_results=max_results,
                search_depth="advanced",
                include_answer=True,
            )
            raw_results = response.get("results", [])
            cleaned = [
                {
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "snippet": _truncate_text(item.get("content", ""), limit=1200),
                }
                for item in raw_results
            ]
            if cleaned or response.get("answer"):
                out = {"query": query, "provider": "tavily", "results": cleaned}
                if response.get("answer"):
                    out["answer"] = response["answer"]
                return out
        except Exception as e:
            errors.append(f"Tavily: {e}")
            logger.warning(f"Tavily search failed, falling back to DDG: {e}")

    # 2. Fallback: Direct ddgs / duckduckgo_search client
    if _HAS_DIRECT_DDGS and DDGS is not None:
        try:
            with DDGS() as ddgs:
                raw = list(ddgs.text(query, max_results=max_results))
            if raw:
                cleaned = [
                    {
                        "title": item.get("title", ""),
                        "url": _clean_url(item.get("href", "")),
                        "snippet": _truncate_text(item.get("body", ""), limit=800),
                    }
                    for item in raw
                ]
                return {"query": query, "provider": "duckduckgo", "results": cleaned}
        except Exception as e:
            errors.append(f"DDGS: {e}")
            logger.warning(f"Direct DDGS search failed, trying LangChain wrapper: {e}")

    # 3. Fallback: LangChain Community wrapper
    if _HAS_COMMUNITY_DDG and DuckDuckGoSearchAPIWrapper is not None:
        try:
            wrapper = DuckDuckGoSearchAPIWrapper(max_results=max_results)
            raw = wrapper.results(query, max_results=max_results)
            if raw:
                cleaned = [
                    {
                        "title": item.get("title", ""),
                        "url": _clean_url(item.get("link", "")),
                        "snippet": _truncate_text(item.get("snippet", ""), limit=800),
                    }
                    for item in raw
                ]
                return {"query": query, "provider": "duckduckgo", "results": cleaned}
        except Exception as e:
            errors.append(f"DuckDuckGoSearchAPIWrapper: {e}")
            logger.warning(f"DuckDuckGoSearchAPIWrapper failed: {e}")

    error_detail = "; ".join(errors) if errors else "No search provider available."
    raise RuntimeError(f"All web search providers failed ({error_detail})")


class SearchInput(BaseModel):
    query: str = Field(
        ...,
        description="Specific web search query for up-to-date facts, news, stock prices, documentation, or current events.",
    )
    max_results: int = Field(
        default=5,
        description="Maximum number of search results to return (default 5, max 8).",
        ge=1,
        le=8,
    )


class FetchWebpageInput(BaseModel):
    url: str = Field(
        ...,
        description="Full http/https URL to read detailed page content from (e.g. from search results).",
    )


class DateTimeInput(BaseModel):
    timezone_name: str = Field(
        default="Asia/Kolkata",
        description="IANA timezone name (e.g., 'Asia/Kolkata' for IST, 'UTC', 'America/New_York').",
    )


@tool(args_schema=SearchInput)
def search(query: str, max_results: int = 5):
    """
    Searches the live web (Tavily AI Search with DuckDuckGo fallback) for up-to-date facts,
    news, stock market data, documentation, and real-world answers with source URLs.
    If snippets are not detailed enough, follow up with `fetch_webpage` on the best URL.
    """
    cache_key = f"search:{query.strip().lower()}:{max_results}"
    if cache_key in _SEARCH_CACHE:
        prev_result = _SEARCH_CACHE[cache_key]
        return {
            "query": query,
            "warning": "⚠️ [LOOP GUARD] You already ran this exact query. Refine your query with more specific keywords or call `fetch_webpage` on a result URL.",
            "results": prev_result.get("results", []) if isinstance(prev_result, dict) else [],
        }

    try:
        out = _perform_web_search(query, max_results=max_results)
        if out.get("results") or out.get("answer"):
            _SEARCH_CACHE[cache_key] = out
        return out
    except Exception as e:
        logger.warning(f"Web search error for query '{query}': {e}")
        return {"query": query, "error": str(e), "results": []}


@tool(args_schema=FetchWebpageInput)
def fetch_webpage(url: str):
    """
    Opens a webpage URL and extracts its readable text content (up to ~6000 characters).
    Use this after `search` whenever snippets are incomplete or you need full article/data details.
    """
    target_url = _clean_url(url)
    if not target_url.startswith(("http://", "https://")):
        return {"url": url, "error": "Invalid URL. Must start with http:// or https://."}

    # 1. Try Tavily Extract API first when configured
    api_key = _get_tavily_key()
    if api_key:
        try:
            from tavily import TavilyClient

            client = TavilyClient(api_key=api_key)
            if hasattr(client, "extract"):
                extracted = client.extract(urls=[target_url])
                items = extracted.get("results", []) if isinstance(extracted, dict) else []
                if items and items[0].get("raw_content"):
                    return {
                        "url": target_url,
                        "content": _truncate_text(items[0]["raw_content"], limit=6000),
                    }
        except Exception as e:
            logger.debug(f"Tavily extract fallback to HTTP for '{target_url}': {e}")

    # 2. Direct HTTP fetch + HTML text extraction
    try:
        req = urllib.request.Request(
            target_url,
            headers={
                "User-Agent": "Mozilla/5.0 (compatible; AIBuddyBot/1.0)",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            },
        )
        with urllib.request.urlopen(req, timeout=12) as resp:
            raw_bytes = resp.read(512_000)
            charset = resp.headers.get_content_charset() or "utf-8"
            html_text = raw_bytes.decode(charset, errors="ignore")

        parser = _HTMLTextExtractor()
        parser.feed(html_text)
        extracted_text = parser.get_text()
        if not extracted_text:
            return {"url": target_url, "error": "Page returned no readable text."}
        return {"url": target_url, "content": _truncate_text(extracted_text, limit=6000)}
    except Exception as e:
        logger.warning(f"Webpage fetch error for '{target_url}': {e}")
        return {"url": target_url, "error": str(e)}


@tool(args_schema=DateTimeInput)
def get_current_datetime(timezone_name: str = "Asia/Kolkata"):
    """
    Returns the exact live current date, day of week, and time in the requested timezone (default: IST / Asia/Kolkata) and UTC.
    Always use this for questions about the current date, day, or time.
    """
    try:
        tz = ZoneInfo(timezone_name)
    except Exception:
        tz = ZoneInfo("Asia/Kolkata")
        timezone_name = "Asia/Kolkata"

    now_utc = datetime.now(timezone.utc)
    now_local = now_utc.astimezone(tz)
    return {
        "timezone": timezone_name,
        "date": now_local.strftime("%Y-%m-%d"),
        "day": now_local.strftime("%A"),
        "time_24h": now_local.strftime("%H:%M:%S"),
        "time_12h": now_local.strftime("%I:%M %p"),
        "iso": now_local.isoformat(),
        "utc": now_utc.strftime("%Y-%m-%d %H:%M:%S UTC"),
    }


class SearchTool:

    def __init__(self):
        self.search = search
        self.fetch_webpage = fetch_webpage
        self.get_current_datetime = get_current_datetime
        self.all_tools = [search, fetch_webpage, get_current_datetime]
