# Camera Manager

Auto-provisions cameras so that **adding a camera in the app actually streams**,
with no compose edits or manual process launches.

## Why

Registering a camera (`POST /cameras`) only creates a backend row. To stream,
each camera needs an **ffmpeg bridge** (its RTSP → MediaMTX) and an **AI
inference** process. The manager keeps those running per camera, driven by the
backend's camera list:

```
GET /cameras ──▶ per enabled camera:  ffmpeg bridge + YOLO inference
              ──▶ removed/disabled:    stop its processes
```

Add a camera in the app → within one poll it streams, detects, and reports
online. Delete or disable it → its processes stop. (Priority 16: one publish per
camera; inference consumes the MediaMTX copy, never the camera directly.)

## Run

```bash
cd services/camera-manager
cp .env.example .env          # set BACKEND_URL, MEDIAMTX_RTSP_HOST, admin creds
python manager.py
```

It runs on the host (which has `ffmpeg` and the `ai-inference` Python deps).
Per-camera logs are written to `services/camera-manager/logs/cam<id>_*.log`.

## Config (.env)

| Var | Default | Purpose |
|-----|---------|---------|
| `BACKEND_URL` | `http://127.0.0.1:8000` | backend to read cameras from |
| `ADMIN_USER` / `ADMIN_PASS` | `admin` / `admin` | login for `/cameras` |
| `MEDIAMTX_RTSP_HOST` / `_PORT` | `127.0.0.1` / `8554` | where bridges publish |
| `MQTT_HOST` | `127.0.0.1` | passed to inference |
| `POLL_INTERVAL_S` | `10` | reconcile cadence |
| `RUN_BRIDGE` | `true` | run the ffmpeg bridge per camera |
| `RUN_INFERENCE` | `true` | run YOLOv8 per camera |

> **CPU note:** inference runs one YOLO process per camera. On a CPU-only host,
> watch load as you add cameras; set `RUN_INFERENCE=false` for bridge-only
> (stream without AI) on constrained machines.

## Replaces

The static `ffmpeg-bridge*` services in `docker-compose.override.yml` — the
manager owns all per-camera bridges now, so cameras are dynamic.
