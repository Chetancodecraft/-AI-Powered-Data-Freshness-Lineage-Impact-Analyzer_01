"""
Email Alert Adapter

Sends alerts via SMTP.
"""
import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from app.alerting.adapters.base import AlertAdapter, AlertPayload

logger = logging.getLogger("email_adapter")

class EmailAdapter(AlertAdapter):
    """
    Email channel adapter.
    
    Sends alerts via SMTP with HTML formatting.
    """
    
    def __init__(
        self,
        smtp_host: str = "localhost",
        smtp_port: int = 587,
        smtp_user: str = None,
        smtp_password: str = None,
        from_address: str = "alerts@dataplatform.com"
    ):
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.smtp_user = smtp_user
        self.smtp_password = smtp_password
        self.from_address = from_address
    
    def send(self, payload: AlertPayload) -> bool:
        """Send alert via email."""
        # For demo purposes, we'll just log
        # In production, implement actual SMTP sending
        logger.info(f"[EMAIL] Would send alert for {payload.incident_id}")
        logger.info(f"  To: {payload.asset_external_id}@company.com")
        logger.info(f"  Subject: {payload.title}")
        return True
    
    def get_channel_name(self) -> str:
        return "EMAIL"
    
    def _build_html_body(self, payload: AlertPayload) -> str:
        """Build HTML email body."""
        return f"""
        <html>
        <body>
            <h2>{payload.title}</h2>
            <p><strong>Incident ID:</strong> {payload.incident_id}</p>
            <p><strong>Asset:</strong> {payload.asset_name}</p>
            <p><strong>Severity:</strong> {payload.severity}</p>
            <p><strong>Time:</strong> {payload.timestamp}</p>
            <hr>
            <p>{payload.summary}</p>
            <h3>Remediation Steps:</h3>
            <ul>
                {''.join(f'<li>{step}</li>' for step in payload.remediation_steps)}
            </ul>
        </body>
        </html>
        """
