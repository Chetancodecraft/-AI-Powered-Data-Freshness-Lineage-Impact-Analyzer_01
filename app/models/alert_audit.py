"""
Alert Audit Log Model

Immutable record of all alerts sent by the system.
Used for deduplication and audit trail.
"""
from sqlalchemy import Column, String, Integer, DateTime, Text
from app.db.base import Base
from datetime import datetime

class AlertAuditLog(Base):
    """
    Immutable audit trail of all dispatched alerts.
    
    CRITICAL: Used for:
    - Deduplication (via payload_hash)
    - Suppression window enforcement
    - Compliance and audit requirements
    """
    __tablename__ = "alert_audit_log"
    
    alert_id = Column(Integer, primary_key=True, index=True)
    asset_external_id = Column(String, index=True, nullable=False)
    
    # Alert Classification
    channel = Column(String, nullable=False)  # EMAIL, TEAMS, SLACK
    severity = Column(String, nullable=False)  # LOW, MEDIUM, HIGH
    
    # Deduplication
    payload_hash = Column(String, index=True, nullable=False)  # SHA256 of alert content
    
    # Audit
    sent_at = Column(DateTime, default=datetime.utcnow, index=True)
    payload_json = Column(Text, nullable=True)  # Full alert payload for debugging
