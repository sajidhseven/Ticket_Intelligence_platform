"""Server-enforced administrator operations; no password hashes or API keys returned."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session
from auth.dependencies import require_roles
from auth.routes import RegisterRequest, UserResponse, create_user
from database.database import get_db
from models.user import UserDB
from models.ticket import TicketDB
from models.incident import IncidentDB
from models.admin_audit import AdminAuditDB
from services.incident_memory import provider

router = APIRouter(prefix="/admin", tags=["Administration"])
admin = require_roles("admin")
Role = Literal["admin", "support_agent", "viewer"]


class AdminCreate(RegisterRequest):
    role: Role = "viewer"


class AdminUpdate(BaseModel):
    role: Role | None = None
    is_active: bool | None = None


def audit(db, actor, action, target, changes):
    db.add(AdminAuditDB(actor=actor.username, action=action, target=target, changes=changes))


def counts(db, model, column):
    return {str(key or "unknown"): count for key, count in db.execute(select(column, func.count()).select_from(model).group_by(column))}


@router.get("/overview")
def overview(db: Session = Depends(get_db), actor: UserDB = Depends(admin)):
    roles = counts(db, UserDB, UserDB.role)
    ticket_status = counts(db, TicketDB, TicketDB.status)
    incident_status = counts(db, IncidentDB, IncidentDB.status)
    memory_status = counts(db, IncidentDB, IncidentDB.memory_status)
    return {
        "current_user": UserResponse.model_validate(actor).model_dump(),
        "users": {"total": sum(roles.values()), "active": db.scalar(select(func.count()).select_from(UserDB).where(UserDB.is_active.is_(True))), "by_role": roles},
        "tickets": {"total": sum(ticket_status.values()), "by_status": ticket_status},
        "incidents": {"total": sum(incident_status.values()), "by_status": incident_status},
        "memory": {"provider": provider(), "by_status": memory_status},
        "recent_tickets": [{"id": r.id, "customer": r.customer, "issue": r.issue, "priority": r.priority, "status": r.status}
                           for r in db.scalars(select(TicketDB).order_by(TicketDB.id.desc()).limit(15))],
        "recent_incidents": [{"id": r.id, "title": r.title, "service": r.service, "severity": r.severity,
                              "status": r.status, "memory_status": r.memory_status}
                             for r in db.scalars(select(IncidentDB).order_by(IncidentDB.created_at.desc()).limit(15))],
    }


@router.get("/users")
def users(q: str = Query("", max_length=100), offset: int = Query(0, ge=0),
          limit: int = Query(50, ge=1, le=100), db: Session = Depends(get_db), actor: UserDB = Depends(admin)):
    stmt = select(UserDB)
    if q.strip():
        # Escape SQL LIKE wildcards so the search is literal.
        term = q.strip()
        stmt = stmt.where(or_(UserDB.username.icontains(term, autoescape=True),
                              UserDB.email.icontains(term, autoescape=True)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(UserDB.id.desc()).offset(offset).limit(limit))
    return {"total": total, "users": [UserResponse.model_validate(r).model_dump() for r in rows]}


@router.post("/users", response_model=UserResponse, status_code=201)
def admin_create_user(request: AdminCreate, db: Session = Depends(get_db), actor: UserDB = Depends(admin)):
    user = create_user(db, request, request.role)
    audit(db, actor, "user_created", user.username, {"role": user.role, "active": True})
    db.commit()
    db.refresh(user)
    return user


@router.patch("/users/{user_id}", response_model=UserResponse)
def update_user(user_id: int, request: AdminUpdate, db: Session = Depends(get_db), actor: UserDB = Depends(admin)):
    target = db.get(UserDB, user_id)
    if target is None:
        raise HTTPException(404, "User not found")
    changes = {}
    if request.role is not None and request.role != target.role:
        changes["role"] = {"from": target.role, "to": request.role}
    if request.is_active is not None and request.is_active != target.is_active:
        changes["is_active"] = {"from": target.is_active, "to": request.is_active}
    if changes and actor.id == target.id:
        raise HTTPException(409, "You cannot change your own role or account status")
    # Last-admin protection. Self-modification is also forbidden above.
    if target.role == "admin" and target.is_active and (
        request.role not in (None, "admin") or request.is_active is False
    ):
        count = db.scalar(select(func.count()).select_from(UserDB).where(UserDB.role == "admin", UserDB.is_active.is_(True)))
        if count <= 1:
            raise HTTPException(409, "At least one active administrator must remain")
    if changes:
        for key, value in changes.items():
            setattr(target, key, value["to"])
        audit(db, actor, "user_updated", target.username, changes)
        db.commit()
        db.refresh(target)
    return target


@router.get("/audit")
def get_audit(limit: int = Query(50, ge=1, le=100), db: Session = Depends(get_db), actor: UserDB = Depends(admin)):
    rows = db.scalars(select(AdminAuditDB).order_by(AdminAuditDB.id.desc()).limit(limit))
    return [{"id": r.id, "actor": r.actor, "action": r.action, "target": r.target,
             "changes": r.changes, "created_at": r.created_at.isoformat()} for r in rows]
