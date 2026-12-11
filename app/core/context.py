# app/core/context.py

from app.core.prompt_registry import PromptRegistry


class ContextBuilder:
    def __init__(self):
        pass

    def build(self, query: str = "", async_enabled: bool = True) -> str:
        base_prompt = PromptRegistry.main_prompt()
        tool_synthesis_rule = (
            "\n\nTOOL EXECUTION & SYNTHESIS DIRECTIVE:\n"
            "- When an online search or tool is needed, call the tool directly. Do NOT output internal thoughts like 'We need to search for...'.\n"
            "- Once the tool returns results, synthesize the factual information into a warm, natural, and conversational response for the user (English or WhatsApp-style Hinglish). Never output robotic lists or formal reports unless requested.\n"
            "- NEVER finish a turn with an empty response or generic completion message. Always provide the actual answer!"
        )
        if query and query.strip():
            return f"{base_prompt}{tool_synthesis_rule}\n\nCURRENT USER QUERY:\n{query.strip()}"
        return f"{base_prompt}{tool_synthesis_rule}"

