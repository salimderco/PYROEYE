"""
Tracking detector (Priority 3).

Uses Ultralytics' built-in ByteTrack via model.track(persist=True). This keeps
the system CPU-only and dependency-light (no separate ByteTrack repo / no ReID
network). Each detection carries a persistent track_id that survives across
frames, which downstream smart-filtering and analytics rely on.
"""
from __future__ import annotations

import logging
import pathlib
from dataclasses import dataclass
from typing import List, Optional

import numpy as np
import torch
from ultralytics import YOLO

from config import FireSmokeConfig, InferenceConfig

logger = logging.getLogger("detector")

# Object types that are treated as critical (fire/smoke). Kept here so the
# detector, smart filter and event manager agree on one definition.
CRITICAL_OBJECT_TYPES = frozenset({"fire", "smoke"})


@dataclass
class TrackedDetection:
    track_id: Optional[int]
    object_type: str
    confidence: float
    bounding_box: List[int]  # [x1,y1,x2,y2] pixels

    @property
    def centroid(self) -> tuple[float, float]:
        x1, y1, x2, y2 = self.bounding_box
        return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)

    @property
    def foot_point(self) -> tuple[float, float]:
        """Bottom-center — better than centroid for ground-plane zones/lines."""
        x1, _y1, x2, y2 = self.bounding_box
        return ((x1 + x2) / 2.0, float(y2))

    @property
    def is_critical(self) -> bool:
        return self.object_type in CRITICAL_OBJECT_TYPES


class TrackingDetector:
    def __init__(
        self, cfg: InferenceConfig, fire_smoke: Optional[FireSmokeConfig] = None
    ):
        self.cfg = cfg
        torch.set_num_threads(max(1, cfg.num_threads))
        logger.info("Loading %s with tracker %s (CPU)", cfg.model_path, cfg.tracker_cfg)
        self.model = YOLO(cfg.model_path)
        try:
            self.model.fuse()
        except Exception:  # noqa: BLE001
            pass

        # ---- optional dedicated fire/smoke model (critical events) ----
        self.fs_cfg = fire_smoke
        self.fs_model: Optional[YOLO] = None
        self._fs_label: dict[int, str] = {}
        self._fs_threshold: dict[int, float] = {}
        if fire_smoke and fire_smoke.enabled:
            if pathlib.Path(fire_smoke.model_path).exists():
                logger.info("Loading fire/smoke model %s (CPU)", fire_smoke.model_path)
                self.fs_model = YOLO(fire_smoke.model_path)
                try:
                    self.fs_model.fuse()
                except Exception:  # noqa: BLE001
                    pass
                for cid in fire_smoke.fire_class_ids:
                    self._fs_label[cid] = "fire"
                    self._fs_threshold[cid] = fire_smoke.fire_confidence
                for cid in fire_smoke.smoke_class_ids:
                    self._fs_label[cid] = "smoke"
                    self._fs_threshold[cid] = fire_smoke.smoke_confidence
            else:
                logger.warning(
                    "FIRE_SMOKE_ENABLED but model not found at %s - fire/smoke "
                    "detection inactive (event types still supported end-to-end)",
                    fire_smoke.model_path,
                )

    def track(self, frame: np.ndarray) -> List[TrackedDetection]:
        out = self._run(
            self.model,
            frame,
            imgsz=self.cfg.imgsz,
            conf=self.cfg.confidence_threshold,
            classes=self.cfg.class_ids,
            label_for=lambda cid: self.cfg.classes_of_interest.get(cid),
        )
        # Merge in fire/smoke detections from the dedicated model, if loaded.
        if self.fs_model is not None and self.fs_cfg is not None:
            min_conf = min(self.fs_cfg.fire_confidence, self.fs_cfg.smoke_confidence)
            out.extend(
                self._run(
                    self.fs_model,
                    frame,
                    imgsz=self.fs_cfg.imgsz,
                    conf=min_conf,
                    classes=list(self._fs_label.keys()),
                    label_for=self._fs_label.get,
                    # per-class threshold so fire/smoke can differ.
                    min_conf_for=self._fs_threshold.get,
                )
            )
        return out

    def _run(
        self, model, frame, *, imgsz, conf, classes, label_for, min_conf_for=None
    ) -> List[TrackedDetection]:
        results = model.track(
            frame,
            device="cpu",
            imgsz=imgsz,
            conf=conf,
            classes=classes,
            tracker=self.cfg.tracker_cfg,
            persist=True,
            verbose=False,
        )
        out: List[TrackedDetection] = []
        if not results:
            return out
        boxes = results[0].boxes
        if boxes is None or boxes.shape[0] == 0:
            return out

        ids = boxes.id
        for i in range(boxes.shape[0]):
            cls_id = int(boxes.cls[i].item())
            label = label_for(cls_id)
            if label is None:
                continue
            conf_i = float(boxes.conf[i].item())
            if min_conf_for is not None and conf_i < (min_conf_for(cls_id) or 0.0):
                continue
            x1, y1, x2, y2 = (int(v) for v in boxes.xyxy[i].tolist())
            tid = int(ids[i].item()) if ids is not None else None
            out.append(
                TrackedDetection(
                    track_id=tid,
                    object_type=label,
                    confidence=round(conf_i, 4),
                    bounding_box=[x1, y1, x2, y2],
                )
            )
        return out
