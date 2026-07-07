# Environmental Sensor Service

A tiny **standalone microservice** that bridges ESP sensor telemetry (MQTT) to the
backend Fire Safety subsystem (HTTP). It is the authority on **sensor health**.

## What it does

```
ESP32 ──MQTT──► sensor/dht | sensor/flame | sensor/gas
                     │
                     ▼
            [sensor-service]
              ├─ in-memory registry (latest values + health)
              ├─ POST /firesafety/internal/reading   (every reading → history + WS)
              ├─ POST /firesafety/internal/event      (threshold breaches)
              └─ POST /firesafety/internal/health     (offline on timeout)
```

- **Temperature & humidity** today (`sensor/dht`), **flame** (`sensor/flame`) and
  **gas** (`sensor/gas`) the moment those sensors come online — same code path,
  no changes needed.
- **Health:** marks a sensor **offline** if no reading arrives within
  `SENSOR_OFFLINE_TIMEOUT_S` (default 30s) and notifies the backend.
- **Thresholds:** raises `warning`/`critical` fire-safety events for high temp /
  gas / flame (with a cooldown). The ESP node still does its own **real-time local
  alarm**; this service is the telemetry + app-facing record.

## Accepted MQTT payloads

```jsonc
// sensor/dht
{"id":"esp32-alert-01","temp":27.5,"humidity":61.0}
// sensor/gas
{"id":"esp32-alert-01","gas":420}
// sensor/flame
{"id":"esp32-alert-01","flame":true}
```

`id` is optional — falls back to `sensor`, then `component`, then
`DEFAULT_SENSOR_UID`. `temp`/`temperature`, `humidity`/`hum`, `gas`/`ppm` are all
accepted.

## Run

```bash
cd services/sensor-service
pip install -r requirements.txt   # paho-mqtt + requests only
python main.py
```

Docker:

```bash
docker compose -f ../../docker-compose.firesafety.yml up -d sensor-service
```

## Key env vars

| Var | Default | Purpose |
|-----|---------|---------|
| `MQTT_HOST` | `127.0.0.1` | Broker |
| `SENSOR_OFFLINE_TIMEOUT_S` | `30` | Mark offline after this gap |
| `TEMP_WARNING_C` / `TEMP_CRITICAL_C` | `45` / `55` | Heat thresholds |
| `GAS_WARNING_PPM` / `GAS_CRITICAL_PPM` | `300` / `600` | Gas thresholds |
| `BACKEND_URL` | `http://127.0.0.1:8000` | Fire Safety subsystem |
