"""
Fire Safety ORM tables (isolated, additive).

Three brand-new tables — none of the existing surveillance tables are touched.
SQLAlchemy's create_all() builds these fresh on startup; no manual migration is
needed because we never ALTER an existing table here.

  - fire_safety_events : fire/smoke/flame/gas/heat events (parallel to `events`)
  - sensors            : sensor registry + latest reading + health status
  - sensor_readings    : time-series history of sensor readings
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text
from sqlalchemy.sql import func

from database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class FireSafetyEvent(Base):
    """A fire-safety alert from any source (camera AI, flame sensor, gas sensor,
    over-temperature). Kept separate from the surveillance `events` table so the
    fire-safety subsystem is fully isolated."""

    __tablename__ = "fire_safety_events"

    id = Column(Integer, primary_key=True, index=True)
    # "ai" (camera), "flame", "gas", "heat", "manual"
    source = Column(String(24), index=True, nullable=False)
    # "fire" | "smoke" | "flame" | "gas" | "heat"
    kind = Column(String(16), index=True, nullable=False)
    severity = Column(String(16), default="critical", index=True)  # critical|warning
    camera_id = Column(Integer, index=True, nullable=True)
    sensor_uid = Column(String(64), index=True, nullable=True)
    confidence = Column(Float, default=1.0)
    value = Column(Float, nullable=True)        # e.g. gas ppm / temperature °C
    snapshot_path = Column(Text, nullable=True)  # relative path under snapshots dir
    message = Column(Text, default="")
    timestamp = Column(String(40), nullable=False, index=True)
    acknowledged = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Sensor(Base):
    """Registry of known environmental sensors + their latest values + health."""

    __tablename__ = "sensors"

    id = Column(Integer, primary_key=True, index=True)
    sensor_uid = Column(String(64), unique=True, index=True, nullable=False)
    kind = Column(String(24), default="environmental")  # dht|flame|gas|environmental
    name = Column(String(120), default="")
    location = Column(String(160), default="")
    online = Column(Boolean, default=False, index=True)
    last_seen = Column(DateTime(timezone=True), nullable=True)
    # Latest reading values (null until first reading of that metric arrives).
    last_temperature = Column(Float, nullable=True)
    last_humidity = Column(Float, nullable=True)
    last_flame = Column(Boolean, nullable=True)
    last_gas = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class SensorReading(Base):
    """Time-series history row. One row per ingested reading bundle; per-metric
    columns are null when that sensor doesn't report that metric."""

    __tablename__ = "sensor_readings"

    id = Column(Integer, primary_key=True, index=True)
    sensor_uid = Column(String(64), index=True, nullable=False)
    temperature = Column(Float, nullable=True)
    humidity = Column(Float, nullable=True)
    flame = Column(Boolean, nullable=True)
    gas = Column(Float, nullable=True)
    timestamp = Column(String(40), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
