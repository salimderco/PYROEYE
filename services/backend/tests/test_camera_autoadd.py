"""
Tests for the automatic camera-add workflow (backend side):
  - separated username/password are injected into the RTSP URL
  - probe metadata (codec/resolution/fps/bitrate) is stored and exposed
  - delete removes the camera
The host-side probing + process orchestration lives in the camera-manager.
"""


def test_create_injects_credentials(client, auth):
    r = client.post("/cameras", headers=auth, json={
        "name": "Front Door",
        "rtsp_url": "rtsp://192.168.1.50:554/stream",
        "username": "admin",
        "password": "p@ss word",
    })
    assert r.status_code == 200, r.text
    cam = r.json()
    # credentials injected, password URL-encoded
    assert cam["rtsp_url"] == "rtsp://admin:p%40ss%20word@192.168.1.50:554/stream"
    assert cam["probe_status"] == "pending"
    client.delete(f"/cameras/{cam['id']}", headers=auth)


def test_create_keeps_embedded_credentials(client, auth):
    r = client.post("/cameras", headers=auth, json={
        "name": "Embedded",
        "rtsp_url": "rtsp://u:pw@10.0.0.9:554/h264",
        "username": "ignored",
        "password": "ignored",
    })
    assert r.status_code == 200, r.text
    cam = r.json()
    assert cam["rtsp_url"] == "rtsp://u:pw@10.0.0.9:554/h264"  # unchanged
    client.delete(f"/cameras/{cam['id']}", headers=auth)


def test_probe_metadata_roundtrip(client, auth):
    cam = client.post("/cameras", headers=auth, json={
        "name": "Probe", "rtsp_url": "rtsp://10.0.0.5:554/live",
    }).json()
    cid = cam["id"]
    # camera-manager writes probe results back via PUT
    r = client.put(f"/cameras/{cid}", headers=auth, json={
        "codec": "h264", "resolution": "1920x1080",
        "source_fps": 25.0, "bitrate_kbps": 4096,
        "probe_status": "ok", "probe_error": "",
    })
    assert r.status_code == 200, r.text
    got = client.get(f"/cameras/{cid}", headers=auth).json()
    assert got["codec"] == "h264"
    assert got["resolution"] == "1920x1080"
    assert got["source_fps"] == 25.0
    assert got["bitrate_kbps"] == 4096
    assert got["probe_status"] == "ok"
    # delete cleans up
    assert client.delete(f"/cameras/{cid}", headers=auth).status_code == 200
    assert client.get(f"/cameras/{cid}", headers=auth).status_code == 404
