"""WebSocket connection registry with thread-safe broadcasting.

FastAPI runs on an asyncio loop, while the MQTT client and the simulation
engine call in from worker threads. ``broadcast_threadsafe`` bridges both
worlds with ``asyncio.run_coroutine_threadsafe``.
"""

from __future__ import annotations

import asyncio
import json
import threading
from datetime import date, datetime
from typing import Any

from fastapi import WebSocket

from app.core.logging import get_logger

logger = get_logger(__name__)


def _json_default(value: Any) -> str:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()
        self._lock = threading.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        with self._lock:
            self._connections.add(websocket)
        logger.info("WebSocket client connected (%d total)", len(self._connections))

    def disconnect(self, websocket: WebSocket) -> None:
        with self._lock:
            self._connections.discard(websocket)
        logger.info("WebSocket client disconnected (%d left)", len(self._connections))

    @property
    def connection_count(self) -> int:
        with self._lock:
            return len(self._connections)

    async def broadcast(self, event: dict[str, Any]) -> None:
        payload = json.dumps(event, default=_json_default)
        with self._lock:
            targets = list(self._connections)
        dead: list[WebSocket] = []
        for websocket in targets:
            try:
                await websocket.send_text(payload)
            except Exception:  # client vanished mid-send
                dead.append(websocket)
        if dead:
            with self._lock:
                for websocket in dead:
                    self._connections.discard(websocket)

    def broadcast_threadsafe(self, event: dict[str, Any]) -> None:
        loop = self._loop
        if loop is None or loop.is_closed() or not loop.is_running():
            return
        try:
            asyncio.run_coroutine_threadsafe(self.broadcast(event), loop)
        except RuntimeError:
            logger.debug("WebSocket loop unavailable; dropped event %s", event.get("event"))


ws_manager = ConnectionManager()
