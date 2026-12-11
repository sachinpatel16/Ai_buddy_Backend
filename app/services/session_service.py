# app/services/session_service.py

import logging
from typing import List, Optional, Any, Dict
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import select, func, desc, or_

from app.models.session import ChatSession
from app.models.message import ChatMessage

logger = logging.getLogger("service.session")


class SessionService:
    """
    Manages persistence of conversation sessions, thread states, and agentic message turns in SQLite.
    """

    @staticmethod
    def get_or_create_session(
        db: Session,
        thread_id: str,
        conversation_id: Optional[str] = None,
        initial_query: Optional[str] = None,
        rubric: Optional[str] = None,
        selected_tools: Optional[str] = None,
    ) -> ChatSession:
        """Retrieves an existing session by thread_id or conversation_id, or creates a new one."""
        effective_conv_id = conversation_id or thread_id

        stmt = select(ChatSession).where(
            or_(
                ChatSession.thread_id == thread_id,
                ChatSession.conversation_id == effective_conv_id,
            )
        )
        session = db.scalar(stmt)

        if not session:
            # Generate a clean title from the initial query
            if initial_query and initial_query.strip():
                clean_q = initial_query.strip().replace("\n", " ")
                title = clean_q[:50] + ("..." if len(clean_q) > 50 else "")
            else:
                title = f"Conversation {thread_id.replace('thread-', '')}"

            session = ChatSession(
                thread_id=thread_id,
                conversation_id=effective_conv_id,
                title=title,
                rubric=rubric,
                selected_tools=selected_tools,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            db.add(session)
            db.commit()
            db.refresh(session)
            logger.info(f"📁 [SESSION SERVICE] Created new chat session: '{thread_id}' with title: '{title}'")
        else:
            # Update rubric or tools if provided and changed
            modified = False
            if rubric and session.rubric != rubric:
                session.rubric = rubric
                modified = True
            if selected_tools and session.selected_tools != selected_tools:
                session.selected_tools = selected_tools
                modified = True
            if not session.conversation_id:
                session.conversation_id = effective_conv_id
                modified = True
            if modified:
                session.updated_at = datetime.utcnow()
                db.commit()

        return session

    @staticmethod
    def record_message(
        db: Session,
        thread_id: str,
        role: str,
        content: str,
        conversation_id: Optional[str] = None,
        thoughts: Optional[List[Dict[str, Any]]] = None,
        todos: Optional[List[Dict[str, Any]]] = None,
        rubric: Optional[str] = None,
        selected_tools: Optional[str] = None,
    ) -> ChatMessage:
        """Appends a message (User or Assistant turn with thoughts and todos) to the session."""
        effective_conv_id = conversation_id or thread_id

        session = SessionService.get_or_create_session(
            db,
            thread_id=thread_id,
            conversation_id=effective_conv_id,
            initial_query=content if role == "user" else None,
            rubric=rubric,
            selected_tools=selected_tools,
        )

        msg = ChatMessage(
            session_id=session.id,
            conversation_id=effective_conv_id,
            thread_id=thread_id,
            role=role,
            content=content,
            thoughts=thoughts,
            todos=todos,
            created_at=datetime.utcnow(),
        )
        db.add(msg)
        session.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(msg)
        return msg

    @staticmethod
    def list_sessions(db: Session, limit: int = 50, offset: int = 0):
        """Lists chat sessions ordered by recent activity, including message counts."""
        stmt = (
            select(
                ChatSession.id,
                ChatSession.conversation_id,
                ChatSession.thread_id,
                ChatSession.title,
                ChatSession.rubric,
                ChatSession.selected_tools,
                ChatSession.created_at,
                ChatSession.updated_at,
                func.count(ChatMessage.id).label("message_count"),
            )
            .outerjoin(ChatMessage, ChatMessage.session_id == ChatSession.id)
            .group_by(ChatSession.id)
            .order_by(desc(ChatSession.updated_at))
            .limit(limit)
            .offset(offset)
        )
        rows = db.execute(stmt).all()
        return [
            {
                "id": r.id,
                "conversation_id": r.conversation_id or r.thread_id,
                "thread_id": r.thread_id,
                "title": r.title,
                "rubric": r.rubric,
                "selected_tools": r.selected_tools,
                "created_at": r.created_at,
                "updated_at": r.updated_at,
                "message_count": r.message_count,
            }
            for r in rows
        ]

    @staticmethod
    def get_session_detail(db: Session, thread_id: str) -> Optional[ChatSession]:
        """Retrieves a session and all its messages (including thoughts and todos)."""
        stmt = select(ChatSession).where(
            or_(
                ChatSession.thread_id == thread_id,
                ChatSession.conversation_id == thread_id,
            )
        )
        return db.scalar(stmt)

    @staticmethod
    def delete_session(db: Session, thread_id: str) -> bool:
        """Deletes a session and its associated messages."""
        session = SessionService.get_session_detail(db, thread_id)
        if not session:
            return False

        db.delete(session)
        db.commit()
        logger.info(f"🗑️ [SESSION SERVICE] Deleted session: '{thread_id}'")
        return True


session_service = SessionService()
