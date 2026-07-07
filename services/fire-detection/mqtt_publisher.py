"""
Critical-alert MQTT publisher for the fire-detection service.

Publishes to alert/fire and alert/smoke — the same topics the ESP32 alert node
already subscribes to — so a camera-detected fire triggers the node's highest-
priority alarm with no firmware change. Also publishes a retained component
status so the platform health view sees this microservice.
"""
from __future__ import annotations

import json
import logging
import threading
import time
import uuid

import paho.mqtt.client as mqtt

from config import MQTTConfig

logger = logging.getLogger("mqtt_pub")


class AlertPublisher:
    def __init__(self, cfg: MQTTConfig):
        self.cfg = cfg
        self._connected = threading.Event()
        # Unique client id per PROCESS. The camera-manager runs one fire-detection
        # process per camera; a shared/fixed id makes the broker evict each
        # duplicate as the next connects -> an endless connect/disconnect storm
        # that drops realtime messages. A random suffix guarantees uniqueness.
        self._client_id = f"{cfg.client_id}-{uuid.uuid4().hex[:6]}"
        self._client = mqtt.Client(client_id=self._client_id, clean_session=True)
        if cfg.username:
            self._client.username_pw_set(cfg.username, cfg.password)
        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect
        self._client.reconnect_delay_set(min_delay=1, max_delay=30)
        self._client.will_set(
            cfg.topic_status,
            json.dumps({"component": "fire-detection", "online": False}),
            qos=cfg.qos, retain=True,
        )

    def start(self) -> None:
        if not self.cfg.enabled:
            logger.info("Fire alert MQTT disabled")
            return
        try:
            self._client.connect_async(self.cfg.host, self.cfg.port, self.cfg.keepalive)
            self._client.loop_start()
            logger.info("Alert publisher -> %s:%d", self.cfg.host, self.cfg.port)
        except Exception as exc:  # noqa: BLE001
            logger.error("Alert MQTT connect failed: %s", exc)

    def stop(self) -> None:
        if not self.cfg.enabled:
            return
        try:
            self._client.publish(
                self.cfg.topic_status,
                json.dumps({"component": "fire-detection", "online": False}),
                qos=self.cfg.qos, retain=True,
            )
            self._client.loop_stop()
            self._client.disconnect()
        except Exception:  # noqa: BLE001
            pass

    def publish_alert(self, object_type: str, payload: dict) -> None:
        """Publish a fire or smoke alert. object_type is 'fire' or 'smoke'."""
        if not self.cfg.enabled:
            return
        topic = self.cfg.topic_fire if object_type == "fire" else self.cfg.topic_smoke
        try:
            self._client.publish(topic, json.dumps(payload), qos=self.cfg.qos, retain=False)
        except Exception:  # noqa: BLE001
            pass

    def heartbeat(self) -> None:
        if not self.cfg.enabled:
            return
        try:
            self._client.publish(
                self.cfg.topic_status,
                json.dumps({"component": "fire-detection", "online": True}),
                qos=self.cfg.qos, retain=True,
            )
        except Exception:  # noqa: BLE001
            pass

    @property
    def connected(self) -> bool:
        return self._connected.is_set()

    def _on_connect(self, *_a):
        self._connected.set()
        self.heartbeat()
        logger.info("Alert publisher connected")

    def _on_disconnect(self, *_a):
        self._connected.clear()
