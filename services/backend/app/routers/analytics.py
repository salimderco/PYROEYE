"""Analytics metrics (Priority 9)."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from config import settings
from database import get_db
from models import Camera, Event
from schemas import AnalyticsSummary
from security import get_current_user
from state import state

router = APIRouter(prefix="/analytics", tags=["analytics"])

PERSON_TYPES = {"person"}
VEHICLE_TYPES = {"car", "bus", "truck"}
ALERT_TYPES = {"INTRUSION_ALERT", "LINE_CROSSING", "FIRE_DETECTED", "SMOKE_DETECTED"}


def _today_start_iso() -> str:
    now = datetime.now(timezone.utc)
    return now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()


@router.get("/summary", response_model=AnalyticsSummary)
def summary(db: Session = Depends(get_db), _=Depends(get_current_user)):
    start = _today_start_iso()
    today = db.query(Event).filter(Event.timestamp >= start)

    detections = today.count()
    persons = today.filter(Event.object_type.in_(PERSON_TYPES)).count()
    vehicles = today.filter(Event.object_type.in_(VEHICLE_TYPES)).count()
    alerts = today.filter(Event.event_type.in_(ALERT_TYPES)).count()
    fires = today.filter(Event.object_type == "fire").count()
    smokes = today.filter(Event.object_type == "smoke").count()
    criticals = today.filter(Event.critical.is_(True)).count()

    cams = state.camera_snapshot(settings.camera_timeout_s)
    online = sum(1 for c in cams.values() if c["online"])
    avg_fps = round(
        sum(c["fps"] for c in cams.values()) / len(cams), 2
    ) if cams else 0.0
    total_cams = db.query(Camera).count()

    # Hourly trend for today (0..23) — all events plus a critical-only series.
    rows = today.with_entities(Event.timestamp, Event.critical).all()
    buckets = [0] * 24
    crit_buckets = [0] * 24
    for ts, is_crit in rows:
        try:
            h = datetime.fromisoformat(ts).astimezone(timezone.utc).hour
        except (ValueError, TypeError):
            continue
        buckets[h] += 1
        if is_crit:
            crit_buckets[h] += 1
    trend = [{"hour": h, "count": buckets[h]} for h in range(24)]
    critical_trend = [{"hour": h, "count": crit_buckets[h]} for h in range(24)]

    return AnalyticsSummary(
        detections_today=detections,
        persons_today=persons,
        vehicles_today=vehicles,
        alerts_today=alerts,
        fire_today=fires,
        smoke_today=smokes,
        critical_today=criticals,
        avg_fps=avg_fps,
        cameras_online=online,
        cameras_total=total_cams,
        trend=trend,
        critical_trend=critical_trend,
    )
