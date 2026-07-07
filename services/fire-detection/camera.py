"""
RTSP camera reader (standalone copy for the fire-detection service).

Mirrors the proven ingestion pattern from the AI service: a background thread
keeps only the freshest frame so detection never runs on a stale buffer, with
automatic reconnect and TCP transport. Kept self-contained so this microservice
has zero import dependency on the surveillance AI service.
"""
from __future__ import annotations

import logging
import os
import threading
import time
from typing import Optional

import cv2
import numpy as np

from config import CameraConfig

logger = logging.getLogger("camera")


class RTSPCamera:
    def __init__(self, cfg: CameraConfig):
        self.cfg = cfg
        self._cap: Optional[cv2.VideoCapture] = None
        self._latest_frame: Optional[np.ndarray] = None
        self._frame_lock = threading.Lock()
        self._running = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._connected = threading.Event()
        self._last_frame_ts: float = 0.0
        if self.cfg.force_tcp:
            os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp")

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._running.set()
        self._thread = threading.Thread(
            target=self._capture_loop, name="fire-rtsp", daemon=True
        )
        self._thread.start()
        logger.info("Camera %s capture thread started", self.cfg.camera_id)

    def stop(self) -> None:
        self._running.clear()
        if self._thread:
            self._thread.join(timeout=5.0)
        self._release()

    @property
    def is_connected(self) -> bool:
        return self._connected.is_set()

    def read(self) -> Optional[np.ndarray]:
        with self._frame_lock:
            return None if self._latest_frame is None else self._latest_frame.copy()

    def _open(self) -> bool:
        self._release()
        logger.info("Opening RTSP stream: %s", self._safe_url())
        cap = cv2.VideoCapture(self.cfg.rtsp_url, cv2.CAP_FFMPEG)
        try:
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        except cv2.error:
            pass
        if not cap.isOpened():
            logger.warning("Failed to open stream %s", self._safe_url())
            cap.release()
            return False
        self._cap = cap
        self._connected.set()
        logger.info("Stream connected: camera %s", self.cfg.camera_id)
        return True

    def _release(self) -> None:
        self._connected.clear()
        if self._cap is not None:
            try:
                self._cap.release()
            except Exception:  # noqa: BLE001
                pass
            self._cap = None

    def _capture_loop(self) -> None:
        while self._running.is_set():
            # Any unexpected exception (decode error, malformed frame, resize on a
            # zero-sized frame) must NOT kill this thread — otherwise the camera
            # would never reconnect. Recover by releasing and retrying.
            try:
                if self._cap is None or not self._connected.is_set():
                    if not self._open():
                        time.sleep(self.cfg.reconnect_delay_s)
                        continue
                ok, frame = self._cap.read()
                if not ok or frame is None:
                    self._release()
                    time.sleep(self.cfg.reconnect_delay_s)
                    continue
                processed = cv2.resize(
                    frame, (self.cfg.frame_width, self.cfg.frame_height),
                    interpolation=cv2.INTER_AREA,
                )
                with self._frame_lock:
                    self._latest_frame = processed
                    self._last_frame_ts = time.time()
            except Exception as exc:  # noqa: BLE001
                logger.warning("Capture loop error (recovering): %s", exc)
                self._release()
                time.sleep(self.cfg.reconnect_delay_s)

    def _safe_url(self) -> str:
        url = self.cfg.rtsp_url
        if "@" in url and "//" in url:
            scheme, rest = url.split("//", 1)
            _creds, host = rest.split("@", 1)
            return f"{scheme}//***:***@{host}"
        return url
