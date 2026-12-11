# app/middleware/summarize.py

import logging
from typing import Dict, List
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage

logger = logging.getLogger(__name__)


class ThreadMemoryManager:
    """
    Manages per-thread conversation history with automatic Summarize Middleware integration.
    Preserves context (e.g., user name, preferences) while keeping token usage minimal.
    """

    def __init__(self):
        self._memories: Dict[str, List[BaseMessage]] = {}

    def get_messages(self, thread_id: str) -> List[BaseMessage]:
        if thread_id not in self._memories:
            self._memories[thread_id] = []
        return self._memories[thread_id]

    def add_user_message(self, thread_id: str, content: str) -> None:
        messages = self.get_messages(thread_id)
        messages.append(HumanMessage(content=content))

    def add_ai_message(self, thread_id: str, content: str) -> None:
        messages = self.get_messages(thread_id)
        messages.append(AIMessage(content=content))

    def summarize_if_needed(self, thread_id: str, model, max_messages: int = 6) -> None:
        """
        Summarize Middleware: If conversation history exceeds max_messages,
        summarizes older turns into a concise SystemMessage to save tokens.
        """
        messages = self.get_messages(thread_id)
        if len(messages) <= max_messages:
            return

        # Separate older messages from recent 3 messages
        older_messages = messages[:-3]
        recent_messages = messages[-3:]

        from app.core.model_provider import extract_message_text

        # Extract text to summarize
        conversation_text = ""
        for msg in older_messages:
            msg_text = extract_message_text(msg.content)
            role = "User" if isinstance(msg, HumanMessage) else "Assistant"
            if isinstance(msg, SystemMessage):
                conversation_text += f"Prior Context: {msg_text}\n"
            else:
                conversation_text += f"{role}: {msg_text}\n"

        from app.core.prompt_registry import PromptRegistry

        summary_prompt = [
            SystemMessage(content=PromptRegistry.summarizer_prompt()),
            HumanMessage(content=f"Summarize this conversation:\n{conversation_text}"),
        ]

        try:
            res = model.invoke(summary_prompt)
            summary_text = extract_message_text(res.content).strip()

            new_history = [
                SystemMessage(
                    content=f"Summary of prior conversation:\n{summary_text}"
                )
            ] + recent_messages

            self._memories[thread_id] = new_history
            print(
                f"\n🧠 [SUMMARIZE MIDDLEWARE] Compressed thread '{thread_id}' memory ({len(messages)} -> {len(new_history)} messages).\n   Summary: {summary_text}"
            )
        except Exception as e:
            logger.error(f"Failed to summarize conversation for thread {thread_id}: {e}")


# Singleton instance for memory management
memory_manager = ThreadMemoryManager()
