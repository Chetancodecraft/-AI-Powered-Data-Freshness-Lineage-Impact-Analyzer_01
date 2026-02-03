from app.models.alerting import Alert
import json
import logging

logger = logging.getLogger("alert_dispatcher")
logger.setLevel(logging.INFO)
handler = logging.StreamHandler()
handler.setFormatter(logging.Formatter('%(message)s'))
logger.addHandler(handler)

class AlertDispatcher:
    """
    Produces final machine-readable JSON payload for downstream consumption (Power BI / Auto-Healing).
    """
    
    @staticmethod
    def dispatch(alert: Alert):
        payload = {
            "incident_id": alert.alert_id,
            "failure_type": alert.failure_type or "Operational",
            "severity": alert.severity,
            "rca_summary": alert.rca_summary,
            "root_cause_asset": {
                "id": alert.root_asset_external_id,
                "domain": alert.domain,
                "owner": alert.team_name
            },
            "impact_analysis": {
                "impacted_domains": json.loads(alert.impacted_domains_json) if alert.impacted_domains_json else [],
                "impacted_assets_count": len(json.loads(alert.impacted_assets_json)) if alert.impacted_assets_json else 0,
                "powerbi_reports": json.loads(alert.powerbi_reports_json) if alert.powerbi_reports_json else []
            },
            "suggested_fixes": [json.loads(alert.suggested_fix_json)] if alert.suggested_fix_json else []
        }
        
        # Machine-readable JSON output
        logger.info(json.dumps(payload, indent=2))
