"""
V2 ORM tables.

New/changed vs V1:
  - cameras            (Priority 10/16: camera management)
  - events             (extended: track_id, zone_id, line_id, ack workflow)
  - snapshots          (Priority 2)
  - recordings         (Priority 11/16)
  - zones              (Priority 7)
  - lines              (Priority 8)
  - users              (Priority 13: JWT auth + roles)
  - acknowledgments    (Priority 14: audit trail)
  - component_health   (Priority 15)
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Camera(Base):
    __tablename__ = "cameras"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    location = Column(String(200), default="")
    rtsp_url = Column(Text, nullable=False)
    # MediaMTX path name this camera is published under (for client streams).
    stream_path = Column(String(120), default="")
    enabled = Column(Boolean, default=True)
    status = Column(String(16), default="unknown")  # online|offline|unknown
    last_heartbeat = Column(DateTime(timezone=True), nullable=True)
    fps = Column(Float, default=0.0)
    # Per-camera critical-detection toggles (fire & smoke). The AI service reads
    # these from the camera record so operators can enable/disable per camera.
    fire_detection_enabled = Column(Boolean, default=True, nullable=False)
    smoke_detection_enabled = Column(Boolean, default=True, nullable=False)
    # Auto-probed stream metadata (filled by the camera-manager via ffprobe on the
    # host). Additive/optional — the core platform works if these stay empty.
    codec = Column(String(32), default="")
    resolution = Column(String(20), default="")           # e.g. "1920x1080"
    source_fps = Column(Float, default=0.0)               # declared stream fps
    bitrate_kbps = Column(Integer, default=0)
    probe_status = Column(String(16), default="pending")  # pending|ok|error
    probe_error = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Event(Base):
    __tablename__ = "events"
    id = Column(Integer, primary_key=True, index=True)
    event_type = Column(String(32), index=True, nullable=False)
    object_type = Column(String(16), index=True, nullable=False)
    confidence = Column(Float, nullable=False)
    camera_id = Column(Integer, index=True, nullable=False)
    track_id = Column(Integer, index=True, nullable=True)
    zone_id = Column(Integer, ForeignKey("zones.id"), nullable=True)
    line_id = Column(Integer, ForeignKey("lines.id"), nullable=True)
    direction = Column(String(8), nullable=True)  # in|out for crossings
    timestamp = Column(String(40), nullable=False)
    bounding_box = Column(Text, nullable=False)  # JSON [x1,y1,x2,y2]
    # Critical events (fire/smoke) — flagged for reporting + arm-bypass dispatch.
    critical = Column(Boolean, default=False, index=True, nullable=False)
    published = Column(Boolean, default=False)
    # Acknowledgment workflow
    acknowledged = Column(Boolean, default=False, index=True)
    false_positive = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    snapshot = relationship("Snapshot", back_populates="event", uselist=False)
    acks = relationship("Acknowledgment", back_populates="event")


class Snapshot(Base):
    __tablename__ = "snapshots"
    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("events.id"), index=True)
    camera_id = Column(Integer, index=True, nullable=False)
    path = Column(Text, nullable=False)            # relative path on disk
    object_type = Column(String(16))
    confidence = Column(Float)
    timestamp = Column(String(40), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    event = relationship("Event", back_populates="snapshot")


class Recording(Base):
    __tablename__ = "recordings"
    id = Column(Integer, primary_key=True, index=True)
    camera_id = Column(Integer, index=True, nullable=False)
    event_id = Column(Integer, ForeignKey("events.id"), nullable=True)
    mode = Column(String(16), default="event")     # continuous|motion|event
    path = Column(Text, nullable=False)
    start_time = Column(String(40), nullable=False)
    end_time = Column(String(40), nullable=True)
    duration_s = Column(Float, default=0.0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Zone(Base):
    __tablename__ = "zones"
    id = Column(Integer, primary_key=True, index=True)
    camera_id = Column(Integer, index=True, nullable=False)
    name = Column(String(120), nullable=False)
    zone_type = Column(String(24), default="restricted")  # restricted|parking|entry|exit
    # Polygon as JSON list of [x,y] in NORMALIZED 0..1 coords (resolution-independent).
    polygon = Column(Text, nullable=False)
    enabled = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Line(Base):
    __tablename__ = "lines"
    id = Column(Integer, primary_key=True, index=True)
    camera_id = Column(Integer, index=True, nullable=False)
    name = Column(String(120), nullable=False)
    # Two endpoints as normalized coords: {"a":[x,y],"b":[x,y]}.
    geometry = Column(Text, nullable=False)
    # Which crossing direction is "in" relative to the line normal.
    enabled = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(80), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(16), default="viewer")  # admin|operator|viewer
    active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Acknowledgment(Base):
    __tablename__ = "acknowledgments"
    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("events.id"), index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    username = Column(String(80))
    action = Column(String(24))  # acknowledge|false_positive|note
    note = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    event = relationship("Event", back_populates="acks")


class ComponentHealth(Base):
    __tablename__ = "component_health"
    id = Column(Integer, primary_key=True, index=True)
    component = Column(String(40), unique=True, index=True)  # mqtt|yolo|esp32|backend
    online = Column(Boolean, default=False)
    detail = Column(Text, default="")
    last_seen = Column(DateTime(timezone=True), nullable=True)
