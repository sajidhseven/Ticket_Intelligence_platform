"""Separate incident lifecycle; existing customer support tickets remain intact."""
from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import Column, String, Text, DateTime, JSON, Integer, ForeignKey
from database.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class IncidentDB(Base):
    __tablename__ = "incidents"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    title = Column(String(200), nullable=False)
    service = Column(String(100), nullable=False, index=True)
    severity = Column(String(20), nullable=False)
    symptoms = Column(Text, nullable=False)
    evidence = Column(Text, nullable=False, default="")
    source = Column(String(30), nullable=False, default="manual")
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=True)
    status = Column(String(20), nullable=False, default="open")
    created_by = Column(String(100), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    investigated_at = Column(DateTime(timezone=True))
    resolved_at = Column(DateTime(timezone=True))
    investigation = Column(JSON)
    postmortem = Column(JSON)
    verified_by = Column(String(100))
    memory_status = Column(String(30), nullable=False, default="not_retained")
