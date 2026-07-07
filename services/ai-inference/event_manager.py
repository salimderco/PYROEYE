"""
Event manager (V2).

Builds the final event JSON dispatched to the backend, for two sources:
  1. Confirmed detection alerts (from SmartFilter) -> PERSON_DETECTED / VEHICLE_DETECTED
  2. Analytics events (from AnalyticsEngine) -> zone/line event types

A snapshot is attached for the highest-value events (detections + intrusions).
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, Optional

from detector import CRITICAL_OBJECT_TYPES, TrackedDetection

EVENT_TYPE_MAP: Dict[str, str] = {
    "person": "PERSON_DETECTED",
    "car": "VEHICLE_DETECTED",
    "bus": "VEHICLE_DETECTED",
    "truck": "VEHICLE_DETECTED",
    "fire": "FIRE_DETECTED",
    "smoke": "SMOKE_DETECTED",
}

# Critical event types — fire & smoke. Mirrored on the backend so it can bypass
# the arm gate and flag the row.
CRITICAL_EVENT_TYPES = {"FIRE_DETECTED", "SMOKE_DETECTED"}

SNAPSHOT_EVENT_TYPES = {
    "PERSON_DETECTED",
    "VEHICLE_DETECTED",
    "INTRUSION_ALERT",
    "LINE_CROSSING",
    "FIRE_DETECTED",
    "SMOKE_DETECTED",
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_detection_event(
    det: TrackedDetection, camera_id: int, snapshot_b64: Optional[str]
) -> dict:
    return {
        "event_type": EVENT_TYPE_MAP.get(det.object_type, "PERSON_DETECTED"),
        "object_type": det.object_type,
        "confidence": det.confidence,
        "camera_id": camera_id,
        "track_id": det.track_id,
        "zone_id": None,
        "line_id": None,
        "direction": None,
        "timestamp": _now_iso(),
        "bounding_box": det.bounding_box,
        "snapshot_b64": snapshot_b64,
        "critical": det.object_type in CRITICAL_OBJECT_TYPES,
    }


def finalize_analytics_event(
    raw: dict, camera_id: int, snapshot_b64: Optional[str]
) -> dict:
    return {
        "event_type": raw["event_type"],
        "object_type": raw["object_type"],
        "confidence": raw["confidence"],
        "camera_id": camera_id,
        "track_id": raw.get("track_id"),
        "zone_id": raw.get("zone_id"),
        "line_id": raw.get("line_id"),
        "direction": raw.get("direction"),
        "timestamp": _now_iso(),
        "bounding_box": raw["bounding_box"],
        "snapshot_b64": snapshot_b64
        if raw["event_type"] in SNAPSHOT_EVENT_TYPES
        else None,
        "critical": raw["event_type"] in CRITICAL_EVENT_TYPES,
    }
