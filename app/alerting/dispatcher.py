"""
Alert Dispatcher

Fully decoupled alerting orchestration layer.

CRITICAL RESPONSIBILITIES:
- Read evaluation results (NEVER compute them)
- Query alert policies from metadata
- Deduplicate alerts
- Enforce suppression windows
- Fan-out to channel adapters

NO SLA LOGIC. NO RCA LOGIC. PURE ROUTING.
"""
import json
import hashlib
import logging
from typing import List, Dict, Any
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.models.day2 import SLAEvaluation, ImpactResult
from app.models.rca_findings import RCAFinding
from app.models.alert_audit import AlertAuditLog
from app.metadata.services import MetadataService
from app.alerting.adapters import AlertAdapter, AlertPayload, TeamsAdapter, EmailAdapter

logger = logging.getLogger("alert_dispatcher")

class AlertDispatcher:
    """
    Decoupled alert orchestration.
    
    Reads from:
    - sla_evaluations
    - impact_results
    - rca_findings
    - alert_policies (metadata)
    - escalation_rules (metadata)
    
    Writes to:
    - alert_audit_log
    
    NEVER modifies source tables.
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.metadata_service = MetadataService(db)
        
        # Initialize channel adapters
        self.adapters: Dict[str, AlertAdapter] = {
            "TEAMS": TeamsAdapter(),
            "EMAIL": EmailAdapter()
        }
    
    def dispatch_alerts(self, evaluation_id: str) -> List[str]:
        """
        Main entry point: dispatch alerts for a given SLA evaluation.
        
        Returns list of alert IDs that were sent.
        """
        # 1. Load evaluation
        evaluation = self.db.query(SLAEvaluation).filter(
            SLAEvaluation.evaluation_id == evaluation_id
        ).first()
        
        if not evaluation:
            logger.warning(f"Evaluation {evaluation_id} not found")
            return []
        
        # 2. Get asset metadata
        asset = self.metadata_service.get_asset(evaluation.asset_external_id)
        if not asset:
            logger.warning(f"Asset {evaluation.asset_external_id} not in metadata registry")
            return []
        
        # 3. Query alert policy
        policy = self.metadata_service.get_alert_policy(
            criticality=asset.criticality,
            risk_level=evaluation.risk_level
        )
        
        if not policy or not policy.notify:
            logger.info(f"No alert policy or notify=false for {asset.criticality}/{evaluation.risk_level}")
            return []
        
        # 4. Check suppression window
        if self._is_suppressed(evaluation.asset_external_id, policy.suppression_minutes):
            logger.info(f"Alert suppressed for {evaluation.asset_external_id}")
            return []
        
        # 5. Build alert payload
        payload = self._build_payload(evaluation, asset)
        
        # 6. Check deduplication
        payload_hash = self._compute_hash(payload)
        if self._is_duplicate(payload_hash, policy.suppression_minutes):
            logger.info(f"Duplicate alert detected (hash: {payload_hash[:8]}...)")
            return []
        
        # 7. Get escalation rules
        escalation_rules = self.metadata_service.get_escalation_rules(asset.criticality)
        
        # 8. Fan-out to channels
        alert_ids = []
        for rule in escalation_rules:
            if rule.channel_type in self.adapters:
                adapter = self.adapters[rule.channel_type]
                
                try:
                    success = adapter.send(payload)
                    
                    if success:
                        # Record in audit log
                        audit = AlertAuditLog(
                            asset_external_id=evaluation.asset_external_id,
                            channel=adapter.get_channel_name(),
                            severity=asset.criticality,
                            payload_hash=payload_hash,
                            sent_at=datetime.utcnow(),
                            payload_json=json.dumps(payload.__dict__)
                        )
                        self.db.add(audit)
                        self.db.commit()
                        self.db.refresh(audit)
                        
                        alert_ids.append(str(audit.alert_id))
                        logger.info(f"Alert {audit.alert_id} sent via {adapter.get_channel_name()}")
                    
                except Exception as e:
                    logger.error(f"Failed to send via {rule.channel_type}: {str(e)}")
                    # Continue to next channel (isolation)
        
        return alert_ids
    
    def _is_suppressed(self, asset_external_id: str, suppression_minutes: int) -> bool:
        """Check if alerts for this asset are currently suppressed."""
        cutoff_time = datetime.utcnow() - timedelta(minutes=suppression_minutes)
        
        recent_alert = self.db.query(AlertAuditLog).filter(
            and_(
                AlertAuditLog.asset_external_id == asset_external_id,
                AlertAuditLog.sent_at >= cutoff_time
            )
        ).first()
        
        return recent_alert is not None
    
    def _is_duplicate(self, payload_hash: str, lookback_minutes: int) -> bool:
        """Check if identical alert was recently sent."""
        cutoff_time = datetime.utcnow() - timedelta(minutes=lookback_minutes)
        
        duplicate = self.db.query(AlertAuditLog).filter(
            and_(
                AlertAuditLog.payload_hash == payload_hash,
                AlertAuditLog.sent_at >= cutoff_time
            )
        ).first()
        
        return duplicate is not None
    
    def _build_payload(self, evaluation: SLAEvaluation, asset) -> AlertPayload:
        """Build standardized alert payload."""
        # Load RCA findings
        findings = self.db.query(RCAFinding).filter(
            RCAFinding.asset_external_id == evaluation.asset_external_id
        ).order_by(RCAFinding.detected_at.desc()).limit(3).all()
        
        # Load impact results
        impacts = self.db.query(ImpactResult).filter(
            ImpactResult.evaluation_id == evaluation.evaluation_id
        ).all()
        
        # Build evidence
        evidence = {
            "risk_level": evaluation.risk_level,
            "sla_breached": evaluation.sla_breached,
            "delay_minutes": evaluation.delay_minutes,
            "impacted_assets": [i.impacted_asset_external_id for i in impacts],
            "root_causes": [f.root_cause_type for f in findings]
        }
        
        # Build remediation steps
        remediation_steps = []
        for finding in findings:
            if finding.root_cause_type == "MISSING_UPSTREAM":
                remediation_steps.append("Check upstream pipeline status and dependencies")
            elif finding.root_cause_type == "SLA_BREACH":
                remediation_steps.append("Review pipeline performance and resource allocation")
            elif finding.root_cause_type == "DEPENDENCY_DELAY":
                remediation_steps.append("Investigate upstream delay propagation")
        
        if not remediation_steps:
            remediation_steps = ["Investigate pipeline logs and execution history"]
        
        return AlertPayload(
            asset_external_id=evaluation.asset_external_id,
            asset_name=asset.asset_name,
            severity=asset.criticality,
            title=f"SLA Breach: {asset.asset_name}",
            summary=f"Asset {asset.asset_name} has breached its SLA with risk level {evaluation.risk_level}",
            evidence=evidence,
            remediation_steps=remediation_steps,
            incident_id=evaluation.evaluation_id,
            timestamp=datetime.utcnow().isoformat()
        )
    
    def _compute_hash(self, payload: AlertPayload) -> str:
        """Compute SHA256 hash of alert payload for deduplication."""
        # Hash key fields only (not timestamp)
        hash_input = f"{payload.asset_external_id}:{payload.severity}:{payload.title}"
        return hashlib.sha256(hash_input.encode()).hexdigest()
