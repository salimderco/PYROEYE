"""
Event-triggered recording daemon (Priority 3).

Subscribes to the MQTT alert topics and, on each alert, records a clip from the
camera's MediaMTX stream (NOT from the YOLO service) via ffmpeg, then registers
it with the backend (`POST /internal/recordings`) so it appears in `/recordings`
and is playable in the Flutter app.

Per-camera cooldown prevents a burst of alerts from spawning overlapping
recordings. Clips are written under RECORDINGS_DIR/camera_<id>/.

Run:
    MEDIAMTX_RTSP_BASE=rtsp://192.168.1.50:8554 \
    BACKEND_URL=http://192.168.1.50:8000 \
    MQTT_HOST=192.168.1.50 \
    RECORDINGS_DIR=./storage/recordings \
    python event_recorder.py
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from typing import Dict

import paho.mqtt.client as mqtt

from recorder import RecorderConfig, record_event_clip

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-7s [%(name)s] %(message)s",
)
logger = logging.getLogger("event_recorder")

MQTT_HOST = os.getenv("MQTT_HOST", "127.0.0.1")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USERNAME", "")
MQTT_PASS = os.getenv("MQTT_PASSWORD", "")
MEDIAMTX_RTSP_BASE = os.getenv("MEDIAMTX_RTSP_BASE", "rtsp://127.0.0.1:8554")
BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")
RECORDINGS_DIR = os.getenv("RECORDINGS_DIR", "./storage/recordings")
PRE_SECONDS = int(os.getenv("PRE_SECONDS", "10"))
POST_SECONDS = int(os.getenv("POST_SECONDS", "20"))
COOLDOWN_S = float(os.getenv("RECORD_COOLDOWN_S", "30"))

ALERT_TOPICS = [
    ("alert/person", 1),
    ("alert/vehicle", 1),
    ("alert/intrusion", 1),
    ("alert/control", 1),
]

_last_record: Dict[int, float] = {}
_lock = threading.Lock()


def _stream_url(camera_id: int) -> str:
    return f"{MEDIAMTX_RTSP_BASE.rstrip('/')}/cam{camera_id}"


def _record(camera_id: int, event_id, post_seconds: int, respect_cooldown: bool) -> None:
    if not camera_id:
        return
    if respect_cooldown:
        now = time.monotonic()
        with _lock:
            last = _last_record.get(camera_id, 0.0)
            if (now - last) < COOLDOWN_S:
                return
            _last_record[camera_id] = now

    cfg = RecorderConfig(
        camera_id=camera_id,
        stream_url=_stream_url(camera_id),
        output_dir=os.path.join(RECORDINGS_DIR, f"camera_{camera_id}"),
        backend_url=BACKEND_URL,
        pre_seconds=PRE_SECONDS,
        post_seconds=post_seconds,
        mode="event",
    )
    logger.info("Recording clip cam=%s event=%s post=%ds", camera_id, event_id, post_seconds)
    threading.Thread(
        target=record_event_clip,
        args=(cfg, event_id if event_id is not None else 0),
        daemon=True,
    ).start()


def _handle_alert(payload: dict) -> None:
    _record(
        int(payload.get("camera_id", 0)),
        payload.get("id"),
        POST_SECONDS,
        respect_cooldown=True,
    )


def _handle_control(payload: dict) -> None:
    if payload.get("command") != "record":
        return  # mute/test are for the ESP32, not the recorder
    _record(
        int(payload.get("camera_id", 0)),
        None,
        int(payload.get("seconds", POST_SECONDS)),
        respect_cooldown=False,  # manual request always records
    )


def _on_connect(client, _u, _f, rc, *args):
    if rc == 0:
        logger.info("Connected to MQTT %s:%d", MQTT_HOST, MQTT_PORT)
        client.subscribe(ALERT_TOPICS)
    else:
        logger.error("MQTT connect failed rc=%s", rc)


def _on_message(_c, _u, msg):
    try:
        payload = json.loads(msg.payload.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return
    if msg.topic == "alert/control":
        _handle_control(payload)
    else:
        _handle_alert(payload)


def main() -> None:
    client = mqtt.Client(client_id="event-recorder", clean_session=True)
    if MQTT_USER:
        client.username_pw_set(MQTT_USER, MQTT_PASS)
    client.on_connect = _on_connect
    client.on_message = _on_message
    client.reconnect_delay_set(min_delay=1, max_delay=30)
    client.connect_async(MQTT_HOST, MQTT_PORT, 30)
    logger.info("Event recorder started (pre=%ds post=%ds cooldown=%ss)",
                PRE_SECONDS, POST_SECONDS, COOLDOWN_S)
    client.loop_forever()


if __name__ == "__main__":
    main()
