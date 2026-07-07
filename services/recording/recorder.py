"""
Recording subsystem (Priority 11 / 16).

Records from the MediaMTX stream (NOT the YOLO service) using ffmpeg, so video
capture is independent of inference. Two strategies:

  1. Continuous segmenter: rolls the stream into N-second mp4 segments on disk.
     This is what enables "10s before the event" — the pre-roll already exists
     on disk, so an event clip = pre-roll segment(s) + a short post-roll record.

  2. Event clip: on an alert, copy the relevant pre-roll segment and capture
     `post_seconds` more, then register the clip with the backend.

This module is a working reference implementation. Wire it to the backend's
event stream (subscribe to MQTT alert/# or the WebSocket) to trigger
`record_event_clip`. ffmpeg must be installed and on PATH.

CPU note: uses stream copy (`-c copy`) — no re-encoding — so cost is near zero.
"""
from __future__ import annotations

import logging
import os
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

import requests

logger = logging.getLogger("recorder")


@dataclass
class RecorderConfig:
    camera_id: int
    stream_url: str          # e.g. rtsp://mediamtx:8554/cam1
    output_dir: str          # storage/recordings/camera_<id>
    backend_url: str
    segment_seconds: int = 10
    pre_seconds: int = 10
    post_seconds: int = 20
    mode: str = "event"      # continuous|motion|event


class ContinuousSegmenter:
    """Roll the stream into fixed-length segments for pre-roll availability."""

    def __init__(self, cfg: RecorderConfig):
        self.cfg = cfg
        self._proc: Optional[subprocess.Popen] = None
        os.makedirs(cfg.output_dir, exist_ok=True)

    def start(self) -> None:
        pattern = os.path.join(self.cfg.output_dir, "seg_%Y%m%d_%H%M%S.mp4")
        cmd = [
            "ffmpeg", "-nostdin", "-rtsp_transport", "tcp",
            "-i", self.cfg.stream_url,
            "-c", "copy",
            "-f", "segment",
            "-segment_time", str(self.cfg.segment_seconds),
            "-segment_format", "mp4",
            "-reset_timestamps", "1",
            "-strftime", "1",
            pattern,
        ]
        logger.info("Starting continuous segmenter: %s", " ".join(cmd))
        self._proc = subprocess.Popen(
            cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )

    def stop(self) -> None:
        if self._proc:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._proc.kill()


def record_event_clip(cfg: RecorderConfig, event_id: int) -> Optional[str]:
    """Capture a `post_seconds` clip starting now and register it.

    With a ContinuousSegmenter running, pre-roll already exists as segments and
    can be concatenated; here we record the post-roll directly for simplicity.
    """
    os.makedirs(cfg.output_dir, exist_ok=True)
    start = datetime.now(timezone.utc)
    fname = f"event_{event_id}_{int(start.timestamp())}.mp4"
    abs_path = os.path.join(cfg.output_dir, fname)
    duration = cfg.post_seconds
    cmd = [
        "ffmpeg", "-nostdin", "-rtsp_transport", "tcp",
        "-i", cfg.stream_url,
        "-t", str(duration),
        "-c", "copy",
        abs_path,
    ]
    logger.info("Recording event clip %s (%ds)", fname, duration)
    try:
        subprocess.run(cmd, timeout=duration + 15, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (subprocess.SubprocessError, OSError) as exc:
        logger.error("ffmpeg failed: %s", exc)
        return None

    rel_path = os.path.join(f"camera_{cfg.camera_id}", fname)
    _register(cfg, event_id, rel_path, start, duration)
    return abs_path


def _register(cfg, event_id, rel_path, start, duration) -> None:
    """Tell the backend a recording exists (extend backend with POST
    /internal/recordings to accept this — schema mirrors RecordingOut)."""
    payload = {
        "camera_id": cfg.camera_id,
        "event_id": event_id,
        "mode": cfg.mode,
        "path": rel_path,
        "start_time": start.isoformat(),
        "end_time": (start.timestamp() + duration),
        "duration_s": duration,
    }
    try:
        requests.post(
            cfg.backend_url.rstrip("/") + "/internal/recordings",
            json=payload, timeout=3,
        )
    except requests.RequestException:
        logger.warning("Could not register recording with backend")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    # Example: continuous recording for camera 1.
    cfg = RecorderConfig(
        camera_id=1,
        stream_url=os.getenv("STREAM_URL", "rtsp://127.0.0.1:8554/cam1"),
        output_dir=os.getenv("OUTPUT_DIR", "./storage/recordings/camera_1"),
        backend_url=os.getenv("BACKEND_URL", "http://127.0.0.1:8000"),
        mode="continuous",
    )
    seg = ContinuousSegmenter(cfg)
    seg.start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        seg.stop()
