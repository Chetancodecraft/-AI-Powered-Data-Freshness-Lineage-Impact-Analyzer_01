from sqlalchemy import Column, String, Integer, ForeignKey, DateTime, Boolean, Text
from app.db.base import Base
from app.models.base_mixin import TimestampMixin
from sqlalchemy.orm import relationship
import datetime

class SLADefinition(Base, TimestampMixin):
    __tablename__ = "sla_definitions"
    
    id = Column(Integer, primary_key=True, index=True)
    sla_id = Column(String, unique=True, index=True) # Logical ID
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False)
    
    sla_type = Column(String, nullable=False) # FRESHNESS, VOLUME
    
    # New Fields for specific calculation
    frequency_minutes = Column(Integer, default=60) # Expected Cadence
    grace_period_minutes = Column(Integer, default=15) # Buffer
    
    # Backward compatibility (mapped to grace_period logic)
    expected_schedule = Column(String, nullable=True) 
    max_delay_seconds = Column(Integer, default=3600)  # Deprecated in favor of frequency + grace logic
    warning_delay_seconds = Column(Integer, default=1800)
    
    asset = relationship("app.models.registry.Asset")

class SLAEvaluation(Base):
    __tablename__ = "sla_evaluations"
    
    evaluation_id = Column(String, primary_key=True)
    asset_external_id = Column(String, index=True, nullable=False)
    
    evaluation_time = Column(DateTime, default=datetime.datetime.utcnow)
    last_success_time = Column(DateTime, nullable=True)
    
    delay_minutes = Column(Integer, nullable=True)
    risk_level = Column(String) # LOW, MEDIUM, HIGH
    sla_breached = Column(Boolean, default=False)
    
    status = Column(String, default="MISSED") # MISSED, LATE, RECOVERED
    actual_end_time = Column(DateTime, nullable=True)
    expected_end_time = Column(DateTime, nullable=True)
    
    calculation_metadata_json = Column(Text, nullable=True)

class ImpactResult(Base):
    __tablename__ = "impact_results"
    
    analysis_id = Column(String, primary_key=True)
    evaluation_id = Column(String, index=True)
    
    root_asset_external_id = Column(String, index=True, nullable=False)
    impacted_asset_external_id = Column(String, index=True, nullable=False)
    
    inherited_risk = Column(String) # MEDIUM, HIGH
    depth = Column(Integer, nullable=True)
    
    computed_at = Column(DateTime, default=datetime.datetime.utcnow)
