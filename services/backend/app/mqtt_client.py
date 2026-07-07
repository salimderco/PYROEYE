"""
MQTT publisher (V2). Adds intrusion/control topics and component-aware status.

Topic map (publish):
  alert/person        person events
  alert/vehicle       vehicle events
  alert/intrusion     intrusion / line-crossing / zone events
  alert/control       remote control to ESP32 (mute/unmute, test)
  system/status       component online flags + arm state (retained)
  camera/status       per-camera online/offline + fps (retained per camera)
"""
from __future__ import annotations

import json
import logging
import threading
import uuid
from typing import Optional

import paho.mqtt.client as mqtt

from config import MQTTConfig, settings

logger = logging.getLogger("mqtt")

TOPIC_CONTROL = "alert/control"
TOPIC_SYSTEM = "system/status"
TOPIC_CAMERA = "camera/status"


class MQTTPublisher:
    def __init__(self, cfg: MQTTConfig):
        self.cfg = cfg
        self._connected = threading.Event()
        self._client = mqtt.Client(
            client_id=f"{cfg.client_id}-{uuid.uuid4().hex[:6]}", clean_session=True)
        if cfg.username:
            self._client.username_pw_set(cfg.username, cfg.password)
        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect
        self._client.reconnect_delay_set(min_delay=1, max_delay=30)
        self._client.will_set(
            TOPIC_SYSTEM,
            json.dumps({"component": "backend", "online": False}),
            qos=cfg.qos,
            retain=True,
        )

    @property
    def is_connected(self) -> bool:
        return self._connected.is_set()

    def start(self) -> None:
        try:
            self._client.connect_async(self.cfg.host, self.cfg.port, self.cfg.keepalive)
            self._client.loop_start()
            logger.info("MQTT loop started -> %s:%d", self.cfg.host, self.cfg.port)
        except Exception as exc:  # noqa: BLE001
            logger.error("MQTT connect failed: %s", exc)

    def stop(self) -> None:
        try:
            self.publish_status({"component": "backend", "online": False})
            self._client.loop_stop()
            self._client.disconnect()
        except Exception:  # noqa: BLE001
            pass

    # ---- publish helpers ----
    def publish_event(self, event: dict) -> bool:
        topic = settings.event_topic_map.get(event.get("event_type", ""))
        if not topic:
            return False
        return self._publish(topic, event)

    def publish_control(self, payload: dict) -> bool:
        return self._publish(TOPIC_CONTROL, payload)

    def publish_status(self, payload: dict, retain: bool = True) -> bool:
        return self._publish(TOPIC_SYSTEM, payload, retain=retain)

    def publish_camera_status(self, camera_id: int, payload: dict) -> bool:
        return self._publish(f"{TOPIC_CAMERA}/{camera_id}", payload, retain=True)

    def _publish(self, topic: str, payload: dict, retain: bool = False) -> bool:
        try:
            info = self._client.publish(
                topic, json.dumps(payload), qos=self.cfg.qos, retain=retain
            )
            return info.rc == mqtt.MQTT_ERR_SUCCESS
        except Exception as exc:  # noqa: BLE001
            logger.warning("Publish %s failed: %s", topic, exc)
            return False

    def _on_connect(self, _c, _u, _f, rc, *args):
        if rc == 0:
            self._connected.set()
            self.publish_status({"component": "backend", "online": True})
            logger.info("MQTT connected")
        else:
            self._connected.clear()

    def _on_disconnect(self, _c, _u, rc, *args):
        self._connected.clear()
        logger.warning("MQTT disconnected (rc=%s)", rc)


_publisher: Optional[MQTTPublisher] = None


def get_publisher() -> MQTTPublisher:
    global _publisher
    if _publisher is None:
        _publisher = MQTTPublisher(settings.mqtt)
    return _publisher
