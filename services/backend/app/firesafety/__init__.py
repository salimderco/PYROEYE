"""
Fire Safety Monitoring subsystem (isolated, additive).

A parallel subsystem to the core surveillance platform. It owns:
  - fire/smoke detection events produced by the standalone Fire Detection service
  - environmental sensor readings (temperature, humidity, flame, gas) produced by
    the standalone Environmental Sensor service
  - sensor health (online/offline with a configurable timeout)
  - a dedicated real-time WebSocket channel (/ws/firesafety)

NOTHING in this package touches the existing surveillance tables, routers, MQTT
publisher or WebSocket broadcaster. It is wired into the app via three additive
lines in main.py + database.py and can be removed by reverting those lines.
"""
from __future__ import annotations

from . import models  # noqa: F401  (register ORM tables on Base.metadata)
from .router import router  # noqa: F401
from .service import fire_safety  # noqa: F401
from .ws import sensor_ws  # noqa: F401

__all__ = ["router", "fire_safety", "sensor_ws", "models"]
