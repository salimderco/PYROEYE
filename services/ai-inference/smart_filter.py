"""
Smart alert filtering (Priority 4).

For every persistent track we maintain:
  - consecutive confirmation count (must reach confirm_frames before first alert)
  - last-alert timestamp (cooldown gate)

This drastically reduces false positives and duplicate alerts vs. naive
"detected -> alert" logic. State is keyed by (object_type, track_id) and is
purged when a track goes stale (track_ttl_seconds), preventing unbounded growth.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from config import SmartFilterConfig
from detector import TrackedDetection


@dataclass
class _TrackState:
    consecutive: int = 0
    last_seen: float = field(default_factory=time.monotonic)
    last_alert: float = 0.0
    alerted: bool = False


class SmartFilter:
    """Per-track confirmation + cooldown.

    `overrides` maps an object_type to (confirm_frames, cooldown_seconds) so
    critical classes (fire/smoke) can confirm faster and re-alert sooner while
    reusing the exact same gating logic — no separate filter, no duplication.
    """

    def __init__(
        self,
        cfg: SmartFilterConfig,
        overrides: Optional[Dict[str, Tuple[int, float]]] = None,
    ):
        self.cfg = cfg
        self._overrides = overrides or {}
        self._tracks: Dict[Tuple[str, int], _TrackState] = {}

    def _params(self, object_type: str) -> Tuple[int, float]:
        if object_type in self._overrides:
            return self._overrides[object_type]
        return self.cfg.confirm_frames, self.cfg.cooldown_seconds

    def update(self, detections: List[TrackedDetection]) -> List[TrackedDetection]:
        """Return only the detections that should fire an alert this frame."""
        now = time.monotonic()
        self._purge(now)

        seen_keys = set()
        confirmed: List[TrackedDetection] = []

        for det in detections:
            if det.track_id is None:
                continue
            key = (det.object_type, det.track_id)
            seen_keys.add(key)
            st = self._tracks.setdefault(key, _TrackState())
            st.consecutive += 1
            st.last_seen = now

            confirm_frames, cooldown_seconds = self._params(det.object_type)
            # Must be confirmed over N consecutive processed frames.
            if st.consecutive < confirm_frames:
                continue
            # Cooldown gate per track.
            if st.alerted and (now - st.last_alert) < cooldown_seconds:
                continue

            st.last_alert = now
            st.alerted = True
            confirmed.append(det)

        # Reset consecutive counter for tracks not seen this frame so a
        # re-appearance must re-confirm.
        for key, st in self._tracks.items():
            if key not in seen_keys:
                st.consecutive = 0

        return confirmed

    def _purge(self, now: float) -> None:
        stale = [
            k
            for k, st in self._tracks.items()
            if (now - st.last_seen) > self.cfg.track_ttl_seconds
        ]
        for k in stale:
            del self._tracks[k]
