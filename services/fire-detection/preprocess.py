"""
Frame preprocessing for the fire/smoke detector.

Enhances the frame that is fed to the (unchanged) YOLO model so it detects
fire/smoke that is dim, distant, low-contrast, or noisy — improving detection
distance and reducing false negatives. It does NOT touch the model, the weights,
or the architecture; it only conditions the input image.

Pipeline (each step configurable, applied in this order):
  1. Adaptive gamma       — auto-brighten dark scenes toward a target mean luma
  2. CLAHE                 — contrast-limited adaptive histogram equalisation (L
                             channel) for local contrast on flame/smoke edges
  3. Unsharp sharpening    — recover fine edges of small/distant fire
  4. Bilateral denoise     — optional (off by default: CPU cost)

Every step fails OPEN (returns the input unchanged on any error) so preprocessing
can never break inference. The ORIGINAL frame is kept by the caller for the
colour/motion validators — only the model sees the enhanced copy.
"""
from __future__ import annotations

import logging
import math
from typing import Dict

import numpy as np

try:
    import cv2
    _HAS_CV2 = True
except Exception:  # noqa: BLE001
    _HAS_CV2 = False

logger = logging.getLogger("fire_detector.preprocess")


class FramePreprocessor:
    def __init__(self, cfg) -> None:
        self.cfg = cfg
        self._enabled = bool(getattr(cfg, "preprocess_enabled", False)) and _HAS_CV2
        self._clahe = None
        self._gamma_lut: Dict[float, "np.ndarray"] = {}
        if self._enabled and getattr(cfg, "clahe_enabled", False):
            try:
                self._clahe = cv2.createCLAHE(
                    clipLimit=float(cfg.clahe_clip),
                    tileGridSize=(int(cfg.clahe_grid), int(cfg.clahe_grid)),
                )
            except Exception:  # noqa: BLE001
                self._clahe = None

    @property
    def enabled(self) -> bool:
        return self._enabled

    def apply(self, frame: np.ndarray) -> np.ndarray:
        if not self._enabled or frame is None or frame.size == 0:
            return frame
        try:
            # Cheap luma stats (downscaled) drive CONDITIONAL enhancement: only
            # touch frames that need it, so bright/clear fire is left untouched
            # (no confidence loss, no wasted CPU) and dim/low-contrast frames get help.
            gray = cv2.cvtColor(cv2.resize(frame, (160, 120)), cv2.COLOR_BGR2GRAY)
            mean = float(gray.mean()) / 255.0
            std = float(gray.std()) / 255.0

            out = frame
            # 1. Brighten only DARK scenes (never darken a bright fire).
            if self.cfg.gamma_adaptive and mean < (float(self.cfg.gamma_target) - 0.03):
                out = self._brighten(out, mean)
            # 2. CLAHE only on LOW-contrast scenes (haze/smoke/washed-out).
            if self._clahe is not None and std < float(self.cfg.clahe_std_max):
                out = self._apply_clahe(out)
            # 3. Mild sharpening — recover small/distant fire edges (cheap, safe).
            if self.cfg.sharpen_enabled:
                out = self._sharpen(out)
            # 4. Optional denoise (off by default: CPU cost).
            if self.cfg.denoise_enabled:
                out = cv2.bilateralFilter(out, 5, 50, 50)
            return out
        except Exception as exc:  # noqa: BLE001 - never break inference
            logger.debug("preprocess failed (using original frame): %s", exc)
            return frame

    # ---- steps ----
    def _brighten(self, img: np.ndarray, mean: float) -> np.ndarray:
        """Gamma that only LIGHTENS (fire is bright — never darken it)."""
        if mean <= 0.01:
            return img
        target = float(self.cfg.gamma_target)
        gamma = math.log(max(mean, 1e-3)) / math.log(max(target, 1e-3))
        # gamma > 1 lightens; clamp to the brighten range only.
        gamma = min(max(gamma, 1.0), float(self.cfg.gamma_max))
        if gamma <= 1.05:
            return img
        return cv2.LUT(img, self._lut_for(round(gamma, 2)))

    def _lut_for(self, gamma: float) -> np.ndarray:
        lut = self._gamma_lut.get(gamma)
        if lut is None:
            inv = 1.0 / gamma
            lut = np.array([((i / 255.0) ** inv) * 255 for i in range(256)],
                           dtype=np.uint8)
            self._gamma_lut[gamma] = lut
        return lut

    def _apply_clahe(self, img: np.ndarray) -> np.ndarray:
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        l = self._clahe.apply(l)
        return cv2.cvtColor(cv2.merge((l, a, b)), cv2.COLOR_LAB2BGR)

    def _sharpen(self, img: np.ndarray) -> np.ndarray:
        amt = float(self.cfg.sharpen_amount)
        if amt <= 0:
            return img
        blur = cv2.GaussianBlur(img, (0, 0), 1.0)
        return cv2.addWeighted(img, 1.0 + amt, blur, -amt, 0)
