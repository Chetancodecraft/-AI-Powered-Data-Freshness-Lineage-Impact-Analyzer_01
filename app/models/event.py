from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from app.db.base import Base
from app.models.base_mixin import TimestampMixin
import datetime

class PlatformEvent(Base, TimestampMixin):
    __tablename__ = "platform_events"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(String, unique=True, index=True, nullable=False) # UUID from source
    
    # We link to internal asset ID, but also store the external ID for audit/re-linking
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=True) 
    asset_external_id = Column(String, index=True, nullable=False)
    
    event_type = Column(String, nullable=False) 
    source_system = Column(String, nullable=False) 
    
    event_time = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)
    status = Column(String, nullable=False)
    
    schema_version = Column(String, default="1.0.0")
    
    metadata_json = Column(Text, nullable=True)
    
    # Store observed lineage as raw JSON for async processing
    observed_upstreams_json = Column(Text, nullable=True)
