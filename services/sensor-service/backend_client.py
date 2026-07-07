"""
Backend client for the Environmental Sensor service.

Forwards readings, threshold-derived fire-safety events, and health flips to the
backend Fire Safety subsystem over HTTP. Non-blocking: a bounded queue + worker
thread so a slow/unavailable backend never stalls MQTT ingestion.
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
    def __init__(self, cfg: BackendConfig):
        self.cfg = cfg
        self._q: "queue.Queue[tuple]" = queue.Queue(maxsize=500)
        self._running = threading.Event()
        self._thread: threading.Thread | None = None
        self._session = requests.Session()
        self._last_hb = 0.0

    def start(self) -> None:
        self._running.set()
        self._thread = threading.Thread(target=self._loop, name="sender", daemon=True)
        self._thread.start()
        logger.info("Backend client started -> %s", self.cfg.base_url)

    def stop(self) -> None:
        self._running.clear()
        if self._thread:
            self._thread.join(timeout=3.0)

    # ---- enqueue (called from MQTT/health threads) ----
    def send_reading(self, payload: dict) -> None:
        self._enqueue(self.cfg.reading_path, payload)

    def send_event(self, payload: dict) -> None:
        self._enqueue(self.cfg.event_path, payload)

    def send_health(self, payload: dict) -> None:
        self._enqueue(self.cfg.health_path, payload)

    def _enqueue(self, path: str, payload: dict) -> None:
        try:
            self._q.put_nowait((path, payload))
        except queue.Full:
            try:
                self._q.get_nowait()
                self._q.put_nowait((path, payload))
            except queue.Empty:
                pass

    def _loop(self) -> None:
        base = self.cfg.base_url.rstrip("/")
        while self._running.is_set():
            try:
                path, payload = self._q.get(timeout=1.0)
            except queue.Empty:
                path, payload = None, None
            if path is not None:
                try:
                    r = self._session.post(
                        base + path, json=payload, timeout=self.cfg.request_timeout_s
                    )
                    if r.status_code // 100 != 2:
                        self._enqueue(path, payload)
                        time.sleep(1.0)
                except requests.RequestException:
                    self._enqueue(path, payload)
                    time.sleep(1.0)
            self._heartbeat(base)

    def _heartbeat(self, base: str) -> None:
        now = time.time()
        if now - self._last_hb < 10.0:
            return
        self._last_hb = now
        try:
            self._session.post(
                base + self.cfg.component_path,
                json={"component": "sensor-service", "online": True, "detail": "mqtt"},
                timeout=self.cfg.request_timeout_s,
            )
        except requests.RequestException:
            pass
