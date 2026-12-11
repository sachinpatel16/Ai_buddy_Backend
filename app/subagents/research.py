# app/subagents/research.py

from deepagents import create_deep_agent
from app.core.model_provider import ModelProvider
from app.tools.search import SearchTool

search_tool = SearchTool()

graph = create_deep_agent(
    model=ModelProvider.get_model(),
    tools=search_tool.all_tools,
    system_prompt="You are an expert research analyst. Use `search`, `fetch_webpage`, and `get_current_datetime` to gather accurate facts, read sources, and synthesize clear answers with citations.",
    skills=["skills/"],
)
