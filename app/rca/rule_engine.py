"""
Rule-Based RCA Engine (Stage 1)

Deterministic root cause analysis with ZERO LLM usage.
This is the mandatory first stage that always runs.

CRITICAL RULES:
- 100% reproducible (same inputs → same outputs)
- No external API calls
- No probabilistic logic
- Outputs to rca_findings table
"""
import json
from typing import List, Optional
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.models.event import PlatformEvent
from app.models.rca_findings import RCAFinding
from app.models.registry import Asset, AuthoritativeLineage
from app.metadata.services import MetadataService
from app.schemas.enums import EventStatus

class RuleEngine:
    """
    Stage 1: Deterministic Root Cause Analysis
    
    Implements three core detection rules:
    1. Missing Upstream Event
    2. SLA Breach Detection
    3. Dependency Delay Propagation
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.metadata_service = MetadataService(db)
    
    def analyze(self, asset_external_id: str, event_time: datetime) -> List[RCAFinding]:
        """
        Run all detection rules for a given asset failure.
        
        Returns list of findings (may be empty if no root cause detected).
        """
        findings = []
        
        # Rule 1: Check for missing upstream dependencies
        upstream_finding = self._check_missing_upstream(asset_external_id, event_time)
        if upstream_finding:
            findings.append(upstream_finding)
        
        # Rule 2: Check for SLA breach
        sla_finding = self._check_sla_breach(asset_external_id, event_time)
        if sla_finding:
            findings.append(sla_finding)
        
        # Rule 3: Check for dependency delay propagation
        delay_finding = self._check_dependency_delay(asset_external_id, event_time)
        if delay_finding:
            findings.append(delay_finding)
        
        # Persist findings
        for finding in findings:
            self.db.add(finding)
        self.db.commit()
        
        return findings
    
    def _check_missing_upstream(
        self,
        asset_external_id: str,
        event_time: datetime
    ) -> Optional[RCAFinding]:
        """
        Rule 1: Missing Upstream Event
        
        Checks if expected parent pipeline completed before this asset ran.
        Uses lineage graph to identify upstream dependencies.
        """
        # Get asset
        asset = self.db.query(Asset).filter(
            Asset.external_id == asset_external_id
        ).first()
        
        if not asset:
            return None
        
        # Find upstream dependencies
        upstream_edges = self.db.query(AuthoritativeLineage).filter(
            AuthoritativeLineage.downstream_asset_id == asset.id
        ).all()
        
        if not upstream_edges:
            return None  # No upstream dependencies
        
        # Check if upstream assets completed in expected window
        lookback_window = event_time - timedelta(hours=24)
        
        for edge in upstream_edges:
            upstream_asset = self.db.query(Asset).filter(
                Asset.id == edge.upstream_asset_id
            ).first()
            
            if not upstream_asset:
                continue
            
            # Check for recent successful completion
            recent_success = self.db.query(PlatformEvent).filter(
                PlatformEvent.asset_id == upstream_asset.id,
                PlatformEvent.status == EventStatus.SUCCESS,
                PlatformEvent.event_time >= lookback_window,
                PlatformEvent.event_time <= event_time
            ).first()
            
            if not recent_success:
                # Missing upstream event detected
                evidence = {
                    "upstream_asset": upstream_asset.external_id,
                    "expected_window_start": lookback_window.isoformat(),
                    "expected_window_end": event_time.isoformat(),
                    "actual_events_found": 0
                }
                
                return RCAFinding(
                    asset_external_id=asset_external_id,
                    root_cause_type="MISSING_UPSTREAM",
                    confidence=1.0,
                    evidence_json=json.dumps(evidence),
                    detected_at=datetime.utcnow(),
                    event_time=event_time
                )
        
        return None
    
    def _check_sla_breach(
        self,
        asset_external_id: str,
        event_time: datetime
    ) -> Optional[RCAFinding]:
        """
        Rule 2: SLA Breach Detection
        
        Compares actual completion time vs. expected SLA from metadata.
        Uses time-travel query to get historically accurate SLA policy.
        """
        # Get asset
        asset = self.db.query(Asset).filter(
            Asset.external_id == asset_external_id
        ).first()
        
        if not asset:
            return None
        
        # Get SLA policy active at event_time (time-travel query)
        sla = self.metadata_service.get_active_sla(asset.id, as_of_time=event_time)
        
        if not sla:
            return None  # No SLA defined
        
        # Find last successful completion
        last_success = self.db.query(PlatformEvent).filter(
            PlatformEvent.asset_id == asset.id,
            PlatformEvent.status == EventStatus.SUCCESS,
            PlatformEvent.event_time < event_time
        ).order_by(desc(PlatformEvent.event_time)).first()
        
        if not last_success:
            return None  # No baseline to compare
        
        # Calculate delay
        expected_next_run = last_success.event_time + timedelta(
            minutes=sla.expected_frequency_minutes
        )
        max_allowed_time = expected_next_run + timedelta(
            minutes=sla.max_delay_minutes
        )
        
        if event_time > max_allowed_time:
            # SLA breach detected
            delay_minutes = (event_time - expected_next_run).total_seconds() / 60
            
            evidence = {
                "last_success_time": last_success.event_time.isoformat(),
                "expected_next_run": expected_next_run.isoformat(),
                "max_allowed_time": max_allowed_time.isoformat(),
                "actual_time": event_time.isoformat(),
                "delay_minutes": delay_minutes,
                "sla_frequency_minutes": sla.expected_frequency_minutes,
                "sla_max_delay_minutes": sla.max_delay_minutes
            }
            
            return RCAFinding(
                asset_external_id=asset_external_id,
                root_cause_type="SLA_BREACH",
                confidence=1.0,
                evidence_json=json.dumps(evidence),
                detected_at=datetime.utcnow(),
                event_time=event_time
            )
        
        return None
    
    def _check_dependency_delay(
        self,
        asset_external_id: str,
        event_time: datetime
    ) -> Optional[RCAFinding]:
        """
        Rule 3: Dependency Delay Propagation
        
        Checks if upstream dependencies completed late, causing cascading delay.
        """
        # Get asset
        asset = self.db.query(Asset).filter(
            Asset.external_id == asset_external_id
        ).first()
        
        if not asset:
            return None
        
        # Find upstream dependencies
        upstream_edges = self.db.query(AuthoritativeLineage).filter(
            AuthoritativeLineage.downstream_asset_id == asset.id
        ).all()
        
        if not upstream_edges:
            return None
        
        # Check if any upstream asset has recent SLA breach findings
        lookback_window = event_time - timedelta(hours=6)
        
        for edge in upstream_edges:
            upstream_asset = self.db.query(Asset).filter(
                Asset.id == edge.upstream_asset_id
            ).first()
            
            if not upstream_asset:
                continue
            
            # Check for recent SLA breach in upstream
            upstream_breach = self.db.query(RCAFinding).filter(
                RCAFinding.asset_external_id == upstream_asset.external_id,
                RCAFinding.root_cause_type == "SLA_BREACH",
                RCAFinding.event_time >= lookback_window,
                RCAFinding.event_time <= event_time
            ).first()
            
            if upstream_breach:
                # Dependency delay detected
                evidence = {
                    "upstream_asset": upstream_asset.external_id,
                    "upstream_breach_time": upstream_breach.event_time.isoformat(),
                    "propagation_delay_minutes": (
                        event_time - upstream_breach.event_time
                    ).total_seconds() / 60
                }
                
                return RCAFinding(
                    asset_external_id=asset_external_id,
                    root_cause_type="DEPENDENCY_DELAY",
                    confidence=0.9,  # Slightly lower since it's inferred
                    evidence_json=json.dumps(evidence),
                    detected_at=datetime.utcnow(),
                    event_time=event_time
                )
        
        return None
