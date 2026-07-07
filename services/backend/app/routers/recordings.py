"""Recording listing + playback serving (Priority 11 / 16)."""
from __future__ import annotations

import os

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from config import settings
from database import get_db
from models import Recording
from schemas import RecordingOut
from security import get_current_user

router = APIRouter(prefix="/recordings", tags=["recordings"])


def _to_out(r: Recording) -> RecordingOut:
    return RecordingOut(
        id=r.id,
        camera_id=r.camera_id,
        event_id=r.event_id,
        mode=r.mode,
        start_time=r.start_time,
        end_time=r.end_time,
        duration_s=r.duration_s,
        url=f"/recordings/{r.id}/clip",
    )


@router.get("", response_model=list[RecordingOut])
def list_recordings(
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
    limit: int = Query(50, ge=1, le=500),
    camera_id: int | None = None,
    mode: str | None = None,
):
    q = db.query(Recording)
    if camera_id is not None:
        q = q.filter(Recording.camera_id == camera_id)
    if mode:
        q = q.filter(Recording.mode == mode)
    rows = q.order_by(desc(Recording.id)).limit(limit).all()
    return [_to_out(r) for r in rows]


@router.get("/{rec_id}", response_model=RecordingOut)
def get_recording(rec_id: int, db: Session = Depends(get_db), _=Depends(get_current_user)):
    r = db.get(Recording, rec_id)
    if not r:
        raise HTTPException(404, "Recording not found")
    return _to_out(r)


@router.get("/{rec_id}/clip")
def recording_clip(rec_id: int, db: Session = Depends(get_db), _=Depends(get_current_user)):
    r = db.get(Recording, rec_id)
    if not r:
        raise HTTPException(404, "Recording not found")
    abs_path = os.path.join(settings.storage.recordings_dir, r.path)
    if not os.path.isfile(abs_path):
        raise HTTPException(410, "Clip file missing on disk")
    return FileResponse(abs_path, media_type="video/mp4")
