"""
Fire & smoke unit tests for the AI inference layer.

Covers: event-type mapping + critical flag, snapshot eligibility, and the
SmartFilter critical overrides (fire/smoke confirm faster than ordinary tracks).
These avoid loading the YOLO model — they exercise pure logic only.
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from config import FireSmokeConfig, SmartFilterConfig  # noqa: E402
from detector import CRITICAL_OBJECT_TYPES, TrackedDetection  # noqa: E402
from event_manager import (  # noqa: E402
    CRITICAL_EVENT_TYPES,
    EVENT_TYPE_MAP,
    SNAPSHOT_EVENT_TYPES,
    build_detection_event,
)
from smart_filter import SmartFilter  # noqa: E402


def _det(object_type, track_id=1, conf=0.9):
    return TrackedDetection(
        track_id=track_id, object_type=object_type, confidence=conf,
        bounding_box=[0, 0, 10, 10],
    )


def test_event_type_mapping():
    assert EVENT_TYPE_MAP["fire"] == "FIRE_DETECTED"
    assert EVENT_TYPE_MAP["smoke"] == "SMOKE_DETECTED"


def test_build_fire_event_is_critical():
    ev = build_detection_event(_det("fire"), camera_id=1, snapshot_b64="abc")
    assert ev["event_type"] == "FIRE_DETECTED"
    assert ev["object_type"] == "fire"
    assert ev["critical"] is True
    assert ev["snapshot_b64"] == "abc"


def test_build_person_event_not_critical():
    ev = build_detection_event(_det("person"), camera_id=1, snapshot_b64=None)
    assert ev["critical"] is False


def test_snapshot_event_types_include_fire_and_smoke():
    assert {"FIRE_DETECTED", "SMOKE_DETECTED"} <= SNAPSHOT_EVENT_TYPES
    assert {"FIRE_DETECTED", "SMOKE_DETECTED"} == CRITICAL_EVENT_TYPES
    assert CRITICAL_OBJECT_TYPES == frozenset({"fire", "smoke"})


def test_tracked_detection_is_critical_flag():
    assert _det("fire").is_critical is True
    assert _det("smoke").is_critical is True
    assert _det("car").is_critical is False


def test_smart_filter_critical_confirms_faster():
    # Ordinary classes need 5 frames; fire needs only 2 via override.
    cfg = SmartFilterConfig()  # confirm_frames=5 by default
    sf = SmartFilter(cfg, overrides={"fire": (2, 10.0), "smoke": (2, 10.0)})

    # Fire: no alert on frame 1, alert on frame 2.
    assert sf.update([_det("fire", track_id=1)]) == []
    fired = sf.update([_det("fire", track_id=1)])
    assert len(fired) == 1 and fired[0].object_type == "fire"

    # Person on the same filter still needs the full 5 confirmations.
    for _ in range(4):
        assert sf.update([_det("person", track_id=2)]) == []
    person_fired = sf.update([_det("person", track_id=2)])
    assert len(person_fired) == 1 and person_fired[0].object_type == "person"


def test_fire_smoke_config_defaults():
    fs = FireSmokeConfig()
    assert fs.fire_class_ids == [0]
    assert fs.smoke_class_ids == [1]
    assert 0.0 < fs.fire_confidence <= 1.0
    assert fs.confirm_frames >= 1
