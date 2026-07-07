"""
Fire/smoke detector + alert gate.

Runs the dedicated YOLOv8 fire/smoke model (CPU) and turns its raw, noisy
per-frame detections into trustworthy alerts using several independent signals:

  1. YOLO confidence            — the model's own score (per-class threshold).
  2. Motion validation          — real fire/smoke is DYNAMIC; a detection sitting
                                   on a static region (red sign, wall, shirt) is
                                   rejected via frame-to-frame differencing.
  3. Fire-colour validation     — a "fire" box must actually contain a minimum
                                   fraction of flame-coloured (HSV) pixels.
  4. Temporal voting + spatial  — instead of N strictly-consecutive frames, a
     persistence                  class must be seen in >= confirm_frames frames
                                   within a short window AND those boxes must
                                   overlap (same region) — robust to flaky streams
                                   (recall) while rejecting random flicker (precision).
  5. Confidence smoothing (EMA) — the alert decision uses a smoothed score, not a
                                   single jittery frame.

This only changes WHICH candidates become alerts. The public surface
(`detect`, `gate`, `FireDetection`, the alert payloads downstream) is unchanged,
so MQTT topics, the backend event schema, the ESP32 integration, and the
person/vehicle pipeline are entirely unaffected. Runs INERT (no detections) when
no model is loaded. All validators fail OPEN on error so a bug can never silence
a real fire.
"""
from __future__ import annotations

import logging
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Dict, List, Optional, Tuple

import numpy as np

try:
    import cv2  # noqa: F401  (also used by camera.py)
    _HAS_CV2 = True
except Exception:  # noqa: BLE001
    _HAS_CV2 = False

from config import ModelConfig
from model_loader import resolve_model
from preprocess import FramePreprocessor

logger = logging.getLogger("fire_detector")


@dataclass
class FireDetection:
    object_type: str          # "fire" | "smoke"
    confidence: float
    bounding_box: List[int]   # [x1,y1,x2,y2] pixels
    # Validation signals (informational; default 0.0 keeps backward-compatible
    # construction, e.g. FireDetection("smoke", 0.6, [..]) used by tests).
    motion: float = 0.0
    color: float = 0.0


def _iou(a: List[int], b: List[int]) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0, ix2 - ix1), max(0, iy2 - iy1)
    inter = iw * ih
    if inter == 0:
        return 0.0
    area_a = max(0, ax2 - ax1) * max(0, ay2 - ay1)
    area_b = max(0, bx2 - bx1) * max(0, by2 - by1)
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


class FireDetector:
    # Width the frame is downscaled to for the (cheap) motion check.
    _MOTION_W = 320

    def __init__(self, cfg: ModelConfig):
        self.cfg = cfg
        self.model = None
        self._label = cfg.label_map
        self._thresh = cfg.threshold_map
        # Per-class threshold by label name (for the smoothed-score check).
        self._label_thresh = {
            "fire": cfg.fire_confidence,
            "smoke": cfg.smoke_confidence,
        }
        # Temporal-voting state: recent accepted detections per class.
        self._win: Dict[str, Deque[Tuple[float, float, List[int]]]] = {
            "fire": deque(),
            "smoke": deque(),
        }
        self._ema: Dict[str, float] = {}
        self._last_alert: Dict[str, float] = {}
        # Bounding-box smoothing state (per class).
        self._smooth_box: Dict[str, List[int]] = {}
        # Motion state.
        self._prev_gray: Optional["np.ndarray"] = None
        # Input preprocessing (CLAHE / gamma / sharpen) — enhances the frame the
        # model sees; validators still use the original frame.
        self._pre = FramePreprocessor(cfg)

        model_path = resolve_model(cfg)
        if model_path:
            try:
                import torch
                from ultralytics import YOLO

                torch.set_num_threads(max(1, cfg.num_threads))
                self.model = YOLO(model_path)
                try:
                    self.model.fuse()
                except Exception:  # noqa: BLE001
                    pass
                logger.info(
                    "Fire/smoke model ready (CPU) | preprocess=%s motion=%s color=%s "
                    "adaptive=%s vote=%d/%.1fs",
                    self._pre.enabled, cfg.motion_validation, cfg.color_validation,
                    cfg.adaptive_threshold, cfg.confirm_frames, cfg.vote_window_s,
                )
            except Exception as exc:  # noqa: BLE001
                logger.error("Failed to load fire/smoke model: %s", exc)
                self.model = None

    @property
    def active(self) -> bool:
        return self.model is not None

    # ------------------------------------------------------------------ detect
    def detect(self, frame: np.ndarray) -> List[FireDetection]:
        """Validated fire/smoke detections for this frame (no temporal gating).

        Candidates are gathered at a low YOLO threshold, then filtered by the
        per-class confidence threshold + motion + (fire) colour validators.
        """
        if self.model is None:
            return []

        # Preprocess a COPY for the model (dim/distant/low-contrast recall). The
        # validators below still measure colour/motion on the ORIGINAL frame.
        model_frame = self._pre.apply(frame)

        gather = min(self.cfg.gather_conf, self.cfg.fire_confidence, self.cfg.smoke_confidence)
        results = self.model.predict(
            model_frame,
            device="cpu",
            imgsz=self.cfg.imgsz,
            conf=gather,
            classes=list(self._label.keys()),
            verbose=False,
        )

        cur_gray = self._downscale_gray(frame)

        out: List[FireDetection] = []
        if results:
            boxes = results[0].boxes
            if boxes is not None and boxes.shape[0] > 0:
                h, w = frame.shape[:2]
                for i in range(boxes.shape[0]):
                    cls_id = int(boxes.cls[i].item())
                    model_label = self._label.get(cls_id)
                    if model_label is None:
                        continue
                    conf = float(boxes.conf[i].item())
                    x1, y1, x2, y2 = (int(v) for v in boxes.xyxy[i].tolist())
                    box = [max(0, x1), max(0, y1), min(w, x2), min(h, y2)]
                    if box[2] <= box[0] or box[3] <= box[1]:
                        continue

                    # Shape consistency: drop implausibly thin/wide boxes (bars,
                    # trims, edges) that fire/smoke never produce.
                    if not self._shape_ok(box):
                        continue

                    # Flame-colour drives the fire/smoke decision: the D-Fire model
                    # tends to label small/real flames as "smoke", so a flame-coloured
                    # box is (re)classified as FIRE. Otherwise keep the model's label.
                    color = self._fire_color_ratio(frame, box)
                    if (self.cfg.color_validation and color >= 0.0
                            and color >= self.cfg.reclass_color_ratio):
                        label = "fire"
                    else:
                        label = model_label

                    motion = self._motion_score(cur_gray, box, w, h)

                    # Adaptive per-class threshold: strong corroborating evidence
                    # (motion + flame colour) lowers it (distance/recall); weak
                    # evidence raises it (fewer false positives).
                    if conf < self._effective_threshold(label, motion, color):
                        continue

                    if not self._accept(label, motion, color):
                        continue
                    out.append(FireDetection(label, round(conf, 4), box,
                                             round(motion, 2),
                                             round(color if color >= 0 else 0.0, 3)))

        # Update motion reference even if no detections, so the next frame's
        # differencing is against the most recent frame.
        if cur_gray is not None:
            self._prev_gray = cur_gray
        return out

    def _shape_ok(self, box: List[int]) -> bool:
        if not self.cfg.shape_check:
            return True
        bw, bh = box[2] - box[0], box[3] - box[1]
        if bw <= 0 or bh <= 0:
            return False
        aspect = max(bw / bh, bh / bw)
        return aspect <= self.cfg.max_aspect_ratio

    def _effective_threshold(self, label: str, motion: float, color: float) -> float:
        """Class threshold adjusted by corroborating evidence. Neutral (== base)
        when no evidence is measurable, so recall is never penalised blindly."""
        base = self._label_thresh.get(label, 1.0)
        if not self.cfg.adaptive_threshold:
            return base
        parts = []
        if motion >= 0.0:
            parts.append(min(1.0, motion / max(self.cfg.motion_min * 3.0, 1e-6)))
        if color >= 0.0:
            parts.append(min(1.0, color / max(self.cfg.color_min_ratio * 4.0, 1e-6)))
        if not parts:
            return base
        ev = sum(parts) / len(parts)  # 0 (weak) .. 1 (strong)
        eff = base - self.cfg.adaptive_max_drop * ev + self.cfg.adaptive_max_raise * (1.0 - ev)
        return max(0.05, eff)

    def _accept(self, label: str, motion: float, color: float) -> bool:
        """Multi-signal accept/reject. Fails OPEN (accept) on missing signals."""
        # Motion: reject static regions. motion < 0 means "could not measure"
        # (first frame / after a reconnect) -> do not reject on that.
        if self.cfg.motion_validation and motion >= 0.0 and motion < self.cfg.motion_min:
            return False
        # Colour (fire only): require some flame-coloured pixels. color < 0 means
        # "could not measure" -> do not reject.
        if (label == "fire" and self.cfg.color_validation
                and color >= 0.0 and color < self.cfg.color_min_ratio):
            return False
        return True

    # -------------------------------------------------------------------- gate
    def gate(self, detections: List[FireDetection]) -> List[FireDetection]:
        """Temporal voting + spatial persistence + cooldown.

        Returns the detections that should fire an alert this frame (at most one
        per class — the strongest). Replaces the old strict-consecutive streak
        with N-of-M voting in a time window so a dropped/again frame on a flaky
        stream does not reset progress, while scattered flicker is still rejected.
        """
        now = time.monotonic()
        # Strongest candidate per class this frame.
        best: Dict[str, FireDetection] = {}
        for d in detections:
            cur = best.get(d.object_type)
            if cur is None or d.confidence > cur.confidence:
                best[d.object_type] = d

        fired: List[FireDetection] = []
        for label in ("fire", "smoke"):
            win = self._win[label]
            det = best.get(label)
            if det is not None:
                win.append((now, det.confidence, det.bounding_box))
                a = self.cfg.ema_alpha
                self._ema[label] = (
                    det.confidence if label not in self._ema
                    else a * det.confidence + (1.0 - a) * self._ema[label]
                )
            # Drop entries older than the voting window.
            while win and (now - win[0][0]) > self.cfg.vote_window_s:
                win.popleft()
            if det is None:
                continue

            # 1) Enough votes within the window.
            if len(win) < self.cfg.confirm_frames:
                continue
            # 2) Spatially consistent (clustered in the same region).
            if not self._spatially_consistent(win):
                continue
            # 3) Smoothed confidence clears the class threshold.
            if self._ema.get(label, 0.0) < self._label_thresh.get(label, 1.0):
                continue
            # 4) Cooldown so one fire keeps re-alerting but doesn't spam.
            if (now - self._last_alert.get(label, 0.0)) < self.cfg.cooldown_seconds:
                continue

            # Bounding-box smoothing (tracking consistency) + confidence averaging:
            # report the EMA-smoothed confidence and an EMA-smoothed box for a
            # stable alert instead of one jittery frame.
            det.bounding_box = self._smoothed_box(label, det.bounding_box)
            det.confidence = round(self._ema.get(label, det.confidence), 4)
            self._last_alert[label] = now
            fired.append(det)
        return fired

    def _smoothed_box(self, label: str, box: List[int]) -> List[int]:
        if not self.cfg.box_smoothing:
            return box
        prev = self._smooth_box.get(label)
        if prev is not None and _iou(prev, box) >= self.cfg.persist_iou:
            a = self.cfg.box_ema_alpha
            box = [int(a * n + (1.0 - a) * p) for n, p in zip(box, prev)]
        self._smooth_box[label] = box
        return box

    def _spatially_consistent(self, win: Deque[Tuple[float, float, List[int]]]) -> bool:
        """Most recent boxes should overlap the newest one (same fire region)."""
        if len(win) < 2:
            return True
        newest = win[-1][2]
        overlaps = sum(1 for (_, _, b) in list(win)[:-1] if _iou(newest, b) >= self.cfg.persist_iou)
        # Majority of the other recent boxes overlap the newest.
        return overlaps >= max(1, (len(win) - 1) // 2)

    # ---------------------------------------------------------------- signals
    def _downscale_gray(self, frame: np.ndarray) -> Optional["np.ndarray"]:
        if not (self.cfg.motion_validation and _HAS_CV2):
            return None
        try:
            h, w = frame.shape[:2]
            if w <= 0:
                return None
            scale = self._MOTION_W / float(w)
            small = cv2.resize(frame, (self._MOTION_W, max(1, int(h * scale))),
                               interpolation=cv2.INTER_AREA)
            return cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        except Exception:  # noqa: BLE001
            return None

    def _motion_score(self, cur_gray, box, w: int, h: int) -> float:
        """Mean |Δ| (0-255) inside the box between this and the previous frame.
        Returns -1.0 if it cannot be measured (so the caller fails open)."""
        if cur_gray is None or self._prev_gray is None:
            return -1.0
        if cur_gray.shape != self._prev_gray.shape:
            return -1.0
        try:
            gh, gw = cur_gray.shape[:2]
            sx, sy = gw / float(w), gh / float(h)
            x1 = max(0, min(gw - 1, int(box[0] * sx)))
            y1 = max(0, min(gh - 1, int(box[1] * sy)))
            x2 = max(x1 + 1, min(gw, int(box[2] * sx)))
            y2 = max(y1 + 1, min(gh, int(box[3] * sy)))
            a = cur_gray[y1:y2, x1:x2].astype(np.int16)
            b = self._prev_gray[y1:y2, x1:x2].astype(np.int16)
            if a.size == 0:
                return -1.0
            return float(np.abs(a - b).mean())
        except Exception:  # noqa: BLE001
            return -1.0

    def _fire_color_ratio(self, frame: np.ndarray, box) -> float:
        """Fraction of flame-coloured pixels in the box. -1.0 if unmeasurable."""
        if not (self.cfg.color_validation and _HAS_CV2):
            return -1.0
        try:
            x1, y1, x2, y2 = box
            roi = frame[y1:y2, x1:x2]
            if roi.size == 0:
                return -1.0
            hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
            # Orange/red/yellow flame: hue 0-35, saturated, bright.
            warm = cv2.inRange(hsv, (0, 80, 120), (35, 255, 255))
            # Bright near-white flame core.
            core = cv2.inRange(hsv, (0, 0, 220), (179, 60, 255))
            mask = cv2.bitwise_or(warm, core)
            return float(np.count_nonzero(mask)) / float(mask.size)
        except Exception:  # noqa: BLE001
            return -1.0
