"""
RCA Findings Model

Stores deterministic root cause analysis results from the Rule Engine.
This is the output of Stage 1 RCA (no LLM involved).
"""
from sqlalchemy import Column, String, Integer, DateTime, Float, Text
from app.db.base import Base
from datetime import datetime

class RCAFinding(Base):
    """
    Immutable record of rule-based root cause analysis.
    
    CRITICAL: This is populated by deterministic logic only.
    LLM enrichment happens separately and does not modify these findings.
    """
    __tablename__ = "rca_findings"
    
    finding_id = Column(Integer, primary_key=True, index=True)
    asset_external_id = Column(String, index=True, nullable=False)
    
    # Root Cause Classification
    root_cause_type = Column(String, nullable=False)  # MISSING_UPSTREAM, SLA_BREACH, DEPENDENCY_DELAY
    confidence = Column(Float, default=1.0)  # Rule-based = 1.0, heuristic = lower
    
    # Evidence
    evidence_json = Column(Text, nullable=True)  # JSON blob of supporting data
    
    # Timestamps
    detected_at = Column(DateTime, default=datetime.utcnow)
    event_time = Column(DateTime, nullable=True)  # When the failure actually occurred
