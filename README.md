# AI Surveillance Platform — V2 Professional Edition

A modular, CPU-compatible, locally-deployed surveillance platform: YOLOv8 +
ByteTrack inference, MediaMTX streaming, FastAPI backend with JWT auth, MQTT,
ESP32 alerting, and a real-time Flutter client. Built by extending V1 (not a
rewrite).

See `ARCHITECTURE.md` for the system diagram, MQTT topics, API spec, and the
ByteTrack / MediaMTX integration plans.

---

## Implementation status (read this first)

This is a large system. To be transparent about what is drop-in vs. what needs
wiring in your environment:

**Fully implemented & self-contained**
- Backend: auth + RBAC, cameras CRUD, events + acknowledgment workflow + audit,
  snapshots (save + serve), recordings listing/serving + ingest, zones/lines
  CRUD, analytics summary, health monitoring, arm/disarm, ESP32 control. All
  Python parses cleanly.
- AI inference: ByteTrack tracking, smart alert filtering (consecutive frames +
  cooldown + track suppression), zone intrusion + entry/exit, direction-aware
  line crossing (geometry unit-tested), snapshot capture, backend client with
  config refresh + heartbeats.
- ESP32: advanced non-blocking alert state machine + remote mute/test.
- MediaMTX config + docker-compose + native instructions.
- Flutter: real-time MQTT state (no polling), login/RBAC, dashboard, surveillance
  wall (1/2/4/9/16), camera viewer (controls + AI-overlay metadata), analytics
  charts, camera management CRUD, history filters, event detail + acknowledge.

**Live video + overlay + recording — now complete (completion sprint)**
- **Live video**: `lib/services/webrtc_player.dart` is a real WHEP client that
  negotiates with MediaMTX (`:8889/<path>/whep`); `lib/widgets/live_video_view.dart`
  plays WebRTC with automatic HLS fallback and reconnect, using the
  backend-synthesized URLs. Live previews render in the 1/4 grid and the viewer.
  **You must apply `flutter_app/PLATFORM_SETUP.md`** (cleartext + permissions) or
  video fails silently on device.
- **AI overlay**: the AI service publishes per-frame normalized boxes to
  `detections/{camera_id}` (`services/ai-inference/mqtt_publisher.py`); Flutter
  paints them via `lib/widgets/detection_overlay.dart`. Sub-second offset vs. the
  video (separate channel) — noted in PLATFORM_SETUP.md.
- **Recording**: `services/recording/event_recorder.py` subscribes to alerts and
  records ffmpeg clips per camera (with cooldown), registering them with the
  backend; `lib/screens/recordings_screen.dart` lists + plays them. Manual record
  routes through `alert/control`.

**Still a plan, not code**
- **Push notifications (Priority 6, FCM)**: requires your Firebase credentials —
  step-by-step plan below.
- **Rich stream health** (bitrate/latency/packet-loss): FPS is reported; the rest
  comes from the MediaMTX API (`:9997/v3/paths/list`) — poll it in a small backend
  task and expose under `/health/streams`.

---

## Prerequisites

- Python 3.11+, ffmpeg (for recording), an MQTT broker, MediaMTX binary or Docker.
- Flutter 3.19+ for the app.
- RTSP camera(s).

## Quick start (Docker for core services)

```bash
cp services/backend/.env.example services/backend/.env
# edit .env: set a real JWT_SECRET (openssl rand -hex 32) and MEDIAMTX_HOST
docker compose up -d        # mosquitto + mediamtx + backend
```

Default seed login: `admin` / `admin` — change it immediately via `/auth/users`.

## Run cameras — the Camera Manager (recommended)

Adding a camera in the app only creates a backend row. To make it actually
stream, each camera needs an ffmpeg bridge (RTSP → MediaMTX) **and** an AI
inference process. The **camera manager** does this automatically for every
camera in the backend list, so adding a camera in the app just works — no
compose edits, no manual launches:

```bash
cd services/camera-manager
cp .env.example .env          # BACKEND_URL, MEDIAMTX_RTSP_HOST, admin creds
python manager.py
```

Add/enable a camera in the app → within one poll it gets a bridge + inference
and reports online. Disable/delete it → its processes stop. See
`services/camera-manager/README.md`. (Inference is one YOLO process per camera;
set `RUN_INFERENCE=false` for bridge-only on constrained CPUs.)

### Manual alternative (single camera, without the manager)

```bash
cd services/ai-inference
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # set CAMERA_ID, RTSP_URL (point at MediaMTX), BACKEND_URL
python main.py
```

Each physical camera is opened once (cameras publish to MediaMTX; inference and
clients consume independent copies — Priority 16).

### Fire & smoke detection (critical events)

Fire/smoke are first-class, critical event types (topics `alert/fire`,
`alert/smoke`). They are NOT COCO classes, so enable a dedicated fire/smoke
YOLO model in the AI service:

```bash
# in services/ai-inference/.env
FIRE_SMOKE_ENABLED=true
FIRE_SMOKE_MODEL_PATH=fire_smoke.pt     # a fire/smoke-trained YOLOv8 .pt (CPU)
FIRE_CONFIDENCE_THRESHOLD=0.45
SMOKE_CONFIDENCE_THRESHOLD=0.40
FIRE_CLASS_IDS=0                        # class ids in YOUR model
SMOKE_CLASS_IDS=1
```

If the model file is absent the feature stays inert, but the whole stack still
treats fire/smoke as first-class — drop in a model later with no code changes.
Per-camera enable/disable is in the Flutter **Cameras** screen
(`fire_detection_enabled` / `smoke_detection_enabled`); the AI service
hot-reloads it. Backend `CRITICAL_BYPASS_ARM=true` dispatches fire/smoke even
while disarmed.

The events DB schema is migrated automatically on backend startup
(`database.run_migrations`), or run it explicitly:

```bash
cd services/backend/app && python ../migrations/001_fire_smoke.py
```

### Tests

```bash
cd services/backend     && python -m pytest tests/ -q   # API/DB/MQTT/critical-flow
cd services/ai-inference && python -m pytest tests/ -q   # mapping + critical filtering
```

## MediaMTX

Native: download the binary and run `./mediamtx services/mediamtx/mediamtx.yml`.
Add cameras at runtime via the API (no restart) — see
`services/mediamtx/README.md`.

## Backend (native, without Docker)

```bash
cd services/backend
pip install -r requirements.txt
cp .env.example .env
cd app && uvicorn main:app --host 0.0.0.0 --port 8000
```

## Recording service

Event-triggered recorder (records a clip on each alert, plays back in the app):

```bash
cd services/recording
pip install paho-mqtt requests
MQTT_HOST=<host> MEDIAMTX_RTSP_BASE=rtsp://<host>:8554 \
BACKEND_URL=http://<host>:8000 RECORDINGS_DIR=../../storage/recordings \
python event_recorder.py
```

Optional continuous segmenter (provides true pre-roll): `python recorder.py`.

## ESP32

Open `services/esp32/surveillance_alert/` in Arduino IDE, set WiFi/MQTT in
`config.h`, install `PubSubClient` + `ArduinoJson`, flash.

## Flutter app

```bash
cd flutter_app
# 1. Apply platform config FIRST — see PLATFORM_SETUP.md (cleartext + permissions),
#    otherwise live video fails silently on device.
# 2. edit lib/config.dart: backend + MediaMTX host (same LAN IP as the services)
flutter pub get
flutter run
```

---

## End-to-end startup order (Priority 7 test)

1. `docker compose up -d` (mosquitto + mediamtx + backend) — or start each natively.
2. Register/confirm camera paths in MediaMTX, and add the camera in the app
   (Cameras tab) so `stream_path` = `cam<id>`.
3. Start one AI inference process per camera (`services/ai-inference`).
4. Start `event_recorder.py` (`services/recording`).
5. Flash/boot the ESP32.
6. Open the Flutter app and log in (`admin`/`admin`).

Then walk in front of a camera:
- **Wall/viewer** shows live video (WebRTC, HLS fallback) with bounding boxes,
  labels, confidence, and track IDs drawn on top.
- The **alert** appears in the dashboard feed instantly (MQTT, no refresh).
- A **snapshot** is saved and viewable (viewer → Snapshots, or the alert tile).
- The **ESP32** plays the matching pattern (blink/buzz/siren).
- A **recording clip** is saved and plays back under the Clips tab.

---

## Priority 6 — Push notifications (FCM) plan

Not bundled (requires your Firebase project + server credentials). To add:

1. Create a Firebase project; add Android/iOS apps; drop in
   `google-services.json` / `GoogleService-Info.plist`.
2. App: add `firebase_core` + `firebase_messaging` (commented in `pubspec.yaml`),
   request permission, get the FCM token, and POST it to a new backend endpoint
   `POST /devices/register {token}`.
3. Backend: store tokens; on high-value events (person/vehicle/intrusion/camera
   offline/system offline) call the FCM HTTP v1 API with your service-account
   credentials. Send `data` messages so a background isolate can display them
   when the app is closed.
4. Map event types → notification titles; throttle with the same per-track
   cooldown the smart filter already enforces.

## Security notes

- Set a strong `JWT_SECRET` and rotate the bootstrap admin password.
- `/internal/*` endpoints are unauthenticated for the trusted LAN segment;
  firewall them or add a shared internal key before exposing the host.
- For remote WebRTC, configure a TURN server in `mediamtx.yml`.
