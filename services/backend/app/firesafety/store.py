"""
Persistence + broadcast helpers for the Fire Safety subsystem.

Centralizes all DB writes (sensor upsert, reading history, event insert) and the
matching WebSocket broadcasts so both the HTTP ingest routes and the background
health monitor share one consistent path.
"""
from __future__ import annotations

import base64
import logging
import os
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import desc
from sqlalchemy.orm import Session

from config import settings

from .config import fs_settings
from .models import FireSafetyEvent, Sensor, SensorReading
from .schemas import (
    FireSafetyEventIn,
    FireSafetyEventOut,
    SensorOut,
    SensorReadingIn,
)
from .ws import sensor_ws

logger = logging.getLogger("firesafety.store")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def sensor_to_out(s: Sensor) -> SensorOut:
    return SensorOut(
        sensor_uid=s.sensor_uid,
        kind=s.kind,
        name=s.name or s.sensor_uid,
        location=s.location or "",
        online=bool(s.online),
        last_seen=s.last_seen.isoformat() if s.last_seen else None,
        temperature=s.last_temperature,
        humidity=s.last_humidity,
        flame=s.last_flame,
        gas=s.last_gas,
    )


def upsert_reading(db: Session, payload: SensorReadingIn) -> Sensor:
    """Create/update the sensor registry row, append a history row, mark online,
    broadcast the latest snapshot. Returns the updated Sensor row."""
    sensor = (
        db.query(Sensor).filter(Sensor.sensor_uid == payload.sensor_uid).one_or_none()
    )
    if sensor is None:
        sensor = Sensor(sensor_uid=payload.sensor_uid, kind=payload.kind)
        db.add(sensor)

    if payload.name:
        sensor.name = payload.name
    if payload.location:
        sensor.location = payload.location
    if payload.kind:
        sensor.kind = payload.kind
    if payload.temperature is not None:
        sensor.last_temperature = payload.temperature
    if payload.humidity is not None:
        sensor.last_humidity = payload.humidity
    if payload.flame is not None:
        sensor.last_flame = payload.flame
    if payload.gas is not None:
        sensor.last_gas = payload.gas
    sensor.online = True
    sensor.last_seen = _utcnow()

    ts = payload.timestamp or _now_iso()
    db.add(
        SensorReading(
            sensor_uid=payload.sensor_uid,
            temperature=payload.temperature,
            humidity=payload.humidity,
            flame=payload.flame,
            gas=payload.gas,
            timestamp=ts,
        )
    )
    db.commit()
    db.refresh(sensor)
    logger.info("[PIPE 3/4] backend stored reading | sensor=%s temp=%s hum=%s flame=%s gas=%s online=%s",
                sensor.sensor_uid, sensor.last_temperature, sensor.last_humidity,
                sensor.last_flame, sensor.last_gas, sensor.online)

    _prune_history(db, payload.sensor_uid)
    sensor_ws.emit("sensor", sensor_to_out(sensor).model_dump())
    logger.info("[PIPE 4/4] backend -> websocket | emitted sensor update for %s "
                "(dashboard receives via /ws/firesafety)", sensor.sensor_uid)
    return sensor


def _prune_history(db: Session, sensor_uid: str) -> None:
    keep = fs_settings.history_retention_rows
    if keep <= 0:
        return
    # Delete rows older than the newest `keep` for this sensor.
    ids = [
        r.id
        for r in db.query(SensorReading.id)
        .filter(SensorReading.sensor_uid == sensor_uid)
        .order_by(desc(SensorReading.id))
        .offset(keep)
        .all()
    ]
    if ids:
        db.query(SensorReading).filter(SensorReading.id.in_(ids)).delete(
            synchronize_session=False
        )
        db.commit()


def set_health(db: Session, sensor_uid: str, online: bool) -> Optional[Sensor]:
    sensor = db.query(Sensor).filter(Sensor.sensor_uid == sensor_uid).one_or_none()
    if sensor is None:
        return None
    if bool(sensor.online) == online:
        return sensor
    sensor.online = online
    db.commit()
    db.refresh(sensor)
    sensor_ws.emit(
        "sensor_health", {"sensor_uid": sensor_uid, "online": online}
    )
    return sensor


def _save_snapshot(b64: str, event_id: int, camera_id: Optional[int]) -> Optional[str]:
    cam = camera_id if camera_id is not None else 0
    cam_dir = os.path.join(settings.storage.snapshots_dir, f"firesafety_cam_{cam}")
    os.makedirs(cam_dir, exist_ok=True)
    fname = f"fs_{event_id}_{int(datetime.now(timezone.utc).timestamp()*1000)}.jpg"
    rel_path = os.path.join(f"firesafety_cam_{cam}", fname)
    abs_path = os.path.join(settings.storage.snapshots_dir, rel_path)
    try:
        with open(abs_path, "wb") as fh:
            fh.write(base64.b64decode(b64))
    except (ValueError, OSError) as exc:
        logger.warning("Failed to persist fire-safety snapshot: %s", exc)
        return None
    return rel_path


def record_event(db: Session, payload: FireSafetyEventIn) -> FireSafetyEvent:
    row = FireSafetyEvent(
        source=payload.source,
        kind=payload.kind,
        severity=payload.severity,
        camera_id=payload.camera_id,
        sensor_uid=payload.sensor_uid,
        confidence=payload.confidence,
        value=payload.value,
        message=payload.message,
        timestamp=payload.timestamp or _now_iso(),
        acknowledged=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    if payload.snapshot_b64:
        rel = _save_snapshot(payload.snapshot_b64, row.id, payload.camera_id)
        if rel:
            row.snapshot_path = rel
            db.commit()
            db.refresh(row)

    sensor_ws.emit("fire_event", FireSafetyEventOut.from_row(row).model_dump())
    logger.info(
        "FIRE-SAFETY %s/%s sev=%s cam=%s sensor=%s val=%s",
        payload.source, payload.kind, payload.severity,
        payload.camera_id, payload.sensor_uid, payload.value,
    )
    return row
