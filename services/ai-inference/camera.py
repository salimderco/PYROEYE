"""
RTSP camera ingestion layer.

Uses a dedicated background thread to continuously pull frames from the RTSP
stream and keep only the most recent one. This decouples the (slow) inference
loop from the (real-time) stream so we always run detection on a *fresh* frame
instead of draining a stale buffer — critical for surveillance latency.

Handles:
  - Automatic reconnect on read failure / stream drop
  - TCP transport enforcement for RTSP
  - Frame preprocessing (resize)
"""
from __future__ import annotations

import logging
import os
import threading
import time
from typing import Optional, Tuple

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
            # Tell FFmpeg (OpenCV backend) to use TCP for RTSP transport.
            os.environ.setdefault(
                "OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp"
            )

    # ------------------------------------------------------------------ #
    # Lifecycle
    # ------------------------------------------------------------------ #
    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._running.set()
        self._thread = threading.Thread(
            target=self._capture_loop, name="rtsp-capture", daemon=True
        )
        self._thread.start()
        logger.info("Camera %s capture thread started", self.cfg.camera_id)

    def stop(self) -> None:
        self._running.clear()
        if self._thread:
            self._thread.join(timeout=5.0)
        self._release()
        logger.info("Camera %s stopped", self.cfg.camera_id)

    @property
    def is_connected(self) -> bool:
        return self._connected.is_set()

    @property
    def seconds_since_last_frame(self) -> float:
        if self._last_frame_ts == 0.0:
            return float("inf")
        return time.time() - self._last_frame_ts

    # ------------------------------------------------------------------ #
    # Frame access
    # ------------------------------------------------------------------ #
    def read(self) -> Optional[np.ndarray]:
        """Return the most recent preprocessed frame, or None if unavailable."""
        with self._frame_lock:
            if self._latest_frame is None:
                return None
            return self._latest_frame.copy()

    # ------------------------------------------------------------------ #
    # Internal
    # ------------------------------------------------------------------ #
    def _open(self) -> bool:
        self._release()
        logger.info("Opening RTSP stream: %s", self._safe_url())
        cap = cv2.VideoCapture(self.cfg.rtsp_url, cv2.CAP_FFMPEG)
        # Keep internal buffer tiny so we never accumulate latency.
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
            except Exception:  # noqa: BLE001 - best effort cleanup
                pass
            self._cap = None

    def _capture_loop(self) -> None:
        while self._running.is_set():
            # An unexpected exception here (decode/resize on a malformed frame)
            # must not kill the thread, or the camera would never reconnect.
            try:
                if self._cap is None or not self._connected.is_set():
                    if not self._open():
                        time.sleep(self.cfg.reconnect_delay_s)
                        continue

                ok, frame = self._cap.read()
                if not ok or frame is None:
                    logger.warning(
                        "Read failed on camera %s; reconnecting in %.1fs",
                        self.cfg.camera_id,
                        self.cfg.reconnect_delay_s,
                    )
                    self._release()
                    time.sleep(self.cfg.reconnect_delay_s)
                    continue

                processed = self._preprocess(frame)
                with self._frame_lock:
                    self._latest_frame = processed
                    self._last_frame_ts = time.time()
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Capture loop error on camera %s (recovering): %s",
                    self.cfg.camera_id, exc,
                )
                self._release()
                time.sleep(self.cfg.reconnect_delay_s)

    def _preprocess(self, frame: np.ndarray) -> np.ndarray:
        """Resize to the configured inference resolution.

        Normalization (0-1 scaling, BGR->RGB) is handled inside Ultralytics,
        so here we only resize to control compute cost deterministically.
        """
        return cv2.resize(
            frame,
            (self.cfg.frame_width, self.cfg.frame_height),
            interpolation=cv2.INTER_AREA,
        )

    def _safe_url(self) -> str:
        """Mask credentials before logging the RTSP URL."""
        url = self.cfg.rtsp_url
        if "@" in url and "//" in url:
            scheme, rest = url.split("//", 1)
            creds, host = rest.split("@", 1)
            return f"{scheme}//***:***@{host}"
        return url


def frame_resolution(cfg: CameraConfig) -> Tuple[int, int]:
    return cfg.frame_width, cfg.frame_height
