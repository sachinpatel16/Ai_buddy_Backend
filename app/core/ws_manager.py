# app/core/ws_manager.py

import json
import logging
from typing import Dict, Set
from fastapi import WebSocket, WebSocketDisconnect

logger = logging.getLogger("agent.websocket")


class ConnectionManager:
    """
    Manages active WebSocket connections, enabling real-time bidirectional
    streaming of agent thought events, tool executions, and token chunks.
    """

    def __init__(self):
        # Maps thread_id -> set of active WebSockets
        self.active_connections: Dict[str, Set[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, thread_id: str = "default"):
        await websocket.accept()
        if thread_id not in self.active_connections:
            self.active_connections[thread_id] = set()
        self.active_connections[thread_id].add(websocket)
        logger.info(f"🔌 [WS CONNECT] Client connected to thread: '{thread_id}'. Total active: {len(self.active_connections[thread_id])}")

    def disconnect(self, websocket: WebSocket, thread_id: str = "default"):
        if thread_id in self.active_connections:
            self.active_connections[thread_id].discard(websocket)
            if not self.active_connections[thread_id]:
                del self.active_connections[thread_id]
        logger.info(f"🔌 [WS DISCONNECT] Client disconnected from thread: '{thread_id}'")

    async def send_event(self, websocket: WebSocket, event_type: str, data: dict):
        """Sends a structured event packet {type, data} over the websocket."""
        try:
            payload = {"type": event_type, "data": data}
            await websocket.send_text(json.dumps(payload))
        except (WebSocketDisconnect, RuntimeError, Exception) as e:
            logger.debug(f"Could not send WS event '{event_type}': {e}")

    async def broadcast_to_thread(self, thread_id: str, event_type: str, data: dict):
        """Broadcasts an event to all clients listening on the same thread."""
        if thread_id in self.active_connections:
            payload = {"type": event_type, "data": data}
            payload_str = json.dumps(payload)
            disconnected = []
            for connection in self.active_connections[thread_id]:
                try:
                    await connection.send_text(payload_str)
                except Exception:
                    disconnected.append(connection)
            for conn in disconnected:
                self.disconnect(conn, thread_id)


# Global singleton instance
ws_manager = ConnectionManager()
