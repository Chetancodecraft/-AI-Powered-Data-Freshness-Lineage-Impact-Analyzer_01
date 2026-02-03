from sqlalchemy import Column, String, Integer, ForeignKey, DateTime, Float, Text, Enum as SQLEnum
from app.db.base import Base
from app.models.base_mixin import TimestampMixin
from datetime import datetime
import uuid

class RootCauseAnalysis(Base, TimestampMixin):
    __tablename__ = "root_cause_analysis"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    asset_external_id = Column(String, index=True, nullable=False)
    
    evaluation_id = Column(String, index=True, nullable=True)
    
    detected_cause = Column(String, nullable=False) 
    failure_type = Column(String, nullable=False, default="Operational") # Schema, ACL, Infra
    
    confidence_score = Column(Float, default=1.0)
    supporting_facts_json = Column(Text, nullable=True)
    suggested_fix_json = Column(Text, nullable=True) # Remediation Stub
    
    generated_at = Column(DateTime, default=datetime.utcnow)

class Alert(Base, TimestampMixin):
    __tablename__ = "alerts"
    
    alert_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    
    severity = Column(String, nullable=False) 
    status = Column(String, default="OPEN") 
    
    root_asset_external_id = Column(String, index=True, nullable=False)
    failure_type = Column(String, nullable=True) # Data Quality, Schema, Infra, Security
    
    # Enriched Registry Context
    domain = Column(String, index=True, nullable=True)
    team_name = Column(String, index=True, nullable=True)
    
    # Impact Context
    impacted_assets_json = Column(Text, nullable=True) 
    impacted_domains_json = Column(Text, nullable=True)
    powerbi_reports_json = Column(Text, nullable=True) # New: Impacted downstream dashboards
    
    rca_summary = Column(Text, nullable=True)
    suggested_fix_json = Column(Text, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
