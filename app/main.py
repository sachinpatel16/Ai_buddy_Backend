# app/main.py

import os
import warnings
from typing import Optional

warnings.filterwarnings(
    "ignore",
    message=".*Core Pydantic V1 functionality isn't compatible with Python 3.14.*",
)

from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware

from contextlib import asynccontextmanager
from app.core.config import settings
from app.core.logger import setup_logger
from app.api.deps import get_agent_service
from app.api.v1.api import api_router
from app.api.v1.endpoints.chat import websocket_chat
from app.db.base import Base
from app.db.session import engine
import app.models  # Ensures all ORM models are registered with Base.metadata

# 📝 Initialize Logging
logger = setup_logger()
logger.info("Application starting up...")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initializes SQLite database tables on startup for immediate POC readiness."""
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("🗄️ [DATABASE] SQLite tables initialized successfully.")
    except Exception as e:
        logger.error(f"❌ [DATABASE] Could not initialize database tables: {e}")
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Scalable Multi-Agent AI Backend with SSE and WebSocket Real-Time Live Streaming",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)


# 🌐 Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 🚀 Mount Scalable Versioned API Router (/api/v1)
app.include_router(api_router, prefix="/api/v1")

# 🔌 Root WebSocket Alias (/ws/chat -> /api/v1/chat/ws)
@app.websocket("/ws/chat")
async def root_websocket_endpoint(websocket: WebSocket):
    service = get_agent_service()
    await websocket_chat(websocket, service=service)


# ==============================================================================
# 🔄 Backward Compatibility Endpoints (Legacy Root Routes)
# ==============================================================================
@app.get("/", summary="Serve Built-in Web UI")
async def serve_index():
    index_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": f"Welcome to {settings.APP_NAME}", "docs": "/docs"}


@app.post("/invoke", summary="Legacy Synchronous Invoke")
def legacy_invoke(
    query: str,
    rubric: Optional[str] = None,
    thread_id: str = "default",
    tools: Optional[str] = None,
):
    service = get_agent_service()
    return service.run(query=query, rubric=rubric, thread_id=thread_id, tools=tools)


@app.post("/stream", summary="Legacy SSE Stream")
async def legacy_stream(
    request: Request,
    query: str,
    rubric: Optional[str] = None,
    thread_id: str = "default",
    tools: Optional[str] = None,
):
    service = get_agent_service()
    return StreamingResponse(
        service.stream(query, rubric, thread_id, tools, request=request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
