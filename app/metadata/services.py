"""
Metadata Service

Provides CRUD operations and time-travel queries for the Metadata Registry.

CRITICAL: This is the ONLY way to access SLA policies and alert configurations.
"""
from typing import Optional, List
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_
from app.metadata.models import Asset, SLAVersion, AlertPolicy, EscalationRule

class MetadataService:
    """
    Service layer for metadata operations.
    
    Enforces business rules:
    - Only one active SLA version per asset at any time
    - Time-travel queries for historical SLA evaluation
    - Policy resolution based on criticality + risk_level
    """
    
    def __init__(self, db: Session):
        self.db = db
    
    # ==================== ASSET OPERATIONS ====================
    
    def get_asset(self, asset_external_id: str) -> Optional[Asset]:
        """Retrieve asset by external ID."""
        return self.db.query(Asset).filter(
            Asset.asset_external_id == asset_external_id
        ).first()
    
    def register_asset(
        self,
        asset_external_id: str,
        asset_type: str,
        asset_name: str,
        criticality: str = "MEDIUM",
        owner_team: Optional[str] = None
    ) -> Asset:
        """Register a new asset in the metadata registry."""
        asset = Asset(
            asset_external_id=asset_external_id,
            asset_type=asset_type,
            asset_name=asset_name,
            criticality=criticality,
            owner_team=owner_team,
            is_active=True
        )
        self.db.add(asset)
        self.db.commit()
        self.db.refresh(asset)
        return asset
    
    # ==================== SLA VERSION OPERATIONS ====================
    
    def get_active_sla(
        self,
        asset_id: int,
        as_of_time: Optional[datetime] = None
    ) -> Optional[SLAVersion]:
        """
        Time-travel query: Get the SLA policy active at a specific time.
        
        This is CRITICAL for replay/backfill scenarios:
        - If as_of_time is None, returns currently active SLA
        - Otherwise, returns the SLA that was active at that historical time
        
        This ensures idempotent evaluation regardless of when we run.
        """
        if as_of_time is None:
            as_of_time = datetime.utcnow()
        
        return self.db.query(SLAVersion).filter(
            and_(
                SLAVersion.asset_id == asset_id,
                SLAVersion.effective_from <= as_of_time,
                or_(
                    SLAVersion.effective_to.is_(None),
                    SLAVersion.effective_to > as_of_time
                )
            )
        ).first()
    
    def create_sla_version(
        self,
        asset_id: int,
        expected_frequency_minutes: int,
        max_delay_minutes: int,
        effective_from: datetime,
        created_by: Optional[str] = None
    ) -> SLAVersion:
        """
        Create a new SLA version.
        
        Automatically closes any existing active SLA for this asset.
        """
        # Close existing active SLA
        existing = self.db.query(SLAVersion).filter(
            and_(
                SLAVersion.asset_id == asset_id,
                SLAVersion.effective_to.is_(None)
            )
        ).first()
        
        if existing:
            existing.effective_to = effective_from
            self.db.add(existing)
        
        # Create new version
        sla = SLAVersion(
            asset_id=asset_id,
            expected_frequency_minutes=expected_frequency_minutes,
            max_delay_minutes=max_delay_minutes,
            effective_from=effective_from,
            created_by=created_by
        )
        self.db.add(sla)
        self.db.commit()
        self.db.refresh(sla)
        return sla
    
    # ==================== ALERT POLICY OPERATIONS ====================
    
    def get_alert_policy(
        self,
        criticality: str,
        risk_level: str
    ) -> Optional[AlertPolicy]:
        """
        Resolve alert policy based on criticality and risk level.
        
        Returns None if no matching policy exists (no alert should be sent).
        """
        return self.db.query(AlertPolicy).filter(
            and_(
                AlertPolicy.criticality == criticality,
                AlertPolicy.risk_level == risk_level
            )
        ).first()
    
    def create_alert_policy(
        self,
        criticality: str,
        risk_level: str,
        notify: bool = True,
        suppression_minutes: int = 60,
        dedup_key: Optional[str] = None
    ) -> AlertPolicy:
        """Create a new alert policy."""
        policy = AlertPolicy(
            criticality=criticality,
            risk_level=risk_level,
            notify=notify,
            suppression_minutes=suppression_minutes,
            dedup_key=dedup_key
        )
        self.db.add(policy)
        self.db.commit()
        self.db.refresh(policy)
        return policy
    
    # ==================== ESCALATION RULE OPERATIONS ====================
    
    def get_escalation_rules(self, criticality: str) -> List[EscalationRule]:
        """Get all escalation rules for a given criticality level."""
        return self.db.query(EscalationRule).filter(
            EscalationRule.criticality == criticality
        ).order_by(EscalationRule.escalation_delay_minutes).all()
    
    def create_escalation_rule(
        self,
        criticality: str,
        channel_type: str,
        target: str,
        escalation_delay_minutes: int = 0
    ) -> EscalationRule:
        """Create a new escalation rule."""
        rule = EscalationRule(
            criticality=criticality,
            channel_type=channel_type,
            target=target,
            escalation_delay_minutes=escalation_delay_minutes
        )
        self.db.add(rule)
        self.db.commit()
        self.db.refresh(rule)
        return rule
