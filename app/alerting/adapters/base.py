"""
Alert Adapter Base Class

Defines the interface for all alert channel implementations.
"""
from abc import ABC, abstractmethod
from typing import Dict, Any
from dataclasses import dataclass

@dataclass
class AlertPayload:
    """
    Standardized alert payload structure.
    All adapters receive this format.
    """
    asset_external_id: str
    asset_name: str
    severity: str
    title: str
    summary: str
    evidence: Dict[str, Any]
    remediation_steps: list
    incident_id: str
    timestamp: str

class AlertAdapter(ABC):
    """
    Base class for all alert channel adapters.
    
    CRITICAL: Adapters are pluggable and isolated.
    Failures in one adapter do not affect others.
    """
    
    @abstractmethod
    def send(self, payload: AlertPayload) -> bool:
        """
        Send alert via this channel.
        
        Returns:
            True if sent successfully, False otherwise
        """
        pass
    
    @abstractmethod
    def get_channel_name(self) -> str:
        """Return the channel identifier (EMAIL, TEAMS, SLACK)."""
        pass
