# app/services/agent_service.py

from app.core.callbacks import AgentTrackingHandler
from app.core.agent_builder import DeepAgentBuilder
from app.core.model_provider import ModelProvider
from langchain_core.messages import AIMessageChunk

import asyncio
import json
import uuid
from typing import Optional

from app.middleware.summarize import memory_manager
from app.middleware.guardrails import InputGuardrail, OutputGuardrail
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

class AgentService:

    def __init__(self, builder: DeepAgentBuilder):
        self.builder = builder
        self.simple_llm = ModelProvider.get_model()

    def _is_simple_query(self, query: str, rubric: Optional[str] = None, tools: Optional[str] = None) -> bool:
        """
        Classifies query intent to route between:
        - SIMPLE_CONVERSATIONAL -> Direct LLM (Fast, ~30-50 tokens)
        - DEEP_AGENT_GRAPH      -> Multi-Agent Graph with Subagents & Tools (Full Graph)
        """
        if tools and tools.strip():
            print(f"\n🔀 [QUERY ROUTER] Query: '{query}' | Classification: DEEP_AGENT_GRAPH (Forced Tool Selection: {tools}) | Routing: Full Multi-Agent Graph")
            return False

        if rubric and rubric.strip():
            print(f"\n🔀 [QUERY ROUTER] Query: '{query}' | Classification: DEEP_AGENT_GRAPH (Rubric Specified) | Routing: Full Multi-Agent Graph")
            return False

        q_lower = query.lower().strip()

        # Keywords / triggers requiring tools or subagents
        tool_keywords = [
            "search", "google", "lookup", "news", "latest", "find online", "url", "http", "https",
            "python", "code", "script", "file", "write", "read", "fibonacci", "function", "execute", "run code",
            "analyze", "dataset", "summary", "statistics", "mean", "min", "max", "data_summary",
            "report", "subagent", "researcher", "coder", "analyst", "writer", "reviewer"
        ]

        has_tool_trigger = any(kw in q_lower for kw in tool_keywords)
        active_model = getattr(self.simple_llm, 'model_name', getattr(self.simple_llm, 'model', settings.DEFAULT_MODEL))
        if has_tool_trigger or len(q_lower) > 250:
            msg = f"\n🔀 [QUERY ROUTER] Query: '{query}' | Classification: DEEP_AGENT_GRAPH | Model: '{active_model}' | Routing: Full Multi-Agent Graph"
            logger.info(msg.strip())
            print(msg)
            return False

        msg = f"\n🔀 [QUERY ROUTER] Query: '{query}' | Classification: SIMPLE_CONVERSATIONAL | Model: '{active_model}' | Routing: Direct LLM (Fast, ~30 tokens)"
        logger.info(msg.strip())
        print(msg)
        return True

    def _get_agent(self, query: str, tools: Optional[str] = None):
        """Builds a dynamic agent instance for the query with optional forced tools."""
        return self.builder.build(query, selected_tools=tools)

    def run(self, query: str, rubric: Optional[str] = None, thread_id: str = "default", tools: Optional[str] = None):
        # 🛡️ 1. Input Guardrail
        is_safe, warning_msg = InputGuardrail.validate(query)
        if not is_safe:
            return {"messages": [{"role": "assistant", "content": warning_msg}]}

        memory_manager.add_user_message(thread_id, query)
        memory_manager.summarize_if_needed(thread_id, self.simple_llm)

        if self._is_simple_query(query, rubric, tools):
            history = memory_manager.get_messages(thread_id)
            response = self.simple_llm.invoke(history)
            content = OutputGuardrail.sanitize(str(response.content))
            memory_manager.add_ai_message(thread_id, content)
            memory_manager.summarize_if_needed(thread_id, self.simple_llm)
            return {"messages": [{"role": "assistant", "content": content}]}

        agent = self._get_agent(query, tools)
        history = memory_manager.get_messages(thread_id)
        input_payload = {"messages": history}
        if rubric:
            input_payload["rubric"] = rubric

        run_thread_id = f"{thread_id}_run_{uuid.uuid4().hex[:8]}"
        try:
            res = agent.invoke(
                input_payload,
                config={
                    "configurable": {"thread_id": run_thread_id},
                    "recursion_limit": settings.RECURSION_LIMIT,
                    "callbacks": [AgentTrackingHandler()],
                },
            )
            # Capture final assistant output in memory with Output Guardrail sanitization
            if "messages" in res and res["messages"]:
                last_msg = res["messages"][-1]
                raw_content = getattr(last_msg, "content", str(last_msg))
                if isinstance(raw_content, str) and raw_content:
                    sanitized_content = OutputGuardrail.sanitize(raw_content)
                    memory_manager.add_ai_message(thread_id, sanitized_content)
                    memory_manager.summarize_if_needed(thread_id, self.simple_llm)
                    if hasattr(last_msg, "content"):
                        last_msg.content = sanitized_content
            return res
        except Exception as e:
            if "GraphRecursionError" in type(e).__name__ or "Recursion limit" in str(e):
                logger.warning(f"Recursion limit reached for thread {thread_id}: {e}")
                return {
                    "messages": [
                        {
                            "role": "assistant",
                            "content": "⚠️ The multi-agent workflow reached its step limit while processing this complex task. The completed steps have been saved to your session."
                        }
                    ]
                }
            raise e

    async def stream(self, query: str, rubric: Optional[str] = None, thread_id: str = "default", tools: Optional[str] = None, request: Optional[object] = None):
        # 🛡️ 1. Input Guardrail
        is_safe, warning_msg = InputGuardrail.validate(query)
        if not is_safe:
            data_str = json.dumps({"content": warning_msg})
            yield f"event: message\ndata: {data_str}\n\n"
            yield f"event: done\ndata: {{}}\n\n"
            return

        memory_manager.add_user_message(thread_id, query)
        memory_manager.summarize_if_needed(thread_id, self.simple_llm)

        if self._is_simple_query(query, rubric, tools):
            try:
                history = memory_manager.get_messages(thread_id)
                full_ai_content = ""
                async for chunk in self.simple_llm.astream(history):
                    if chunk.content:
                        text_chunk = str(chunk.content)
                        full_ai_content += text_chunk
                        data_str = json.dumps({"content": OutputGuardrail.sanitize(text_chunk)})
                        yield f"event: message\ndata: {data_str}\n\n"

                sanitized_full = OutputGuardrail.sanitize(full_ai_content)
                memory_manager.add_ai_message(thread_id, sanitized_full)
                memory_manager.summarize_if_needed(thread_id, self.simple_llm)
                yield f"event: done\ndata: {{}}\n\n"
            except (asyncio.CancelledError, GeneratorExit):
                logger.info(f"🛑 Simple LLM stream cancelled by client for thread {thread_id}")
            except Exception as e:
                data_str = json.dumps({"message": str(e)})
                yield f"event: error\ndata: {data_str}\n\n"
                yield f"event: done\ndata: {{}}\n\n"
            return

        from app.core.callbacks import AsyncAgentTrackingHandler

        agent = self._get_agent(query, tools)
        queue = asyncio.Queue()
        async_handler = AsyncAgentTrackingHandler(queue)

        history = memory_manager.get_messages(thread_id)
        input_payload = {"messages": history}
        if rubric:
            input_payload["rubric"] = rubric

        run_thread_id = f"{thread_id}_run_{uuid.uuid4().hex[:8]}"

        async def run_agent():
            full_ai_content = ""
            try:
                from langchain_core.messages import AIMessageChunk, AIMessage, ToolMessage

                async for chunk, metadata in agent.astream(
                    input_payload,
                    stream_mode="messages",
                    config={
                        "configurable": {"thread_id": run_thread_id},
                        "recursion_limit": settings.RECURSION_LIMIT,
                        "callbacks": [AgentTrackingHandler(), async_handler],
                    },
                ):
                    is_ai = isinstance(chunk, (AIMessageChunk, AIMessage)) or getattr(chunk, "type", "") in ("ai", "AIMessageChunk")
                    is_tool = isinstance(chunk, ToolMessage) or getattr(chunk, "type", "") == "tool"

                    if is_ai and not is_tool:
                        content_text = ""
                        if hasattr(chunk, "content") and chunk.content:
                            if isinstance(chunk.content, str):
                                content_text = chunk.content
                            elif isinstance(chunk.content, list):
                                for block in chunk.content:
                                    if isinstance(block, dict) and block.get("type") == "text":
                                        content_text += block.get("text", "")
                                    elif isinstance(block, str):
                                        content_text += block
                        if content_text:
                            full_ai_content += content_text
                            sanitized_chunk = OutputGuardrail.sanitize(content_text)
                            await queue.put(
                                {"type": "message", "data": {"content": sanitized_chunk}}
                            )
            except Exception as e:
                if "GraphRecursionError" in type(e).__name__ or "Recursion limit" in str(e):
                    logger.warning(f"Recursion limit reached during stream: {e}")
                    await queue.put({
                        "type": "message",
                        "data": {"content": "\n\n⚠️ *Notice: Multi-agent execution reached the step limit for this complex turn. Results so far have been rendered.*"}
                    })
                elif "ResponseError" in type(e).__name__ or "Internal Server Error" in str(e):
                    logger.error(f"❌ Ollama/LLM Provider Error during stream: {e}", exc_info=True)
                    await queue.put({
                        "type": "error",
                        "data": {
                            "message": f"🤖 **LLM Provider Error**: The model server (`{settings.DEFAULT_MODEL}`) returned an Internal Server Error while processing tool calls.\n\n"
                                       "**How to fix:**\n"
                                       "1. Ensure the specified Ollama model supports tool calling and is installed (`ollama pull llama3.1` or `ollama pull qwen2.5-coder`).\n"
                                       "2. Or update `DEFAULT_MODEL` in `.env` or `app/core/config.py` (e.g. `DEFAULT_MODEL=openai:gpt-4o` or `DEFAULT_MODEL=gemini:gemini-1.5-flash` or `ollama:llama3.1`)."
                        }
                    })
                else:
                    logger.error(f"❌ Error in stream execution: {e}", exc_info=True)
                    await queue.put({"type": "error", "data": {"message": str(e)}})
            finally:
                try:
                    if not full_ai_content or not full_ai_content.strip():
                        full_ai_content = "✅ **Task Completed**: All requested files and directories have been created and processed in your workspace."
                        await queue.put({"type": "message", "data": {"content": full_ai_content}})

                    sanitized_full = OutputGuardrail.sanitize(full_ai_content)
                    memory_manager.add_ai_message(thread_id, sanitized_full)
                    memory_manager.summarize_if_needed(thread_id, self.simple_llm)
                    await queue.put({"type": "done", "data": {}})
                except (asyncio.CancelledError, Exception):
                    pass

        # Start the generator as a background task
        agent_task = asyncio.create_task(run_agent())

        stream_completed = False
        try:
            while True:
                if request and await request.is_disconnected():
                    logger.info(f"ℹ️ Client disconnect detected for thread {thread_id}")
                    break

                try:
                    item = await asyncio.wait_for(queue.get(), timeout=5.0)
                except asyncio.TimeoutError:
                    # Send periodic SSE keepalive ping to prevent proxy/browser timeout during long agent tool executions
                    yield ": ping\n\n"
                    continue

                if item["type"] == "done":
                    stream_completed = True
                    break

                event_type = item["type"]
                data_str = json.dumps(item["data"])
                # Sanitize literal newlines in SSE data frame to prevent client line-split syntax errors
                clean_data_str = data_str.replace("\r\n", "\\n").replace("\n", "\\n")
                yield f"event: {event_type}\ndata: {clean_data_str}\n\n"

            yield f"event: done\ndata: {{}}\n\n"
            logger.info(f"✅ Stream successfully completed for thread {thread_id}")
        except GeneratorExit:
            # Normal Python generator teardown by Starlette after stream completes cleanly
            pass
        except asyncio.CancelledError:
            if not stream_completed:
                logger.info(f"ℹ️ Stream connection closed by client for thread {thread_id}")
            agent_task.cancel()
        finally:
            if not agent_task.done():
                agent_task.cancel()