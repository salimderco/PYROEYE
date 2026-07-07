"""
Tests for the isolated Fire Safety subsystem.

Covers sensor ingest + registry/health, fire-safety event ingest + summary,
history, acknowledgment, and — importantly — ISOLATION: fire-safety ingest does
not leak into the core surveillance `events` table, and vice-versa.
"""
from __future__ import annotations

from datetime import datetime, timezone


def _now():
    return datetime.now(timezone.utc).isoformat()


# --------------------------------- Sensors -----------------------------------
def test_sensor_reading_creates_registry_and_history(client, auth):
    r = client.post(
        "/firesafety/internal/reading",
        json={"sensor_uid": "esp32-test", "kind": "dht",
              "temperature": 24.5, "humidity": 50.0, "timestamp": _now()},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["online"] is True
    assert body["temperature"] == 24.5

    sensors = client.get("/sensors", headers=auth).json()
    assert any(s["sensor_uid"] == "esp32-test" for s in sensors)

    hist = client.get("/sensors/esp32-test/history", headers=auth).json()
    assert len(hist) >= 1
    assert hist[-1]["temperature"] == 24.5


def test_sensor_health_flip(client, auth):
    client.post("/firesafety/internal/reading",
                json={"sensor_uid": "esp32-health", "temperature": 20.0})
    client.post("/firesafety/internal/health",
                json={"sensor_uid": "esp32-health", "online": False})
    s = client.get("/sensors/esp32-health", headers=auth).json()
    assert s["online"] is False


# ------------------------------- Fire events ---------------------------------
def test_fire_event_ingest_and_summary(client, auth):
    r = client.post(
        "/firesafety/internal/event",
        json={"source": "ai", "kind": "fire", "severity": "critical",
              "camera_id": 1, "confidence": 0.9,
              "message": "fire on cam 1", "timestamp": _now()},
    )
    assert r.status_code == 200, r.text
    assert r.json()["kind"] == "fire"

    client.post(
        "/firesafety/internal/event",
        json={"source": "gas", "kind": "gas", "severity": "warning",
              "sensor_uid": "esp32-test", "value": 420.0, "timestamp": _now()},
    )

    events = client.get("/firesafety/events", headers=auth).json()
    kinds = {e["kind"] for e in events}
    assert {"fire", "gas"} <= kinds

    summary = client.get("/firesafety/summary", headers=auth).json()
    assert summary["fire_today"] >= 1
    assert summary["gas_today"] >= 1
    assert summary["critical_today"] >= 1
    assert "gas_critical_ppm" in summary["thresholds"]


def test_fire_event_acknowledge(client, auth):
    ev = client.post(
        "/firesafety/internal/event",
        json={"source": "flame", "kind": "flame", "severity": "critical",
              "sensor_uid": "esp32-test", "timestamp": _now()},
    ).json()
    r = client.post(f"/firesafety/events/{ev['id']}/ack", headers=auth, json={})
    assert r.status_code == 200
    assert r.json()["acknowledged"] is True


# -------------------------------- Isolation ----------------------------------
def test_firesafety_does_not_leak_into_core_events(client, auth):
    before = len(client.get("/events", headers=auth).json())
    client.post(
        "/firesafety/internal/event",
        json={"source": "ai", "kind": "smoke", "severity": "critical",
              "camera_id": 2, "timestamp": _now()},
    )
    after = len(client.get("/events", headers=auth).json())
    # The fire-safety event must NOT appear in the surveillance events table.
    assert after == before


def test_core_event_does_not_leak_into_firesafety(client, auth):
    before = len(client.get("/firesafety/events", headers=auth).json())
    client.post(
        "/internal/events",
        json={"event_type": "PERSON_DETECTED", "object_type": "person",
              "confidence": 0.8, "camera_id": 1, "timestamp": _now(),
              "bounding_box": [1, 2, 3, 4]},
    )
    after = len(client.get("/firesafety/events", headers=auth).json())
    assert after == before
