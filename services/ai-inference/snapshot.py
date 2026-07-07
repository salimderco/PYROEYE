"""
Snapshot capture (Priority 2).

Produces a JPEG (optionally annotated with the bounding box + label) and
returns it base64-encoded so it can travel inline with the event POST. The
backend persists it under snapshots/camera_<id>/.
"""
from __future__ import annotations

import base64
from typing import Optional

import cv2
import numpy as np

from config import SnapshotConfig
from detector import TrackedDetection

# BGR colors for snapshot annotation by object type.
_ANNOTATE_COLORS = {
    "person": (0, 0, 255),     # red
    "fire": (0, 80, 255),      # orange-red (critical)
    "smoke": (160, 160, 160),  # grey (critical)
}


class SnapshotMaker:
    def __init__(self, cfg: SnapshotConfig):
        self.cfg = cfg

    def capture(
        self, frame: np.ndarray, det: TrackedDetection
    ) -> Optional[str]:
        if not self.cfg.enabled:
            return None
        img = frame.copy()
        if self.cfg.annotate:
            x1, y1, x2, y2 = det.bounding_box
            color = _ANNOTATE_COLORS.get(
                det.object_type,
                (0, 0, 255) if det.object_type == "person" else (0, 200, 255),
            )
            cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
            label = f"{det.object_type}"
            if det.track_id is not None:
                label += f" #{det.track_id}"
            label += f" {int(det.confidence * 100)}%"
            cv2.putText(
                img, label, (x1, max(0, y1 - 6)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2, cv2.LINE_AA,
            )
        ok, buf = cv2.imencode(
            ".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), self.cfg.jpeg_quality]
        )
        if not ok:
            return None
        return base64.b64encode(buf.tobytes()).decode("ascii")
