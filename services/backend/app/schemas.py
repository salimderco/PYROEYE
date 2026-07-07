"""Pydantic request/response schemas (V2)."""
from __future__ import annotations

import json
from typing import List, Optional

from pydantic import BaseModel, Field


# ---------------- Auth ----------------
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    username: str


class LoginRequest(BaseModel):
    username: str
    password: str


class UserCreate(BaseModel):
    username: str
    password: str
    role: str = "viewer"


class UserOut(BaseModel):
    id: int
    username: str
    role: str
    active: bool


# ---------------- Cameras ----------------
class CameraIn(BaseModel):
    name: str
    location: str = ""
    rtsp_url: str
    # Optional separated credentials. If given (and rtsp_url has none), they are
    # injected into rtsp_url — supports the "name / url / user / pass" add form
    # while staying backward compatible with URLs that already embed credentials.
    username: Optional[str] = None
    password: Optional[str] = None
    stream_path: str = ""
    enabled: bool = True
    fire_detection_enabled: bool = True
    smoke_detection_enabled: bool = True


class CameraUpdate(BaseModel):
    name: Optional[str] = None
    location: Optional[str] = None
    rtsp_url: Optional[str] = None
    stream_path: Optional[str] = None
    enabled: Optional[bool] = None
    fire_detection_enabled: Optional[bool] = None
    smoke_detection_enabled: Optional[bool] = None
    # Auto-probe metadata (written by the camera-manager).
    codec: Optional[str] = None
    resolution: Optional[str] = None
    source_fps: Optional[float] = None
    bitrate_kbps: Optional[int] = None
    probe_status: Optional[str] = None
    probe_error: Optional[str] = None


class CameraOut(BaseModel):
    id: int
    name: str
    location: str
    rtsp_url: str
    stream_path: str
    enabled: bool
    status: str
    fps: float
    fire_detection_enabled: bool = True
    smoke_detection_enabled: bool = True
    last_heartbeat: Optional[str] = None
    # Auto-probed stream metadata.
    codec: str = ""
    resolution: str = ""
    source_fps: float = 0.0
    bitrate_kbps: int = 0
    probe_status: str = "pending"
    probe_error: str = ""
    # Convenience stream URLs (filled by router).
    webrtc_url: Optional[str] = None
    hls_url: Optional[str] = None
    rtsp_proxy_url: Optional[str] = None


# ---------------- Events ----------------
class EventIn(BaseModel):
    event_type: str
    object_type: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    camera_id: int
    timestamp: str
    bounding_box: List[int] = Field(..., min_length=4, max_length=4)
    track_id: Optional[int] = None
    zone_id: Optional[int] = None
    line_id: Optional[int] = None
    direction: Optional[str] = None
    # Marked critical by the AI service (fire/smoke). The backend also derives
    # this from event_type, so older producers still work.
    critical: bool = False
    # Optional inline snapshot (base64 jpg) the AI service captured.
    snapshot_b64: Optional[str] = None


class EventOut(BaseModel):
    id: int
    event_type: str
    object_type: str
    confidence: float
    camera_id: int
    track_id: Optional[int]
    zone_id: Optional[int]
    line_id: Optional[int]
    direction: Optional[str]
    timestamp: str
    bounding_box: List[int]
    critical: bool = False
    published: bool
    acknowledged: bool
    false_positive: bool
    snapshot_id: Optional[int] = None

    @classmethod
    def from_row(cls, row) -> "EventOut":
        return cls(
            id=row.id,
            event_type=row.event_type,
            object_type=row.object_type,
            confidence=row.confidence,
            camera_id=row.camera_id,
            track_id=row.track_id,
            zone_id=row.zone_id,
            line_id=row.line_id,
            direction=row.direction,
            timestamp=row.timestamp,
            bounding_box=json.loads(row.bounding_box),
            critical=bool(getattr(row, "critical", False)),
            published=row.published,
            acknowledged=row.acknowledged,
            false_positive=row.false_positive,
            snapshot_id=row.snapshot.id if row.snapshot else None,
        )


# ---------------- Snapshots ----------------
class SnapshotOut(BaseModel):
    id: int
    event_id: Optional[int]
    camera_id: int
    object_type: Optional[str]
    confidence: Optional[float]
    timestamp: str
    url: str  # served path


# ---------------- Recordings ----------------
class RecordingOut(BaseModel):
    id: int
    camera_id: int
    event_id: Optional[int]
    mode: str
    start_time: str
    end_time: Optional[str]
    duration_s: float
    url: str


# ---------------- Zones / Lines ----------------
class ZoneIn(BaseModel):
    camera_id: int
    name: str
    zone_type: str = "restricted"
    polygon: List[List[float]]  # normalized [[x,y],...]
    enabled: bool = True


class ZoneOut(ZoneIn):
    id: int


class LineIn(BaseModel):
    camera_id: int
    name: str
    a: List[float]  # [x,y] normalized
    b: List[float]
    enabled: bool = True


class LineOut(LineIn):
    id: int


# ---------------- Acknowledgment ----------------
class AckRequest(BaseModel):
    action: str  # acknowledge|false_positive|note
    note: str = ""


# ---------------- Analytics ----------------
class AnalyticsSummary(BaseModel):
    detections_today: int
    persons_today: int
    vehicles_today: int
    alerts_today: int
    fire_today: int = 0
    smoke_today: int = 0
    critical_today: int = 0
    avg_fps: float
    cameras_online: int
    cameras_total: int
    trend: List[dict]  # [{hour:int, count:int}, ...]
    # Hourly critical (fire/smoke) trend, same 24-bucket shape as `trend`.
    critical_trend: List[dict] = []


# ---------------- Health ----------------
class ComponentStatus(BaseModel):
    component: str
    online: bool
    detail: str
    last_seen: Optional[str]


class SystemHealth(BaseModel):
    components: List[ComponentStatus]
    cameras_online: int
    cameras_total: int
    # Critical-event metrics (fire/smoke) over the last 24h for at-a-glance health.
    fire_today: int = 0
    smoke_today: int = 0
    critical_today: int = 0
    critical_unacknowledged: int = 0


# ---------------- Internal (AI -> backend) ----------------
class HeartbeatIn(BaseModel):
    camera_id: int
    camera_connected: bool
    fps: float = 0.0
    queue_depth: int = 0


class ComponentHeartbeatIn(BaseModel):
    component: str
    online: bool = True
    detail: str = ""
