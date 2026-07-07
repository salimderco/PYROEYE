"""
Camera manager / orchestrator (Priority 16 — dynamic cameras).

Problem it solves: registering a camera in the app only creates a backend DB
row. To actually stream, each camera needs (1) an ffmpeg bridge pulling its RTSP
and publishing into MediaMTX, and (2) an AI inference process. Doing that by
hand per camera (editing docker-compose, launching python) does not scale and is
exactly why a freshly-added camera "doesn't work".

This service reconciles reality to the backend's camera list:

    GET /cameras  ──▶  for each enabled camera:
                         • ensure an ffmpeg bridge  (rtsp_url ─▶ MediaMTX/<path>)
                         • ensure an AI inference    (consumes the MediaMTX copy)
                       for removed/disabled cameras: stop their processes.

So you add a camera in the app and, within one poll, it streams + detects +
reports online — no restart, no code change, no compose edits (Priority 16).

It runs on the host (which has ffmpeg + the ai-inference Python deps) and owns
ALL per-camera bridges/inference, replacing the static docker bridge services.

Run:  python services/camera-manager/manager.py
"""
from __future__ import annotations

import logging
import os
import pathlib
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, field
from typing import Dict, Optional

import requests

# Load a sibling .env (no python-dotenv dependency) before reading config.
_ENV = pathlib.Path(__file__).resolve().parent / ".env"
if _ENV.exists():
    for _line in _ENV.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _, _v = _line.partition("=")
            os.environ.setdefault(_k.strip(), _v.strip())

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)-7s [manager] %(message)s",
)
log = logging.getLogger("manager")

# --------------------------------------------------------------------------- #
# Config
# --------------------------------------------------------------------------- #
BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
# Host MediaMTX is reachable here from the host; bridges publish + inference pulls
# the published copy (never the camera directly — Priority 16).
MEDIAMTX_RTSP = os.getenv("MEDIAMTX_RTSP_HOST", "127.0.0.1")
MEDIAMTX_RTSP_PORT = os.getenv("MEDIAMTX_RTSP_PORT", "8554")
MQTT_HOST = os.getenv("MQTT_HOST", "127.0.0.1")
ADMIN_USER = os.getenv("ADMIN_USER", "admin")
ADMIN_PASS = os.getenv("ADMIN_PASS", "admin")
POLL_S = float(os.getenv("POLL_INTERVAL_S", "10"))


def _flag(name: str, default: str) -> bool:
    return os.getenv(name, default).lower() in ("1", "true", "yes", "on")


RUN_INFERENCE = _flag("RUN_INFERENCE", "true")
RUN_BRIDGE = _flag("RUN_BRIDGE", "true")
RUN_FIRE = _flag("RUN_FIRE", "true")            # per-camera fire/smoke detection
PROBE_ENABLED = _flag("PROBE_ENABLED", "true")  # ffprobe validation + metadata
PROBE_TIMEOUT_S = float(os.getenv("PROBE_TIMEOUT_S", "12"))
# If a camera is enabled with a live bridge but stays offline (no frames) for this
# long, treat the stream as frozen/dead and force-restart its bridge.
FREEZE_TIMEOUT_S = float(os.getenv("FREEZE_TIMEOUT_S", "30"))

_HERE = pathlib.Path(__file__).resolve().parent
AI_DIR = pathlib.Path(os.getenv("AI_INFERENCE_DIR", _HERE.parent / "ai-inference"))
FIRE_DIR = pathlib.Path(os.getenv("FIRE_DETECTION_DIR", _HERE.parent / "fire-detection"))
LOG_DIR = pathlib.Path(os.getenv("MANAGER_LOG_DIR", _HERE / "logs"))
LOG_DIR.mkdir(parents=True, exist_ok=True)


def _mediamtx_url(path: str) -> str:
    return f"rtsp://{MEDIAMTX_RTSP}:{MEDIAMTX_RTSP_PORT}/{path}"


# --------------------------------------------------------------------------- #
# Per-camera process group
# --------------------------------------------------------------------------- #
@dataclass
class CamProcs:
    signature: tuple
    bridge: Optional[subprocess.Popen] = None
    inference: Optional[subprocess.Popen] = None
    fire: Optional[subprocess.Popen] = None
    logs: list = field(default_factory=list)
    bridge_started: float = 0.0     # when the current bridge was (re)spawned
    last_online: float = 0.0        # last time the camera reported online w/ frames

    def _members(self):
        return (self.bridge, self.inference, self.fire)

    def alive(self, p: Optional[subprocess.Popen]) -> bool:
        return p is not None and p.poll() is None

    def stop(self) -> None:
        for p in self._members():
            if p is None:
                continue
            try:
                p.terminate()
            except Exception:  # noqa: BLE001
                pass
        # Give them a moment, then hard-kill stragglers.
        deadline = time.time() + 5
        for p in self._members():
            if p is None:
                continue
            while p.poll() is None and time.time() < deadline:
                time.sleep(0.1)
            if p.poll() is None:
                try:
                    p.kill()
                except Exception:  # noqa: BLE001
                    pass
        for fh in self.logs:
            try:
                fh.close()
            except Exception:  # noqa: BLE001
                pass

    def stop_bridge(self) -> None:
        """Stop only the bridge (used to force-restart a frozen stream)."""
        p = self.bridge
        if p is None:
            return
        try:
            p.terminate()
            deadline = time.time() + 5
            while p.poll() is None and time.time() < deadline:
                time.sleep(0.1)
            if p.poll() is None:
                p.kill()
        except Exception:  # noqa: BLE001
            pass
        self.bridge = None


class Manager:
    def __init__(self) -> None:
        self._running = True
        self._token: Optional[str] = None
        self._procs: Dict[int, CamProcs] = {}
        # cam_id -> signature that has already been ffprobe-validated (re-probe on change).
        self._probed: Dict[int, tuple] = {}
        signal.signal(signal.SIGINT, self._sig)
        try:
            signal.signal(signal.SIGTERM, self._sig)
        except (ValueError, AttributeError):  # not available on some platforms
            pass

    def _sig(self, *_a) -> None:
        log.info("Shutting down — stopping all camera processes…")
        self._running = False

    # ---- backend ----
    def _login(self) -> Optional[str]:
        try:
            r = requests.post(
                f"{BACKEND_URL}/auth/login",
                json={"username": ADMIN_USER, "password": ADMIN_PASS},
                timeout=5,
            )
            if r.status_code == 200:
                return r.json()["access_token"]
            log.warning("Login failed: HTTP %s", r.status_code)
        except requests.RequestException as exc:
            log.warning("Login error: %s", exc)
        return None

    def _fetch_cameras(self) -> Optional[list]:
        if not self._token:
            self._token = self._login()
            if not self._token:
                return None
        try:
            r = requests.get(
                f"{BACKEND_URL}/cameras",
                headers={"Authorization": f"Bearer {self._token}"},
                timeout=5,
            )
            if r.status_code == 401:  # token expired
                self._token = self._login()
                return None
            if r.status_code == 200:
                return r.json()
            log.warning("GET /cameras -> HTTP %s", r.status_code)
        except requests.RequestException as exc:
            log.warning("GET /cameras error: %s", exc)
        return None

    # ---- process spawning ----
    def _spawn_bridge(self, cam: dict) -> subprocess.Popen:
        rtsp_in = cam["rtsp_url"]
        path = cam["stream_path"] or f"cam{cam['id']}"
        out = _mediamtx_url(path)
        cmd = [
            "ffmpeg", "-hide_banner", "-loglevel", "warning",
            "-rtsp_transport", "tcp",
            # Give ffmpeg enough data to find the H.264 parameters when a camera
            # has just (re)started — avoids "Could not find codec parameters".
            "-analyzeduration", "10000000", "-probesize", "10000000",
            "-use_wallclock_as_timestamps", "1",
            "-fflags", "+genpts",
            "-i", rtsp_in,
            "-c", "copy",
            "-rtsp_transport", "tcp",
            "-f", "rtsp", out,
        ]
        fh = open(LOG_DIR / f"cam{cam['id']}_bridge.log", "a", buffering=1)
        fh.write(f"\n=== bridge start {time.ctime()}: {rtsp_in} -> {out} ===\n")
        log.info("cam %s: starting bridge %s -> %s", cam["id"], _mask(rtsp_in), out)
        proc = subprocess.Popen(cmd, stdout=fh, stderr=subprocess.STDOUT)
        return proc, fh

    def _spawn_inference(self, cam: dict) -> subprocess.Popen:
        path = cam["stream_path"] or f"cam{cam['id']}"
        env = dict(os.environ)
        env.update({
            "CAMERA_ID": str(cam["id"]),
            "RTSP_URL": _mediamtx_url(path),  # consume the MediaMTX copy
            "BACKEND_URL": BACKEND_URL,
            "MQTT_HOST": MQTT_HOST,
        })
        fh = open(LOG_DIR / f"cam{cam['id']}_inference.log", "a", buffering=1)
        fh.write(f"\n=== inference start {time.ctime()} cam{cam['id']} ===\n")
        log.info("cam %s: starting inference (RTSP=%s)", cam["id"], env["RTSP_URL"])
        proc = subprocess.Popen(
            [sys.executable, "-u", "main.py"],
            cwd=str(AI_DIR), env=env, stdout=fh, stderr=subprocess.STDOUT,
        )
        return proc, fh

    def _spawn_fire(self, cam: dict) -> subprocess.Popen:
        path = cam["stream_path"] or f"cam{cam['id']}"
        env = dict(os.environ)
        env.update({
            "CAMERA_ID": str(cam["id"]),
            "RTSP_URL": _mediamtx_url(path),   # consume the MediaMTX copy
            "BACKEND_URL": BACKEND_URL,
            "MQTT_HOST": MQTT_HOST,
            # keep the fire windows quiet (harmless h264 decode spam)
            "OPENCV_FFMPEG_LOGLEVEL": os.getenv("OPENCV_FFMPEG_LOGLEVEL", "8"),
        })
        fh = open(LOG_DIR / f"cam{cam['id']}_fire.log", "a", buffering=1)
        fh.write(f"\n=== fire-detection start {time.ctime()} cam{cam['id']} ===\n")
        log.info("cam %s: starting fire-detection (RTSP=%s)", cam["id"], env["RTSP_URL"])
        proc = subprocess.Popen(
            [sys.executable, "-u", "main.py"],
            cwd=str(FIRE_DIR), env=env, stdout=fh, stderr=subprocess.STDOUT,
        )
        return proc, fh

    # ---- ffprobe validation + metadata ----
    def _probe_camera(self, cam: dict) -> dict:
        """Validate the RTSP URL/credentials and read codec/resolution/fps/bitrate
        via ffprobe (host-side). Returns a CameraUpdate-shaped dict."""
        cmd = [
            "ffprobe", "-v", "error", "-rtsp_transport", "tcp",
            "-select_streams", "v:0",
            "-show_entries",
            "stream=codec_name,width,height,r_frame_rate,bit_rate:format=bit_rate",
            "-of", "json", cam["rtsp_url"],
        ]
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=PROBE_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            return {"probe_status": "error", "probe_error": "timeout connecting to RTSP stream"}
        except FileNotFoundError:
            return {"probe_status": "error", "probe_error": "ffprobe not installed on host"}
        if p.returncode != 0:
            err = (p.stderr or "probe failed").strip().splitlines()
            err = err[-1] if err else "probe failed"
            low = err.lower()
            if "401" in err or "unauthorized" in low:
                err = "invalid credentials (401 Unauthorized)"
            elif "connection refused" in low:
                err = "connection refused"
            elif "404" in err or "not found" in low:
                err = "stream path not found (404)"
            return {"probe_status": "error", "probe_error": err[:200]}
        try:
            import json as _json
            data = _json.loads(p.stdout or "{}")
            streams = data.get("streams", [])
            if not streams:
                return {"probe_status": "error", "probe_error": "no video stream found"}
            s = streams[0]
            w, h = int(s.get("width") or 0), int(s.get("height") or 0)
            br = int(s.get("bit_rate") or data.get("format", {}).get("bit_rate") or 0)
            rate = s.get("r_frame_rate", "0/1")
            try:
                n, d = rate.split("/")
                fps = round(float(n) / float(d), 2) if float(d) else 0.0
            except Exception:  # noqa: BLE001
                fps = 0.0
            return {
                "probe_status": "ok", "probe_error": "",
                "codec": s.get("codec_name", ""),
                "resolution": f"{w}x{h}" if w and h else "",
                "source_fps": fps,
                "bitrate_kbps": br // 1000 if br else 0,
            }
        except Exception as exc:  # noqa: BLE001
            return {"probe_status": "error", "probe_error": f"parse error: {exc}"[:200]}

    def _write_probe(self, cam_id: int, result: dict) -> None:
        if not self._token:
            return
        try:
            requests.put(
                f"{BACKEND_URL}/cameras/{cam_id}",
                headers={"Authorization": f"Bearer {self._token}"},
                json=result, timeout=5,
            )
            log.info("cam %s: probe %s %s", cam_id, result.get("probe_status"),
                     result.get("resolution") or result.get("probe_error", ""))
        except requests.RequestException as exc:
            log.warning("cam %s: probe write failed: %s", cam_id, exc)

    @staticmethod
    def _signature(cam: dict) -> tuple:
        # Restart a camera's processes only when its source/path changes.
        return (cam["rtsp_url"], cam["stream_path"] or f"cam{cam['id']}")

    # ---- reconcile ----
    def _reconcile(self, cameras: list) -> None:
        now = time.time()
        desired: Dict[int, dict] = {
            c["id"]: c
            for c in cameras
            if c.get("enabled", True) and (c.get("rtsp_url") or "").strip()
        }

        # Stop ALL processes for cameras that disappeared or were disabled, and
        # forget their probe state so a re-add re-validates cleanly.
        for cam_id in list(self._procs):
            if cam_id not in desired:
                log.info("cam %s: removed/disabled — stopping all processes + cleanup", cam_id)
                self._procs.pop(cam_id).stop()
                self._probed.pop(cam_id, None)

        # Start / restart processes for desired cameras.
        for cam_id, cam in desired.items():
            sig = self._signature(cam)
            cp = self._procs.get(cam_id)

            if cp and cp.signature != sig:
                log.info("cam %s: config changed — restarting", cam_id)
                cp.stop()
                cp = None

            if cp is None:
                cp = CamProcs(signature=sig, last_online=now)
                self._procs[cam_id] = cp

            # Validate RTSP + credentials and record codec/resolution/fps/bitrate,
            # once per (camera, signature). Written back to the backend for Flutter.
            if PROBE_ENABLED and self._probed.get(cam_id) != sig:
                self._write_probe(cam_id, self._probe_camera(cam))
                self._probed[cam_id] = sig

            # (Re)start the bridge if it crashed/exited (camera reboot, WiFi loss,
            # RTSP timeout, ffmpeg crash, MediaMTX restart all make it exit).
            if RUN_BRIDGE and not cp.alive(cp.bridge):
                try:
                    cp.bridge, fh = self._spawn_bridge(cam)
                    cp.logs.append(fh)
                    cp.bridge_started = now
                except Exception as exc:  # noqa: BLE001
                    log.error("cam %s: bridge spawn failed: %s", cam_id, exc)

            # (Re)start inference if needed.
            if RUN_INFERENCE and not cp.alive(cp.inference):
                try:
                    cp.inference, fh = self._spawn_inference(cam)
                    cp.logs.append(fh)
                except Exception as exc:  # noqa: BLE001
                    log.error("cam %s: inference spawn failed: %s", cam_id, exc)

            # (Re)start fire-detection if needed.
            if RUN_FIRE and not cp.alive(cp.fire):
                try:
                    cp.fire, fh = self._spawn_fire(cam)
                    cp.logs.append(fh)
                except Exception as exc:  # noqa: BLE001
                    log.error("cam %s: fire-detection spawn failed: %s", cam_id, exc)

            # Freeze/stall recovery: the bridge can stay ALIVE while the camera has
            # silently stopped sending frames (stream freeze). Detect it via the
            # backend's own online/fps signal and force-restart the bridge.
            online = (cam.get("status") == "online") and float(cam.get("fps", 0) or 0) > 0.1
            if online:
                cp.last_online = now
            elif (RUN_BRIDGE and cp.alive(cp.bridge) and cp.bridge_started
                  and (now - cp.bridge_started) > FREEZE_TIMEOUT_S
                  and (now - cp.last_online) > FREEZE_TIMEOUT_S):
                log.warning("cam %s: stream frozen (no frames for %.0fs) — restarting bridge",
                            cam_id, now - cp.last_online)
                cp.stop_bridge()
                cp.last_online = now  # grace before the next freeze check (anti-thrash)

    def run(self) -> None:
        log.info("Camera manager starting (backend=%s, mediamtx=%s:%s, inference=%s)",
                 BACKEND_URL, MEDIAMTX_RTSP, MEDIAMTX_RTSP_PORT, RUN_INFERENCE)
        while self._running:
            cams = self._fetch_cameras()
            if cams is not None:
                self._reconcile(cams)
                online = sum(1 for c in cams if c.get("enabled", True))
                log.debug("reconciled %d cameras (%d managed)", online, len(self._procs))
            slept = 0.0
            while self._running and slept < POLL_S:
                time.sleep(0.25)
                slept += 0.25

        for cp in self._procs.values():
            cp.stop()
        log.info("Camera manager stopped")


def _mask(url: str) -> str:
    if "@" in url and "//" in url:
        scheme, rest = url.split("//", 1)
        _creds, host = rest.split("@", 1)
        return f"{scheme}//***:***@{host}"
    return url


if __name__ == "__main__":
    Manager().run()
