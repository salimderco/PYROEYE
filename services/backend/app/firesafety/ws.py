"""
Dedicated WebSocket broadcaster for the Fire Safety subsystem.

Reuses the core `WebSocketBroadcaster` implementation (no duplicated logic) but
runs as a SEPARATE instance on a SEPARATE endpoint (/ws/firesafety), so the
fire-safety real-time feed is fully isolated from /ws/events. Clients that only
care about sensors/fire don't receive surveillance traffic and vice-versa.

Message envelope (JSON):
  {"channel": "sensor", "data": {...SensorOut...}}
  {"channel": "fire_event", "data": {...FireSafetyEventOut...}}
  {"channel": "sensor_health", "data": {"sensor_uid": "...", "online": false}}
"""
from __future__ import annotations

from ws import WebSocketBroadcaster


class SensorBroadcaster(WebSocketBroadcaster):
    """Same fan-out machinery as the core broadcaster, with typed helpers that
    wrap each payload in a channel envelope."""

    def emit(self, channel: str, data: dict) -> None:
        self.broadcast_threadsafe({"channel": channel, "data": data})


sensor_ws = SensorBroadcaster()
