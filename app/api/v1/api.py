# app/api/v1/api.py

from fastapi import APIRouter
from app.api.v1.endpoints import chat, agents, tools, health, sessions, memories

api_router = APIRouter()

api_router.include_router(chat.router, prefix="/chat", tags=["Chat & Real-Time Streaming"])
api_router.include_router(sessions.router, prefix="/sessions", tags=["Conversation Sessions & History"])
api_router.include_router(memories.router, prefix="/memories", tags=["Memory Vault (Long-Term Episodic Memory)"])
api_router.include_router(agents.router, prefix="/agents", tags=["Agents"])
api_router.include_router(tools.router, prefix="/tools", tags=["Tools"])
api_router.include_router(health.router, prefix="/health", tags=["System Health"])


