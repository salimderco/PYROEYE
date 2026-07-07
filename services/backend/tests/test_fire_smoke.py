"""
End-to-end backend tests for fire & smoke (critical events).

Covers: critical flagging, arm-bypass dispatch, MQTT alert routing
(alert/fire, alert/smoke), snapshot linkage, analytics + health metrics,
per-camera toggles, and the additive DB migration.
"""
from __future__ import annotations

import base64
from datetime import datetime, timezone


def _now():
    return datetime.now(timezone.utc).isoformat()


def _fire_event(camera_id=1, **over):
    e = {
        "event_type": "FIRE_DETECTED",
        "object_type": "fire",
        "confidence": 0.91,
        "camera_id": camera_id,
        "timestamp": _now(),
        "bounding_box": [10, 10, 80, 80],
        "track_id": 7,
    }
    e.update(over)
    return e


# 1x1 red JPEG, base64 — a valid image the backend can persist as a snapshot.
_TINY_JPEG_B64 = (
    "/9j/4AAQSkZJRgABAQEAYABgAAD/2wBDAP//////////////////////////////////"
    "////////////////////////////////////////////////////wgALCAABAAEBAREA/"
    "8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABPxA="
)


def test_fire_event_is_flagged_critical_and_routed(client):
    r = client.post("/internal/events", json=_fire_event())
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["event_type"] == "FIRE_DETECTED"
    assert body["critical"] is True
    # Routed to the fire MQTT topic.
    topics = [t for t, _ in client.fake.events]
    assert "alert/fire" in topics


def test_smoke_event_routes_to_smoke_topic(client):
    r = client.post(
        "/internal/events",
        json=_fire_event(event_type="SMOKE_DETECTED", object_type="smoke"),
    )
    assert r.status_code == 200
    assert r.json()["critical"] is True
    assert "alert/smoke" in [t for t, _ in client.fake.events]


def test_critical_bypasses_arm_when_disarmed(client):
    # Disarm the system; ordinary events would NOT dispatch, critical still must.
    import state as state_mod
    state_mod.state.set_armed(False)
    try:
        client.fake.events.clear()
        # Ordinary person event: suppressed while disarmed.
        client.post(
            "/internal/events",
            json=_fire_event(event_type="PERSON_DETECTED", object_type="person"),
        )
        assert client.fake.events == []
        # Fire event: dispatched despite being disarmed.
        client.post("/internal/events", json=_fire_event())
        assert "alert/fire" in [t for t, _ in client.fake.events]
    finally:
        state_mod.state.set_armed(True)


def test_derives_critical_from_event_type_without_flag(client):
    # Producer omits the `critical` flag entirely — backend still derives it.
    ev = _fire_event()
    ev.pop("critical", None)
    r = client.post("/internal/events", json=ev)
    assert r.json()["critical"] is True


def test_snapshot_linked_to_fire_event(client, auth):
    r = client.post("/internal/events", json=_fire_event(snapshot_b64=_TINY_JPEG_B64))
    assert r.status_code == 200
    snap_id = r.json()["snapshot_id"]
    assert snap_id is not None
    # The snapshot is fetchable and tagged with the fire object type.
    snaps = client.get("/snapshots", headers=auth).json()
    match = [s for s in snaps if s["id"] == snap_id]
    assert match and match[0]["object_type"] == "fire"


def test_analytics_counts_fire_smoke_and_critical(client, auth):
    client.post("/internal/events", json=_fire_event())
    client.post(
        "/internal/events",
        json=_fire_event(event_type="SMOKE_DETECTED", object_type="smoke"),
    )
    a = client.get("/analytics/summary", headers=auth).json()
    assert a["fire_today"] >= 1
    assert a["smoke_today"] >= 1
    assert a["critical_today"] >= 2
    assert len(a["critical_trend"]) == 24


def test_health_includes_critical_metrics(client, auth):
    client.post("/internal/events", json=_fire_event())
    h = client.get("/health/system", headers=auth).json()
    assert h["fire_today"] >= 1
    assert h["critical_today"] >= 1
    assert h["critical_unacknowledged"] >= 1


def test_per_camera_toggles_roundtrip(client, auth):
    created = client.post(
        "/cameras",
        headers=auth,
        json={
            "name": "Cam A",
            "rtsp_url": "rtsp://x/y",
            "fire_detection_enabled": True,
            "smoke_detection_enabled": False,
        },
    ).json()
    assert created["fire_detection_enabled"] is True
    assert created["smoke_detection_enabled"] is False

    updated = client.put(
        f"/cameras/{created['id']}",
        headers=auth,
        json={"smoke_detection_enabled": True},
    ).json()
    assert updated["smoke_detection_enabled"] is True
    assert updated["fire_detection_enabled"] is True  # unchanged


def test_migration_added_columns(client):
    # init_db()/run_migrations() ran on startup — verify the new columns exist.
    from sqlalchemy import inspect
    import database

    insp = inspect(database.engine)
    ev_cols = {c["name"] for c in insp.get_columns("events")}
    cam_cols = {c["name"] for c in insp.get_columns("cameras")}
    assert "critical" in ev_cols
    assert {"fire_detection_enabled", "smoke_detection_enabled"} <= cam_cols
