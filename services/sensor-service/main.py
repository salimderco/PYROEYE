"""
Environmental Sensor service entrypoint.

  MQTT sensor/dht | sensor/flame | sensor/gas
    -> parse + update in-memory registry (latest values, health)
    -> POST reading to backend (/firesafety/internal/reading)
    -> derive threshold events -> POST to backend (/firesafety/internal/event)
  Background health sweep -> mark offline on timeout -> POST health flip.

The ESP node handles its own real-time local alarms; this service is the
data/telemetry + health authority that feeds the platform and the app.

Run:  python main.py
"""
from __future__ import annotations

import json
import logging
import signal
import sys
import threading
import time
from datetime import datetime, timezone

import uuid

import paho.mqtt.client as mqtt

from backend_client import BackendClient
from config import settings
from registry import SensorRegistry

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)-7s [%(name)s] %(message)s",
)
logger = logging.getLogger("main")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sensor_uid(payload: dict) -> str:
    return (
        payload.get("id")
        or payload.get("sensor")
        or payload.get("component")
        or settings.health.default_sensor_uid
    )


def _as_bool(v) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v != 0
    return str(v).strip().lower() in ("1", "true", "yes", "on")


class SensorService:
    def __init__(self) -> None:
        self.registry = SensorRegistry(settings.thresholds)
        self.backend = BackendClient(settings.backend)
        self._running = True
        self._client = mqtt.Client(client_id=f"{settings.mqtt.client_id}-{uuid.uuid4().hex[:6]}", clean_session=True)
        if settings.mqtt.username:
            self._client.username_pw_set(settings.mqtt.username, settings.mqtt.password)
        self._client.on_connect = self._on_connect
        self._client.on_message = self._on_message
        self._client.reconnect_delay_set(min_delay=1, max_delay=30)

    # ---- lifecycle ----
    def _sig(self, signum, _f):
        logger.info("Signal %s -> shutting down", signum)
        self._running = False

    def run(self) -> None:
        signal.signal(signal.SIGINT, self._sig)
        signal.signal(signal.SIGTERM, self._sig)
        self.backend.start()
        try:
            self._client.connect_async(
                settings.mqtt.host, settings.mqtt.port, settings.mqtt.keepalive
            )
            self._client.loop_start()
        except Exception as exc:  # noqa: BLE001
            logger.error("MQTT connect failed: %s", exc)
        threading.Thread(target=self._health_loop, name="health", daemon=True).start()
        logger.info("Sensor service started (broker %s:%d)",
                    settings.mqtt.host, settings.mqtt.port)
        while self._running:
            time.sleep(0.5)
        self._client.loop_stop()
        self.backend.stop()
        logger.info("Sensor service stopped")

    # ---- MQTT ----
    def _on_connect(self, client, *_a):
        for topic in (settings.mqtt.topic_dht, settings.mqtt.topic_flame,
                      settings.mqtt.topic_gas):
            client.subscribe(topic, qos=1)
        logger.info("Subscribed: %s, %s, %s",
                    settings.mqtt.topic_dht, settings.mqtt.topic_flame,
                    settings.mqtt.topic_gas)

    def _on_message(self, _c, _u, msg):
        try:
            payload = json.loads(msg.payload.decode("utf-8", "ignore"))
        except (ValueError, AttributeError):
            return
        if not isinstance(payload, dict):
            return
        try:
            self._process(payload, msg.topic)
        except Exception as exc:  # noqa: BLE001 - never let one bad message break ingestion
            logger.warning("Error processing message on %s: %s", msg.topic, exc)

    def _process(self, payload: dict, topic: str) -> None:
        uid = _sensor_uid(payload)
        logger.info("[PIPE 1/4] ESP32 -> MQTT -> sensor-service | topic=%s uid=%s payload=%s",
                    topic, uid, payload)

        temperature = payload.get("temp", payload.get("temperature"))
        humidity = payload.get("humidity", payload.get("hum"))
        flame = payload.get("flame")
        gas = payload.get("gas", payload.get("ppm"))

        kind = "environmental"
        if topic == settings.mqtt.topic_flame or flame is not None:
            kind = "flame"
        elif topic == settings.mqtt.topic_gas or gas is not None:
            kind = "gas"
        elif temperature is not None or humidity is not None:
            kind = "dht"

        state = self.registry.record(
            uid,
            kind=kind,
            location=payload.get("location", settings.health.default_location),
            temperature=_num(temperature),
            humidity=_num(humidity),
            flame=_as_bool(flame) if flame is not None else None,
            gas=_num(gas),
        )

        # Forward the reading.
        self.backend.send_reading({
            "sensor_uid": uid,
            "kind": kind,
            "name": payload.get("name"),
            "location": state.location,
            "temperature": state.temperature if temperature is not None else None,
            "humidity": state.humidity if humidity is not None else None,
            "flame": state.flame if flame is not None else None,
            "gas": state.gas if gas is not None else None,
            "timestamp": _now_iso(),
        })
        logger.info("[PIPE 2/4] sensor-service -> backend | forwarded reading uid=%s "
                    "temp=%s hum=%s flame=%s gas=%s",
                    uid, state.temperature, state.humidity, state.flame, state.gas)

        # Derive + forward threshold events.
        for ev in self.registry.evaluate_thresholds(state):
            ev["timestamp"] = _now_iso()
            self.backend.send_event(ev)
            logger.info("THRESHOLD %s/%s sensor=%s val=%s",
                        ev["kind"], ev["severity"], uid, ev.get("value"))

    # ---- health ----
    def _health_loop(self) -> None:
        while self._running:
            time.sleep(settings.health.poll_interval_s)
            for uid in self.registry.sweep_offline(settings.health.offline_timeout_s):
                logger.info("Sensor %s OFFLINE (timeout)", uid)
                self.backend.send_health({"sensor_uid": uid, "online": False})


def _num(v):
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def main() -> int:
    SensorService().run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
