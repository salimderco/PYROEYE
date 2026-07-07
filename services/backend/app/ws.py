"""
WebSocket broadcaster.

Provides an alternative real-time channel to MQTT for clients (e.g. the Flutter
app) that prefer a direct WebSocket. Events that pass the publish gate are
fanned out to all connected sockets.
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import List, Optional, Set

from fastapi import WebSocket

logger = logging.getLogger("ws")


class WebSocketBroadcaster:
    def __init__(self) -> None:
        self._clients: Set[WebSocket] = set()
        self._lock = asyncio.Lock()
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._clients.add(ws)
        logger.info("WS client connected (%d total)", len(self._clients))

    async def disconnect(self, ws: WebSocket) -> None:
        async with self._lock:
            self._clients.discard(ws)
        logger.info("WS client disconnected (%d total)", len(self._clients))

    async def _broadcast(self, message: str) -> None:
        async with self._lock:
            clients: List[WebSocket] = list(self._clients)
        dead: List[WebSocket] = []
        for ws in clients:
            try:
                await ws.send_text(message)
            except Exception:  # noqa: BLE001
                dead.append(ws)
        if dead:
            async with self._lock:
                for ws in dead:
                    self._clients.discard(ws)

    def broadcast_threadsafe(self, payload: dict) -> None:
        """Schedule a broadcast from a non-async context (e.g. a route handler
        running in the threadpool)."""
        if self._loop is None:
            return
        message = json.dumps(payload)
        asyncio.run_coroutine_threadsafe(self._broadcast(message), self._loop)


broadcaster = WebSocketBroadcaster()
