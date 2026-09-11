# app/subagents/analyst.py

from deepagents import create_deep_agent
from app.core.model_provider import ModelProvider
from app.tools.analyst_tool import AnalystTool

analyst_tool = AnalystTool()

graph = create_deep_agent(
    model=ModelProvider.get_model(),
    tools=[analyst_tool.data_summary],
    system_prompt="You are an expert data analyst. Process and summarize data securely. Look for anomalies and correlations.",
    skills=["skills/"],
)
