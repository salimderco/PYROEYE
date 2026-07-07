"""
Fire Safety + Environmental Sensor HTTP/WS API (isolated).

Routes (all NEW — no existing route is touched):

  Ingest (trusted LAN, no JWT — same trust model as /internal):
    POST /firesafety/internal/reading      sensor microservice -> readings
    POST /firesafety/internal/health       sensor microservice -> health flip
    POST /firesafety/internal/event        fire microservice  -> fire/smoke event

  Read (JWT-protected, same as the rest of the app):
    GET  /sensors                          list sensors + latest values + health
    GET  /sensors/{uid}                    one sensor
    GET  /sensors/{uid}/history            reading history
    GET  /firesafety/events                fire-safety event log
    GET  /firesafety/events/{id}           one event
    POST /firesafety/events/{id}/ack       acknowledge an event
    GET  /firesafety/events/{id}/snapshot  event snapshot image
    GET  /firesafety/summary               counts + sensor health rollup
    GET  /firesafety/config                active thresholds/timeouts

  Real-time:
    WS   /ws/firesafety                     sensor + fire-event live stream
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import FileResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from config import settings
from database import get_db
from security import get_current_user, require_role

from .config import fs_settings
from .models import FireSafetyEvent, Sensor, SensorReading
from .schemas import (
    AckIn,
    FireSafetyEventIn,
    FireSafetyEventOut,
    FireSafetySummary,
    SensorHealthIn,
    SensorOut,
    SensorReadingIn,
    SensorReadingOut,
)
from .store import record_event, sensor_to_out, set_health, upsert_reading
from .ws import sensor_ws

router = APIRouter(tags=["fire-safety"])

_CRITICAL_KINDS = {"fire", "smoke", "flame"}


def _today_start_iso() -> str:
    now = datetime.now(timezone.utc)
    return now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()


# ----------------------------- Ingest (trusted) -----------------------------
@router.post("/firesafety/internal/reading", response_model=SensorOut)
def ingest_reading(payload: SensorReadingIn, db: Session = Depends(get_db)):
    sensor = upsert_reading(db, payload)
    return sensor_to_out(sensor)


@router.post("/firesafety/internal/health")
def ingest_health(payload: SensorHealthIn, db: Session = Depends(get_db)):
    set_health(db, payload.sensor_uid, payload.online)
    return {"ok": True}


@router.post("/firesafety/internal/event", response_model=FireSafetyEventOut)
def ingest_event(payload: FireSafetyEventIn, db: Session = Depends(get_db)):
    row = record_event(db, payload)
    return FireSafetyEventOut.from_row(row)


# ------------------------------- Sensors (read) ------------------------------
@router.get("/sensors", response_model=List[SensorOut])
def list_sensors(db: Session = Depends(get_db), _=Depends(get_current_user)):
    rows = db.query(Sensor).order_by(Sensor.sensor_uid).all()
    return [sensor_to_out(s) for s in rows]


@router.get("/sensors/{uid}", response_model=SensorOut)
def get_sensor(uid: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    s = db.query(Sensor).filter(Sensor.sensor_uid == uid).one_or_none()
    if s is None:
        raise HTTPException(404, "Sensor not found")
    return sensor_to_out(s)


@router.get("/sensors/{uid}/history", response_model=List[SensorReadingOut])
def sensor_history(
    uid: str,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
    limit: int = Query(100, ge=1, le=2000),
):
    rows = (
        db.query(SensorReading)
        .filter(SensorReading.sensor_uid == uid)
        .order_by(desc(SensorReading.id))
        .limit(limit)
        .all()
    )
    # Return oldest-first so charts read left-to-right.
    return [
        SensorReadingOut(
            timestamp=r.timestamp,
            temperature=r.temperature,
            humidity=r.humidity,
            flame=r.flame,
            gas=r.gas,
        )
        for r in reversed(rows)
    ]


# --------------------------- Fire-safety events (read) -----------------------
@router.get("/firesafety/events", response_model=List[FireSafetyEventOut])
def list_events(
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
    limit: int = Query(50, ge=1, le=500),
    kind: Optional[str] = None,
    source: Optional[str] = None,
    acknowledged: Optional[bool] = None,
):
    q = db.query(FireSafetyEvent)
    if kind:
        q = q.filter(FireSafetyEvent.kind == kind)
    if source:
        q = q.filter(FireSafetyEvent.source == source)
    if acknowledged is not None:
        q = q.filter(FireSafetyEvent.acknowledged == acknowledged)
    rows = q.order_by(desc(FireSafetyEvent.id)).limit(limit).all()
    return [FireSafetyEventOut.from_row(r) for r in rows]


@router.get("/firesafety/events/{event_id}", response_model=FireSafetyEventOut)
def get_event(event_id: int, db: Session = Depends(get_db), _=Depends(get_current_user)):
    row = db.get(FireSafetyEvent, event_id)
    if not row:
        raise HTTPException(404, "Event not found")
    return FireSafetyEventOut.from_row(row)


@router.post("/firesafety/events/{event_id}/ack", response_model=FireSafetyEventOut)
def ack_event(
    event_id: int,
    body: AckIn,
    db: Session = Depends(get_db),
    _=Depends(require_role("operator")),
):
    row = db.get(FireSafetyEvent, event_id)
    if not row:
        raise HTTPException(404, "Event not found")
    row.acknowledged = True
    db.commit()
    db.refresh(row)
    return FireSafetyEventOut.from_row(row)


@router.get("/firesafety/events/{event_id}/snapshot")
def event_snapshot(
    event_id: int, db: Session = Depends(get_db), _=Depends(get_current_user)
):
    row = db.get(FireSafetyEvent, event_id)
    if not row or not row.snapshot_path:
        raise HTTPException(404, "No snapshot")
    abs_path = os.path.join(settings.storage.snapshots_dir, row.snapshot_path)
    if not os.path.exists(abs_path):
        raise HTTPException(404, "Snapshot file missing")
    return FileResponse(abs_path, media_type="image/jpeg")


@router.get("/firesafety/summary", response_model=FireSafetySummary)
def summary(db: Session = Depends(get_db), _=Depends(get_current_user)):
    start = _today_start_iso()
    today = db.query(FireSafetyEvent).filter(FireSafetyEvent.timestamp >= start)
    by_kind = lambda k: today.filter(FireSafetyEvent.kind == k).count()  # noqa: E731
    sensors = db.query(Sensor).all()
    return FireSafetySummary(
        fire_today=by_kind("fire"),
        smoke_today=by_kind("smoke"),
        flame_today=by_kind("flame"),
        gas_today=by_kind("gas"),
        critical_today=today.filter(
            FireSafetyEvent.severity == "critical"
        ).count(),
        unacknowledged=db.query(FireSafetyEvent)
        .filter(FireSafetyEvent.acknowledged.is_(False))
        .count(),
        sensors_total=len(sensors),
        sensors_online=sum(1 for s in sensors if s.online),
        thresholds=fs_settings.thresholds(),
    )


@router.get("/firesafety/config")
def get_config(_=Depends(get_current_user)):
    return fs_settings.thresholds()


# --------------------------------- WebSocket ---------------------------------
@router.websocket("/ws/firesafety")
async def ws_firesafety(ws: WebSocket):
    await sensor_ws.connect(ws)
    try:
        while True:
            await ws.receive_text()
    except (WebSocketDisconnect, Exception):  # noqa: BLE001
        await sensor_ws.disconnect(ws)
