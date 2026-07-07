"""
Internal endpoints called by the AI inference + recording services.

These are not behind JWT (they live on the trusted LAN segment); in production
restrict by network/firewall or add a shared internal API key.
"""
from __future__ import annotations

import base64
import json
import os
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from config import settings
from database import get_db
from models import Camera, Event, Recording, Snapshot
from mqtt_client import get_publisher
from schemas import ComponentHeartbeatIn, EventIn, EventOut, HeartbeatIn
from state import state
from ws import broadcaster

router = APIRouter(prefix="/internal", tags=["internal"])


def _save_snapshot(event: EventIn, event_id: int) -> Snapshot | None:
    if not event.snapshot_b64:
        return None
    cam_dir = os.path.join(
        settings.storage.snapshots_dir, f"camera_{event.camera_id}"
    )
    os.makedirs(cam_dir, exist_ok=True)
    fname = f"evt_{event_id}_{int(datetime.now(timezone.utc).timestamp()*1000)}.jpg"
    rel_path = os.path.join(f"camera_{event.camera_id}", fname)
    abs_path = os.path.join(settings.storage.snapshots_dir, rel_path)
    try:
        with open(abs_path, "wb") as fh:
            fh.write(base64.b64decode(event.snapshot_b64))
    except (ValueError, OSError):
        return None
    return Snapshot(
        event_id=event_id,
        camera_id=event.camera_id,
        path=rel_path,
        object_type=event.object_type,
        confidence=event.confidence,
        timestamp=event.timestamp,
    )


@router.post("/events", response_model=EventOut)
def ingest_event(event: EventIn, db: Session = Depends(get_db)):
    # Critical = flagged by the AI service OR derived from the event type, so
    # fire/smoke are always critical even if an older producer omits the flag.
    critical = bool(event.critical) or event.event_type in settings.critical_event_types
    row = Event(
        event_type=event.event_type,
        object_type=event.object_type,
        confidence=event.confidence,
        camera_id=event.camera_id,
        track_id=event.track_id,
        zone_id=event.zone_id,
        line_id=event.line_id,
        direction=event.direction,
        timestamp=event.timestamp,
        bounding_box=json.dumps(event.bounding_box),
        critical=critical,
        published=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    snap = _save_snapshot(event, row.id)
    if snap:
        db.add(snap)
        db.commit()
        db.refresh(row)

    # Business gate: dispatch alerts while armed — but critical events (fire/
    # smoke) bypass the arm gate when CRITICAL_BYPASS_ARM is on.
    if state.armed or (critical and settings.critical_bypass_arm):
        out = EventOut.from_row(row)
        # Publish the stored event (includes DB id + snapshot_id) so the recorder
        # and Flutter receive a fully-formed, linkable event.
        if get_publisher().publish_event(out.model_dump()):
            row.published = True
            db.commit()
            db.refresh(row)
            out = EventOut.from_row(row)
        broadcaster.broadcast_threadsafe(out.model_dump())

    return EventOut.from_row(row)


@router.post("/heartbeat")
def camera_heartbeat(hb: HeartbeatIn, db: Session = Depends(get_db)):
    state.record_camera(hb.camera_id, hb.camera_connected, hb.fps, hb.queue_depth)
    cam = db.get(Camera, hb.camera_id)
    if cam:
        cam.status = "online" if hb.camera_connected else "offline"
        cam.fps = hb.fps
        cam.last_heartbeat = datetime.now(timezone.utc)
        db.commit()
    get_publisher().publish_camera_status(
        hb.camera_id,
        {"camera_id": hb.camera_id, "online": hb.camera_connected, "fps": hb.fps},
    )
    return {"ok": True}


@router.post("/component-heartbeat")
def component_heartbeat(hb: ComponentHeartbeatIn):
    state.record_component(hb.component, hb.online, hb.detail)
    return {"ok": True}


@router.post("/recordings")
def register_recording(body: dict, db: Session = Depends(get_db)):
    """Called by the recording service after a clip is written to disk."""
    rec = Recording(
        camera_id=int(body.get("camera_id", 0)),
        event_id=body.get("event_id"),
        mode=body.get("mode", "event"),
        path=body.get("path", ""),
        start_time=str(body.get("start_time", "")),
        end_time=(str(body["end_time"]) if body.get("end_time") is not None else None),
        duration_s=float(body.get("duration_s", 0.0)),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {"id": rec.id}
