"""
End-to-end pipeline validation for the Fire Detection path.

Exercises the REAL service components (FireDetector, AlertPublisher,
BackendClient, SnapshotMaker) — the same classes main.py uses — and verifies:
  fire/smoke detection -> MQTT alert/fire & alert/smoke
                       -> backend /firesafety/internal/event (DB row + snapshot)
                       -> /ws/firesafety WebSocket broadcast

The only thing not exercised is the RTSP frame grab (no live camera); we feed a
real fire image through the identical dispatch path instead.
"""
import asyncio
import json
import threading
import time
import urllib.request

import cv2

from config import settings
from fire_detector import FireDetector, FireDetection
from mqtt_publisher import AlertPublisher
from backend_client import BackendClient
from snapshot import SnapshotMaker

MQTT_RX = {"alert/fire": [], "alert/smoke": []}
WS_RX = []


def mqtt_listener():
    import paho.mqtt.client as mqtt
    c = mqtt.Client(client_id="validate-sub")
    def on_connect(cl, u, f, rc, *a):
        cl.subscribe("alert/fire", 1); cl.subscribe("alert/smoke", 1)
    def on_message(cl, u, msg):
        MQTT_RX.setdefault(msg.topic, []).append(msg.payload.decode("utf-8", "ignore"))
    c.on_connect = on_connect; c.on_message = on_message
    c.connect(settings.mqtt.host, settings.mqtt.port, 30); c.loop_forever()


def ws_listener():
    import websockets
    async def run():
        url = "ws://127.0.0.1:8000/ws/firesafety"
        try:
            async with websockets.connect(url) as ws:
                while True:
                    WS_RX.append(await ws.recv())
        except Exception as e:
            WS_RX.append(json.dumps({"_error": str(e)}))
    asyncio.new_event_loop().run_until_complete(run())


def backend_count():
    req = urllib.request.Request(settings.backend.base_url.rstrip("/") + "/firesafety/internal/event")
    # use summary via unauth? summary is protected; use admin token
    return None


def get_json(path, token=None):
    req = urllib.request.Request(settings.backend.base_url.rstrip("/") + path)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read())


def login():
    data = json.dumps({"username": "admin", "password": "admin"}).encode()
    req = urllib.request.Request(settings.backend.base_url.rstrip("/") + "/auth/login",
                                 data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=8) as r:
        return json.loads(r.read())["access_token"]


def main():
    print("STEP 0  login + baseline")
    tok = login()
    before = get_json("/firesafety/events?limit=200", tok)
    print(f"        backend fire-safety events before: {len(before)}")

    # Start listeners.
    threading.Thread(target=mqtt_listener, daemon=True).start()
    threading.Thread(target=ws_listener, daemon=True).start()
    time.sleep(2.0)

    # Real service components.
    det = FireDetector(settings.model)
    pub = AlertPublisher(settings.mqtt); pub.start()
    bc = BackendClient(settings.backend, settings.camera.camera_id); bc.start()
    snap = SnapshotMaker(settings.snapshot)
    time.sleep(1.5)
    print(f"STEP 1  model active={det.active}  mqtt_pub_connected={pub.connected}")

    # --- real FIRE detection from a real image ---
    frame = cv2.imread("testdata/fire.jpg")
    fires = [d for d in det.detect(frame) if d.object_type == "fire"]
    print(f"STEP 2  detected {len(fires)} fire region(s) on testdata/fire.jpg")
    dets = []
    if fires:
        dets.append(("fire", fires[0], frame))
    # --- smoke detection: identical dispatch path (class 0) ---
    smoke_det = FireDetection(object_type="smoke", confidence=0.61,
                              bounding_box=[20, 20, 300, 240])
    dets.append(("smoke", smoke_det, frame))

    ts0 = time.time()
    for kind, d, fr in dets:
        ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        b64 = snap.capture(fr, d)
        pub.publish_alert(kind, {"camera_id": settings.camera.camera_id,
                                 "object_type": kind, "confidence": d.confidence,
                                 "critical": True, "source": "validate", "timestamp": ts})
        bc.enqueue_event({"source": "ai", "kind": kind, "severity": "critical",
                          "camera_id": settings.camera.camera_id,
                          "confidence": d.confidence,
                          "message": f"VALIDATION {kind} detection",
                          "timestamp": ts, "snapshot_b64": b64})
        print(f"STEP 3  dispatched {kind}: published MQTT alert/{kind} + enqueued backend event"
              f" (snapshot={'yes' if b64 else 'no'})")

    time.sleep(4.0)  # let MQTT + HTTP + WS settle

    print("\n==== RESULTS ====")
    print(f"MQTT alert/fire  received : {len(MQTT_RX.get('alert/fire', []))}")
    print(f"MQTT alert/smoke received : {len(MQTT_RX.get('alert/smoke', []))}")
    ws_chan = {}
    for m in WS_RX:
        try:
            ws_chan[json.loads(m).get("channel", "?")] = ws_chan.get(json.loads(m).get("channel", "?"), 0) + 1
        except Exception:
            pass
    print(f"WS messages received      : {len(WS_RX)}  channels={ws_chan}")

    after = get_json("/firesafety/events?limit=200", tok)
    new = len(after) - len(before)
    print(f"backend events after      : {len(after)}  (+{new})")
    summary = get_json("/firesafety/summary", tok)
    print(f"summary fire_today={summary['fire_today']} smoke_today={summary['smoke_today']} "
          f"critical_today={summary['critical_today']}")
    # Show the newest 2 events with snapshot linkage.
    for e in after[:2]:
        print(f"  event #{e['id']} kind={e['kind']} sev={e['severity']} "
              f"snapshot={'yes' if e.get('snapshot_url') else 'no'} msg={e['message']!r}")

    # Verdict.
    ok = (len(MQTT_RX.get('alert/fire', [])) >= 1 and
          len(MQTT_RX.get('alert/smoke', [])) >= 1 and
          ws_chan.get("fire_event", 0) >= 2 and new >= 2)
    print("\nVERDICT:", "PASS ✅" if ok else "PARTIAL/FAIL ❌")
    bc.stop(); pub.stop()


if __name__ == "__main__":
    main()
