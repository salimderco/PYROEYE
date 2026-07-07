"""Backend configuration (V2) loaded from environment variables."""
from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass, field
from typing import Dict

log = logging.getLogger("config")

# Characters that are legal in a hostname / IP literal. Anything else
# (whitespace, zero-width / combining Unicode marks, smart quotes, etc.) is
# stripped so it can never leak into a synthesized stream URL and make the
# host unresolvable. A misconfigured MEDIAMTX_HOST is the single most common
# cause of "the stream URL looks correct but the player can't connect".
_HOST_ALLOWED = re.compile(r"[^A-Za-z0-9._:\-\[\]]")


def _s(k: str, d: str) -> str:
    return os.getenv(k, d)


def _host(k: str, d: str) -> str:
    """Read a host env var and strip any character not valid in a hostname."""
    raw = os.getenv(k, d)
    cleaned = _HOST_ALLOWED.sub("", raw.strip())
    if cleaned != raw:
        log.warning(
            "Sanitized %s: %r -> %r (removed %d invalid char(s))",
            k, raw, cleaned, len(raw) - len(cleaned),
        )
    return cleaned


def _i(k: str, d: int) -> int:
    try:
        return int(os.getenv(k, str(d)))
    except (TypeError, ValueError):
        return d


def _f(k: str, d: float) -> float:
    try:
        return float(os.getenv(k, str(d)))
    except (TypeError, ValueError):
        return d


def _b(k: str, d: bool) -> bool:
    return os.getenv(k, str(d)).strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class MQTTConfig:
    host: str = _host("MQTT_HOST", "127.0.0.1")
    port: int = _i("MQTT_PORT", 1883)
    username: str = _s("MQTT_USERNAME", "")
    password: str = _s("MQTT_PASSWORD", "")
    keepalive: int = _i("MQTT_KEEPALIVE", 30)
    client_id: str = _s("MQTT_CLIENT_ID", "surveillance-backend")
    qos: int = _i("MQTT_QOS", 1)


@dataclass(frozen=True)
class AuthConfig:
    # CHANGE THIS in production. Generate with: openssl rand -hex 32
    secret_key: str = _s("JWT_SECRET", "CHANGE_ME_dev_only_secret_key")
    algorithm: str = _s("JWT_ALGORITHM", "HS256")
    access_token_minutes: int = _i("JWT_EXPIRE_MINUTES", 720)
    # Seed admin created on first boot if no users exist.
    bootstrap_admin_user: str = _s("BOOTSTRAP_ADMIN_USER", "admin")
    bootstrap_admin_pass: str = _s("BOOTSTRAP_ADMIN_PASS", "admin")


@dataclass(frozen=True)
class StorageConfig:
    snapshots_dir: str = _s("SNAPSHOTS_DIR", "./storage/snapshots")
    recordings_dir: str = _s("RECORDINGS_DIR", "./storage/recordings")


@dataclass(frozen=True)
class MediaMTXConfig:
    host: str = _host("MEDIAMTX_HOST", "127.0.0.1")
    rtsp_port: int = _i("MEDIAMTX_RTSP_PORT", 8554)
    hls_port: int = _i("MEDIAMTX_HLS_PORT", 8888)
    webrtc_port: int = _i("MEDIAMTX_WEBRTC_PORT", 8889)


@dataclass(frozen=True)
class Settings:
    database_url: str = _s("DATABASE_URL", "sqlite:///./surveillance.db")
    camera_timeout_s: float = _f("CAMERA_TIMEOUT_S", 30.0)
    component_timeout_s: float = _f("COMPONENT_TIMEOUT_S", 30.0)
    log_level: str = _s("LOG_LEVEL", "INFO")
    # Critical-event behavior (fire/smoke). When True, critical alerts dispatch
    # to MQTT/WebSocket/ESP32 even while the system is DISARMED — a fire is a
    # fire regardless of arm state.
    critical_bypass_arm: bool = _b("CRITICAL_BYPASS_ARM", True)
    mqtt: MQTTConfig = field(default_factory=MQTTConfig)
    auth: AuthConfig = field(default_factory=AuthConfig)
    storage: StorageConfig = field(default_factory=StorageConfig)
    mediamtx: MediaMTXConfig = field(default_factory=MediaMTXConfig)
    # Event types treated as critical (fire/smoke).
    critical_event_types: frozenset = field(
        default_factory=lambda: frozenset({"FIRE_DETECTED", "SMOKE_DETECTED"})
    )
    # event_type -> mqtt alert topic suffix
    event_topic_map: Dict[str, str] = field(
        default_factory=lambda: {
            "PERSON_DETECTED": "alert/person",
            "VEHICLE_DETECTED": "alert/vehicle",
            "INTRUSION_ALERT": "alert/intrusion",
            "VEHICLE_ENTRY": "alert/vehicle",
            "VEHICLE_EXIT": "alert/vehicle",
            "PERSON_ENTRY": "alert/person",
            "PERSON_EXIT": "alert/person",
            "LINE_CROSSING": "alert/intrusion",
            "FIRE_DETECTED": "alert/fire",
            "SMOKE_DETECTED": "alert/smoke",
        }
    )


settings = Settings()
