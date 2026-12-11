from pathlib import Path
from typing import Any, Dict

import yaml


class PromptRegistry:
    """Compatibility registry for prompt metadata and prompt text."""

    _defaults: Dict[str, Any] = {
        "main_prompt": (
            "You are Sage, a warm, thoughtful, emotionally intelligent, and perceptive AI Buddy and personal friend."
        ),
        "subagents": {
            "researcher": {
                "name": "researcher",
                "description": "Deep web research and synthesis.",
                "system_prompt": "You are an expert research analyst.",
            },
        },
    }
    _cache: Dict[str, Any] | None = None

    @classmethod
    def _load(cls) -> Dict[str, Any]:
        prompts_path = Path(__file__).with_name("prompts.yaml")
        if prompts_path.exists():
            try:
                data = yaml.safe_load(prompts_path.read_text(encoding="utf-8")) or {}
                if isinstance(data, dict):
                    cls._cache = data
                    return cls._cache
            except Exception:
                pass

        cls._cache = cls._defaults
        return cls._cache

    @classmethod
    def reload(cls) -> None:
        """Force reloads prompt registry from prompts.yaml."""
        cls._cache = None
        cls._load()

    @classmethod
    def main_prompt(cls) -> str:
        data = cls._load()
        return data.get("main_prompt", cls._defaults["main_prompt"])

    @classmethod
    def subagent(cls, key: str) -> Dict[str, str]:
        data = cls._load()
        subagents = data.get("subagents", {})
        if isinstance(subagents, dict) and key in subagents:
            value = subagents[key]
            if isinstance(value, dict):
                return value
        return cls._defaults["subagents"].get(key, {})

    @classmethod
    def subagent_prompt(cls, key: str) -> str:
        return cls.subagent(key).get("system_prompt", "")

    @classmethod
    def summarizer_prompt(cls) -> str:
        data = cls._load()
        summarizer = data.get("summarizer", {})
        if isinstance(summarizer, dict) and "system_prompt" in summarizer:
            return summarizer["system_prompt"]
        return "You are a conversation summarizer. Summarize key facts concisely."

    @classmethod
    def guardrail_warning(cls, key: str = "input_safety_warning") -> str:
        data = cls._load()
        guardrails = data.get("guardrails", {})
        if isinstance(guardrails, dict) and key in guardrails:
            return guardrails[key]
        return "⚠️ Safety guardrail triggered."
