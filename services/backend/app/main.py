"""
FastAPI backend entrypoint (V2).

Run (from services/backend/app):
    uvicorn main:app --host 0.0.0.0 --port 8000
"""
from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from database import SessionLocal, init_db
from mqtt_client import get_publisher
from routers import (
    analytics,
    auth,
    cameras,
    events,
    health,
    internal,
    recordings,
    snapshots,
    zones,
)
from security import bootstrap_admin
from ws import broadcaster

# Fire Safety subsystem (isolated, additive). Imported as a unit so the core
# platform is unaffected if this package is ever removed.
from firesafety import router as firesafety_router
from firesafety.service import fire_safety
from firesafety.ws import sensor_ws

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)-7s [%(name)s] %(message)s",
)
logger = logging.getLogger("app")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    os.makedirs(settings.storage.snapshots_dir, exist_ok=True)
    os.makedirs(settings.storage.recordings_dir, exist_ok=True)
    db = SessionLocal()
    try:
        bootstrap_admin(db)
    finally:
        db.close()
    broadcaster.bind_loop(asyncio.get_running_loop())
    get_publisher().start()
    # Fire Safety subsystem: bind its dedicated WS loop + start the health monitor.
    sensor_ws.bind_loop(asyncio.get_running_loop())
    fire_safety.start()
    logger.info("Backend V2 started")
    yield
    fire_safety.stop()
    get_publisher().stop()
    logger.info("Backend V2 stopped")


app = FastAPI(title="AI Surveillance Backend V2", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (
    auth.router,
    cameras.router,
    events.router,
    snapshots.router,
    recordings.router,
    zones.router,
    analytics.router,
    health.router,
    internal.router,
    # Fire Safety subsystem routes (/sensors, /firesafety/*, /ws/firesafety).
    firesafety_router,
):
    app.include_router(r)


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.websocket("/ws/events")
async def ws_events(ws: WebSocket):
    await broadcaster.connect(ws)
    try:
        while True:
            await ws.receive_text()
    except (WebSocketDisconnect, Exception):  # noqa: BLE001
        await broadcaster.disconnect(ws)
