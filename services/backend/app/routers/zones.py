"""Zone + virtual line configuration (Priority 7 / 8). Editable from Flutter."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import Line, Zone
from schemas import LineIn, LineOut, ZoneIn, ZoneOut
from security import get_current_user, require_role

router = APIRouter(tags=["zones"])


# ---------------- Zones ----------------
def _zone_out(z: Zone) -> ZoneOut:
    return ZoneOut(
        id=z.id,
        camera_id=z.camera_id,
        name=z.name,
        zone_type=z.zone_type,
        polygon=json.loads(z.polygon),
        enabled=z.enabled,
    )


@router.get("/zones", response_model=list[ZoneOut])
def list_zones(
    camera_id: int | None = None,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    q = db.query(Zone)
    if camera_id is not None:
        q = q.filter(Zone.camera_id == camera_id)
    return [_zone_out(z) for z in q.all()]


@router.post("/zones", response_model=ZoneOut)
def create_zone(
    body: ZoneIn, db: Session = Depends(get_db), _=Depends(require_role("operator"))
):
    z = Zone(
        camera_id=body.camera_id,
        name=body.name,
        zone_type=body.zone_type,
        polygon=json.dumps(body.polygon),
        enabled=body.enabled,
    )
    db.add(z)
    db.commit()
    db.refresh(z)
    return _zone_out(z)


@router.put("/zones/{zone_id}", response_model=ZoneOut)
def update_zone(
    zone_id: int, body: ZoneIn, db: Session = Depends(get_db), _=Depends(require_role("operator"))
):
    z = db.get(Zone, zone_id)
    if not z:
        raise HTTPException(404, "Zone not found")
    z.camera_id = body.camera_id
    z.name = body.name
    z.zone_type = body.zone_type
    z.polygon = json.dumps(body.polygon)
    z.enabled = body.enabled
    db.commit()
    db.refresh(z)
    return _zone_out(z)


@router.delete("/zones/{zone_id}")
def delete_zone(zone_id: int, db: Session = Depends(get_db), _=Depends(require_role("operator"))):
    z = db.get(Zone, zone_id)
    if not z:
        raise HTTPException(404, "Zone not found")
    db.delete(z)
    db.commit()
    return {"deleted": zone_id}


# ---------------- Lines ----------------
def _line_out(ln: Line) -> LineOut:
    geo = json.loads(ln.geometry)
    return LineOut(
        id=ln.id,
        camera_id=ln.camera_id,
        name=ln.name,
        a=geo["a"],
        b=geo["b"],
        enabled=ln.enabled,
    )


@router.get("/lines", response_model=list[LineOut])
def list_lines(
    camera_id: int | None = None, db: Session = Depends(get_db), _=Depends(get_current_user)
):
    q = db.query(Line)
    if camera_id is not None:
        q = q.filter(Line.camera_id == camera_id)
    return [_line_out(ln) for ln in q.all()]


@router.post("/lines", response_model=LineOut)
def create_line(
    body: LineIn, db: Session = Depends(get_db), _=Depends(require_role("operator"))
):
    ln = Line(
        camera_id=body.camera_id,
        name=body.name,
        geometry=json.dumps({"a": body.a, "b": body.b}),
        enabled=body.enabled,
    )
    db.add(ln)
    db.commit()
    db.refresh(ln)
    return _line_out(ln)


@router.delete("/lines/{line_id}")
def delete_line(line_id: int, db: Session = Depends(get_db), _=Depends(require_role("operator"))):
    ln = db.get(Line, line_id)
    if not ln:
        raise HTTPException(404, "Line not found")
    db.delete(ln)
    db.commit()
    return {"deleted": line_id}
