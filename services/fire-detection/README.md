# Fire & Smoke Detection Service

A **standalone microservice** that runs a dedicated fire/smoke YOLOv8 model on one
camera's RTSP stream and raises critical alerts. It is completely independent of
the person/vehicle AI service (`ai-inference`) — different process, different
model, separate deploy. You can run zero, one, or N of these (one per camera).

## Pipeline

```
RTSP (MediaMTX) ─► YOLOv8 fire/smoke ─► confirm+cooldown gate ─┬─► MQTT alert/fire | alert/smoke ─► ESP32 alarm
                                                               └─► POST /firesafety/internal/event ─► backend (DB + WS + snapshot)
```

- **MQTT** uses the *same* `alert/fire` / `alert/smoke` topics the ESP32 already
  subscribes to, so a camera-detected fire triggers the node's highest-priority
  alarm with **no firmware change**.
- **Backend** stores the event in the isolated `fire_safety_events` table and
  pushes it to the `/ws/firesafety` WebSocket for the Flutter Fire Safety screen.
- Honors the existing **per-camera** `fire_detection_enabled` /
  `smoke_detection_enabled` toggles (fetched from `/cameras/{id}`).

## The model ("selected from the internet")

This service needs a YOLOv8 model trained on fire/smoke (it is **not** a COCO
class). Two ways to provide it:

1. **Drop a file** at `models/fire_smoke.pt` (the default `FIRE_MODEL_PATH`).
2. **Set `FIRE_MODEL_URL`** to a direct `.pt` download link — it is fetched on
   first run.

**Integrated & validated model:** [`rabahdev/fire-smoke-yolov8n`](https://huggingface.co/rabahdev/fire-smoke-yolov8n)
— a YOLOv8n fine-tune on the **D-Fire** dataset (mAP50 0.75), AGPL-3.0. The shipped
`.env` auto-downloads it via `FIRE_MODEL_URL`.

> ⚠️ **Class order for this model is `0=smoke, 1=fire`** — the *opposite* of the
> generic default. The `.env` is already set correctly: `FIRE_CLASS_IDS=1`,
> `SMOKE_CLASS_IDS=0`. If you swap in a different model, check its card and adjust.

Other sources:
- Search the **Ultralytics HUB** / **Hugging Face** for "YOLOv8 fire smoke".
- Or train your own on D-Fire: `yolo detect train model=yolov8n.pt data=fire.yaml`.

**Until a model is present the service runs INERT** (connects, heartbeats, produces
no detections — no false alarms).

A self-contained pipeline validation is included: `python validate_pipeline.py`
(runs the model on a real fire image and asserts MQTT + backend + WebSocket
delivery). The DHT chain has `../sensor-service/validate_dht.py`.

## Run

```bash
cd services/fire-detection
pip install -r requirements.txt
# edit .env (RTSP_URL, MQTT_HOST, BACKEND_URL, model)
python main.py
```

Self-healing loop (recommended, matches the AI service):

```powershell
while ($true) { python main.py; Start-Sleep 3 }
```

Docker:

```bash
docker compose -f ../../docker-compose.firesafety.yml up -d fire-detection
```

## Key env vars

| Var | Default | Purpose |
|-----|---------|---------|
| `RTSP_URL` | `rtsp://127.0.0.1:8554/cam1` | Camera stream (via MediaMTX) |
| `FIRE_MODEL_PATH` | `models/fire_smoke.pt` | Local model weights |
| `FIRE_MODEL_URL` | _(empty)_ | Optional download URL for the model |
| `FIRE_CONFIDENCE` / `SMOKE_CONFIDENCE` | `0.45` / `0.40` | Per-class thresholds |
| `FIRE_CONFIRM_FRAMES` | `2` | Frames before first alert (FP suppression) |
| `FIRE_COOLDOWN_SECONDS` | `12` | Min gap between repeat alerts per class |
| `MQTT_HOST` | `127.0.0.1` | Broker (ESP32 + backend share it) |
| `BACKEND_URL` | `http://127.0.0.1:8000` | Backend Fire Safety subsystem |
