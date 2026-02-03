import json
import uuid
from typing import List, Optional, Set
from sqlalchemy.orm import Session
from app.models.day2 import SLAEvaluation, ImpactResult
from app.models.alerting import Alert, RootCauseAnalysis
from app.models.registry import Asset, Ownership

class AlertBuilder:
    def __init__(self, db: Session):
        self.db = db

    def build_alert(self, rca: RootCauseAnalysis, impact_list: List[ImpactResult]) -> Optional[Alert]:
        
        # 1. Deduplication
        existing_alert = self.db.query(Alert).filter(
            Alert.root_asset_external_id == rca.asset_external_id,
            Alert.status == "OPEN"
        ).first()
        
        if existing_alert:
            return None 
            
        # 2. Registry Context
        asset_info = self.db.query(Asset).filter(Asset.external_id == rca.asset_external_id).first()
        domain = asset_info.domain if asset_info else "Unknown"
        
        team = "Unknown"
        if asset_info:
            ownership = self.db.query(Ownership).filter(Ownership.asset_id == asset_info.id).first()
            if ownership:
                team = ownership.team_name

        # 3. Lineage Enrichment (Domains & Reports)
        impacted_external_ids = [i.impacted_asset_external_id for i in impact_list]
        
        impacted_domains: Set[str] = set()
        powerbi_reports: List[str] = []
        
        if impacted_external_ids:
            downstream_assets = self.db.query(Asset).filter(Asset.external_id.in_(impacted_external_ids)).all()
            for da in downstream_assets:
                if da.domain:
                    impacted_domains.add(da.domain)
                if da.type in ("DASHBOARD", "REPORT"):
                    powerbi_reports.append(da.name)

        # 4. Severity & Summary
        facts = json.loads(rca.supporting_facts_json) if rca.supporting_facts_json else {}
        
        # Severity
        severity = "MEDIUM"
        if asset_info and asset_info.criticality == "P0":
            severity = "CRITICAL"
        if len(impact_list) > 2:
            severity = "CRITICAL"
        if rca.failure_type == "Security":
            severity = "HIGH"

        # Summary (From RCA or Default)
        human_summary = facts.get("human_summary", f"Issues detected in {domain}.")
        
        alert = Alert(
            alert_id=str(uuid.uuid4()),
            severity=severity,
            status="OPEN",
            root_asset_external_id=rca.asset_external_id,
            failure_type=rca.failure_type,
            domain=domain,
            team_name=team,
            impacted_assets_json=json.dumps(impacted_names:=impacted_external_ids),
            impacted_domains_json=json.dumps(list(impacted_domains)),
            powerbi_reports_json=json.dumps(powerbi_reports),
            rca_summary=human_summary,
            suggested_fix_json=rca.suggested_fix_json
        )
        
        return alert
