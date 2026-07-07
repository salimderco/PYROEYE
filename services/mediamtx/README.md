# MediaMTX Streaming Layer

MediaMTX decouples *video delivery* from *AI inference*. Cameras publish once to
MediaMTX; both the YOLO service and every Flutter client consume independent
copies. This is what lets multiple clients watch the same camera and lets you
add cameras without touching code.

```
 RTSP Camera ──► MediaMTX ──┬──► RTSP  (YOLO inference service, internal)
                            ├──► WebRTC (Flutter live view, low latency)
                            └──► HLS    (Flutter fallback / web)
```

## Endpoints (default ports)

| Protocol | URL pattern | Use |
|----------|-------------|-----|
| RTSP | `rtsp://<host>:8554/<path>` | YOLO ingest (internal) |
| WebRTC | `http://<host>:8889/<path>` (WHEP) | Mobile live view (preferred) |
| HLS | `http://<host>:8888/<path>/index.m3u8` | Fallback / web |
| API | `http://<host>:9997` | Camera registration |

`<path>` matches the backend camera's `stream_path` (default `cam<id>`). The
backend synthesizes these URLs in `GET /cameras` so the app never hardcodes them.

## Native deployment

```bash
# Download the binary for your OS from github.com/bluenviron/mediamtx/releases
tar -xzf mediamtx_*.tar.gz
./mediamtx /path/to/services/mediamtx/mediamtx.yml
```

## Docker deployment

Included in the top-level `docker-compose.yml`. Or standalone:

```bash
docker run --rm -it --network host \
  -v $PWD/services/mediamtx/mediamtx.yml:/mediamtx.yml \
  bluenviron/mediamtx:latest
```

## Camera registration workflow (no restart needed)

When an admin adds a camera in the Flutter app:

1. `POST /cameras` is sent to the backend with `rtsp_url` + `stream_path`.
2. The backend (or an operator) registers that path with MediaMTX via its API:

```bash
curl -X POST http://<host>:9997/v3/config/paths/add/cam3 \
  -H 'Content-Type: application/json' \
  -d '{"source":"rtsp://USER:PASS@192.168.1.12:554/stream","sourceProtocol":"tcp","sourceOnDemand":false}'
```

3. The YOLO service for that camera is started with
   `RTSP_URL=rtsp://<host>:8554/cam3` (it consumes the MediaMTX copy, not the
   camera directly — so the camera is only opened once).

> Tip: you can have the backend call the MediaMTX API automatically inside
> `create_camera()` — the path + body are exactly as above. It's left manual
> here so the streaming server stays an independent, swappable component.
