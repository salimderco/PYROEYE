"""Snapshot listing + image serving (Priority 2)."""
from __future__ import annotations

import os

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from config import settings
from database import get_db
from models import Snapshot
from schemas import SnapshotOut
from security import get_current_user

router = APIRouter(prefix="/snapshots", tags=["snapshots"])


def _to_out(s: Snapshot) -> SnapshotOut:
    return SnapshotOut(
        id=s.id,
        event_id=s.event_id,
        camera_id=s.camera_id,
        object_type=s.object_type,
        confidence=s.confidence,
        timestamp=s.timestamp,
        url=f"/snapshots/{s.id}/image",
    )


@router.get("", response_model=list[SnapshotOut])
def list_snapshots(
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
    limit: int = Query(50, ge=1, le=500),
    camera_id: int | None = None,
):
    q = db.query(Snapshot)
    if camera_id is not None:
        q = q.filter(Snapshot.camera_id == camera_id)
    rows = q.order_by(desc(Snapshot.id)).limit(limit).all()
    return [_to_out(s) for s in rows]


@router.get("/{snap_id}", response_model=SnapshotOut)
def get_snapshot(snap_id: int, db: Session = Depends(get_db), _=Depends(get_current_user)):
    s = db.get(Snapshot, snap_id)
    if not s:
        raise HTTPException(404, "Snapshot not found")
    return _to_out(s)


@router.get("/{snap_id}/image")
def snapshot_image(snap_id: int, db: Session = Depends(get_db), _=Depends(get_current_user)):
    s = db.get(Snapshot, snap_id)
    if not s:
        raise HTTPException(404, "Snapshot not found")
    abs_path = os.path.join(settings.storage.snapshots_dir, s.path)
    if not os.path.isfile(abs_path):
        raise HTTPException(410, "Image file missing on disk")
    return FileResponse(abs_path, media_type="image/jpeg")
