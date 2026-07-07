"""
Shared pytest fixtures for the backend.

Spins up the FastAPI app against a throwaway SQLite DB and replaces the MQTT
publisher with a fake that records every published (topic, payload) so tests can
assert on alert routing without a real broker.

The temp DB + env are set at import time — before any app module is imported —
so `config.settings` (a frozen dataclass evaluated at import) picks them up and
no module reloading is needed.
"""
from __future__ import annotations

import os
import pathlib
import sys
import tempfile

import pytest

# Make the app package importable (mirrors how uvicorn runs it from app/).
_APP = pathlib.Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(_APP))

# Throwaway DB + critical config, set BEFORE importing the app.
_TMPDB = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_TMPDB.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_TMPDB.name}"
os.environ["CRITICAL_BYPASS_ARM"] = "true"


class FakePublisher:
    """Stand-in for MQTTPublisher — records publishes, no network."""

    def __init__(self):
        self.events = []          # list[(topic, payload)]
        self.camera_status = []
        self.status = []
        self.control = []
        self._connected = True

    @property
    def is_connected(self):
        return self._connected

    def start(self):
        pass

    def stop(self):
        pass

    def publish_event(self, event: dict) -> bool:
        from config import settings
        topic = settings.event_topic_map.get(event.get("event_type", ""))
        if not topic:
            return False
        self.events.append((topic, event))
        return True

    def publish_camera_status(self, camera_id, payload):
        self.camera_status.append((camera_id, payload))
        return True

    def publish_status(self, payload, retain: bool = True):
        self.status.append(payload)
        return True

    def publish_control(self, payload):
        self.control.append(payload)
        return True


@pytest.fixture(scope="session")
def client():
    # Test-only shim: some host envs ship passlib + bcrypt 4.x, whose backend
    # self-test trips the "72 byte" check. Swap to a pure-Python scheme so the
    # auth flow is exercised without depending on the host's bcrypt build. The
    # production image pins compatible versions and uses bcrypt unchanged.
    import security
    from passlib.context import CryptContext
    security.pwd_ctx = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")

    # Install the fake publisher singleton before the app's lifespan starts it.
    import mqtt_client
    fake = FakePublisher()
    mqtt_client._publisher = fake

    import main
    from fastapi.testclient import TestClient

    with TestClient(main.app) as c:
        c.fake = fake  # expose for assertions
        yield c

    try:
        os.unlink(_TMPDB.name)
    except OSError:
        pass


@pytest.fixture()
def auth(client):
    """Return an Authorization header for the bootstrapped admin."""
    r = client.post("/auth/login", json={"username": "admin", "password": "admin"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
