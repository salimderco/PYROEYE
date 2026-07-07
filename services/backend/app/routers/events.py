"""Events listing + acknowledgment workflow (Priority 14)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session

from database import get_db
from models import Acknowledgment, Event, User
from schemas import AckRequest, EventOut
from security import get_current_user, require_role

router = APIRouter(prefix="/events", tags=["events"])


@router.get("", response_model=list[EventOut])
def list_events(
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
    limit: int = Query(50, ge=1, le=500),
    object_type: Optional[str] = None,
    event_type: Optional[str] = None,
    camera_id: Optional[int] = None,
    acknowledged: Optional[bool] = None,
):
    q = db.query(Event)
    if object_type:
        q = q.filter(Event.object_type == object_type)
    if event_type:
        q = q.filter(Event.event_type == event_type)
    if camera_id is not None:
        q = q.filter(Event.camera_id == camera_id)
    if acknowledged is not None:
        q = q.filter(Event.acknowledged == acknowledged)
    rows = q.order_by(desc(Event.id)).limit(limit).all()
    return [EventOut.from_row(r) for r in rows]


@router.get("/{event_id}", response_model=EventOut)
def get_event(event_id: int, db: Session = Depends(get_db), _=Depends(get_current_user)):
    ev = db.get(Event, event_id)
    if not ev:
        raise HTTPException(404, "Event not found")
    return EventOut.from_row(ev)


@router.post("/{event_id}/ack", response_model=EventOut)
def acknowledge(
    event_id: int,
    body: AckRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("operator")),
):
    ev = db.get(Event, event_id)
    if not ev:
        raise HTTPException(404, "Event not found")
    if body.action == "acknowledge":
        ev.acknowledged = True
    elif body.action == "false_positive":
        ev.acknowledged = True
        ev.false_positive = True
    elif body.action != "note":
        raise HTTPException(400, "Invalid action")

    db.add(
        Acknowledgment(
            event_id=ev.id,
            user_id=user.id,
            username=user.username,
            action=body.action,
            note=body.note,
        )
    )
    db.commit()
    db.refresh(ev)
    return EventOut.from_row(ev)


@router.get("/{event_id}/audit")
def audit_trail(event_id: int, db: Session = Depends(get_db), _=Depends(get_current_user)):
    rows = (
        db.query(Acknowledgment)
        .filter(Acknowledgment.event_id == event_id)
        .order_by(Acknowledgment.id)
        .all()
    )
    return [
        {
            "id": r.id,
            "username": r.username,
            "action": r.action,
            "note": r.note,
            "at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
