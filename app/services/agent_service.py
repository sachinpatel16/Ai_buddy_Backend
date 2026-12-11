# app/services/agent_service.py

from app.core.callbacks import AgentTrackingHandler
from app.core.agent_builder import DeepAgentBuilder
from app.core.model_provider import ModelProvider, extract_message_text
from langchain_core.messages import AIMessageChunk, SystemMessage

import asyncio
import json
import uuid
import threading
from typing import Optional, Any, Dict, List

from app.middleware.summarize import memory_manager
from app.middleware.guardrails import InputGuardrail, OutputGuardrail
from app.core.config import settings
from app.core.context import get_live_time_banner
from app.core.prompt_registry import PromptRegistry
from app.services.memory_service import memory_service
import logging

logger = logging.getLogger(__name__)

def _persist_message(
    thread_id: str,
    role: str,
    content: str,
    conversation_id: Optional[str] = None,
    thoughts: Optional[List[Dict[str, Any]]] = None,
    todos: Optional[List[Dict[str, Any]]] = None,
    rubric: Optional[str] = None,
    selected_tools: Optional[str] = None,
):
    """Safely saves conversation turns to the SQLite database without blocking execution."""
    try:
        from app.db.session import SessionLocal
        from app.services.session_service import session_service
        with SessionLocal() as db:
            session_service.record_message(
                db=db,
                thread_id=thread_id,
                role=role,
                content=content,
                conversation_id=conversation_id,
                thoughts=thoughts,
                todos=todos,
                rubric=rubric,
                selected_tools=selected_tools,
            )
    except Exception as e:
        logger.warning(f"Could not persist {role} message to SQLite: {e}")


class AgentService:

    def __init__(self, builder: DeepAgentBuilder):
        self.builder = builder
        self.simple_llm = ModelProvider.get_model()

    def _is_simple_query(self, query: str, rubric: Optional[str] = None, tools: Optional[str] = None) -> bool:
        """
        Classifies query intent into two routing paths:
        1. FORCED ACTIVE: User manually selected tools/agents from UI.
        2. AUTOMATIC DETECTION: Detects if search, live info, movies, news, weather, or file operations are needed.
        Otherwise routes to SIMPLE_CONVERSATIONAL for fast direct LLM dialogue.
        """
        # 1. WAY 1: Forcefully active tool / agent
        if tools and tools.strip():
            msg = f"\n🔀 [QUERY ROUTER] Query: '{query}' | Mode: FORCED_TOOL_ACTIVE ({tools}) | Routing: Full Multi-Agent Graph"
            logger.info(msg.strip())
            print(msg)
            return False

        if rubric and rubric.strip():
            return False

        # 2. WAY 2: Automatic detection of tool requirement
        q_lower = query.lower().strip()

        # Comprehensive triggers for search, real-time info, trending, movies, news, weather, files
        search_triggers = [
            # English
            "search", "google", "lookup", "news", "latest", "trending", "trend", "current", "today",
            "weather", "temperature", "forecast", "score", "match", "live", "price", "stock", "share", "rate",
            "nse", "bse", "nifty", "sensex", "ipo", "crypto", "bitcoin", "time", "date", "day",
            "release", "movie", "movies", "cinema", "theater", "theatre", "film", "films", "box office",
            "who is", "who won", "what is", "where is", "when is", "how much", "find", "url", "http", "https",
            "explain", "detail", "verify", "compare",
            # Hindi / Hinglish
            "aaj", "abhi", "taza", "khabar", "samachar", "mausam", "bhav", "dam", "kaun", "kab",
            "kaha", "kahan", "kya chal raha", "kya hua", "bata", "batao", "bata na", "bata de",
            "dhoondo", "dhoondh", "pata karo", "check karo", "konsi", "kon si", "kaunsi", "kaun si",
            "kiska", "kisne", "trending me", "top 10", "list", "tarikh", "samay", "kitne baje", "baat kar raha"
        ]

        all_triggers = search_triggers
        has_tool_trigger = any(kw in q_lower for kw in all_triggers)
        active_model = getattr(self.simple_llm, 'model_name', getattr(self.simple_llm, 'model', settings.DEFAULT_MODEL))

        if has_tool_trigger or len(q_lower) > 250:
            msg = f"\n🔀 [QUERY ROUTER] Query: '{query}' | Mode: AUTO_DETECTED_TOOL_REQUIRED | Model: '{active_model}' | Routing: Full Graph"
            logger.info(msg.strip())
            print(msg)
            return False

        msg = f"\n🔀 [QUERY ROUTER] Query: '{query}' | Mode: SIMPLE_CONVERSATIONAL | Model: '{active_model}' | Routing: Direct LLM (Fast, ~30 tokens)"
        logger.info(msg.strip())
        print(msg)
        return True

    def _get_agent(
        self,
        query: str,
        tools: Optional[str] = None,
        on_rubric_eval: Optional[callable] = None,
    ):
        """Builds a dynamic agent instance for the query with optional forced tools and rubric evaluation callback."""
        return self.builder.build(query, selected_tools=tools, on_rubric_eval=on_rubric_eval)

    def _build_augmented_messages(self, thread_id: str) -> List[Any]:
        """
        Builds the conversation messages augmented with Sage AI Buddy persona
        and long-term memory vault context.
        """
        system_parts = [PromptRegistry.main_prompt(), get_live_time_banner()]
        try:
            from app.db.session import SessionLocal
            with SessionLocal() as db:
                mem_context = memory_service.get_memory_context(db)
            if mem_context:
                system_parts.append(mem_context)
        except Exception as e:
            logger.warning(f"Could not retrieve memory context: {e}")

        full_system_msg = "\n\n".join(system_parts)
        history = memory_manager.get_messages(thread_id)
        return [SystemMessage(content=full_system_msg)] + list(history)

    def _extract_memories_background(self, query: str, response: str) -> None:
        """Triggers asynchronous long-term memory extraction in the background."""
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(memory_service.extract_and_save_memories_async(query, response))
        except RuntimeError:
            threading.Thread(
                target=lambda: asyncio.run(memory_service.extract_and_save_memories_async(query, response)),
                daemon=True,
            ).start()
        except Exception as e:
            logger.warning(f"Could not trigger memory extraction: {e}")

    def run(
        self,
        query: str,
        rubric: Optional[str] = None,
        thread_id: str = "default",
        tools: Optional[str] = None,
        conversation_id: Optional[str] = None,
    ):
        # 🛡️ 1. Input Guardrail
        is_safe, warning_msg = InputGuardrail.validate(query)
        if not is_safe:
            return {"messages": [{"role": "assistant", "content": warning_msg}]}

        memory_manager.add_user_message(thread_id, query)
        memory_manager.summarize_if_needed(thread_id, self.simple_llm)
        _persist_message(
            thread_id=thread_id,
            role="user",
            content=query,
            conversation_id=conversation_id,
            rubric=rubric,
            selected_tools=tools,
        )

        if self._is_simple_query(query, rubric, tools):
            augmented_msgs = self._build_augmented_messages(thread_id)
            response = self.simple_llm.invoke(augmented_msgs)
            try:
                from app.core.callbacks import _serialize_llm_result
                logger.info(f"💡 [LLM WHOLE RESPONSE JSON]\n{json.dumps(_serialize_llm_result(response), indent=2, default=str)}")
            except Exception:
                pass
            content = OutputGuardrail.sanitize(extract_message_text(response.content))
            memory_manager.add_ai_message(thread_id, content)
            memory_manager.summarize_if_needed(thread_id, self.simple_llm)
            _persist_message(
                thread_id=thread_id,
                role="assistant",
                content=content,
                conversation_id=conversation_id,
                rubric=rubric,
                selected_tools=tools,
            )
            self._extract_memories_background(query, content)
            return {"messages": [{"role": "assistant", "content": content}]}

        def log_evaluation(ev: dict) -> None:
            """Callback to monitor and log RubricMiddleware grading results."""
            try:
                iter_num = ev.get("iteration", 1)
                result = ev.get("result", "UNKNOWN")
                explanation = ev.get("explanation", "")
                logger.info(f"\n📋 [Rubric Iteration {iter_num}] Verdict: {result} | Explanation: {explanation}")
                for c in ev.get("criteria", []):
                    status = "PASS" if c.get("passed") else f"FAIL ({c.get('gap', 'No detail')})"
                    logger.info(f"  • {c.get('name', 'criterion')}: {status}")
            except Exception as e:
                logger.warning(f"Error in log_evaluation callback: {e}")

        agent = self._get_agent(query, tools, on_rubric_eval=log_evaluation if rubric else None)
        augmented_msgs = self._build_augmented_messages(thread_id)
        input_payload = {"messages": augmented_msgs}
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
            try:
                logger.info(f"💡 [AGENT GRAPH WHOLE RESPONSE JSON]\n{json.dumps(res, indent=2, default=str)}")
            except Exception:
                pass

            # Capture final assistant output in memory with Output Guardrail sanitization
            if "messages" in res and res["messages"]:
                last_msg = res["messages"][-1]
                raw_content = extract_message_text(getattr(last_msg, "content", last_msg))
                if raw_content:
                    sanitized_content = OutputGuardrail.sanitize(raw_content)
                    memory_manager.add_ai_message(thread_id, sanitized_content)
                    memory_manager.summarize_if_needed(thread_id, self.simple_llm)
                    _persist_message(
                        thread_id=thread_id,
                        role="assistant",
                        content=sanitized_content,
                        conversation_id=conversation_id,
                        rubric=rubric,
                        selected_tools=tools,
                    )
                    if hasattr(last_msg, "content"):
                        last_msg.content = sanitized_content
                    self._extract_memories_background(query, sanitized_content)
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

    async def stream_events(
        self,
        query: str,
        rubric: Optional[str] = None,
        thread_id: str = "default",
        tools: Optional[str] = None,
        request: Optional[object] = None,
        is_disconnected_fn: Optional[callable] = None,
        conversation_id: Optional[str] = None,
    ):
        """
        Core async generator that yields structured stream events:
        {"type": "thought" | "message" | "todos" | "done" | "error" | "ping", "data": {...}}
        Shared by both SSE and WebSocket endpoints for consistent real-time streaming.
        """
        # 🛡️ 1. Input Guardrail
        is_safe, warning_msg = InputGuardrail.validate(query)
        if not is_safe:
            yield {"type": "message", "data": {"content": warning_msg}}
            yield {"type": "done", "data": {}}
            return

        memory_manager.add_user_message(thread_id, query)
        memory_manager.summarize_if_needed(thread_id, self.simple_llm)
        _persist_message(
            thread_id=thread_id,
            role="user",
            content=query,
            conversation_id=conversation_id,
            rubric=rubric,
            selected_tools=tools,
        )

        if self._is_simple_query(query, rubric, tools):
            try:
                augmented_msgs = self._build_augmented_messages(thread_id)
                full_ai_content = ""
                async for chunk in self.simple_llm.astream(augmented_msgs):
                    text_chunk = extract_message_text(getattr(chunk, "content", None))
                    if text_chunk:
                        full_ai_content += text_chunk
                        yield {"type": "message", "data": {"content": OutputGuardrail.sanitize(text_chunk, is_chunk=True)}}

                sanitized_full = OutputGuardrail.sanitize(full_ai_content)
                memory_manager.add_ai_message(thread_id, sanitized_full)
                memory_manager.summarize_if_needed(thread_id, self.simple_llm)
                _persist_message(
                    thread_id=thread_id,
                    role="assistant",
                    content=sanitized_full,
                    conversation_id=conversation_id,
                    rubric=rubric,
                    selected_tools=tools,
                )
                self._extract_memories_background(query, sanitized_full)
                yield {"type": "done", "data": {"content": sanitized_full}}
            except (asyncio.CancelledError, GeneratorExit):
                logger.info(f"🛑 Simple LLM stream cancelled by client for thread {thread_id}")
            except Exception as e:
                yield {"type": "error", "data": {"message": str(e)}}
                yield {"type": "done", "data": {}}
            return

        from app.core.callbacks import AsyncAgentTrackingHandler

        queue = asyncio.Queue()
        async_handler = AsyncAgentTrackingHandler(queue)
        loop = asyncio.get_running_loop()

        def stream_rubric_eval(ev: dict):
            """Callback invoked by RubricMiddleware during agent streaming."""
            try:
                iter_num = ev.get("iteration", 1)
                result = ev.get("result", "UNKNOWN")
                explanation = ev.get("explanation", "")
                criteria = ev.get("criteria", [])

                crit_lines = []
                for c in criteria:
                    mark = "✅" if c.get("passed") else "❌"
                    gap = f" ({c.get('gap')})" if not c.get("passed") and c.get("gap") else ""
                    crit_lines.append(f"{mark} {c.get('name', 'Criterion')}{gap}")

                crit_summary = " | ".join(crit_lines) if crit_lines else explanation
                msg = f"📋 [Rubric Eval #{iter_num}] Verdict: {result}"
                if crit_summary:
                    msg += f" • {crit_summary}"

                asyncio.run_coroutine_threadsafe(
                    queue.put({
                        "type": "thought",
                        "data": {
                            "action": "normal",
                            "tool": "RubricEvaluator",
                            "message": msg,
                            "rubric_iteration": iter_num,
                            "verdict": result,
                        },
                    }),
                    loop,
                )
            except Exception as e:
                logger.warning(f"Error pushing rubric event to stream: {e}")

        agent = self._get_agent(query, tools, on_rubric_eval=stream_rubric_eval if rubric else None)

        augmented_msgs = self._build_augmented_messages(thread_id)
        input_payload = {"messages": augmented_msgs}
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
                        content_text = extract_message_text(getattr(chunk, "content", None))
                        if content_text:
                            full_ai_content += content_text
                            sanitized_chunk = OutputGuardrail.sanitize(content_text, is_chunk=True)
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
                elif any(
                    hint in type(e).__name__ or hint in str(e)
                    for hint in (
                        "API_KEY",
                        "PermissionDenied",
                        "Unauthenticated",
                        "ResourceExhausted",
                        "ServiceUnavailable",
                        "InternalServerError",
                        "503",
                        "UNAVAILABLE",
                        "429",
                    )
                ):
                    logger.error(f"❌ LLM Provider Error during stream: {e}", exc_info=True)
                    await queue.put({
                        "type": "error",
                        "data": {
                            "message": f"🤖 **LLM Provider Error**: `{settings.DEFAULT_MODEL}` is temporarily unavailable or rejected the request.\n\n"
                                       "**How to fix:**\n"
                                       "1. Verify `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) is valid and not rate-limited in `.env`.\n"
                                       "2. If Google returned `503 UNAVAILABLE` (temporary high demand), retry in a moment or switch `DEFAULT_MODEL` (e.g. `gemini:gemini-3.5-flash-lite`)."
                        }
                    })
                else:
                    logger.error(f"❌ Error in stream execution: {e}", exc_info=True)
                    await queue.put({"type": "error", "data": {"message": str(e)}})
            finally:
                try:
                    if not full_ai_content or not full_ai_content.strip():
                        logger.info("ℹ️ Agent stream produced no direct text, executing dynamic fallback synthesis...")
                        try:
                            augmented_msgs = self._build_augmented_messages(thread_id)
                            fallback_res = await self.simple_llm.ainvoke(augmented_msgs)
                            full_ai_content = OutputGuardrail.sanitize(extract_message_text(fallback_res.content))
                        except Exception as fe:
                            logger.warning(f"Fallback synthesis error: {fe}")
                            full_ai_content = "I checked that for you. Is there anything specific you would like me to look into?"
                        await queue.put({"type": "message", "data": {"content": full_ai_content}})

                    sanitized_full = OutputGuardrail.sanitize(full_ai_content)
                    memory_manager.add_ai_message(thread_id, sanitized_full)
                    memory_manager.summarize_if_needed(thread_id, self.simple_llm)
                    self._extract_memories_background(query, sanitized_full)
                    await queue.put({"type": "done", "data": {"content": sanitized_full}})
                except (asyncio.CancelledError, Exception):
                    pass

        # Start the agent as a background task
        agent_task = asyncio.create_task(run_agent())

        stream_completed = False
        accumulated_thoughts: List[Dict[str, Any]] = []
        accumulated_todos: Optional[List[Dict[str, Any]]] = None
        assistant_persisted = False
        final_content_buffered = ""

        try:
            while True:
                # Check for disconnect
                if request and await request.is_disconnected():
                    logger.info(f"ℹ️ Client disconnect detected for thread {thread_id}")
                    break
                if is_disconnected_fn and await is_disconnected_fn():
                    logger.info(f"ℹ️ Client disconnect detected for thread {thread_id}")
                    break

                try:
                    item = await asyncio.wait_for(queue.get(), timeout=5.0)
                except asyncio.TimeoutError:
                    # Periodic ping event to keep connection alive
                    yield {"type": "ping", "data": {}}
                    continue

                if item["type"] == "thought":
                    accumulated_thoughts.append(item.get("data", {}))
                elif item["type"] == "todos":
                    accumulated_todos = item.get("data", {}).get("todos", [])
                elif item["type"] == "message":
                    chunk_text = item.get("data", {}).get("content", "")
                    final_content_buffered += chunk_text
                elif item["type"] == "done":
                    done_content = item.get("data", {}).get("content", "") or final_content_buffered
                    _persist_message(
                        thread_id=thread_id,
                        role="assistant",
                        content=done_content,
                        conversation_id=conversation_id,
                        thoughts=accumulated_thoughts if accumulated_thoughts else None,
                        todos=accumulated_todos if accumulated_todos else None,
                        rubric=rubric,
                        selected_tools=tools,
                    )
                    assistant_persisted = True
                    stream_completed = True
                    yield item
                    break

                yield item

            logger.info(f"✅ Stream successfully completed for thread {thread_id}")
        except GeneratorExit:
            pass
        except asyncio.CancelledError:
            if not stream_completed:
                logger.info(f"ℹ️ Stream connection closed by client for thread {thread_id}")
            agent_task.cancel()
        finally:
            if not assistant_persisted and final_content_buffered.strip():
                _persist_message(
                    thread_id=thread_id,
                    role="assistant",
                    content=final_content_buffered,
                    conversation_id=conversation_id,
                    thoughts=accumulated_thoughts if accumulated_thoughts else None,
                    todos=accumulated_todos if accumulated_todos else None,
                    rubric=rubric,
                    selected_tools=tools,
                )
            if not agent_task.done():
                agent_task.cancel()

    async def stream(
        self,
        query: str,
        rubric: Optional[str] = None,
        thread_id: str = "default",
        tools: Optional[str] = None,
        request: Optional[object] = None,
        conversation_id: Optional[str] = None,
    ):
        """
        SSE-formatted streaming generator yielding Server-Sent Events frames.
        """
        async for item in self.stream_events(
            query=query,
            rubric=rubric,
            thread_id=thread_id,
            tools=tools,
            request=request,
            conversation_id=conversation_id,
        ):
            event_type = item["type"]
            if event_type == "ping":
                yield ": ping\n\n"
                continue
            data_str = json.dumps(item["data"])
            clean_data_str = data_str.replace("\r\n", "\\n").replace("\n", "\\n")
            yield f"event: {event_type}\ndata: {clean_data_str}\n\n"
