"""Persistent idempotency record for every accepted monitoring alert."""
from sqlalchemy import Column, String, DateTime, ForeignKey, Integer
from database.database import Base
from models.incident import utcnow


class AlertDB(Base):
    __tablename__ = "alert_deliveries"
    event_key = Column(String(64), primary_key=True)
    event_id = Column(String(128), nullable=False)
    origin = Column(String(50), nullable=False)
    incident_id = Column(String(36), ForeignKey("incidents.id"), nullable=False)
    deliveries = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    last_received_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
