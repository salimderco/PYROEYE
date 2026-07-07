# Architecture — Surveillance Platform V2

A CPU-only, locally-deployable NVR/VMS-style platform. V2 decouples video
delivery from AI inference, adds tracking + analytics, auth, and a real-time
Flutter client.

## System diagram

```
                          ┌──────────────────────────┐
   RTSP Cameras ─────────▶│        MediaMTX           │  (streaming server)
                          │  RTSP 8554 / HLS 8888 /   │
                          │  WebRTC 8889 / API 9997   │
                          └───────┬───────────┬───────┘
                       RTSP (in)  │           │  WebRTC / HLS (out)
                                  ▼           ▼
                  ┌────────────────────┐   ┌──────────────────────┐
                  │  AI Inference (n)  │   │   Flutter App         │
                  │  YOLOv8 + ByteTrack│   │  live view + grid     │
                  │  smart filter      │   │  dashboard/analytics  │
                  │  zones/lines       │   └─────────┬─────────────┘
                  │  snapshots         │             │ REST + WS + MQTT
                  └─────────┬──────────┘             │
                 HTTP /internal/*                    │
                            ▼                         ▼
                  ┌───────────────────────────────────────────────┐
                  │              FastAPI Backend                   │
                  │  auth · cameras · events · snapshots ·         │
                  │  recordings · zones/lines · analytics · health │
                  │  SQLite + JWT + WebSocket broadcaster          │
                  └───────┬───────────────────────────┬───────────┘
                          │ publish                    │ recordings
                          ▼                            ▼
                  ┌───────────────┐           ┌──────────────────┐
                  │  Mosquitto    │           │ Recording service│
                  │  MQTT broker  │           │  ffmpeg segments │
                  └──────┬────────┘           └──────────────────┘
                         │ subscribe
                         ▼
                  ┌───────────────┐
                  │  ESP32 node   │  LED / buzzer / siren / red flash
                  └───────────────┘
```

Key principle (Priority 16): cameras publish **once** to MediaMTX. The YOLO
service and every Flutter client each pull an independent copy — so multiple
viewers and inference never compete for the camera, and inference never serves
video to clients.

## Folder structure

```
surveillance-v2/
├── docker-compose.yml
├── services/
│   ├── ai-inference/      detector(ByteTrack) · smart_filter · analytics · snapshot
│   ├── backend/app/       FastAPI + routers/ + security + mqtt + ws
│   ├── mediamtx/          mediamtx.yml + integration README
│   ├── recording/         ffmpeg continuous + event-clip recorder
│   ├── mqtt/              mosquitto.conf
│   └── esp32/             advanced alert firmware
└── flutter_app/lib/       models · services · state · screens · widgets
```

## MQTT topic definitions

| Topic | Direction | Payload | Purpose |
|-------|-----------|---------|---------|
| `alert/person` | backend → clients/ESP32 | event JSON | person detected |
| `alert/vehicle` | backend → clients/ESP32 | event JSON | vehicle detected |
| `alert/intrusion` | backend → clients/ESP32 | event JSON | intrusion / line crossing |
| `alert/fire` | backend → clients/ESP32 | event JSON (`critical:true`) | **fire detected (critical)** |
| `alert/smoke` | backend → clients/ESP32 | event JSON (`critical:true`) | **smoke detected (critical)** |
| `alert/control` | backend → ESP32 | `{command:mute|test,...}` | remote mute / test |
| `system/status` | backend/ESP32 → all | `{component,online,armed}` | component health + arm state (retained) |
| `camera/status/{id}` | backend → clients | `{camera_id,online,fps}` | per-camera status (retained) |

Event JSON shape:

```json
{
  "id": 42, "event_type": "PERSON_DETECTED", "object_type": "person",
  "confidence": 0.93, "camera_id": 1, "track_id": 15,
  "zone_id": null, "line_id": null, "direction": null,
  "timestamp": "2026-01-01T12:00:00+00:00", "bounding_box": [x1,y1,x2,y2],
  "critical": false,
  "acknowledged": false, "false_positive": false, "snapshot_id": 7
}
```

`event_type` ∈ {`PERSON_DETECTED`, `VEHICLE_DETECTED`, `INTRUSION_ALERT`,
`LINE_CROSSING`, `*_ENTRY`/`*_EXIT`, **`FIRE_DETECTED`**, **`SMOKE_DETECTED`**}.
Fire/smoke carry `critical: true`; they reuse the entire detection →
ByteTrack → SmartFilter → snapshot → event → MQTT/WebSocket pipeline, with
faster confirmation, a shorter cooldown, and (optionally) arm-bypass dispatch.

## Fire & smoke detection (critical events)

Fire and smoke are first-class event types. Because they are not COCO classes,
the AI service optionally loads a **dedicated fire/smoke YOLO model** alongside
the COCO detector (`FIRE_SMOKE_ENABLED`, `FIRE_SMOKE_MODEL_PATH`) and merges its
detections — still CPU-only. If the model file is absent the feature is inert
but every downstream layer (DB, API, analytics, MQTT, Flutter) still supports
the event types, so a model can be added with zero code changes.

- **Thresholds:** `FIRE_CONFIDENCE_THRESHOLD`, `SMOKE_CONFIDENCE_THRESHOLD`.
- **Critical filtering:** `FIRE_SMOKE_CONFIRM_FRAMES` (default 2), `FIRE_SMOKE_COOLDOWN_SECONDS` (default 10) — reuse the same SmartFilter via per-class overrides.
- **Critical behavior:** `CRITICAL_BYPASS_ARM` (backend) dispatches fire/smoke even when disarmed.
- **Per-camera:** `cameras.fire_detection_enabled` / `smoke_detection_enabled`, editable from the Flutter camera screen; the AI service hot-reloads them.

## API specification (summary)

| Method | Path | Role | Purpose |
|--------|------|------|---------|
| POST | `/auth/login` | public | obtain JWT |
| GET | `/auth/me` | any | current user |
| GET/POST | `/auth/users` | admin | list/create users |
| GET | `/cameras` | any | list cameras (+ synthesized stream URLs) |
| POST/PUT/DELETE | `/cameras[/{id}]` | admin | manage cameras |
| GET | `/events` | any | list/filter events |
| POST | `/events/{id}/ack` | operator | acknowledge / false-positive / note |
| GET | `/events/{id}/audit` | any | acknowledgment audit trail |
| GET | `/snapshots` · `/snapshots/{id}/image` | any | list / fetch snapshot image |
| GET | `/recordings` · `/recordings/{id}/clip` | any | list / fetch clip |
| GET/POST/PUT/DELETE | `/zones` · `/lines` | operator(write) | zone & line config |
| GET | `/analytics/summary` | any | metrics + hourly trend |
| GET | `/health/system` | any | component + camera health |
| POST | `/arm` · `/control/mute` · `/control/test` | operator | arm + ESP32 control |
| POST | `/internal/events` · `/heartbeat` · `/component-heartbeat` · `/recordings` | internal | AI/recorder ingest |
| WS | `/ws/events` | — | live event push (web fallback) |

## ByteTrack integration plan

Tracking uses Ultralytics' built-in ByteTrack via `model.track(persist=True,
tracker="bytetrack.yaml")`. This keeps the system CPU-only with no separate
tracker repo and no appearance/ReID network. `bytetrack.yaml` is tuned for
motion-only association. Each detection carries a persistent `track_id` that:

1. feeds **smart filtering** (per-track consecutive-frame confirmation + cooldown), and
2. feeds **analytics** (edge-triggered zone entry/exit and line crossings),

so duplicate alerts for the same object are suppressed and each zone/line event
fires once per transition rather than every frame.

## MediaMTX integration plan

See `services/mediamtx/README.md`. Cameras are MediaMTX *paths*; the backend
synthesizes `webrtc_url` / `hls_url` / `rtsp_proxy_url` per camera from its
`stream_path`, so the app never hardcodes stream addresses and new cameras
need no code changes (register the path via the MediaMTX API). The Flutter
`StreamService` selects WebRTC → HLS → RTSP in that priority order.
