"""In-memory runtime state shared across requests/threads (V2)."""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Dict


@dataclass
class _CamHealth:
    camera_connected: bool = False
    fps: float = 0.0
    queue_depth: int = 0
    last_seen: float = 0.0


@dataclass
class _CompHealth:
    online: bool = False
    detail: str = ""
    last_seen: float = 0.0


class SystemState:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._armed = True
        self._cams: Dict[int, _CamHealth] = {}
        self._comps: Dict[str, _CompHealth] = {}

    @property
    def armed(self) -> bool:
        with self._lock:
            return self._armed

    def set_armed(self, v: bool) -> None:
        with self._lock:
            self._armed = v

    def record_camera(self, cam_id: int, connected: bool, fps: float, qd: int) -> None:
        with self._lock:
            self._cams[cam_id] = _CamHealth(connected, fps, qd, time.time())

    def record_component(self, name: str, online: bool, detail: str) -> None:
        with self._lock:
            self._comps[name] = _CompHealth(online, detail, time.time())

    def camera_snapshot(self, timeout_s: float) -> Dict[int, dict]:
        now = time.time()
        with self._lock:
            return {
                cid: {
                    "camera_id": cid,
                    "connected": h.camera_connected,
                    "fps": h.fps,
                    "queue_depth": h.queue_depth,
                    "online": (now - h.last_seen) <= timeout_s,
                    "last_seen": h.last_seen,
                }
                for cid, h in self._cams.items()
            }

    def component_snapshot(self, timeout_s: float) -> Dict[str, dict]:
        now = time.time()
        with self._lock:
            return {
                name: {
                    "component": name,
                    "online": h.online and (now - h.last_seen) <= timeout_s,
                    "detail": h.detail,
                    "last_seen": h.last_seen,
                }
                for name, h in self._comps.items()
            }


state = SystemState()
