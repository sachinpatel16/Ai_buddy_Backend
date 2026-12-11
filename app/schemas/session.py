# app/schemas/session.py

from datetime import datetime
from typing import List, Optional, Any, Dict
from pydantic import BaseModel, ConfigDict


class MessageOut(BaseModel):
    id: int
    conversation_id: Optional[str] = None
    thread_id: Optional[str] = None
    role: str
    content: str
    thoughts: Optional[List[Dict[str, Any]]] = None
    todos: Optional[List[Dict[str, Any]]] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SessionOut(BaseModel):
    id: int
    conversation_id: Optional[str] = None
    thread_id: str
    title: str
    rubric: Optional[str] = None
    selected_tools: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    message_count: Optional[int] = 0

    model_config = ConfigDict(from_attributes=True)


class SessionDetail(BaseModel):
    id: int
    conversation_id: Optional[str] = None
    thread_id: str
    title: str
    rubric: Optional[str] = None
    selected_tools: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    messages: List[MessageOut] = []

    model_config = ConfigDict(from_attributes=True)
