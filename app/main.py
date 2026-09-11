# app/main.py

import warnings

warnings.filterwarnings(
    "ignore",
    message=".*Core Pydantic V1 functionality isn't compatible with Python 3.14.*",
)

import os
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from app.core.agent_builder import DeepAgentBuilder
from app.services.agent_service import AgentService
from app.core.logger import setup_logger

# 📝 Initialize Logging
logger = setup_logger()
logger.info("Application starting up...")

app = FastAPI()

# 🌐 Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For development, allow all origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

builder = DeepAgentBuilder()
service = AgentService(builder)


from typing import Optional

@app.get("/")
async def serve_index():
    index_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "index.html")
    return FileResponse(index_path)


@app.post("/invoke")
def invoke(
    query: str,
    rubric: Optional[str] = None,
    thread_id: str = "default",
    tools: Optional[str] = None,
):
    return service.run(query, rubric, thread_id, tools)


@app.post("/stream")
async def stream(
    request: Request,
    query: str,
    rubric: Optional[str] = None,
    thread_id: str = "default",
    tools: Optional[str] = None,
):
    return StreamingResponse(
        service.stream(query, rubric, thread_id, tools, request=request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

