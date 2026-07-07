# Fire Safety Monitoring Module

A **parallel, isolated subsystem** added alongside the existing PyroEye surveillance
platform. It does **not** modify or depend on the Person/Vehicle pipeline,
ByteTrack, camera streaming, or any existing screen. Everything below is additive
and independently deployable.

```
                         ┌──────────────────────────────────────────────┐
   RTSP (MediaMTX) ─────►│  fire-detection (microservice, YOLOv8)        │
                         │   ├─ MQTT alert/fire | alert/smoke ──────────┐│
                         │   └─ HTTP /firesafety/internal/event         ││
                         └──────────────────────────────────────────────┘│
                                                                          │
   ESP32 sensors ──MQTT──► sensor/dht|flame|gas                          │
                         ┌──────────────────────────────────────────────┐│
                         │  sensor-service (microservice)               ││
                         │   ├─ registry + health (offline timeout)     ││
                         │   ├─ HTTP /firesafety/internal/reading        ││
                         │   ├─ HTTP /firesafety/internal/event (thresh)││
                         │   └─ HTTP /firesafety/internal/health         ││
                         └──────────────────────────────────────────────┘│
                                          │                               │
                         ┌────────────────▼───────────────┐               │
                         │  backend  app/firesafety/       │               │
                         │   tables: fire_safety_events,   │               │
                         │           sensors, sensor_readings              │
                         │   APIs:   /sensors, /firesafety/*               │
                         │   WS:     /ws/firesafety        │               │
                         └────────────────┬───────────────┘               │
                                          │                               │
                         ┌────────────────▼───────────────┐   ┌───────────▼─────────┐
                         │  Flutter  lib/firesafety/       │   │  ESP32 alert node    │
                         │   "Safety" tab: Environment +   │   │  highest-priority    │
                         │   Fire & Smoke (live via WS)    │   │  alarm (fire/flame/  │
                         └─────────────────────────────────┘   │  gas/heat)           │
                                                               └──────────────────────┘
```

## Components & key files

### Backend subsystem — `services/backend/app/firesafety/` (NEW, isolated package)
| File | Purpose |
|------|---------|
| `models.py` | 3 new tables: `fire_safety_events`, `sensors`, `sensor_readings`. No existing table touched. |
| `schemas.py` | Ingest + read Pydantic models. |
| `config.py` | Subsystem env config (thresholds, offline timeout, retention). |
| `store.py` | All DB writes + WS broadcasts (sensor upsert, reading history, event insert, snapshot save). |
| `ws.py` | `SensorBroadcaster` — separate WS instance, channel-enveloped messages. |
| `service.py` | Background health-monitor thread (marks sensors offline on timeout). |
| `router.py` | All routes: `/sensors*`, `/firesafety/*`, `/ws/firesafety`. Ingest routes are trusted-LAN (like `/internal`); read routes are JWT-protected. |

**Integration (additive only):** `database.init_db()` imports the subsystem models;
`main.py` includes the router, binds the WS loop, starts/stops the health monitor.
Reverting those ~3 line-blocks fully removes the subsystem.

### Microservice 1 — `services/fire-detection/` (NEW, standalone)
Runs a dedicated fire/smoke YOLOv8 model per camera. Publishes `alert/fire`/
`alert/smoke` (ESP32 alarm) **and** posts events to the backend. Honors per-camera
`fire_detection_enabled`/`smoke_detection_enabled`. Runs **inert** until a model is
provided. See its `README.md`.

### Microservice 2 — `services/sensor-service/` (NEW, standalone)
Subscribes to `sensor/dht|flame|gas`, keeps latest values + health, marks sensors
offline on timeout, and forwards readings + threshold events to the backend. Tiny
footprint (paho-mqtt + requests). See its `README.md`.

### Flutter — `lib/firesafety/` (NEW, isolated)
Separate `FireSafetyState` provider + `/ws/firesafety` socket. New **"Safety"** tab
(Environment + Fire & Smoke sub-tabs). No existing screen modified. Additive edits:
`main.dart` (MultiProvider, shared AuthService), `home_shell.dart` (one nav entry),
`config.dart` (`firesafetyWsUrl`).

### ESP32 — `services/esp32/surveillance_alert/`
Additive, **default-OFF** flame/gas support (`ENABLE_FLAME_SENSOR` /
`ENABLE_GAS_SENSOR` = 0). Reflashing changes nothing today; enabling a flag wires a
sensor that publishes telemetry and raises the same highest-priority `CRITICAL_ALARM`
as a camera-detected fire. DHT payload now also carries an `id`. **No reflash is
needed for temperature/humidity monitoring** — the existing firmware already
publishes `sensor/dht`.

## Run

```bash
# 1) Core stack (unchanged)
docker compose up -d

# 2) Fire Safety microservices
docker compose -f docker-compose.firesafety.yml up -d
#   or run locally:
cd services/sensor-service && python main.py
cd services/fire-detection && python main.py     # needs a fire/smoke model

# 3) Flutter — the new "Safety" tab appears automatically
cd flutter_app && flutter run -d chrome --web-port=5000
```

## New API surface (all additive)

```
POST /firesafety/internal/reading     POST /firesafety/internal/event
POST /firesafety/internal/health
GET  /sensors        GET /sensors/{uid}      GET /sensors/{uid}/history
GET  /firesafety/events     GET /firesafety/events/{id}
POST /firesafety/events/{id}/ack        GET /firesafety/events/{id}/snapshot
GET  /firesafety/summary    GET /firesafety/config
WS   /ws/firesafety
```

## Isolation guarantees (verified by tests)
- A fire-safety event never appears in the core `/events` table, and a core event
  never appears in `/firesafety/events` (`tests/test_firesafety.py`).
- Separate DB tables, separate WebSocket, separate Flutter provider, separate
  processes. Removing the subsystem touches only the additive wiring lines.
