# app/subagents/coder.py

from deepagents import create_deep_agent
from app.core.model_provider import ModelProvider
from app.tools.coder_tool import CoderTool

coder_tool = CoderTool()

graph = create_deep_agent(
    model=ModelProvider.get_model(),
    tools=[coder_tool.python_interpreter, coder_tool.write_file, coder_tool.read_file],
    system_prompt="You are an expert Python software engineer. Focus on clean, efficient, and well-tested code.",
    skills=["skills/"],
)
