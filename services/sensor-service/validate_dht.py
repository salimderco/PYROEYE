"""
DHT pipeline validation: ESP32 -> MQTT -> sensor-service -> backend -> websocket -> dashboard.

The physical ESP32 is offline, so we publish a message in the EXACT firmware
payload format (services/esp32 readDht(): {"id":..,"component":"esp32","temp":..,
"humidity":..}). The sensor-service must be running separately. We verify the
WebSocket broadcast and the backend REST storage.
"""
import asyncio
import json
import threading
import time
import urllib.request

import paho.mqtt.client as mqtt

BASE = "http://127.0.0.1:8000"
UID = "esp32-alert-01"
WS_RX = []


def ws_listener():
    import websockets
    async def run():
        try:
            async with websockets.connect("ws://127.0.0.1:8000/ws/firesafety") as ws:
                while True:
                    WS_RX.append(await ws.recv())
        except Exception as e:
            WS_RX.append(json.dumps({"_error": str(e)}))
    asyncio.new_event_loop().run_until_complete(run())


def login():
    data = json.dumps({"username": "admin", "password": "admin"}).encode()
    req = urllib.request.Request(BASE + "/auth/login", data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=8) as r:
        return json.loads(r.read())["access_token"]


def get_json(path, tok):
    req = urllib.request.Request(BASE + path)
    req.add_header("Authorization", f"Bearer {tok}")
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read())


def main():
    tok = login()
    threading.Thread(target=ws_listener, daemon=True).start()
    time.sleep(1.5)

    # Publish exactly what the ESP32 firmware sends on sensor/dht.
    c = mqtt.Client(client_id="esp32-sim")
    c.connect("127.0.0.1", 1883, 30); c.loop_start(); time.sleep(1)
    payloads = [
        {"id": UID, "component": "esp32", "temp": 26.4, "humidity": 58.0},
        {"id": UID, "component": "esp32", "temp": 27.1, "humidity": 57.2},
        {"id": UID, "component": "esp32", "temp": 28.0, "humidity": 55.9},
    ]
    print("STEP A  simulating ESP32 publishing sensor/dht (firmware payload format)")
    for p in payloads:
        c.publish("sensor/dht", json.dumps(p), qos=1)
        print("        ->", json.dumps(p))
        time.sleep(1.2)
    c.loop_stop()

    time.sleep(3.0)  # let sensor-service -> backend -> ws settle

    print("\n==== RESULTS ====")
    # WS sensor channel
    chans = {}
    last_sensor = None
    for m in WS_RX:
        try:
            d = json.loads(m)
            chans[d.get("channel", "?")] = chans.get(d.get("channel", "?"), 0) + 1
            if d.get("channel") == "sensor":
                last_sensor = d["data"]
        except Exception:
            pass
    print(f"WS messages: {len(WS_RX)} channels={chans}")
    if last_sensor:
        print(f"WS latest sensor: uid={last_sensor['sensor_uid']} "
              f"temp={last_sensor['temperature']} hum={last_sensor['humidity']} "
              f"online={last_sensor['online']}")

    # Backend storage
    sensors = get_json("/sensors", tok)
    me = next((s for s in sensors if s["sensor_uid"] == UID), None)
    print(f"/sensors -> {len(sensors)} sensor(s); {UID}: "
          f"temp={me['temperature'] if me else None} "
          f"hum={me['humidity'] if me else None} "
          f"online={me['online'] if me else None}")
    hist = get_json(f"/sensors/{UID}/history?limit=10", tok)
    print(f"/sensors/{UID}/history -> {len(hist)} rows; latest="
          f"{hist[-1] if hist else None}")

    ok = (me is not None and me["temperature"] is not None and
          chans.get("sensor", 0) >= 1 and len(hist) >= 1)
    print("\nVERDICT:", "PASS ✅" if ok else "FAIL ❌")


if __name__ == "__main__":
    main()
