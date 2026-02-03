"""Alerting adapters package."""
from app.alerting.adapters.base import AlertAdapter, AlertPayload
from app.alerting.adapters.teams_adapter import TeamsAdapter
from app.alerting.adapters.email_adapter import EmailAdapter

__all__ = ["AlertAdapter", "AlertPayload", "TeamsAdapter", "EmailAdapter"]
