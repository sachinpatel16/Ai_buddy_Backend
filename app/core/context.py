# app/core/context.py

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from app.core.prompt_registry import PromptRegistry


def get_live_time_banner() -> str:
    """Returns a concise live date/time banner so the LLM always knows today's real date."""
    now_utc = datetime.now(timezone.utc)
    now_ist = now_utc.astimezone(ZoneInfo("Asia/Kolkata"))
    return (
        f"[CURRENT LIVE DATE & TIME]: "
        f"{now_ist.strftime('%A, %d %B %Y, %I:%M %p IST')} "
        f"({now_utc.strftime('%Y-%m-%d %H:%M UTC')})"
    )


class ContextBuilder:
    def __init__(self):
        pass

    def build(self, query: str = "", async_enabled: bool = True) -> str:
        base_prompt = PromptRegistry.main_prompt()
        time_banner = get_live_time_banner()
        tool_synthesis_rule = (
            "\n\nAGENTIC RESEARCH & SYNTHESIS DIRECTIVE:\n"
            "- For questions about today's date, time, or day, call `get_current_datetime` or use the live date/time banner directly.\n"
            "- For live facts, stock prices, market updates, news, or anything uncertain, call `search` directly with specific, well-formed queries (include relevant entity names, tickers, or current month/year).\n"
            "- If initial search snippets are incomplete, refine your query and run another `search`, or call `fetch_webpage` on the most relevant URL to read the actual page before answering.\n"
            "- NEVER output internal thoughts like 'Let me search for...' as final text, and NEVER fabricate live prices, dates, or stats.\n"
            "- Synthesize retrieved facts into a clear, accurate, helpful answer in the user's language (English or casual Hinglish). For informational/research questions, give thorough details and include clickable markdown source links (`[Source](url)`) when citing web results.\n"
            "- NEVER finish a turn with an empty response or generic completion message."
        )
        if query and query.strip():
            return f"{base_prompt}\n\n{time_banner}{tool_synthesis_rule}\n\nCURRENT USER QUERY:\n{query.strip()}"
        return f"{base_prompt}\n\n{time_banner}{tool_synthesis_rule}"
