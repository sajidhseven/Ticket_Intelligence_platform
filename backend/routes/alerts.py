"""Monitoring alerts: authenticated ingestion, idempotency, and read-only investigation."""
import hashlib
import hmac
import logging
import os
from typing import Annotated, Literal
from uuid import uuid4
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select, update, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from auth.dependencies import require_roles
from database.database import get_db
from models.alert import AlertDB
from models.incident import IncidentDB, utcnow
from models.user import UserDB
from routes.incidents import serialize, history
from services.incident_service import investigate

router = APIRouter(prefix="/alerts", tags=["Monitoring alerts"])
operator = require_roles("admin", "support_agent")
log = logging.getLogger(__name__)
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class AlertInput(BaseModel):
    event_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
    origin: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)] = "monitor"
    title: Text
    service: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    severity: Literal["low", "medium", "high", "critical"] = "high"
    symptoms: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
    evidence: str = Field(default="", max_length=12000)


class DemoInput(BaseModel):
    event_id: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{32}$")] | None = None


def authenticate_webhook(x_alert_key: str | None = Header(default=None)):
    key = os.getenv("ALERT_WEBHOOK_KEY", "").strip()
    if not key:
        raise HTTPException(503, "Webhook disabled; configure ALERT_WEBHOOK_KEY in the backend .env.")
    if not x_alert_key or not hmac.compare_digest(x_alert_key.encode(), key.encode()):
        raise HTTPException(403, "Invalid alert key.")


def duplicate(db, delivery):
    # Atomic increment even when the monitoring system retries concurrently.
    db.execute(update(AlertDB).where(AlertDB.event_key == delivery.event_key).values(
        deliveries=AlertDB.deliveries + 1, last_received_at=utcnow()))
    db.commit()
    db.refresh(delivery)
    row = db.get(IncidentDB, delivery.incident_id)
    return {"event_id": delivery.event_id, "duplicate": True,
            "deliveries": delivery.deliveries, "incident": serialize(row), "warning": None}


def ingest(db: Session, payload: AlertInput, demo=False, actor="monitoring-webhook"):
    namespace = "demo" if demo else "monitoring"
    event_key = hashlib.sha256(
        f"{namespace}\0{payload.origin.casefold()}\0{payload.event_id}".encode()
    ).hexdigest()
    existing = db.get(AlertDB, event_key)
    if existing:
        return duplicate(db, existing)

    row = IncidentDB(
        title=payload.title, service=payload.service, severity=payload.severity,
        symptoms=payload.symptoms, evidence=payload.evidence,
        source="demo" if demo else "monitoring", created_by=actor,
    )
    try:
        db.add(row)
        db.flush()
        delivery = AlertDB(event_key=event_key, event_id=payload.event_id,
                           origin=payload.origin, incident_id=row.id)
        db.add(delivery)
        db.commit()
        db.refresh(row)
    except IntegrityError:
        db.rollback()
        existing = db.get(AlertDB, event_key)
        if existing:
            return duplicate(db, existing)
        raise

    # Persist the alert BEFORE slow external calls. Failures leave an open incident
    # that can be manually investigated. Never execute infrastructure changes.
    warning = None
    try:
        result = investigate(serialize(row), history(db, row.id), True)
        db.execute(update(IncidentDB).where(
            IncidentDB.id == row.id, IncidentDB.status == "open"
        ).values(investigation=result, investigated_at=utcnow(), status="investigating"))
        db.commit()
    except Exception as exc:
        db.rollback()
        log.warning("Automatic investigation failed: %s", type(exc).__name__)
        warning = "Alert saved. Automatic investigation failed; retry from the incident page."
    db.refresh(row)
    return {"event_id": payload.event_id, "duplicate": False,
            "deliveries": 1, "incident": serialize(row), "warning": warning}


@router.post("/webhook", dependencies=[Depends(authenticate_webhook)])
def receive(payload: AlertInput, db: Session = Depends(get_db)):
    return ingest(db, payload)


@router.post("/demo")
def demo_alert(request: DemoInput, db: Session = Depends(get_db), user: UserDB = Depends(operator)):
    payload = AlertInput(
        event_id=request.event_id or uuid4().hex, origin="synthetic-demo",
        title="[Demo alert] Checkout API returning HTTP 500",
        service="checkout-api", severity="high",
        symptoms="Synthetic checkout API HTTP 500 errors and database connection timeouts after deployment.",
        evidence="SIMULATED monitoring alert: database pool acquisition timed out. No live system was changed.",
    )
    return ingest(db, payload, demo=True, actor=user.username)


@router.get("/metrics")
def metrics(db: Session = Depends(get_db), user: UserDB = Depends(operator)):
    count, deliveries = db.execute(select(func.count(AlertDB.event_key),
        func.coalesce(func.sum(AlertDB.deliveries), 0))).one()
    return {
        "unique_alerts": int(count), "duplicate_deliveries": int(deliveries - count),
        "received_deliveries": int(deliveries),
        "webhook_configured": bool(os.getenv("ALERT_WEBHOOK_KEY", "").strip()),
    }
