# app/api/v1/endpoints/chat.py

import json
import logging
from typing import Optional
from fastapi import APIRouter, Depends, Request, WebSocket, WebSocketDisconnect, Query
from fastapi.responses import StreamingResponse

from app.api.deps import get_agent_service
from app.services.agent_service import AgentService
from app.schemas.chat import ChatRequest, ChatResponse
from app.core.ws_manager import ws_manager

logger = logging.getLogger("api.chat")
router = APIRouter()


@router.post("/invoke", response_model=ChatResponse, summary="Synchronous agent execution")
def invoke_agent(
    payload: Optional[ChatRequest] = None,
    query: Optional[str] = Query(None, description="Query string (legacy query param support)"),
    conversation_id: Optional[str] = Query(None, description="User conversation ID"),
    rubric: Optional[str] = Query(None, description="Optional grading rubric"),
    thread_id: str = Query("default", description="Session thread ID"),
    tools: Optional[str] = Query(None, description="Comma-separated forced tools"),
    service: AgentService = Depends(get_agent_service),
):
    """
    Executes the query synchronously through the AI Agent graph or direct LLM.
    Supports both JSON body (`ChatRequest`) and URL query parameters for full compatibility.
    """
    effective_query = (payload.query if payload else None) or query or ""
    effective_rubric = (payload.rubric if payload else None) or rubric
    effective_thread_id = (payload.thread_id if payload else None) or thread_id
    effective_conversation_id = (payload.conversation_id if payload else None) or conversation_id or effective_thread_id
    effective_tools = (payload.tools if payload else None) or tools

    if not effective_query.strip():
        return {"messages": [{"role": "assistant", "content": "⚠️ Error: Query cannot be empty."}]}

    return service.run(
        query=effective_query,
        rubric=effective_rubric,
        thread_id=effective_thread_id,
        conversation_id=effective_conversation_id,
        tools=effective_tools,
    )


@router.post("/stream", summary="Real-time Server-Sent Events (SSE) streaming")
async def stream_agent(
    request: Request,
    payload: Optional[ChatRequest] = None,
    query: Optional[str] = Query(None, description="Query string (legacy query param support)"),
    conversation_id: Optional[str] = Query(None, description="User conversation ID"),
    rubric: Optional[str] = Query(None, description="Optional grading rubric"),
    thread_id: str = Query("default", description="Session thread ID"),
    tools: Optional[str] = Query(None, description="Comma-separated forced tools"),
    service: AgentService = Depends(get_agent_service),
):
    """
    Streams agent thought events, tool executions, and the final answer token-by-token via SSE.
    Supports both JSON body (`ChatRequest`) and URL query parameters.
    """
    effective_query = (payload.query if payload else None) or query or ""
    effective_rubric = (payload.rubric if payload else None) or rubric
    effective_thread_id = (payload.thread_id if payload else None) or thread_id
    effective_conversation_id = (payload.conversation_id if payload else None) or conversation_id or effective_thread_id
    effective_tools = (payload.tools if payload else None) or tools

    return StreamingResponse(
        service.stream(
            query=effective_query,
            rubric=effective_rubric,
            thread_id=effective_thread_id,
            conversation_id=effective_conversation_id,
            tools=effective_tools,
            request=request,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.websocket("/ws")
async def websocket_chat(
    websocket: WebSocket,
    service: AgentService = Depends(get_agent_service),
):
    """
    Bi-directional WebSocket endpoint for real-time live streaming of AI responses.
    Clients can send JSON:
    {
      "action": "query",
      "query": "Your prompt here",
      "thread_id": "optional-thread-id",
      "conversation_id": "optional-conversation-id",
      "rubric": null,
      "tools": null
    }

    The server streams back structured event frames:
    - {"type": "thought", "data": {"message": "..."}}
    - {"type": "todos", "data": {"todos": [...]}}
    - {"type": "message", "data": {"content": "token..."}}
    - {"type": "done", "data": {}}
    - {"type": "error", "data": {"message": "..."}}
    """
    thread_id = "default"
    await ws_manager.connect(websocket, thread_id)

    try:
        while True:
            raw_data = await websocket.receive_text()
            try:
                msg = json.loads(raw_data)
            except json.JSONDecodeError:
                await ws_manager.send_event(websocket, "error", {"message": "Invalid JSON format."})
                continue

            action = msg.get("action", "query")

            if action == "ping":
                await ws_manager.send_event(websocket, "pong", {})
                continue

            if action == "query":
                user_query = msg.get("query", "").strip()
                if not user_query:
                    await ws_manager.send_event(websocket, "error", {"message": "Query cannot be empty."})
                    continue

                msg_thread = msg.get("thread_id", thread_id)
                conversation_id = msg.get("conversation_id") or msg_thread
                rubric = msg.get("rubric")
                tools = msg.get("tools")

                # Stream thoughts, tool calls, and final tokens in real time
                async for event in service.stream_events(
                    query=user_query,
                    rubric=rubric,
                    thread_id=msg_thread,
                    conversation_id=conversation_id,
                    tools=tools,
                ):
                    if event["type"] == "ping":
                        continue
                    await ws_manager.send_event(websocket, event["type"], event["data"])

    except WebSocketDisconnect:
        logger.info(f"WebSocket client disconnected for thread: {thread_id}")
    except Exception as e:
        logger.error(f"WebSocket error: {e}", exc_info=True)
    finally:
        ws_manager.disconnect(websocket, thread_id)
