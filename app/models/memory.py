# app/models/memory.py

from datetime import datetime
from typing import List, Optional
from sqlalchemy import String, Text, DateTime, JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Memory(Base):
    """
    Represents a persistent long-term episodic memory in the Memory Vault.
    Stores personal facts, important dates, preferences, and goals.
    """
    __tablename__ = "user_memories"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(100), default="default_user", index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(100), index=True, nullable=False)  # "Personal Facts" | "Important Dates" | "Emotional Preferences"
    title: Mapped[str] = mapped_column(Text, nullable=False)
    tags: Mapped[Optional[List[str]]] = mapped_column(JSON, default=list, nullable=True)
    source: Mapped[str] = mapped_column(String(50), default="manual", nullable=False)  # "manual" | "conversation_extracted"
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )
