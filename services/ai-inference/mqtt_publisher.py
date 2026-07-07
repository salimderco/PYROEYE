"""
Direct MQTT publisher for the live detection-overlay feed.

Publishes the *current frame's* tracked detections (normalized boxes) to
`detections/{camera_id}` so the Flutter client can paint bounding boxes over the
live video in real time. This is intentionally separate from the confirmed-alert
path (which goes through the backend + DB): overlay data must be low-latency,
high-frequency, and is disposable, so it goes straight to the broker at QoS 0
with no retention.

Auto-reconnects; if the broker is down, publishes are dropped silently (the
overlay simply clears) rather than blocking the inference loop.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from typing import List

import uuid

import paho.mqtt.client as mqtt

from config import MQTTConfig
from detector import TrackedDetection

logger = logging.getLogger("mqtt_pub")


class DetectionPublisher:
    def __init__(self, cfg: MQTTConfig, camera_id: int):
        self.cfg = cfg
        self.camera_id = camera_id
        self._min_interval = 1.0 / cfg.max_publish_fps if cfg.max_publish_fps > 0 else 0.0
        self._last_publish = 0.0
        # Live buzzer trigger throttle (real-time alert node feedback, ~4 Hz).
        self._last_live = 0.0
        self._live_interval = 0.25
        self._connected = threading.Event()
        self._client = mqtt.Client(
            client_id=f"ai-detections-cam{camera_id}-{uuid.uuid4().hex[:6]}", clean_session=True
        )
        if cfg.username:
            self._client.username_pw_set(cfg.username, cfg.password)
        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect
        self._client.reconnect_delay_set(min_delay=1, max_delay=15)

    def start(self) -> None:
        if not self.cfg.enabled:
            logger.info("Detection MQTT publishing disabled")
            return
        try:
            self._client.connect_async(self.cfg.host, self.cfg.port, self.cfg.keepalive)
            self._client.loop_start()
            logger.info("Detection publisher -> %s:%d", self.cfg.host, self.cfg.port)
        except Exception as exc:  # noqa: BLE001
            logger.error("Detection MQTT connect failed: %s", exc)

    def stop(self) -> None:
        if not self.cfg.enabled:
            return
        try:
            # Clear the overlay on shutdown.
            self._publish_raw([], 0, 0)
            self._client.loop_stop()
            self._client.disconnect()
        except Exception:  # noqa: BLE001
            pass

    def publish(self, detections: List[TrackedDetection], frame_w: int, frame_h: int) -> None:
        """Throttled publish of current detections (normalized coords)."""
        if not self.cfg.enabled:
            return
        now = time.monotonic()
        if (now - self._last_publish) < self._min_interval:
            return
        self._last_publish = now
        self._publish_raw(detections, frame_w, frame_h)

    def publish_live_alert(self, detections: List[TrackedDetection]) -> None:
        """Immediate ESP32 buzzer trigger while a person is in frame.

        Bypasses the smart-filter/cooldown so the alert node sounds in real time,
        in sync with the on-screen detection box. Tiny payload on `alert/live`,
        throttled to ~4 Hz; NOT recorded as a DB event (so the log isn't spammed).
        The firmware re-arms a short pattern on each message, so the buzzer stays
        on while the person is present and stops shortly after they leave.
        """
        if not self.cfg.enabled:
            return
        present = [d for d in detections if d.object_type == "person"]
        if not present:
            return
        now = time.monotonic()
        if (now - self._last_live) < self._live_interval:
            return
        self._last_live = now
        try:
            self._client.publish(
                "alert/live",
                json.dumps({"on": True, "type": "person", "camera_id": self.camera_id}),
                qos=0,
                retain=False,
            )
        except Exception:  # noqa: BLE001
            pass

    def _publish_raw(self, detections, frame_w, frame_h) -> None:
        dets = []
        for d in detections:
            x1, y1, x2, y2 = d.bounding_box
            if frame_w and frame_h:
                box = [x1 / frame_w, y1 / frame_h, x2 / frame_w, y2 / frame_h]
            else:
                box = [0, 0, 0, 0]
            dets.append(
                {
                    "track_id": d.track_id,
                    "type": d.object_type,
                    "conf": d.confidence,
                    "box": [round(v, 4) for v in box],
                    "critical": d.is_critical,
                }
            )
        payload = {
            "camera_id": self.camera_id,
            "w": frame_w,
            "h": frame_h,
            "ts": time.time(),
            "dets": dets,
        }
        try:
            self._client.publish(
                f"detections/{self.camera_id}", json.dumps(payload), qos=0, retain=False
            )
        except Exception:  # noqa: BLE001
            pass

    def _on_connect(self, *_a):
        self._connected.set()

    def _on_disconnect(self, *_a):
        self._connected.clear()
