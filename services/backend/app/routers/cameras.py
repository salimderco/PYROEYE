"""Camera management (Priority 10 / 16)."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from config import settings
from database import get_db
from models import Camera
from schemas import CameraIn, CameraOut, CameraUpdate
from security import get_current_user, require_role
from state import state

router = APIRouter(prefix="/cameras", tags=["cameras"])
log = logging.getLogger("cameras")


def _stream_path(cam: Camera) -> str:
    return cam.stream_path or f"cam{cam.id}"


def _with_credentials(rtsp_url: str, username: str | None, password: str | None) -> str:
    """Inject user:pass into an rtsp URL that has none. Backward compatible:
    if the URL already embeds credentials, or none are supplied, it's unchanged."""
    url = (rtsp_url or "").strip()
    if not username or "://" not in url:
        return url
    scheme, rest = url.split("://", 1)
    if "@" in rest.split("/", 1)[0]:  # credentials already present in the authority
        return url
    from urllib.parse import quote
    cred = quote(username, safe="")
    if password:
        cred += ":" + quote(password, safe="")
    return f"{scheme}://{cred}@{rest}"


def _to_out(cam: Camera) -> CameraOut:
    mtx = settings.mediamtx
    path = _stream_path(cam)
    snap = state.camera_snapshot(settings.camera_timeout_s).get(cam.id)
    webrtc_url = f"http://{mtx.host}:{mtx.webrtc_port}/{path}"
    hls_url = f"http://{mtx.host}:{mtx.hls_port}/{path}/index.m3u8"
    rtsp_proxy_url = f"rtsp://{mtx.host}:{mtx.rtsp_port}/{path}"
    # Diagnostics: log the exact URLs handed to clients. If the host ever
    # contains stray/invisible characters again, ascii() makes it obvious here.
    log.debug(
        "camera %s stream urls: webrtc=%s hls=%s rtsp=%s",
        cam.id, ascii(webrtc_url), ascii(hls_url), ascii(rtsp_proxy_url),
    )
    return CameraOut(
        id=cam.id,
        name=cam.name,
        location=cam.location,
        rtsp_url=cam.rtsp_url,
        stream_path=path,
        enabled=cam.enabled,
        status=("online" if (snap and snap["online"]) else "offline"),
        fps=(snap["fps"] if snap else 0.0),
        fire_detection_enabled=bool(getattr(cam, "fire_detection_enabled", True)),
        smoke_detection_enabled=bool(getattr(cam, "smoke_detection_enabled", True)),
        last_heartbeat=(cam.last_heartbeat.isoformat() if cam.last_heartbeat else None),
        codec=getattr(cam, "codec", "") or "",
        resolution=getattr(cam, "resolution", "") or "",
        source_fps=getattr(cam, "source_fps", 0.0) or 0.0,
        bitrate_kbps=getattr(cam, "bitrate_kbps", 0) or 0,
        probe_status=getattr(cam, "probe_status", "pending") or "pending",
        probe_error=getattr(cam, "probe_error", "") or "",
        webrtc_url=webrtc_url,
        hls_url=hls_url,
        rtsp_proxy_url=rtsp_proxy_url,
    )


@router.get("", response_model=list[CameraOut])
def list_cameras(db: Session = Depends(get_db), _=Depends(get_current_user)):
    return [_to_out(c) for c in db.query(Camera).order_by(Camera.id).all()]


@router.get("/{cam_id}", response_model=CameraOut)
def get_camera(cam_id: int, db: Session = Depends(get_db), _=Depends(get_current_user)):
    cam = db.get(Camera, cam_id)
    if not cam:
        raise HTTPException(404, "Camera not found")
    return _to_out(cam)


@router.post("", response_model=CameraOut)
def create_camera(
    body: CameraIn, db: Session = Depends(get_db), _=Depends(require_role("admin"))
):
    cam = Camera(
        name=body.name,
        location=body.location,
        rtsp_url=_with_credentials(body.rtsp_url, body.username, body.password),
        stream_path=body.stream_path,
        enabled=body.enabled,
        fire_detection_enabled=body.fire_detection_enabled,
        smoke_detection_enabled=body.smoke_detection_enabled,
        status="unknown",
        probe_status="pending",
    )
    db.add(cam)
    db.commit()
    db.refresh(cam)
    # The camera-manager (host-side, has ffprobe) validates + probes this camera
    # on its next reconcile and writes codec/resolution/fps/bitrate back here.
    return _to_out(cam)


@router.put("/{cam_id}", response_model=CameraOut)
def update_camera(
    cam_id: int,
    body: CameraUpdate,
    db: Session = Depends(get_db),
    _=Depends(require_role("admin")),
):
    cam = db.get(Camera, cam_id)
    if not cam:
        raise HTTPException(404, "Camera not found")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(cam, field, value)
    db.commit()
    db.refresh(cam)
    return _to_out(cam)


@router.delete("/{cam_id}")
def delete_camera(
    cam_id: int, db: Session = Depends(get_db), _=Depends(require_role("admin"))
):
    cam = db.get(Camera, cam_id)
    if not cam:
        raise HTTPException(404, "Camera not found")
    db.delete(cam)
    db.commit()
    return {"deleted": cam_id}
