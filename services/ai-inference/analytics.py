"""
Zone analytics (Priority 7) and line-crossing detection (Priority 8).

Zones and lines are stored in the backend in NORMALIZED coordinates (0..1) so
they are resolution-independent. Here we convert to pixel space using the
current frame size and evaluate each tracked object's foot point.

Zone events:   INTRUSION_ALERT (restricted), PERSON_ENTRY/EXIT, VEHICLE_ENTRY/EXIT
Line events:   LINE_CROSSING with direction "in"/"out"

Edge transitions are computed against a track's previous position, so an event
fires once per crossing — not every frame the object sits inside a zone.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from detector import TrackedDetection

Point = Tuple[float, float]


# --------------------------------------------------------------------------- #
# Geometry
# --------------------------------------------------------------------------- #
def point_in_polygon(pt: Point, poly: List[Point]) -> bool:
    """Ray-casting point-in-polygon test."""
    x, y = pt
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > y) != (yj > y)) and (
            x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-9) + xi
        ):
            inside = not inside
        j = i
    return inside


def _side(a: Point, b: Point, p: Point) -> float:
    """>0 left of A->B, <0 right, 0 on the line."""
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def _segments_intersect(p1: Point, p2: Point, p3: Point, p4: Point) -> bool:
    d1 = _side(p3, p4, p1)
    d2 = _side(p3, p4, p2)
    d3 = _side(p1, p2, p3)
    d4 = _side(p1, p2, p4)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0))


# --------------------------------------------------------------------------- #
# Config containers (pixel space, rebuilt when frame size or config changes)
# --------------------------------------------------------------------------- #
@dataclass
class PixZone:
    id: int
    name: str
    zone_type: str
    polygon: List[Point]


@dataclass
class PixLine:
    id: int
    name: str
    a: Point
    b: Point


@dataclass
class _TrackMemory:
    last_point: Optional[Point] = None
    inside_zone: Dict[int, bool] = field(default_factory=dict)
    last_seen: float = field(default_factory=time.monotonic)


class AnalyticsEngine:
    def __init__(self) -> None:
        self._zones: List[PixZone] = []
        self._lines: List[PixLine] = []
        self._mem: Dict[int, _TrackMemory] = {}
        self._frame_wh: Tuple[int, int] = (0, 0)

    def configure(
        self,
        zones_norm: List[dict],
        lines_norm: List[dict],
        frame_w: int,
        frame_h: int,
    ) -> None:
        self._frame_wh = (frame_w, frame_h)
        self._zones = [
            PixZone(
                id=z["id"],
                name=z["name"],
                zone_type=z["zone_type"],
                polygon=[(p[0] * frame_w, p[1] * frame_h) for p in z["polygon"]],
            )
            for z in zones_norm
            if z.get("enabled", True) and len(z.get("polygon", [])) >= 3
        ]
        self._lines = [
            PixLine(
                id=ln["id"],
                name=ln["name"],
                a=(ln["a"][0] * frame_w, ln["a"][1] * frame_h),
                b=(ln["b"][0] * frame_w, ln["b"][1] * frame_h),
            )
            for ln in lines_norm
            if ln.get("enabled", True)
        ]

    def evaluate(self, detections: List[TrackedDetection]) -> List[dict]:
        """Return analytics events (zone/line) triggered this frame."""
        now = time.monotonic()
        self._purge(now)
        events: List[dict] = []

        for det in detections:
            if det.track_id is None:
                continue
            mem = self._mem.setdefault(det.track_id, _TrackMemory())
            mem.last_seen = now
            pt = det.foot_point

            events.extend(self._eval_zones(det, mem, pt))
            events.extend(self._eval_lines(det, mem, pt))
            mem.last_point = pt

        return events

    # ---- zones ----
    def _eval_zones(self, det, mem, pt) -> List[dict]:
        out = []
        is_person = det.object_type == "person"
        for z in self._zones:
            now_in = point_in_polygon(pt, z.polygon)
            was_in = mem.inside_zone.get(z.id, False)
            mem.inside_zone[z.id] = now_in
            if now_in and not was_in:  # entry transition
                etype = self._entry_event(z.zone_type, is_person)
                if etype:
                    out.append(self._mk(det, etype, zone_id=z.id))
            elif not now_in and was_in:  # exit transition
                etype = self._exit_event(z.zone_type, is_person)
                if etype:
                    out.append(self._mk(det, etype, zone_id=z.id, direction="out"))
        return out

    @staticmethod
    def _entry_event(zone_type: str, is_person: bool) -> Optional[str]:
        if zone_type == "restricted":
            return "INTRUSION_ALERT"
        if zone_type in ("entry", "parking"):
            return "PERSON_ENTRY" if is_person else "VEHICLE_ENTRY"
        if zone_type == "exit":
            return "PERSON_EXIT" if is_person else "VEHICLE_EXIT"
        return None

    @staticmethod
    def _exit_event(zone_type: str, is_person: bool) -> Optional[str]:
        if zone_type in ("entry", "parking"):
            return "PERSON_EXIT" if is_person else "VEHICLE_EXIT"
        return None

    # ---- lines ----
    def _eval_lines(self, det, mem, pt) -> List[dict]:
        out = []
        if mem.last_point is None:
            return out
        for ln in self._lines:
            if _segments_intersect(mem.last_point, pt, ln.a, ln.b):
                # Direction from sign of side before/after.
                direction = "in" if _side(ln.a, ln.b, pt) >= 0 else "out"
                out.append(
                    self._mk(det, "LINE_CROSSING", line_id=ln.id, direction=direction)
                )
        return out

    def _mk(self, det, event_type, zone_id=None, line_id=None, direction=None) -> dict:
        return {
            "event_type": event_type,
            "object_type": det.object_type,
            "confidence": det.confidence,
            "track_id": det.track_id,
            "bounding_box": det.bounding_box,
            "zone_id": zone_id,
            "line_id": line_id,
            "direction": direction,
        }

    def _purge(self, now: float, ttl: float = 5.0) -> None:
        stale = [tid for tid, m in self._mem.items() if (now - m.last_seen) > ttl]
        for tid in stale:
            del self._mem[tid]
