# app/schemas/agent.py
from typing import List, Optional
from pydantic import BaseModel, Field


class SubAgentInfo(BaseModel):
    name: str = Field(..., description="Unique name/identifier of the subagent.")
    description: str = Field(..., description="Role and persona description of the subagent.")
    system_prompt: str = Field(..., description="System instructions configured for this subagent.")
    tools: List[str] = Field(default_factory=list, description="Tool names attached to this subagent.")
    skills: List[str] = Field(default_factory=list, description="Skills attached to this subagent.")


class ToolInfo(BaseModel):
    name: str = Field(..., description="Name of the tool.")
    description: str = Field(..., description="Description of the tool purpose and functionality.")
    parameters: Optional[dict] = Field(default=None, description="Input parameters schema for the tool.")
