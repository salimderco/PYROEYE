"""
Backend client (V2).

  - Async event sending via bounded queue + worker thread (non-blocking loop).
  - Camera heartbeat (fps, connection).
  - Component heartbeat (reports the YOLO service as a monitored component).
  - Periodic config fetch of zones + lines for this camera.
"""
from __future__ import annotations

import logging
import queue
import threading
import time
from typing import List, Optional

import requests

from config import BackendConfig

logger = logging.getLogger("backend_client")


class BackendClient:
    def __init__(self, cfg: BackendConfig, camera_id: int):
        self.cfg = cfg
        self.camera_id = camera_id
        self._q: "queue.Queue[dict]" = queue.Queue(maxsize=cfg.offline_queue_size)
        self._running = threading.Event()
        self._threads: List[threading.Thread] = []
        self._session = requests.Session()
        self._camera_connected = False
        self._fps = 0.0
        self._zones: List[dict] = []
        self._lines: List[dict] = []
        # Per-camera critical-detection toggles, refreshed from the backend so
        # the Flutter per-camera switches take effect with no restart. Default on.
        self._fire_enabled = True
        self._smoke_enabled = True
        self._cfg_lock = threading.Lock()

    def _headers(self) -> dict:
        if self.cfg.auth_token:
            return {"Authorization": f"Bearer {self.cfg.auth_token}"}
        return {}

    def start(self) -> None:
        self._running.set()
        for target, name in (
            (self._send_loop, "sender"),
            (self._heartbeat_loop, "heartbeat"),
            (self._config_loop, "config"),
        ):
            t = threading.Thread(target=target, name=name, daemon=True)
            t.start()
            self._threads.append(t)
        logger.info("Backend client started -> %s", self.cfg.base_url)

    def stop(self) -> None:
        self._running.clear()
        for t in self._threads:
            t.join(timeout=3.0)

    # ---- inputs from main loop ----
    def set_camera_connected(self, v: bool) -> None:
        self._camera_connected = v

    def set_fps(self, fps: float) -> None:
        self._fps = fps

    def enqueue_event(self, event: dict) -> None:
        try:
            self._q.put_nowait(event)
        except queue.Full:
            try:
                self._q.get_nowait()
                self._q.put_nowait(event)
            except queue.Empty:
                pass

    @property
    def zones(self) -> List[dict]:
        with self._cfg_lock:
            return list(self._zones)

    @property
    def lines(self) -> List[dict]:
        with self._cfg_lock:
            return list(self._lines)

    @property
    def fire_enabled(self) -> bool:
        with self._cfg_lock:
            return self._fire_enabled

    @property
    def smoke_enabled(self) -> bool:
        with self._cfg_lock:
            return self._smoke_enabled

    # ---- workers ----
    def _send_loop(self) -> None:
        url = self.cfg.base_url.rstrip("/") + self.cfg.events_path
        while self._running.is_set():
            try:
                event = self._q.get(timeout=1.0)
            except queue.Empty:
                continue
            try:
                r = self._session.post(
                    url, json=event, timeout=self.cfg.request_timeout_s
                )
                if r.status_code // 100 != 2:
                    self.enqueue_event(event)
                    time.sleep(1.0)
            except requests.RequestException:
                self.enqueue_event(event)
                time.sleep(1.0)

    def _heartbeat_loop(self) -> None:
        base = self.cfg.base_url.rstrip("/")
        while self._running.is_set():
            try:
                self._session.post(
                    base + self.cfg.heartbeat_path,
                    json={
                        "camera_id": self.camera_id,
                        "camera_connected": self._camera_connected,
                        "fps": round(self._fps, 2),
                        "queue_depth": self._q.qsize(),
                    },
                    timeout=self.cfg.request_timeout_s,
                )
                self._session.post(
                    base + self.cfg.component_path,
                    json={"component": "yolo", "online": True,
                          "detail": f"cam{self.camera_id} {self._fps:.1f}fps"},
                    timeout=self.cfg.request_timeout_s,
                )
            except requests.RequestException:
                pass
            time.sleep(self.cfg.heartbeat_interval_s)

    def _config_loop(self) -> None:
        base = self.cfg.base_url.rstrip("/")
        while self._running.is_set():
            try:
                zr = self._session.get(
                    base + self.cfg.zones_path,
                    params={"camera_id": self.camera_id},
                    headers=self._headers(),
                    timeout=self.cfg.request_timeout_s,
                )
                lr = self._session.get(
                    base + self.cfg.lines_path,
                    params={"camera_id": self.camera_id},
                    headers=self._headers(),
                    timeout=self.cfg.request_timeout_s,
                )
                if zr.status_code == 200 and lr.status_code == 200:
                    with self._cfg_lock:
                        self._zones = zr.json()
                        self._lines = lr.json()
                # Per-camera fire/smoke enable flags (Priority: critical events).
                cr = self._session.get(
                    base + f"/cameras/{self.camera_id}",
                    headers=self._headers(),
                    timeout=self.cfg.request_timeout_s,
                )
                if cr.status_code == 200:
                    cam = cr.json()
                    with self._cfg_lock:
                        self._fire_enabled = cam.get("fire_detection_enabled", True)
                        self._smoke_enabled = cam.get("smoke_detection_enabled", True)
            except (requests.RequestException, ValueError):
                pass
            time.sleep(self.cfg.config_refresh_s)
