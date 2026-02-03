"""
Metadata Registry Models

This module defines the core metadata models that drive the Control Plane.
All SLA policies, alert routing, and escalation rules are stored here.

CRITICAL: If it's not in metadata, it must not exist in code.
"""
from sqlalchemy import Column, String, Integer, ForeignKey, DateTime, Boolean, Text, Float
from sqlalchemy.orm import relationship
from app.db.base import Base
from app.models.base_mixin import TimestampMixin
from datetime import datetime
import enum

class Criticality(str, enum.Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"

class AssetType(str, enum.Enum):
    PIPELINE = "PIPELINE"
    DATASET = "DATASET"
    DASHBOARD = "DASHBOARD"
    TABLE = "TABLE"

class Asset(Base, TimestampMixin):
    """
    Canonical registry of all monitored entities.
    This is the single source of truth for asset metadata.
    """
    __tablename__ = "metadata_assets"
    
    asset_id = Column(Integer, primary_key=True, index=True)
    asset_external_id = Column(String, unique=True, index=True, nullable=False)
    asset_type = Column(String, nullable=False)  # PIPELINE, DATASET, DASHBOARD
    asset_name = Column(String, nullable=False)
    criticality = Column(String, default="MEDIUM")  # LOW, MEDIUM, HIGH
    owner_team = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)
    
    # Relationships
    sla_versions = relationship("SLAVersion", back_populates="asset")

class SLAVersion(Base, TimestampMixin):
    """
    Versioned, auditable SLA policies.
    
    CRITICAL DESIGN:
    - Supports time-travel queries for backfill/replay scenarios
    - effective_from/effective_to enable historical SLA evaluation
    - No hardcoded thresholds anywhere in code
    """
    __tablename__ = "metadata_sla_versions"
    
    sla_id = Column(Integer, primary_key=True, index=True)
    asset_id = Column(Integer, ForeignKey("metadata_assets.asset_id"), nullable=False)
    
    # SLA Policy
    expected_frequency_minutes = Column(Integer, nullable=False)  # How often should this run?
    max_delay_minutes = Column(Integer, nullable=False)  # Grace period before breach
    
    # Versioning
    effective_from = Column(DateTime, nullable=False)
    effective_to = Column(DateTime, nullable=True)  # NULL = currently active
    
    # Audit
    created_by = Column(String, nullable=True)
    
    # Relationships
    asset = relationship("Asset", back_populates="sla_versions")

class AlertPolicy(Base, TimestampMixin):
    """
    Declarative alert routing rules.
    
    NO HARDCODED LOGIC:
    - Determines which criticality + risk_level combinations trigger alerts
    - Enforces suppression windows to prevent alert storms
    - Provides deduplication keys
    """
    __tablename__ = "metadata_alert_policies"
    
    policy_id = Column(Integer, primary_key=True, index=True)
    criticality = Column(String, nullable=False)  # LOW, MEDIUM, HIGH
    risk_level = Column(String, nullable=False)  # LOW, MEDIUM, HIGH
    
    notify = Column(Boolean, default=True)  # Should we send alerts?
    suppression_minutes = Column(Integer, default=60)  # Cooldown period
    dedup_key = Column(String, nullable=True)  # For deduplication logic

class EscalationRule(Base, TimestampMixin):
    """
    Channel-specific escalation configuration.
    
    Defines which channels to use for which criticality levels.
    Supports delayed escalation (e.g., email immediately, Teams after 15min).
    """
    __tablename__ = "metadata_escalation_rules"
    
    rule_id = Column(Integer, primary_key=True, index=True)
    criticality = Column(String, nullable=False)  # LOW, MEDIUM, HIGH
    channel_type = Column(String, nullable=False)  # EMAIL, TEAMS, SLACK
    target = Column(String, nullable=False)  # Email address, webhook URL, etc.
    escalation_delay_minutes = Column(Integer, default=0)  # 0 = immediate
