"""
Backend client for the fire-detection service.

  - Posts fire/smoke events to the Fire Safety subsystem
    (/firesafety/internal/event) via a non-blocking queue + worker thread.
  - Periodically fetches this camera's per-camera fire/smoke enable flags from
    /cameras/{id} so the Flutter toggles take effect with no restart.
  - Sends a component heartbeat so the platform health view sees this service.
"""
from __future__ import annotations

import logging
import queue
import threading
import time
from typing import List

import requests

from config import BackendConfig

logger = logging.getLogger("backend_client")


class BackendClient:
    def __init__(self, cfg: BackendConfig, camera_id: int):
        self.cfg = cfg
        self.camera_id = camera_id
        self._q: "queue.Queue[dict]" = queue.Queue(maxsize=200)
        self._running = threading.Event()
        self._threads: List[threading.Thread] = []
        self._session = requests.Session()
        self._lock = threading.Lock()
        self._fire_enabled = True
        self._smoke_enabled = True

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.cfg.auth_token}"} if self.cfg.auth_token else {}

    def start(self) -> None:
        self._running.set()
        for target, name in ((self._send_loop, "sender"), (self._config_loop, "config")):
            t = threading.Thread(target=target, name=name, daemon=True)
            t.start()
            self._threads.append(t)
        logger.info("Backend client started -> %s", self.cfg.base_url)

    def stop(self) -> None:
        self._running.clear()
        for t in self._threads:
            t.join(timeout=3.0)

    @property
    def fire_enabled(self) -> bool:
        with self._lock:
            return self._fire_enabled

    @property
    def smoke_enabled(self) -> bool:
        with self._lock:
            return self._smoke_enabled

    def enqueue_event(self, event: dict) -> None:
        try:
            self._q.put_nowait(event)
        except queue.Full:
            try:
                self._q.get_nowait()
                self._q.put_nowait(event)
            except queue.Empty:
                pass

    def _send_loop(self) -> None:
        url = self.cfg.base_url.rstrip("/") + self.cfg.event_path
        comp_url = self.cfg.base_url.rstrip("/") + self.cfg.component_path
        last_hb = 0.0
        while self._running.is_set():
            try:
                event = self._q.get(timeout=1.0)
            except queue.Empty:
                event = None
            if event is not None:
                try:
                    r = self._session.post(url, json=event, timeout=self.cfg.request_timeout_s)
                    if r.status_code // 100 != 2:
                        self.enqueue_event(event)
                        time.sleep(1.0)
                except requests.RequestException:
                    self.enqueue_event(event)
                    time.sleep(1.0)
            now = time.time()
            if now - last_hb > 10.0:
                last_hb = now
                try:
                    self._session.post(
                        comp_url,
                        json={"component": "fire-detection", "online": True,
                              "detail": f"cam{self.camera_id}"},
                        timeout=self.cfg.request_timeout_s,
                    )
                except requests.RequestException:
                    pass

    def _config_loop(self) -> None:
        url = self.cfg.base_url.rstrip("/") + f"{self.cfg.camera_path}/{self.camera_id}"
        while self._running.is_set():
            try:
                r = self._session.get(url, headers=self._headers(),
                                      timeout=self.cfg.request_timeout_s)
                if r.status_code == 200:
                    cam = r.json()
                    with self._lock:
                        self._fire_enabled = cam.get("fire_detection_enabled", True)
                        self._smoke_enabled = cam.get("smoke_detection_enabled", True)
            except (requests.RequestException, ValueError):
                pass
            time.sleep(self.cfg.config_refresh_s)
