"""Pydantic schemas for the Fire Safety subsystem (isolated)."""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


# ---------------- Ingest (microservices -> backend, trusted LAN) ----------------
class SensorReadingIn(BaseModel):
    """A bundle of readings from one sensor at one moment. Any subset of metrics
    may be present (a DHT node sends temp+humidity; a flame node sends flame)."""

    sensor_uid: str
    kind: str = "environmental"
    name: Optional[str] = None
    location: Optional[str] = None
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    flame: Optional[bool] = None
    gas: Optional[float] = None
    timestamp: Optional[str] = None


class SensorHealthIn(BaseModel):
    sensor_uid: str
    online: bool
    detail: str = ""


class FireSafetyEventIn(BaseModel):
    source: str                       # ai|flame|gas|heat|manual
    kind: str                         # fire|smoke|flame|gas|heat
    severity: str = "critical"
    camera_id: Optional[int] = None
    sensor_uid: Optional[str] = None
    confidence: float = Field(1.0, ge=0.0, le=1.0)
    value: Optional[float] = None
    message: str = ""
    timestamp: Optional[str] = None
    snapshot_b64: Optional[str] = None


# ---------------- Read models (backend -> Flutter) ----------------
class SensorOut(BaseModel):
    sensor_uid: str
    kind: str
    name: str
    location: str
    online: bool
    last_seen: Optional[str] = None
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    flame: Optional[bool] = None
    gas: Optional[float] = None


class SensorReadingOut(BaseModel):
    timestamp: str
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    flame: Optional[bool] = None
    gas: Optional[float] = None


class FireSafetyEventOut(BaseModel):
    id: int
    source: str
    kind: str
    severity: str
    camera_id: Optional[int] = None
    sensor_uid: Optional[str] = None
    confidence: float
    value: Optional[float] = None
    message: str
    timestamp: str
    acknowledged: bool
    snapshot_url: Optional[str] = None

    @classmethod
    def from_row(cls, row) -> "FireSafetyEventOut":
        return cls(
            id=row.id,
            source=row.source,
            kind=row.kind,
            severity=row.severity,
            camera_id=row.camera_id,
            sensor_uid=row.sensor_uid,
            confidence=row.confidence,
            value=row.value,
            message=row.message or "",
            timestamp=row.timestamp,
            acknowledged=bool(row.acknowledged),
            snapshot_url=(
                f"/firesafety/events/{row.id}/snapshot" if row.snapshot_path else None
            ),
        )


class FireSafetySummary(BaseModel):
    fire_today: int = 0
    smoke_today: int = 0
    flame_today: int = 0
    gas_today: int = 0
    critical_today: int = 0
    unacknowledged: int = 0
    sensors_total: int = 0
    sensors_online: int = 0
    thresholds: dict = {}


class AckIn(BaseModel):
    note: str = ""
