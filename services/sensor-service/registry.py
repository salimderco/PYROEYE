"""
In-memory sensor registry: latest values, health (online/offline by timeout),
and threshold-based fire-safety event derivation with per-event cooldown.

This service is the authority on sensor health: it marks a sensor offline if no
reading arrives within the configured timeout and notifies the backend.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from config import ThresholdConfig


@dataclass
class SensorState:
    sensor_uid: str
    kind: str = "environmental"
    location: str = ""
    online: bool = False
    last_seen: float = 0.0
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    flame: Optional[bool] = None
    gas: Optional[float] = None


class SensorRegistry:
    def __init__(self, thresholds: ThresholdConfig):
        self._lock = threading.Lock()
        self._sensors: Dict[str, SensorState] = {}
        self._th = thresholds
        # (sensor_uid, kind) -> last event monotonic time, for cooldown.
        self._last_event: Dict[tuple, float] = {}

    def record(self, sensor_uid: str, *, kind: str = "environmental",
               location: str = "", temperature=None, humidity=None,
               flame=None, gas=None) -> SensorState:
        with self._lock:
            s = self._sensors.get(sensor_uid)
            if s is None:
                s = SensorState(sensor_uid=sensor_uid)
                self._sensors[sensor_uid] = s
            if kind:
                s.kind = kind
            if location:
                s.location = location
            if temperature is not None:
                s.temperature = temperature
            if humidity is not None:
                s.humidity = humidity
            if flame is not None:
                s.flame = flame
            if gas is not None:
                s.gas = gas
            s.online = True
            s.last_seen = time.time()
            return s

    def evaluate_thresholds(self, s: SensorState) -> List[dict]:
        """Return fire-safety events implied by this sensor's latest values,
        respecting a per-(sensor,kind) cooldown so we don't spam."""
        events: List[dict] = []
        now = time.monotonic()

        def emit(kind: str, severity: str, value, message: str):
            key = (s.sensor_uid, kind)
            if now - self._last_event.get(key, 0.0) < self._th.event_cooldown_s:
                return
            self._last_event[key] = now
            events.append({
                "source": kind if kind in ("flame", "gas", "heat") else "heat",
                "kind": kind,
                "severity": severity,
                "sensor_uid": s.sensor_uid,
                "value": value,
                "confidence": 1.0,
                "message": message,
            })

        if s.flame is True:
            emit("flame", "critical", 1.0,
                 f"Flame detected by {s.sensor_uid}")
        if s.gas is not None:
            if s.gas >= self._th.gas_critical_ppm:
                emit("gas", "critical", s.gas,
                     f"Gas critical: {s.gas:.0f}ppm on {s.sensor_uid}")
            elif s.gas >= self._th.gas_warning_ppm:
                emit("gas", "warning", s.gas,
                     f"Gas elevated: {s.gas:.0f}ppm on {s.sensor_uid}")
        if s.temperature is not None:
            if s.temperature >= self._th.temp_critical_c:
                emit("heat", "critical", s.temperature,
                     f"Over-temperature: {s.temperature:.0f}°C on {s.sensor_uid}")
            elif s.temperature >= self._th.temp_warning_c:
                emit("heat", "warning", s.temperature,
                     f"High temperature: {s.temperature:.0f}°C on {s.sensor_uid}")
        return events

    def sweep_offline(self, timeout_s: float) -> List[str]:
        """Flip sensors with no recent reading to offline; return their uids."""
        now = time.time()
        flipped: List[str] = []
        with self._lock:
            for s in self._sensors.values():
                if s.online and (now - s.last_seen) > timeout_s:
                    s.online = False
                    flipped.append(s.sensor_uid)
        return flipped
