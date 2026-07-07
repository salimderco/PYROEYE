"""AI inference service configuration (V2)."""
from __future__ import annotations

import os
import pathlib
from dataclasses import dataclass, field
from typing import Dict, List

# Load .env from the service directory without requiring python-dotenv.
_env_file = pathlib.Path(__file__).parent / ".env"
if _env_file.exists():
    for _line in _env_file.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _, _v = _line.partition("=")
            if _k.strip() not in os.environ:
                os.environ[_k.strip()] = _v.strip()


def _s(k, d): return os.getenv(k, d)
def _i(k, d):
    try: return int(os.getenv(k, str(d)))
    except (TypeError, ValueError): return d
def _f(k, d):
    try: return float(os.getenv(k, str(d)))
    except (TypeError, ValueError): return d
def _b(k, d): return os.getenv(k, str(d)).lower() == "true"
def _il(k, d: List[int]) -> List[int]:
    raw = os.getenv(k)
    if not raw:
        return list(d)
    try:
        return [int(x) for x in raw.replace(" ", "").split(",") if x != ""]
    except ValueError:
        return list(d)


@dataclass(frozen=True)
class CameraConfig:
    camera_id: int = _i("CAMERA_ID", 1)
    rtsp_url: str = _s("RTSP_URL", "rtsp://127.0.0.1:8554/cam1")
    frame_width: int = _i("FRAME_WIDTH", 640)
    frame_height: int = _i("FRAME_HEIGHT", 384)
    reconnect_delay_s: float = _f("RECONNECT_DELAY_S", 2.0)
    force_tcp: bool = _b("RTSP_FORCE_TCP", True)


@dataclass(frozen=True)
class InferenceConfig:
    model_path: str = _s("MODEL_PATH", "yolov8n.pt")
    tracker_cfg: str = _s("TRACKER_CFG", "bytetrack.yaml")
    confidence_threshold: float = _f("CONFIDENCE_THRESHOLD", 0.5)
    frame_skip: int = _i("FRAME_SKIP", 3)
    num_threads: int = _i("INFERENCE_THREADS", 4)
    imgsz: int = _i("INFERENCE_IMGSZ", 640)
    classes_of_interest: Dict[int, str] = field(
        default_factory=lambda: {0: "person", 2: "car", 5: "bus", 7: "truck"}
    )

    @property
    def class_ids(self) -> List[int]:
        return list(self.classes_of_interest.keys())


@dataclass(frozen=True)
class SmartFilterConfig:
    # Priority 4: a track must be seen this many consecutive processed frames
    # before its first alert fires (false-positive suppression).
    confirm_frames: int = _i("CONFIRM_FRAMES", 5)
    # Per-track cooldown: ignore repeat alerts for the same track for N seconds.
    cooldown_seconds: float = _f("COOLDOWN_SECONDS", 30.0)
    # A track is considered lost (and its state purged) after this gap.
    track_ttl_seconds: float = _f("TRACK_TTL_SECONDS", 5.0)


@dataclass(frozen=True)
class FireSmokeConfig:
    """Fire & smoke detection (critical events).

    Runs an optional dedicated YOLO model alongside the COCO detector — fire and
    smoke are NOT COCO classes, so a purpose-trained model is required. If the
    model file is absent the feature is simply inert: the rest of the system
    still treats fire/smoke as first-class event types, so you can wire a model
    later with no code changes. Stays CPU-only (device=cpu, same as the detector).

    Critical events use faster confirmation and a shorter cooldown than ordinary
    detections — a fire must surface immediately and keep re-alerting.
    """
    enabled: bool = _b("FIRE_SMOKE_ENABLED", False)
    model_path: str = _s("FIRE_SMOKE_MODEL_PATH", "fire_smoke.pt")
    fire_confidence: float = _f("FIRE_CONFIDENCE_THRESHOLD", 0.45)
    smoke_confidence: float = _f("SMOKE_CONFIDENCE_THRESHOLD", 0.40)
    # Class ids in the fire/smoke model -> our labels. Defaults match the common
    # 2-class fire/smoke datasets (0=fire, 1=smoke); override per your model.
    fire_class_ids: List[int] = field(default_factory=lambda: _il("FIRE_CLASS_IDS", [0]))
    smoke_class_ids: List[int] = field(default_factory=lambda: _il("SMOKE_CLASS_IDS", [1]))
    imgsz: int = _i("FIRE_SMOKE_IMGSZ", 640)
    # Critical smart-filter overrides (per-track): confirm faster, re-alert sooner.
    confirm_frames: int = _i("FIRE_SMOKE_CONFIRM_FRAMES", 2)
    cooldown_seconds: float = _f("FIRE_SMOKE_COOLDOWN_SECONDS", 10.0)


@dataclass(frozen=True)
class SnapshotConfig:
    enabled: bool = _b("SNAPSHOT_ENABLED", True)
    jpeg_quality: int = _i("SNAPSHOT_JPEG_QUALITY", 75)
    # Draw bbox + label onto the snapshot before sending.
    annotate: bool = _b("SNAPSHOT_ANNOTATE", True)


@dataclass(frozen=True)
class BackendConfig:
    base_url: str = _s("BACKEND_URL", "http://127.0.0.1:8000")
    events_path: str = _s("BACKEND_EVENTS_PATH", "/internal/events")
    heartbeat_path: str = _s("BACKEND_HEARTBEAT_PATH", "/internal/heartbeat")
    component_path: str = _s("BACKEND_COMPONENT_PATH", "/internal/component-heartbeat")
    zones_path: str = _s("BACKEND_ZONES_PATH", "/zones")
    lines_path: str = _s("BACKEND_LINES_PATH", "/lines")
    request_timeout_s: float = _f("BACKEND_TIMEOUT_S", 3.0)
    offline_queue_size: int = _i("OFFLINE_QUEUE_SIZE", 500)
    heartbeat_interval_s: float = _f("HEARTBEAT_INTERVAL_S", 10.0)
    config_refresh_s: float = _f("CONFIG_REFRESH_S", 30.0)
    # Optional JWT for fetching zones/lines if those endpoints are protected.
    auth_token: str = _s("BACKEND_TOKEN", "")


@dataclass(frozen=True)
class MQTTConfig:
    """Direct broker connection for the low-latency live detection overlay feed.
    Confirmed alerts still flow through the backend; this is the per-frame box
    stream that the Flutter overlay paints onto the live video."""
    enabled: bool = _b("DETECTION_MQTT_ENABLED", True)
    host: str = _s("MQTT_HOST", "127.0.0.1")
    port: int = _i("MQTT_PORT", 1883)
    username: str = _s("MQTT_USERNAME", "")
    password: str = _s("MQTT_PASSWORD", "")
    keepalive: int = _i("MQTT_KEEPALIVE", 30)
    # Publish at most this many detection frames per second (throttle).
    max_publish_fps: float = _f("DETECTION_PUBLISH_FPS", 10.0)


@dataclass(frozen=True)
class Settings:
    camera: CameraConfig = field(default_factory=CameraConfig)
    inference: InferenceConfig = field(default_factory=InferenceConfig)
    smart: SmartFilterConfig = field(default_factory=SmartFilterConfig)
    fire_smoke: FireSmokeConfig = field(default_factory=FireSmokeConfig)
    snapshot: SnapshotConfig = field(default_factory=SnapshotConfig)
    backend: BackendConfig = field(default_factory=BackendConfig)
    mqtt: MQTTConfig = field(default_factory=MQTTConfig)
    log_level: str = _s("LOG_LEVEL", "INFO")


settings = Settings()
