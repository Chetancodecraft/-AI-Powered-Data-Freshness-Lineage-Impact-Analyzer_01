import json
import uuid
import logging
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import desc
from app.models.day2 import SLAEvaluation, ImpactResult
from app.models.alerting import RootCauseAnalysis
from app.models.registry import Asset
from app.models.event import PlatformEvent
from app.schemas.enums import EventStatus, EventType
from app.core.config import settings
from openai import OpenAI, AzureOpenAI
import requests
from app.models.incidents import Incident

from datetime import datetime
logger = logging.getLogger("rca_engine")

class RCAEngine:
    """
    AI-Powered RCA Engine.
    Analyzes Error Context & Generates Remediation Stubs.
    Uses Azure OpenAI or Standard OpenAI based on config.
    """
    def __init__(self, db: Session):
        self.db = db
        self.client = self._init_ai_client()

    def _init_ai_client(self):
        if settings.AZURE_OPENAI_ENDPOINT and "your-resource" not in settings.AZURE_OPENAI_ENDPOINT:
            return AzureOpenAI(
                api_key=settings.OPENAI_API_KEY,
                api_version=settings.AZURE_OPENAI_API_VERSION,
                azure_endpoint=settings.AZURE_OPENAI_ENDPOINT
            )
        else:
            return OpenAI(api_key=settings.OPENAI_API_KEY)

    def _get_latest_failure_context(self, asset_id: int) -> Optional[Dict[str, Any]]:
        """
        Fetches the latest failed run to understand WHY it failed.
        """
        event = (self.db.query(PlatformEvent)
            .filter(PlatformEvent.asset_id == asset_id)
            .filter(PlatformEvent.status == EventStatus.FAILED)
            .order_by(desc(PlatformEvent.event_time))
            .first())
        
        if event and event.metadata_json:
            return json.loads(event.metadata_json)
        return None

    def perform_rca(self, evaluation: SLAEvaluation) -> Dict:
        """
        Main entry point for production RCA and alerting.
        """
        # 1. Fetch Asset Metadata
        asset = self.db.query(Asset).filter(Asset.external_id == evaluation.asset_external_id).first()
        asset_name = asset.name if asset else "Unknown"
        
        # 2. Gather Context
        error_context = self._get_latest_failure_context(asset.id) if asset else None
        
        # 3. AI Analysis
        ai_recommendation = self._call_llm(asset, evaluation, error_context)
        
        # 4. Freshness Risk Score Calculation (Scale 0-1)
        # Higher score if breach is significant or critical asset
        delay_hours = (datetime.utcnow() - evaluation.expected_end_time).total_seconds() / 3600.0 if evaluation.expected_end_time else 0
        risk_score = min(1.0, (delay_hours / 12.0) + (0.3 if asset and asset.criticality == "P1" else 0))

        # 5. Build Production Incident JSON
        incident_id = f"inc_{datetime.utcnow().strftime('%Y%m%d_%H%M')}"
        
        # Fetch Real Impacted End Tables from Lineage Result
        impact_results = self.db.query(ImpactResult).filter(ImpactResult.evaluation_id == evaluation.evaluation_id).all()
        impacted_tables = [r.impacted_asset_external_id for r in impact_results]

        report = {
            "incident_id": incident_id,
            "root_activity": asset_name,
            "failure_type": ai_recommendation.get("failure_type", "Operational"),
            "rca_summary": ai_recommendation.get("summary", "Manual investigation required."),
            "evidence": [str(error_context).split("\n")[0]] if error_context else [],
            "freshness_risk_score": round(risk_score, 2),
            "impacted": {
                "domains": [asset.domain] if asset else ["General"],
                "subdomains": ["Accounts Payable"] if "finance" in (asset.domain or "").lower() else ["Data Core"],
                "end_tables": impacted_tables,
                "powerbi_reports": ["Finance_Executive_Dashboard"] if "finance" in (asset.domain or "").lower() else []
            },
            "suggested_fixes": [ai_recommendation.get("fix", {}).get("action", "Check Logs")],
            "links": {
                "lineage_graph": f"https://lineage.demo.internal/graph/{incident_id}",
                "pr_stub": "https://dev.azure.com/org/project/_git/repo/pullrequest/stub"
            }
        }

        # 6. Save to DB
        incident_record = Incident(
            id=incident_id,
            root_activity=asset_name,
            failure_type=report["failure_type"],
            rca_summary=report["rca_summary"],
            freshness_risk_score=report["freshness_risk_score"],
            impact_json=report["impacted"],
            suggested_fixes_json=report["suggested_fixes"],
            evidence_json=report["evidence"],
            links_json=report["links"]
        )
        self.db.add(incident_record)
        self.db.commit()

        # 7. Teams Alerting Condition
        schema_match = any(s in (asset_name or "").lower() for s in ["finance", "gold"])
        if schema_match and risk_score > 0.70:
            self.trigger_teams_notification(report)

        # 8. Final Console Output
        print(f"\n[REPORT_READY] Incident JSON Generated:\n{json.dumps(report, indent=2)}")
        
        return report

    def trigger_teams_notification(self, payload: Dict):
        """
        Sends an Adaptive Card to MS Teams via Webhook.
        """
        webhook_url = settings.TEAMS_WEBHOOK_URL
        if not webhook_url or "your-teams" in webhook_url:
            logger.warning("⚠️ TEAMS_WEBHOOK_URL not configured. Skipping alert.")
            return

        print(f"📣 Sending Teams Alert for Incident: {payload['incident_id']}")
        
        card = {
            "type": "message",
            "attachments": [{
                "contentType": "application/vnd.microsoft.card.adaptive",
                "content": {
                    "type": "AdaptiveCard",
                    "body": [
                        {"type": "TextBlock", "size": "Medium", "weight": "Bolder", "text": f"🚨 SLA Breach: {payload['root_activity']}"},
                        {"type": "FactSet", "facts": [
                            {"title": "Incident ID", "value": payload["incident_id"]},
                            {"title": "Failure Type", "value": payload["failure_type"]},
                            {"title": "Risk Score", "value": str(payload["freshness_risk_score"])}
                        ]},
                        {"type": "TextBlock", "text": payload["rca_summary"], "wrap": True},
                        {"type": "TextBlock", "weight": "Bolder", "text": "Impacted End Tables:"},
                        {"type": "TextBlock", "text": ", ".join(payload["impacted"]["end_tables"]) if payload["impacted"]["end_tables"] else "Unknown", "wrap": True}
                    ],
                    "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                    "version": "1.0"
                }
            }]
        }

        try:
            resp = requests.post(webhook_url, json=card, timeout=10)
            if resp.status_code == 200:
                print("✅ Teams Notification Sent Successfully.")
            else:
                logger.error(f"❌ Teams Webhook Error: {resp.status_code} - {resp.text}")
        except Exception as e:
            logger.error(f"❌ Failed to trigger Teams notification: {str(e)}")

    def _discover_deployments(self):
        """
        Lists available Azure OpenAI deployments for debugging.
        """
        if not settings.AZURE_OPENAI_ENDPOINT:
            return
        
        print("\n🤖 --- AZURE OPENAI DISCOVERY ---")
        try:
            # Azure OpenAI 'models' are deployments
            models = self.client.models.list()
            print("Available Deployments/Models:")
            for m in models.data:
                print(f" - {m.id}")
        except Exception as e:
            print(f"❌ Could not list deployments: {str(e)}")
        print("--- END DISCOVERY ---\n")

    def _call_llm(self, asset: Optional[Asset], evaluation: SLAEvaluation, error_context: Optional[Dict]) -> Dict:
        """
        Calls OpenAI/Azure OpenAI to analyze the failure.
        """
        # 1. Smart Risk Triage (Cost Optimization)
        asset_name = asset.name if asset else "Unknown"
        is_high_risk = any(k in asset_name.upper() for k in ["PROD", "FINANCE", "CRITICAL"])
        
        if not is_high_risk:
            print(f"💰 [COST-SAVER] Skipping AI for Low-Risk Pipeline: {asset_name}")
            return self._heuristic_rca(asset, error_context)

        # 2. If no real AI config, fallback to rule-based or mock
        if "your-resource" in str(settings.AZURE_OPENAI_ENDPOINT) and "sk-" not in str(settings.OPENAI_API_KEY):
            logger.warning("⚠️ No valid AI keys found. Using heuristic fallback.")
            return self._heuristic_rca(asset, error_context)

        try:
            model_name = settings.AZURE_OPENAI_DEPLOYMENT or settings.OPENAI_MODEL
            
            prompt = f"""
            Analyze a data pipeline failure and provide a Root Cause Analysis in JSON format.
            You must return a valid JSON object.
            
            Asset Name: {asset.name if asset else 'Unknown'}
            Domain: {asset.domain if asset else 'Unknown'}
            Criticality: {asset.criticality if asset else 'P2'}
            Risk Level: {evaluation.risk_level}
            
            Error Context from Logs:
            {json.dumps(error_context, indent=2) if error_context else 'No detailed logs available.'}
            
            Response Format (JSON):
            {{
                "cause": "SHORT_CODE",
                "failure_type": "Data Quality/Security/Infrastructure",
                "summary": "Detailed explanation.",
                "fix": {{ "action": "fixed_action", "details": "step by step" }},
                "confidence": 0.95
            }}
            """
            
            model_name = settings.AZURE_OPENAI_DEPLOYMENT or settings.OPENAI_MODEL
            print(f"🚀 Calling Azure OpenAI with deployment: {model_name}...")

            response = self.client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": "You are a data engineering assistant. Always respond in JSON format."},
                    {"role": "user", "content": prompt}
                ],
                response_format={ "type": "json_object" },
                timeout=30.0
            )
            print("✅ Azure OpenAI Response Received.")
            return json.loads(response.choices[0].message.content)
            
        except Exception as e:
            err_str = str(e)
            if "DeploymentNotFound" in err_str or "404" in err_str:
                print(f"\n❌ AI Deployment '{settings.AZURE_OPENAI_DEPLOYMENT}' NOT FOUND.")
                self._discover_deployments()
            else:
                logger.error(f"❌ LLM Call Failed: {err_str}")
            
            return self._heuristic_rca(asset, error_context)

    def _heuristic_rca(self, asset: Optional[Asset], error_context: Optional[Dict]) -> Dict:
        """Fallback heuristics when LLM is unavailable."""
        msg = str(error_context or "").lower()
        if "column" in msg or "schema" in msg:
            return {
                "cause": "SCHEMA_DRIFT",
                "failure_type": "Data Quality",
                "summary": "Detected a change in source schema affecting downstream.",
                "fix": {"action": "update_schema", "details": "Run ALTER TABLE migration."},
                "confidence": 0.9
            }
        return {
            "cause": "GENERIC_FAILURE",
            "failure_type": "Operational",
            "summary": "Pipeline failed without specific error signature.",
            "fix": {"action": "check_logs", "details": "Investigate cluster/ADF logs."},
            "confidence": 0.5
        }
