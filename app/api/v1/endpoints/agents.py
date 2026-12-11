# app/api/v1/endpoints/agents.py

from typing import List
from fastapi import APIRouter
from app.core.prompt_registry import PromptRegistry
from app.schemas.agent import SubAgentInfo

router = APIRouter()


@router.get("/", response_model=List[SubAgentInfo], summary="List all registered subagents")
def list_subagents():
    """
    Returns a list of all configured subagents, their descriptions, system prompts, and tool mappings.
    """
    subagents_keys = ["researcher", "writer", "reviewer"]
    tools_map = {
        "researcher": ["search"],
        "writer": ["search"],
        "reviewer": ["search"],
    }
    skills_map = {
        "researcher": ["skills/research-skill"],
        "writer": ["skills/writer-skill"],
        "reviewer": ["skills/reviewer-skill"],
    }

    result = []
    for key in subagents_keys:
        meta = PromptRegistry.subagent(key)
        result.append(
            SubAgentInfo(
                name=meta.get("name", key),
                description=meta.get("description", ""),
                system_prompt=meta.get("system_prompt", ""),
                tools=tools_map.get(key, []),
                skills=skills_map.get(key, []),
            )
        )
    return result
