# app/schemas/memory.py

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class MemoryCreate(BaseModel):
    category: str = Field(..., description="Category: 'Personal Facts', 'Important Dates', or 'Emotional Preferences'")
    title: str = Field(..., min_length=1, description="The memory text content")
    tags: Optional[List[str]] = Field(default_factory=list, description="Associated tags")
    source: Optional[str] = Field("manual", description="Source: 'manual' or 'conversation_extracted'")


class MemoryUpdate(BaseModel):
    category: Optional[str] = None
    title: Optional[str] = None
    tags: Optional[List[str]] = None


class MemoryOut(BaseModel):
    id: int
    user_id: str
    category: str
    title: str
    tags: List[str] = []
    source: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
