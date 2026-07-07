"""
Fire & Smoke Detection microservice entrypoint.

Per processed frame:
    RTSP frame
      -> fire/smoke YOLO model (CPU)
      -> per-class confirm + cooldown gate
      -> snapshot capture
      -> MQTT alert/fire | alert/smoke   (ESP32 highest-priority alarm)
      -> backend /firesafety/internal/event  (storage + WebSocket + UI)

Independent of the surveillance AI service. Honors per-camera fire/smoke toggles
fetched from the backend. Runs safely INERT if no model is available.

Run:  python main.py
"""
from __future__ import annotations

import logging
import signal
import sys
import time
from datetime import datetime, timezone

from backend_client import BackendClient
from camera import RTSPCamera
from config import settings
from fire_detector import FireDetector
from mqtt_publisher import AlertPublisher
from snapshot import SnapshotMaker

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)-7s [%(name)s] %(message)s",
)
logger = logging.getLogger("main")


class FireDetectionService:
    def __init__(self) -> None:
        self.camera = RTSPCamera(settings.camera)
        self.detector = FireDetector(settings.model)
        self.snapshots = SnapshotMaker(settings.snapshot)
        self.alerts = AlertPublisher(settings.mqtt)
        self.backend = BackendClient(settings.backend, settings.camera.camera_id)
        self._running = True
        self._frame_counter = 0
        self._last_hb = 0.0

    def _sig(self, signum, _f):
        logger.info("Signal %s -> shutting down", signum)
        self._running = False

    def run(self) -> None:
        signal.signal(signal.SIGINT, self._sig)
        signal.signal(signal.SIGTERM, self._sig)
        self.camera.start()
        self.alerts.start()
        self.backend.start()
        skip = max(1, settings.model.frame_skip)
        cam_id = settings.camera.camera_id
        logger.info(
            "Fire-detection loop started (cam=%d, model=%s)",
            cam_id, "active" if self.detector.active else "INERT",
        )

        while self._running:
            frame = self.camera.read()
            if frame is None:
                time.sleep(0.05)
                continue
            self._frame_counter += 1
            if self._frame_counter % skip != 0:
                continue

            now = time.time()
            if now - self._last_hb > 15.0:
                self._last_hb = now
                self.alerts.heartbeat()

            detections = self.detector.detect(frame)
            # Respect per-camera toggles (hot-reloaded from the backend).
            if not self.backend.fire_enabled:
                detections = [d for d in detections if d.object_type != "fire"]
            if not self.backend.smoke_enabled:
                detections = [d for d in detections if d.object_type != "smoke"]

            for det in self.detector.gate(detections):
                self._dispatch(frame, det, cam_id)

        self.camera.stop()
        self.alerts.stop()
        self.backend.stop()
        logger.info("Fire-detection service stopped")

    def _dispatch(self, frame, det, cam_id: int) -> None:
        ts = datetime.now(timezone.utc).isoformat()
        snap_b64 = self.snapshots.capture(frame, det)
        logger.info("FIRE-ALERT %s conf=%.2f cam=%d", det.object_type, det.confidence, cam_id)

        # 1) MQTT critical alert -> ESP32 alarm (compact payload, well under buffer).
        self.alerts.publish_alert(
            det.object_type,
            {
                "camera_id": cam_id,
                "object_type": det.object_type,
                "confidence": det.confidence,
                "critical": True,
                "source": "fire-detection",
                "timestamp": ts,
            },
        )
        # 2) Backend storage + WebSocket + snapshot.
        self.backend.enqueue_event(
            {
                "source": "ai",
                "kind": det.object_type,
                "severity": "critical",
                "camera_id": cam_id,
                "confidence": det.confidence,
                "message": f"{det.object_type} detected on camera {cam_id}",
                "timestamp": ts,
                "snapshot_b64": snap_b64,
            }
        )


def main() -> int:
    FireDetectionService().run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
