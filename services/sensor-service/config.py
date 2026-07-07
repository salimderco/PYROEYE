"""
Environmental Sensor service configuration.

Standalone microservice that subscribes to ESP sensor MQTT topics, keeps the
latest readings + health, marks sensors offline on timeout, and forwards
everything to the backend Fire Safety subsystem. Supports temperature/humidity
now and flame/gas sensors as they come online (same code path).
"""
from __future__ import annotations

import os
import pathlib
from dataclasses import dataclass, field
from typing import List

_env_file = pathlib.Path(__file__).parent / ".env"
if _env_file.exists():
    for _line in _env_file.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _, _v = _line.partition("=")
            if _k.strip() not in os.environ:
                os.environ[_k.strip()] = _v.strip()


def _s(k, d): return os.getenv(k, d)
def _i(k, d):
    try: return int(os.getenv(k, str(d)))
    except (TypeError, ValueError): return d
def _f(k, d):
    try: return float(os.getenv(k, str(d)))
    except (TypeError, ValueError): return d
def _b(k, d): return os.getenv(k, str(d)).strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class MQTTConfig:
    host: str = _s("MQTT_HOST", "127.0.0.1")
    port: int = _i("MQTT_PORT", 1883)
    username: str = _s("MQTT_USERNAME", "")
    password: str = _s("MQTT_PASSWORD", "")
    keepalive: int = _i("MQTT_KEEPALIVE", 30)
    client_id: str = _s("SENSOR_MQTT_CLIENT_ID", "sensor-service-01")
    # Topics to ingest. Extend freely for future sensors.
    topic_dht: str = _s("TOPIC_DHT", "sensor/dht")
    topic_flame: str = _s("TOPIC_FLAME", "sensor/flame")
    topic_gas: str = _s("TOPIC_GAS", "sensor/gas")


@dataclass(frozen=True)
class BackendConfig:
    base_url: str = _s("BACKEND_URL", "http://127.0.0.1:8000")
    reading_path: str = _s("READING_PATH", "/firesafety/internal/reading")
    event_path: str = _s("EVENT_PATH", "/firesafety/internal/event")
    health_path: str = _s("HEALTH_PATH", "/firesafety/internal/health")
    component_path: str = _s("COMPONENT_PATH", "/internal/component-heartbeat")
    request_timeout_s: float = _f("BACKEND_TIMEOUT_S", 3.0)


@dataclass(frozen=True)
class ThresholdConfig:
    """Soft (warning) + hard (critical) alarm thresholds. The ESP node handles
    its own local alarms in real time; the backend records an event here so the
    app can show/trend it and so non-ESP sensors are still covered."""
    temp_warning_c: float = _f("TEMP_WARNING_C", 45.0)
    temp_critical_c: float = _f("TEMP_CRITICAL_C", 55.0)
    gas_warning_ppm: float = _f("GAS_WARNING_PPM", 300.0)
    gas_critical_ppm: float = _f("GAS_CRITICAL_PPM", 600.0)
    # Re-raise the same threshold event at most this often (seconds).
    event_cooldown_s: float = _f("THRESHOLD_EVENT_COOLDOWN_S", 30.0)


@dataclass(frozen=True)
class HealthConfig:
    offline_timeout_s: float = _f("SENSOR_OFFLINE_TIMEOUT_S", 30.0)
    poll_interval_s: float = _f("SENSOR_HEALTH_POLL_S", 5.0)
    # Default sensor identity if a payload omits an id (single-node setups).
    default_sensor_uid: str = _s("DEFAULT_SENSOR_UID", "esp32-alert-01")
    default_location: str = _s("DEFAULT_SENSOR_LOCATION", "")


@dataclass(frozen=True)
class Settings:
    mqtt: MQTTConfig = field(default_factory=MQTTConfig)
    backend: BackendConfig = field(default_factory=BackendConfig)
    thresholds: ThresholdConfig = field(default_factory=ThresholdConfig)
    health: HealthConfig = field(default_factory=HealthConfig)
    log_level: str = _s("LOG_LEVEL", "INFO")


settings = Settings()
