"""Health monitoring (Priority 15), arm/disarm, ESP32 remote control."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from config import settings
from database import get_db
from models import Camera, Event
from mqtt_client import get_publisher
from schemas import ComponentStatus, SystemHealth
from security import get_current_user, require_role
from state import state

router = APIRouter(tags=["system"])


def _today_start_iso() -> str:
    now = datetime.now(timezone.utc)
    return now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()


@router.get("/health/system", response_model=SystemHealth)
def system_health(db: Session = Depends(get_db), _=Depends(get_current_user)):
    comps = state.component_snapshot(settings.component_timeout_s)
    # Always include backend + mqtt computed live.
    comps["backend"] = {
        "component": "backend",
        "online": True,
        "detail": "ok",
        "last_seen": datetime.now(timezone.utc).timestamp(),
    }
    comps["mqtt"] = {
        "component": "mqtt",
        "online": get_publisher().is_connected,
        "detail": "broker connection",
        "last_seen": datetime.now(timezone.utc).timestamp(),
    }
    cams = state.camera_snapshot(settings.camera_timeout_s)
    online = sum(1 for c in cams.values() if c["online"])
    total = db.query(Camera).count()

    # Critical-event metrics for today (fire/smoke).
    start = _today_start_iso()
    today = db.query(Event).filter(Event.timestamp >= start)
    fire_today = today.filter(Event.object_type == "fire").count()
    smoke_today = today.filter(Event.object_type == "smoke").count()
    critical_today = today.filter(Event.critical.is_(True)).count()
    critical_unack = (
        today.filter(Event.critical.is_(True))
        .filter(Event.acknowledged.is_(False))
        .count()
    )

    statuses = [
        ComponentStatus(
            component=c["component"],
            online=c["online"],
            detail=c["detail"],
            last_seen=(
                datetime.fromtimestamp(c["last_seen"], timezone.utc).isoformat()
                if c["last_seen"]
                else None
            ),
        )
        for c in comps.values()
    ]
    return SystemHealth(
        components=statuses,
        cameras_online=online,
        cameras_total=total,
        fire_today=fire_today,
        smoke_today=smoke_today,
        critical_today=critical_today,
        critical_unacknowledged=critical_unack,
    )


@router.get("/status")
def quick_status(_=Depends(get_current_user)):
    return {
        "armed": state.armed,
        "mqtt_connected": get_publisher().is_connected,
    }


@router.post("/arm")
def set_arm(armed: bool, _=Depends(require_role("operator"))):
    state.set_armed(armed)
    get_publisher().publish_status({"component": "system", "armed": armed}, retain=True)
    return {"armed": armed}


@router.post("/control/mute")
def mute(muted: bool, _=Depends(require_role("operator"))):
    """Remote mute/unmute the ESP32 alert node (Priority 12)."""
    get_publisher().publish_control({"command": "mute", "value": muted})
    return {"muted": muted}


@router.post("/control/test")
def test_alert(pattern: str = "siren", _=Depends(require_role("operator"))):
    get_publisher().publish_control({"command": "test", "pattern": pattern})
    return {"test": pattern}


@router.post("/control/record")
def manual_record(camera_id: int, seconds: int = 20, _=Depends(require_role("operator"))):
    """Trigger a manual recording. Published on alert/control; the recording
    service captures the clip from that camera's stream (reuses the existing
    event-recording path — no new pipeline)."""
    get_publisher().publish_control(
        {"command": "record", "camera_id": camera_id, "seconds": seconds}
    )
    return {"recording": camera_id, "seconds": seconds}
