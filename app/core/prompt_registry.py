from pathlib import Path
from typing import Any, Dict

import yaml


class PromptRegistry:
    """Compatibility registry for prompt metadata and prompt text."""

    _defaults: Dict[str, Any] = {
        "main_prompt": (
            "You are a senior AI orchestrator designed for complex multi-modal problem solving."
        ),
        "subagents": {
            "researcher": {
                "name": "researcher",
                "description": "Deep web research and synthesis.",
                "system_prompt": "You are an expert research analyst.",
            },
            "coder": {
                "name": "coder",
                "description": "Expert in Python code generation and file management.",
                "system_prompt": "You are an expert Python software engineer.",
            },
            "analyst": {
                "name": "analyst",
                "description": "Data processing, trend extraction, and statistical reporting.",
                "system_prompt": "You are an expert data analyst focused on extracting trends and themes.",
            },
            "writer": {
                "name": "writer",
                "description": "Drafts structured, engaging content inline from a research + trends brief. Does not write files.",
                "system_prompt": (
                    "You are an expert content writer. Turn the research + trends brief you receive into a "
                    "well-structured, engaging piece in Markdown. Return the drafted content DIRECTLY in your "
                    "response. Do NOT write to files or call any file-I/O tool."
                ),
            },
            "reviewer": {
                "name": "reviewer",
                "description": "Reviews and polishes drafted content, returning final ship-ready Markdown inline. Does not write files.",
                "system_prompt": (
                    "You are a senior editor. Review the draft and return a response with exactly two sections: "
                    "'## Review Notes' (3-6 bullets of concrete improvements) and '## Final Content' (the full "
                    "polished piece in Markdown). Do NOT write to files or call any file-I/O tool."
                ),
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
