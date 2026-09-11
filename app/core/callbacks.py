# app/core/callbacks.py

import logging
from typing import Any, Dict, List, Optional, Union
from uuid import UUID
import asyncio
import json
from langchain_core.callbacks import BaseCallbackHandler, AsyncCallbackHandler
from langchain_core.messages import BaseMessage
from langchain_core.outputs import LLMResult

logger = logging.getLogger("agent.tracker")


class AgentTrackingHandler(BaseCallbackHandler):
    """
    Callback handler that logs agent actions and tool usage for visibility.
    Outputs clear, readable logs to track the chain of thought and operations.
    """

    def on_agent_action(
        self,
        action: Any,
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        **kwargs: Any,
    ) -> Any:
        """Run on agent action (deciding to use a tool)."""
        tool = action.tool
        tool_input = action.tool_input
        log_msg = f"🚀 [AGENT ACTION] Using tool: '{tool}'"
        if tool_input:
            log_msg += f" with input: {tool_input}"
        logger.info(log_msg)

    def on_tool_start(
        self,
        serialized: Dict[str, Any],
        input_str: str,
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> Any:
        """Run when tool starts running."""
        tool_name = serialized.get("name", "Unknown Tool")
        logger.info(f"🛠️ [TOOL START] Executing '{tool_name}'...")

    def on_tool_end(
        self,
        output: Any,
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        **kwargs: Any,
    ) -> Any:
        """Run when tool ends running."""
        # Truncate output if it's too long for logs
        str_output = str(output)
        if len(str_output) > 200:
            str_output = str_output[:200] + "..."
        logger.info(f"✅ [TOOL END] Finished. Output: {str_output}")

    def on_chain_start(
        self,
        serialized: Dict[str, Any],
        inputs: Dict[str, Any],
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> Any:
        """Run when chain (subagent) starts."""
        name = metadata.get("langgraph_node", "Chain") if metadata else "Chain"
        if name != "Chain":
            logger.info(f"🤖 [NODE START] Active Node: '{name}'")

    def on_llm_start(
        self,
        serialized: Dict[str, Any],
        prompts: List[str],
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        **kwargs: Any,
    ) -> Any:
        """Run when LLM starts running."""
        # Optional: Log if you want to see raw prompts (can be noisy)
        pass

    def on_tool_error(
        self,
        error: Union[Exception, KeyboardInterrupt],
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        **kwargs: Any,
    ) -> Any:
        """Run when tool errors."""
        logger.error(f"❌ [TOOL ERROR] tool failed with error: {error}")


class AsyncAgentTrackingHandler(AsyncCallbackHandler):
    """
    Async callback handler that pushes tracking events to an asyncio.Queue
    to be streamed as SSE events.
    """

    def __init__(self, queue: asyncio.Queue):
        super().__init__()
        self.queue = queue

    async def _push_event(self, event_type: str, data: dict):
        # We push a dict. The stream generator will format it as SSE.
        await self.queue.put({"type": event_type, "data": data})

    async def on_agent_action(
        self,
        action: Any,
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        tags: Optional[List[str]] = None,
        **kwargs: Any,
    ) -> None:
        """Run on agent action (deciding to use a tool)."""
        tool = action.tool
        tool_input = action.tool_input if hasattr(action, "tool_input") else None
        if tool_input is not None:
            str_input = str(tool_input)
            if len(str_input) > 250:
                tool_input = str_input[:250] + "..."
        await self._push_event(
            "thought",
            {
                "action": "agent_action",
                "tool": tool,
                "input": tool_input,
                "message": f"🚀 Deciding to use tool: '{tool}'",
            },
        )

    async def on_tool_start(
        self,
        serialized: Dict[str, Any],
        input_str: str,
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        inputs: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> None:
        """Run when tool starts running."""
        tool_name = serialized.get("name", "Unknown Tool")
        await self._push_event(
            "thought",
            {
                "action": "tool_start",
                "tool": tool_name,
                "message": f"🛠️ Executing '{tool_name}'...",
            },
        )

    async def on_tool_end(
        self,
        output: Any,
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        tags: Optional[List[str]] = None,
        **kwargs: Any,
    ) -> None:
        """Run when tool ends running."""
        # 🎯 Detect To-Do updates from the agent
        todos_data = None
        try:
            if hasattr(output, "update") and isinstance(output.update, dict):
                todos_data = output.update.get("todos")
            elif isinstance(output, dict):
                todos_data = output.get("todos")
            # If output is a string representation of Command(update={'todos': ...})
            elif isinstance(output, str) and "'todos':" in output:
                import ast

                # Simple heuristic extraction if stringified
                start = output.find("'todos':") + 8
                # Fallback handled via try/except
        except Exception:
            pass

        if todos_data is not None and isinstance(todos_data, list):
            await self._push_event("todos", {"todos": todos_data})

        str_output = str(output)
        if len(str_output) > 200:
            str_output = str_output[:200] + "..."

        await self._push_event(
            "thought",
            {
                "action": "tool_end",
                "message": f"Finished tool execution. Output: {str_output}",
            },
        )

    async def on_tool_error(
        self,
        error: Union[Exception, KeyboardInterrupt],
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        tags: Optional[List[str]] = None,
        **kwargs: Any,
    ) -> None:
        """Run when tool errors."""
        await self._push_event(
            "thought",
            {"action": "tool_error", "message": f"❌ Tool failed: {str(error)}"},
        )

    async def on_chain_start(
        self,
        serialized: Dict[str, Any],
        inputs: Dict[str, Any],
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> None:
        """Run when chain (subagent) starts."""
        name = metadata.get("langgraph_node", "Chain") if metadata else "Chain"

        # Filter out noisy internal framework nodes
        ignore_nodes = {
            "model",
            "tools",
            "__start__",
            "SkillsMiddleware.before_agent",
            "PatchToolCallsMiddleware.before_agent",
            "TodoListMiddleware.after_model",
        }

        if name not in ignore_nodes and name != "Chain":
            await self._push_event(
                "thought",
                {
                    "action": "chain_start",
                    "node": name,
                    "message": f"🤖 Active Node: '{name}'",
                },
            )
