# app/core/context.py

from app.core.prompt_registry import PromptRegistry


class ContextBuilder:
    def __init__(self):
        pass

    def build(self, query: str = "", async_enabled: bool = True) -> str:
        base_prompt = PromptRegistry.main_prompt()
        if query and query.strip():
            return f"{base_prompt}\n\nCURRENT USER QUERY:\n{query.strip()}"
        return base_prompt
