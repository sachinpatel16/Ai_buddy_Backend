# app/schemas/chat.py
from typing import Optional, Any, Dict, List
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Payload for invoking or streaming agent queries."""
    query: str = Field(..., description="The user query or prompt for the AI agent.", min_length=1)
    conversation_id: Optional[str] = Field(default=None, description="User-facing conversation identifier.")
    thread_id: str = Field(default="default", description="Conversation thread identifier for memory persistence.")
    rubric: Optional[str] = Field(default=None, description="Optional evaluation rubric or guidelines.")
    tools: Optional[str] = Field(default=None, description="Comma-separated list of tools to force enable (e.g. 'search,python_interpreter').")

    model_config = {
        "json_schema_extra": {
            "example": {
                "query": "Write a Python script to calculate Fibonacci numbers up to 100",
                "conversation_id": "conv-123",
                "thread_id": "thread-123",
                "rubric": None,
                "tools": "search,write_file"
            }
        }
    }


class ChatMessage(BaseModel):
    role: str = Field(..., description="Role of the message author ('user', 'assistant', 'system').")
    content: str = Field(..., description="Content of the message.")


class ChatResponse(BaseModel):
    messages: List[Dict[str, Any]] = Field(..., description="List of messages returned by the agent.")


class StreamEvent(BaseModel):
    event: str = Field(..., description="SSE event type: thought, message, todos, ping, done, error.")
    data: Dict[str, Any] = Field(default_factory=dict, description="Event payload.")


class WebSocketInMessage(BaseModel):
    """Payload sent by client over WebSocket."""
    action: str = Field(default="query", description="Action to perform: 'query', 'ping', 'cancel'.")
    query: Optional[str] = Field(default=None, description="Prompt when action is 'query'.")
    conversation_id: Optional[str] = Field(default=None, description="User-facing conversation identifier.")
    thread_id: str = Field(default="default", description="Conversation thread identifier.")
    rubric: Optional[str] = Field(default=None, description="Optional rubric for evaluation.")
    tools: Optional[str] = Field(default=None, description="Optional comma-separated list of forced tools.")
