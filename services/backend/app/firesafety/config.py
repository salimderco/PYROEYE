"""
Fire Safety subsystem configuration.

Isolated from the core backend `config.Settings` so the fire-safety module can be
tuned (or disabled) independently. All values come from environment variables
with safe defaults, so the subsystem works out-of-the-box with no .env changes.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Dict


def _f(k: str, d: float) -> float:
    try:
        return float(os.getenv(k, str(d)))
    except (TypeError, ValueError):
        return d


def _i(k: str, d: int) -> int:
    try:
        return int(os.getenv(k, str(d)))
    except (TypeError, ValueError):
        return d


def _b(k: str, d: bool) -> bool:
    return os.getenv(k, str(d)).strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class FireSafetySettings:
    # A sensor is marked OFFLINE if no reading arrives within this many seconds.
    sensor_offline_timeout_s: float = _f("SENSOR_OFFLINE_TIMEOUT_S", 30.0)
    # How often the health monitor re-evaluates sensor online/offline state.
    health_poll_interval_s: float = _f("SENSOR_HEALTH_POLL_S", 5.0)
    # How many history rows to keep per sensor (older rows are pruned). 0 = keep all.
    history_retention_rows: int = _i("SENSOR_HISTORY_RETENTION", 5000)
    # Default alarm thresholds. The standalone sensor service can override these,
    # but the backend also derives critical events from them as a safety net.
    gas_warning_ppm: float = _f("GAS_WARNING_PPM", 300.0)
    gas_critical_ppm: float = _f("GAS_CRITICAL_PPM", 600.0)
    temp_warning_c: float = _f("TEMP_WARNING_C", 45.0)
    temp_critical_c: float = _f("TEMP_CRITICAL_C", 55.0)
    # Whether the backend-side monitor is allowed to run (set False if you want the
    # sensor microservice to be the sole authority on health).
    enable_health_monitor: bool = _b("FIRESAFETY_HEALTH_MONITOR", True)

    # Per-metric unit labels used in API responses.
    units: Dict[str, str] = field(
        default_factory=lambda: {
            "temperature": "°C",
            "humidity": "%",
            "gas": "ppm",
            "flame": "",
        }
    )

    def thresholds(self) -> dict:
        return {
            "gas_warning_ppm": self.gas_warning_ppm,
            "gas_critical_ppm": self.gas_critical_ppm,
            "temp_warning_c": self.temp_warning_c,
            "temp_critical_c": self.temp_critical_c,
            "sensor_offline_timeout_s": self.sensor_offline_timeout_s,
        }


fs_settings = FireSafetySettings()
