from pydantic import BaseModel, Field, constr
from typing import Optional, Dict, Any, List
from datetime import datetime
from app.schemas.enums import EventType, EventStatus, AssetType

# Constrained types
ExternalId = constr(min_length=1, max_length=256)
VersionStr = constr(pattern=r"^\d+\.\d+\.\d+$")

class ObservedUpstream(BaseModel):
    asset_external_id: ExternalId
    asset_name: str
    source_system: str

class EventIngest(BaseModel):
    schema_version: VersionStr = "1.1.0"
    event_id: str
    asset_external_id: ExternalId
    asset_name: str
    asset_type: AssetType
    event_type: EventType
    status: EventStatus
    source_system: str
    event_time: datetime
    observed_upstreams: Optional[List[ObservedUpstream]] = None
    metadata: Optional[Dict[str, Any]] = None

class CloudIngest(BaseModel):
    """
    Zero-Touch Ingestion Payload.
    """
    run_id: str
    source_type: str  # ADF, DATABRICKS
    platform_name: str # e.g. "prod_adf" or "rg/factory"
