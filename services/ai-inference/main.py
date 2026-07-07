"""
AI inference service entrypoint (V2).

Pipeline per processed frame:
    RTSP frame
      -> ByteTrack detection (persistent track_ids)
      -> AnalyticsEngine (zone/line events, edge-triggered)
      -> SmartFilter (consecutive-frame confirmation + cooldown for raw alerts)
      -> snapshot capture for high-value events
      -> backend (HTTP, async queue)

Video delivery to clients is NOT handled here — that is MediaMTX's job
(Priority 5/16). This service only consumes RTSP for inference.

Run:  python main.py
"""
from __future__ import annotations

import logging
import signal
import sys
import time
from collections import deque

from analytics import AnalyticsEngine
from backend_client import BackendClient
from config import settings
from detector import CRITICAL_OBJECT_TYPES, TrackingDetector
from event_manager import build_detection_event, finalize_analytics_event
from mqtt_publisher import DetectionPublisher
from smart_filter import SmartFilter
from snapshot import SnapshotMaker

# camera.py is reused unchanged from V1.
from camera import RTSPCamera

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)-7s [%(name)s] %(message)s",
)
logger = logging.getLogger("main")


class InferenceServiceV2:
    def __init__(self) -> None:
        self.camera = RTSPCamera(settings.camera)
        self.detector = TrackingDetector(settings.inference, settings.fire_smoke)
        # Critical classes (fire/smoke) confirm faster and re-alert sooner —
        # same SmartFilter, per-object-type overrides (no duplicate pipeline).
        fs = settings.fire_smoke
        critical_overrides = {
            "fire": (fs.confirm_frames, fs.cooldown_seconds),
            "smoke": (fs.confirm_frames, fs.cooldown_seconds),
        }
        self.smart = SmartFilter(settings.smart, overrides=critical_overrides)
        self.analytics = AnalyticsEngine()
        self.snapshots = SnapshotMaker(settings.snapshot)
        self.backend = BackendClient(settings.backend, settings.camera.camera_id)
        self.detection_pub = DetectionPublisher(settings.mqtt, settings.camera.camera_id)
        self._running = True
        self._frame_counter = 0
        self._fps_window = deque(maxlen=30)

    def _sig(self, signum, _f):
        logger.info("Signal %s -> shutting down", signum)
        self._running = False

    def run(self) -> None:
        signal.signal(signal.SIGINT, self._sig)
        signal.signal(signal.SIGTERM, self._sig)
        self.camera.start()
        self.backend.start()
        self.detection_pub.start()
        skip = max(1, settings.inference.frame_skip)
        cam_id = settings.camera.camera_id
        logger.info("V2 inference loop started (cam=%d skip=%d)", cam_id, skip)

        while self._running:
            self.backend.set_camera_connected(self.camera.is_connected)
            frame = self.camera.read()
            if frame is None:
                time.sleep(0.05)
                continue

            self._frame_counter += 1
            if self._frame_counter % skip != 0:
                continue

            t0 = time.perf_counter()
            detections = self.detector.track(frame)

            # Per-camera critical-detection toggles (from backend, hot-reloaded).
            if not self.backend.fire_enabled:
                detections = [d for d in detections if d.object_type != "fire"]
            if not self.backend.smoke_enabled:
                detections = [d for d in detections if d.object_type != "smoke"]

            # Refresh analytics geometry against current config + frame size.
            h, w = frame.shape[:2]
            self.analytics.configure(
                self.backend.zones, self.backend.lines, w, h
            )

            # 0) Live overlay feed — every processed frame's boxes (throttled).
            self.detection_pub.publish(detections, w, h)

            # 1) Analytics (edge-triggered zone/line events). Critical classes
            #    (fire/smoke) are not ground objects — exclude from zone/line logic.
            non_critical = [d for d in detections if d.object_type not in CRITICAL_OBJECT_TYPES]
            for raw in self.analytics.evaluate(non_critical):
                det = self._find_det(detections, raw.get("track_id"))
                snap = self.snapshots.capture(frame, det) if det else None
                event = finalize_analytics_event(raw, cam_id, snap)
                logger.info("ANALYTICS %s track=%s dir=%s",
                            event["event_type"], event["track_id"], event["direction"])
                self.backend.enqueue_event(event)

            # 2) Confirmed raw detection alerts (smart-filtered).
            for det in self.smart.update(detections):
                snap = self.snapshots.capture(frame, det)
                event = build_detection_event(det, cam_id, snap)
                logger.info("ALERT %s track=%s conf=%.2f",
                            event["event_type"], det.track_id, det.confidence)
                self.backend.enqueue_event(event)

            dt = time.perf_counter() - t0
            if dt > 0:
                self._fps_window.append(1.0 / dt)
                self.backend.set_fps(sum(self._fps_window) / len(self._fps_window))

        self.camera.stop()
        self.backend.stop()
        self.detection_pub.stop()
        logger.info("V2 inference service stopped")

    @staticmethod
    def _find_det(detections, track_id):
        for d in detections:
            if d.track_id == track_id:
                return d
        return None


def main() -> int:
    InferenceServiceV2().run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
