from sqlalchemy import Column, String, Float, DateTime, JSON, ForeignKey, Integer
from app.db.base import Base
from datetime import datetime
import uuid

class Incident(Base):
    __tablename__ = "platform_incidents"

    id = Column(String, primary_key=True, default=lambda: f"inc_{datetime.utcnow().strftime('%Y%m%d_%H%M')}")
    root_activity = Column(String, nullable=False) # e.g., adf-pipeline:net_sales_etl
    failure_type = Column(String) # e.g., SchemaDrift, AuthError
    rca_summary = Column(String)
    freshness_risk_score = Column(Float) # 0.0 - 1.0
    impact_json = Column(JSON) # Stores domain, subdomain, end_tables, etc.
    suggested_fixes_json = Column(JSON)
    evidence_json = Column(JSON)
    links_json = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)

class FreshnessMetric(Base):
    __tablename__ = "platform_freshness"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    asset_external_id = Column(String, nullable=False)
    target_table = Column(String)
    last_update_time = Column(DateTime)
    expected_freshness_hours = Column(Integer)
    current_delay_minutes = Column(Integer)
    risk_score = Column(Float)
    recorded_at = Column(DateTime, default=datetime.utcnow)

class BIUsageMetric(Base):
    __tablename__ = "platform_bi_usage"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    report_name = Column(String, nullable=False)
    workspace_name = Column(String)
    user_count_last_30d = Column(Integer)
    criticallity_score = Column(Float) # Derived from usage + owner
    impacted_on_failure = Column(Integer, default=0) # 1 if affected by current incidents
    recorded_at = Column(DateTime, default=datetime.utcnow)
