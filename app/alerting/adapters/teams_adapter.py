"""
Microsoft Teams Alert Adapter

Sends alerts as Adaptive Cards to MS Teams via webhook.
"""
import logging
import requests
from typing import Dict, Any

from app.alerting.adapters.base import AlertAdapter, AlertPayload
from app.core.config import settings

logger = logging.getLogger("teams_adapter")

class TeamsAdapter(AlertAdapter):
    """
    MS Teams channel adapter.
    
    Sends alerts as Adaptive Cards with rich formatting.
    """
    
    def __init__(self, webhook_url: str = None):
        self.webhook_url = webhook_url or settings.TEAMS_WEBHOOK_URL
    
    def send(self, payload: AlertPayload) -> bool:
        """Send alert to Teams via webhook."""
        if not self.webhook_url or "your-teams" in self.webhook_url:
            logger.warning("Teams webhook not configured, skipping")
            return False
        
        card = self._build_adaptive_card(payload)
        
        try:
            response = requests.post(
                self.webhook_url,
                json=card,
                timeout=10
            )
            
            if response.status_code == 200:
                logger.info(f"Teams alert sent for {payload.incident_id}")
                return True
            else:
                logger.error(f"Teams webhook error: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"Failed to send Teams alert: {str(e)}")
            return False
    
    def get_channel_name(self) -> str:
        return "TEAMS"
    
    def _build_adaptive_card(self, payload: AlertPayload) -> Dict[str, Any]:
        """Build Teams Adaptive Card payload."""
        severity_emoji = {
            "LOW": "ℹ️",
            "MEDIUM": "⚠️",
            "HIGH": "🚨"
        }
        
        emoji = severity_emoji.get(payload.severity, "📢")
        
        return {
            "type": "message",
            "attachments": [{
                "contentType": "application/vnd.microsoft.card.adaptive",
                "content": {
                    "type": "AdaptiveCard",
                    "body": [
                        {
                            "type": "TextBlock",
                            "size": "Medium",
                            "weight": "Bolder",
                            "text": f"{emoji} {payload.title}"
                        },
                        {
                            "type": "FactSet",
                            "facts": [
                                {"title": "Incident ID", "value": payload.incident_id},
                                {"title": "Asset", "value": payload.asset_name},
                                {"title": "Severity", "value": payload.severity},
                                {"title": "Time", "value": payload.timestamp}
                            ]
                        },
                        {
                            "type": "TextBlock",
                            "text": payload.summary,
                            "wrap": True
                        },
                        {
                            "type": "TextBlock",
                            "weight": "Bolder",
                            "text": "Remediation Steps:"
                        },
                        {
                            "type": "TextBlock",
                            "text": "\n".join(f"• {step}" for step in payload.remediation_steps),
                            "wrap": True
                        }
                    ],
                    "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                    "version": "1.0"
                }
            }]
        }
