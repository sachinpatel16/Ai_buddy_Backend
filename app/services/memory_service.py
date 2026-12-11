# app/services/memory_service.py

import json
import logging
from datetime import datetime
from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.memory import Memory

logger = logging.getLogger(__name__)

INITIAL_MEMORIES = [
    {
        "category": "Personal Facts",
        "title": "Likes dark roast coffee, especially in the mornings",
        "tags": ["coffee", "morning-routine"],
        "source": "manual",
    },
    {
        "category": "Personal Facts",
        "title": "Working on an AI companion project",
        "tags": ["work", "ai", "passion"],
        "source": "manual",
    },
    {
        "category": "Important Dates",
        "title": "Sister's birthday — October 14th",
        "tags": ["family", "birthday"],
        "source": "manual",
    },
]


class MemoryService:

    @staticmethod
    def _seed_defaults_if_empty(db: Session, user_id: str = "default_user"):
        """Seeds initial companion memories if the vault is empty."""
        try:
            count = db.scalar(select(Memory).where(Memory.user_id == user_id))
            if not count:
                for item in INITIAL_MEMORIES:
                    mem = Memory(
                        user_id=user_id,
                        category=item["category"],
                        title=item["title"],
                        tags=item["tags"],
                        source=item["source"],
                        created_at=datetime.utcnow(),
                        updated_at=datetime.utcnow(),
                    )
                    db.add(mem)
                db.commit()
                logger.info(f"🌱 [MEMORY VAULT] Seeded {len(INITIAL_MEMORIES)} default memories for {user_id}")
        except Exception as e:
            logger.warning(f"Could not check or seed default memories: {e}")
            db.rollback()

    @staticmethod
    def list_memories(db: Session, category: Optional[str] = None, user_id: str = "default_user") -> List[Memory]:
        """Lists user memories, optionally filtered by category."""
        MemoryService._seed_defaults_if_empty(db, user_id)
        stmt = select(Memory).where(Memory.user_id == user_id)
        if category and category.strip():
            stmt = stmt.where(Memory.category == category.strip())
        stmt = stmt.order_by(Memory.created_at.desc())
        return list(db.scalars(stmt).all())

    @staticmethod
    def create_memory(
        db: Session,
        category: str,
        title: str,
        tags: Optional[List[str]] = None,
        source: str = "manual",
        user_id: str = "default_user",
    ) -> Memory:
        """Adds a new memory to the user's vault."""
        mem = Memory(
            user_id=user_id,
            category=category,
            title=title.strip(),
            tags=tags or [],
            source=source,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        db.add(mem)
        db.commit()
        db.refresh(mem)
        logger.info(f"🧠 [MEMORY VAULT] Stored memory ({category}): '{title}' [{source}]")
        return mem

    @staticmethod
    def delete_memory(db: Session, memory_id: int) -> bool:
        """Deletes a memory by ID."""
        mem = db.get(Memory, memory_id)
        if not mem:
            return False
        db.delete(mem)
        db.commit()
        logger.info(f"🗑️ [MEMORY VAULT] Deleted memory id={memory_id}")
        return True

    @staticmethod
    def update_memory(
        db: Session,
        memory_id: int,
        category: Optional[str] = None,
        title: Optional[str] = None,
        tags: Optional[List[str]] = None,
    ) -> Optional[Memory]:
        """Updates an existing memory."""
        mem = db.get(Memory, memory_id)
        if not mem:
            return None
        if category is not None:
            mem.category = category
        if title is not None:
            mem.title = title.strip()
        if tags is not None:
            mem.tags = tags
        mem.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(mem)
        return mem

    @staticmethod
    def get_memory_context(db: Session, user_id: str = "default_user", limit: int = 15) -> str:
        """
        Compiles stored memories into a natural background context string
        to inject into the AI Buddy's prompt.
        """
        memories = MemoryService.list_memories(db, user_id=user_id)
        if not memories:
            return ""

        by_category = {}
        for m in memories[:limit]:
            by_category.setdefault(m.category, []).append(m.title)

        lines = ["[BACKGROUND MEMORY VAULT (User Facts & Preferences)]:", "Important Guidelines: Use standard English alphabet only (never Devanagari script). Match user's language (English or WhatsApp-style Hinglish). Keep these memories as quiet background context—do NOT list or recite them on casual greetings."]
        for cat, titles in by_category.items():
            formatted_items = "; ".join(titles)
            lines.append(f"- {cat}: {formatted_items}")

        return "\n".join(lines)

    @staticmethod
    async def extract_and_save_memories_async(
        user_message: str,
        ai_response: str,
        user_id: str = "default_user",
    ) -> None:
        """
        Asynchronously inspects conversation turns for personal details (habits,
        family, dates, preferences) and saves them automatically to the Memory Vault.
        """
        # Skip trivial greetings or very short messages
        if len(user_message.strip()) < 15:
            return

        from app.core.model_provider import ModelProvider, extract_message_text
        from app.db.session import SessionLocal
        from langchain_core.messages import SystemMessage, HumanMessage

        extraction_prompt = [
            SystemMessage(
                content=(
                    "You are a personal memory extraction assistant for an AI companion. "
                    "Analyze the user's message. Does the user explicitly state a new personal fact, "
                    "preference, relationship, job detail, hobby, or important date about themselves?\n\n"
                    "If YES, return a strictly valid JSON array of objects with keys:\n"
                    "- 'category': 'Personal Facts' | 'Important Dates' | 'Emotional Preferences'\n"
                    "- 'title': concise summary in 3rd person (e.g. 'Has a golden retriever named Max' or 'Sister Maya is visiting this weekend')\n"
                    "- 'tags': list of 1-3 short lowercase string tags (e.g. ['pets', 'dog'])\n\n"
                    "If the user did NOT share any personal facts (e.g., they asked a general question, coding question, or greeting), return: []\n\n"
                    "Return ONLY the JSON array. Do not include markdown code blocks or explanations."
                )
            ),
            HumanMessage(
                content=f"User Message: {user_message}\nAI Response: {ai_response[:200]}"
            ),
        ]

        try:
            model = ModelProvider.get_model()
            res = await model.ainvoke(extraction_prompt)
            raw_text = extract_message_text(res.content).strip()
            # Clean possible markdown block
            if raw_text.startswith("```"):
                raw_text = raw_text.split("```")[1]
                if raw_text.startswith("json"):
                    raw_text = raw_text[4:].strip()
                raw_text = raw_text.strip()

            extracted = json.loads(raw_text)
            if isinstance(extracted, list) and len(extracted) > 0:
                with SessionLocal() as db:
                    for item in extracted:
                        cat = item.get("category", "Personal Facts")
                        title = item.get("title", "").strip()
                        tags = item.get("tags", [])
                        if title:
                            # Avoid duplicates if similar title exists
                            existing = db.scalars(
                                select(Memory).where(
                                    Memory.user_id == user_id,
                                    Memory.title == title,
                                )
                            ).first()
                            if not existing:
                                MemoryService.create_memory(
                                    db=db,
                                    category=cat,
                                    title=title,
                                    tags=tags,
                                    source="conversation_extracted",
                                    user_id=user_id,
                                )
                                logger.info(f"✨ [AUTO MEMORY] Extracted and saved: '{title}' ({cat})")
        except Exception as e:
            # Memory auto-extraction is opportunistic; failures should never disrupt the chat
            logger.debug(f"Memory auto-extraction note: {e}")


memory_service = MemoryService()
