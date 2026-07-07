"""
Fire & Smoke Detection service configuration.

Standalone microservice — independent of the ByteTrack person/vehicle AI service.
It runs a dedicated fire/smoke YOLO model on one camera's RTSP stream, publishes
critical MQTT alerts (alert/fire, alert/smoke) for the ESP32 alert node, and
posts events to the backend Fire Safety subsystem (/firesafety/internal/event).

All settings come from environment variables (loaded from ./.env if present).
"""
from __future__ import annotations

import os
import pathlib
from dataclasses import dataclass, field
from typing import Dict, List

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
def _b(k, d): return os.getenv(k, str(d)).strip().lower() in ("1", "true", "yes", "on")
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
class ModelConfig:
    """Dedicated fire/smoke detection model.

    The model is "selected from the internet" — a community Ultralytics YOLOv8
    model trained on fire/smoke datasets (2 classes: 0=fire, 1=smoke). On first
    run, model_loader downloads FIRE_MODEL_URL to FIRE_MODEL_PATH (if a URL is
    set and the file is absent). If no model is available the service runs in a
    safe INERT mode (no detections) and logs how to provide one — it never
    crashes the pipeline. See README for recommended model sources.
    """
    model_path: str = _s("FIRE_MODEL_PATH", "models/fire_smoke.pt")
    model_url: str = _s("FIRE_MODEL_URL", "")
    imgsz: int = _i("FIRE_IMGSZ", 640)
    num_threads: int = _i("FIRE_THREADS", 2)
    fire_confidence: float = _f("FIRE_CONFIDENCE", 0.45)
    smoke_confidence: float = _f("SMOKE_CONFIDENCE", 0.40)
    fire_class_ids: List[int] = field(default_factory=lambda: _il("FIRE_CLASS_IDS", [0]))
    smoke_class_ids: List[int] = field(default_factory=lambda: _il("SMOKE_CLASS_IDS", [1]))
    # Frames a class must persist before its first alert fires (FP suppression).
    # Acts as the "N" in N-of-M temporal voting (see vote_window_s below).
    confirm_frames: int = _i("FIRE_CONFIRM_FRAMES", 2)
    # Per-class cooldown between repeat alerts (seconds) — a fire must keep re-alerting.
    cooldown_seconds: float = _f("FIRE_COOLDOWN_SECONDS", 12.0)
    frame_skip: int = _i("FIRE_FRAME_SKIP", 3)

    # --- Accuracy: multi-signal validation (precision) + temporal voting (recall) ---
    # These refine the SAME detections/alerts; they do not change outputs, topics,
    # payloads, or the service interface — only WHICH candidates become alerts.
    # Lower YOLO threshold used only to *gather* candidates; the class thresholds
    # above + the validators below make the final accept/reject decision.
    gather_conf: float = _f("FIRE_GATHER_CONF", 0.25)
    # Reject detections in a static image region (real fire/smoke flickers/moves).
    motion_validation: bool = _b("FIRE_MOTION_VALIDATION", True)
    motion_min: float = _f("FIRE_MOTION_MIN", 2.0)          # mean |Δgray| in box (0-255)
    # A "fire"-class box must contain at least this fraction of flame-coloured pixels.
    color_validation: bool = _b("FIRE_COLOR_VALIDATION", True)
    color_min_ratio: float = _f("FIRE_COLOR_MIN_RATIO", 0.04)
    # The D-Fire model often labels a small/real flame as "smoke". A detection
    # whose box is at least this fraction flame-coloured is (re)classified as FIRE
    # regardless of the model's label, so a lighter/flame fires alert/fire. Kept
    # >= color_min_ratio so a reclassified detection still passes fire validation.
    reclass_color_ratio: float = _f("FIRE_RECLASS_COLOR_RATIO", 0.06)
    # Temporal voting window: a class must be seen in >= confirm_frames detections
    # within the last vote_window_s seconds, clustered in the same region (IoU).
    vote_window_s: float = _f("FIRE_VOTE_WINDOW_S", 3.0)
    persist_iou: float = _f("FIRE_PERSIST_IOU", 0.10)
    # Smoothed (EMA) confidence must clear the class threshold before alerting.
    ema_alpha: float = _f("FIRE_EMA_ALPHA", 0.5)

    # --- Preprocessing (improves distance / dim / low-contrast recall) ---------
    # Applied to a COPY fed to the model; colour/motion validators still use the
    # ORIGINAL frame so their signals stay truthful. All steps fail OPEN.
    preprocess_enabled: bool = _b("FIRE_PREPROCESS", True)
    clahe_enabled: bool = _b("FIRE_CLAHE", True)          # local contrast (CLAHE on L)
    clahe_clip: float = _f("FIRE_CLAHE_CLIP", 2.0)
    clahe_grid: int = _i("FIRE_CLAHE_GRID", 8)
    clahe_std_max: float = _f("FIRE_CLAHE_STD_MAX", 0.20)  # only CLAHE LOW-contrast frames
    gamma_adaptive: bool = _b("FIRE_GAMMA_ADAPTIVE", True)  # auto-brighten dark scenes
    gamma_target: float = _f("FIRE_GAMMA_TARGET", 0.48)     # target mean luma (0-1)
    gamma_min: float = _f("FIRE_GAMMA_MIN", 0.5)
    gamma_max: float = _f("FIRE_GAMMA_MAX", 2.5)
    sharpen_enabled: bool = _b("FIRE_SHARPEN", True)        # unsharp mask (small/far fire)
    sharpen_amount: float = _f("FIRE_SHARPEN_AMOUNT", 0.5)
    denoise_enabled: bool = _b("FIRE_DENOISE", False)       # bilateral (off: CPU cost)

    # --- Extra postprocessing --------------------------------------------------
    # Adaptive confidence: strong corroborating evidence (motion + flame colour)
    # lowers the effective threshold (recall/distance); weak evidence raises it (FP).
    adaptive_threshold: bool = _b("FIRE_ADAPTIVE_THRESHOLD", True)
    adaptive_max_drop: float = _f("FIRE_ADAPTIVE_MAX_DROP", 0.12)
    adaptive_max_raise: float = _f("FIRE_ADAPTIVE_MAX_RAISE", 0.10)
    # Shape consistency: reject implausibly thin/wide boxes (bars, edges, trims).
    shape_check: bool = _b("FIRE_SHAPE_CHECK", True)
    max_aspect_ratio: float = _f("FIRE_MAX_ASPECT", 6.0)
    # Bounding-box smoothing (EMA of the fired box across the voting window).
    box_smoothing: bool = _b("FIRE_BOX_SMOOTHING", True)
    box_ema_alpha: float = _f("FIRE_BOX_EMA_ALPHA", 0.5)

    @property
    def label_map(self) -> Dict[int, str]:
        m = {cid: "fire" for cid in self.fire_class_ids}
        m.update({cid: "smoke" for cid in self.smoke_class_ids})
        return m

    @property
    def threshold_map(self) -> Dict[int, float]:
        m = {cid: self.fire_confidence for cid in self.fire_class_ids}
        m.update({cid: self.smoke_confidence for cid in self.smoke_class_ids})
        return m


@dataclass(frozen=True)
class MQTTConfig:
    enabled: bool = _b("FIRE_MQTT_ENABLED", True)
    host: str = _s("MQTT_HOST", "127.0.0.1")
    port: int = _i("MQTT_PORT", 1883)
    username: str = _s("MQTT_USERNAME", "")
    password: str = _s("MQTT_PASSWORD", "")
    keepalive: int = _i("MQTT_KEEPALIVE", 30)
    client_id: str = _s("FIRE_MQTT_CLIENT_ID", "fire-detection-01")
    qos: int = _i("MQTT_QOS", 1)
    topic_fire: str = _s("TOPIC_FIRE", "alert/fire")
    topic_smoke: str = _s("TOPIC_SMOKE", "alert/smoke")
    topic_status: str = _s("TOPIC_STATUS", "system/status")


@dataclass(frozen=True)
class BackendConfig:
    base_url: str = _s("BACKEND_URL", "http://127.0.0.1:8000")
    event_path: str = _s("FIRE_EVENT_PATH", "/firesafety/internal/event")
    camera_path: str = _s("FIRE_CAMERA_PATH", "/cameras")
    request_timeout_s: float = _f("BACKEND_TIMEOUT_S", 3.0)
    config_refresh_s: float = _f("CONFIG_REFRESH_S", 30.0)
    component_path: str = _s("BACKEND_COMPONENT_PATH", "/internal/component-heartbeat")
    auth_token: str = _s("BACKEND_TOKEN", "")


@dataclass(frozen=True)
class SnapshotConfig:
    enabled: bool = _b("SNAPSHOT_ENABLED", True)
    jpeg_quality: int = _i("SNAPSHOT_JPEG_QUALITY", 75)
    annotate: bool = _b("SNAPSHOT_ANNOTATE", True)


@dataclass(frozen=True)
class Settings:
    camera: CameraConfig = field(default_factory=CameraConfig)
    model: ModelConfig = field(default_factory=ModelConfig)
    mqtt: MQTTConfig = field(default_factory=MQTTConfig)
    backend: BackendConfig = field(default_factory=BackendConfig)
    snapshot: SnapshotConfig = field(default_factory=SnapshotConfig)
    log_level: str = _s("LOG_LEVEL", "INFO")


settings = Settings()
