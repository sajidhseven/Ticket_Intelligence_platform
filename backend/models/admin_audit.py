from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, JSON
from database.database import Base


class AdminAuditDB(Base):
    __tablename__ = "admin_audit"
    id = Column(Integer, primary_key=True)
    actor = Column(String(100), nullable=False)
    action = Column(String(50), nullable=False)
    target = Column(String(200), nullable=False)
    changes = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
