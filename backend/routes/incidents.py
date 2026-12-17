"""Authenticated incident workspace and explicit human-verified learning loop."""
from typing import Literal, Annotated
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from auth.dependencies import require_roles
from database.database import get_db
from models.incident import IncidentDB, utcnow
from models.ticket import TicketDB
from models.user import UserDB
from services.incident_memory import provider, retain
from services.incident_service import investigate

router = APIRouter(prefix="/incidents", tags=["Incident response"])
operator = require_roles("admin", "support_agent")
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Long = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class IncidentCreate(BaseModel):
    title: Short
    service: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    severity: Literal["low", "medium", "high", "critical"]
    symptoms: Long
    evidence: str = Field(default="", max_length=12000)
    source: Literal["manual", "monitoring", "ticket", "demo"] = "manual"
    ticket_id: int | None = Field(default=None, gt=0)


class InvestigateRequest(BaseModel):
    use_memory: bool = True


class PostmortemRequest(BaseModel):
    root_cause: Long
    resolution_steps: list[Long] = Field(min_length=1, max_length=10)
    runbook: Short
    runbook_outcome: Literal["worked", "partially_worked", "did_not_work", "not_used"]
    failed_attempts: str = Field(default="", max_length=4000)
    verification: Long
    lessons: str = Field(default="", max_length=4000)
    verified: Literal[True]


def serialize(row):
    result = {column.name: getattr(row, column.name) for column in IncidentDB.__table__.columns}
    for name in ("created_at", "resolved_at", "investigated_at"):
        if result[name]:
            result[name] = result[name].isoformat()
    return result


def find(db, incident_id):
    row = db.get(IncidentDB, incident_id)
    if not row:
        raise HTTPException(404, "Incident not found")
    return row


def history(db, exclude):
    # Only verified closed outcomes; never retain unconfirmed guesses or open incidents.
    rows = db.scalars(select(IncidentDB).where(
        IncidentDB.status == "resolved", IncidentDB.id != exclude,
        IncidentDB.verified_by.is_not(None),
    ).order_by(IncidentDB.resolved_at.desc()).limit(500)).all()
    return [
        {k: getattr(row, k) for k in ("id", "title", "service", "symptoms", "source", "postmortem", "verified_by")}
        for row in rows if row.postmortem and row.postmortem.get("verified") is True
    ]


@router.get("")
def list_incidents(db: Session = Depends(get_db), user: UserDB = Depends(operator)):
    rows = db.scalars(select(IncidentDB).order_by(IncidentDB.created_at.desc())).all()
    durations = [(r.resolved_at - r.created_at).total_seconds() / 60 for r in rows
                 if r.status == "resolved" and r.source != "demo" and r.resolved_at and r.created_at and r.resolved_at >= r.created_at]
    return {
        "memory_provider": provider(),
        "metrics": {
            "mttr_minutes": round(sum(durations)/len(durations), 2) if durations else None,
            "mttr_sample_size": len(durations),
            "total": len(rows), "open": sum(r.status != "resolved" for r in rows),
            "resolved": sum(r.status == "resolved" for r in rows),
            "retained": sum(r.memory_status in {"local_retained", "hindsight_retained"} for r in rows),
            "hindsight_synced": sum(r.memory_status == "hindsight_retained" for r in rows),
        },
        "incidents": [serialize(row) for row in rows],
    }


@router.post("", status_code=201)
def create_incident(request: IncidentCreate, db: Session = Depends(get_db), user: UserDB = Depends(operator)):
    if request.source == "ticket" and not request.ticket_id:
        raise HTTPException(422, "A ticket source requires a ticket ID")
    if request.ticket_id and not db.get(TicketDB, request.ticket_id):
        raise HTTPException(404, "Linked ticket not found")
    row = IncidentDB(**request.model_dump(), created_by=user.username)
    db.add(row)
    db.commit()
    db.refresh(row)
    return serialize(row)


@router.get("/{incident_id}")
def get_incident(incident_id: str, db: Session = Depends(get_db), user: UserDB = Depends(operator)):
    return serialize(find(db, incident_id))


@router.post("/{incident_id}/investigate")
def investigate_incident(incident_id: str, request: InvestigateRequest,
                         db: Session = Depends(get_db), user: UserDB = Depends(operator)):
    row = find(db, incident_id)
    if row.status == "resolved":
        raise HTTPException(409, "Resolved incidents are immutable")
    data = serialize(row)
    records = history(db, incident_id) if request.use_memory else []
    result = investigate(data, records, request.use_memory)
    # Do not overwrite a concurrently verified incident.
    changed = db.execute(update(IncidentDB).where(
        IncidentDB.id == incident_id, IncidentDB.status != "resolved"
    ).values(investigation=result, investigated_at=utcnow(), status="investigating")).rowcount
    if not changed:
        db.rollback()
        raise HTTPException(409, "Incident already resolved")
    db.commit()
    db.refresh(row)
    return serialize(row)


def sync(db, row):
    status = retain(serialize(row))
    row.memory_status = status
    db.commit()
    db.refresh(row)
    return serialize(row)


@router.post("/{incident_id}/postmortem")
def close_incident(incident_id: str, request: PostmortemRequest,
                   db: Session = Depends(get_db), user: UserDB = Depends(operator)):
    row = find(db, incident_id)
    if row.status != "investigating":
        raise HTTPException(409, "Investigate the incident first; resolved incidents cannot be changed")
    values = request.model_dump()
    changed = db.execute(update(IncidentDB).where(
        IncidentDB.id == incident_id, IncidentDB.status == "investigating"
    ).values(status="resolved", resolved_at=utcnow(), postmortem=values,
             verified_by=user.username, memory_status="pending_sync")).rowcount
    if not changed:
        db.rollback()
        raise HTTPException(409, "Incident status changed; reload")
    # Commit verification before contacting external memory.
    db.commit()
    db.refresh(row)
    return sync(db, row)


@router.post("/{incident_id}/sync-memory")
def retry_memory(incident_id: str, db: Session = Depends(get_db), user: UserDB = Depends(operator)):
    row = find(db, incident_id)
    if row.status != "resolved" or not row.postmortem or not row.verified_by:
        raise HTTPException(409, "Only verified resolved incidents can be retained")
    if row.memory_status == "hindsight_retained":
        return serialize(row)
    return sync(db, row)
