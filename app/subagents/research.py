# app/subagents/research.py

from deepagents import create_deep_agent
from app.core.model_provider import ModelProvider
from app.tools.search import SearchTool

search_tool = SearchTool()

graph = create_deep_agent(
    model=ModelProvider.get_model(),
    tools=[search_tool.search],
    system_prompt="You are an expert research analyst. Synthesize information from multiple reliable sources securely and effectively.",
    skills=["skills/"],
)
