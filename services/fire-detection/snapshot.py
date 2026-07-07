"""JPEG snapshot capture for fire/smoke alerts (base64, optionally annotated)."""
from __future__ import annotations

import base64
from typing import Optional

import cv2
import numpy as np

from config import SnapshotConfig
from fire_detector import FireDetection

_COLORS = {"fire": (0, 80, 255), "smoke": (160, 160, 160)}  # BGR


class SnapshotMaker:
    def __init__(self, cfg: SnapshotConfig):
        self.cfg = cfg

    def capture(self, frame: np.ndarray, det: FireDetection) -> Optional[str]:
        if not self.cfg.enabled:
            return None
        img = frame.copy()
        if self.cfg.annotate:
            x1, y1, x2, y2 = det.bounding_box
            color = _COLORS.get(det.object_type, (0, 140, 255))
            cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
            label = f"{det.object_type.upper()} {int(det.confidence * 100)}%"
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
