from sqlalchemy import Column, String, Integer, ForeignKey, Enum as SQLEnum, UniqueConstraint
from sqlalchemy.orm import relationship
from app.db.base import Base
from app.models.base_mixin import TimestampMixin
import enum

class Criticality(str, enum.Enum):
    P0 = "P0"
    P1 = "P1"
    P2 = "P2"

class Asset(Base, TimestampMixin):
    __tablename__ = "assets"

    id = Column(Integer, primary_key=True, index=True)
    # Identity Spine
    external_id = Column(String, unique=True, index=True, nullable=False) # ADF/Databricks ID
    
    name = Column(String, index=True, nullable=False)
    type = Column(String, index=True, nullable=False) # PIPELINE, DATASET
    
    # Metadata
    criticality = Column(String, default="P2") # Using String to allow flexibility or map to Enum
    domain = Column(String, index=True, nullable=True) # e.g., "Finance"
    
    description = Column(String, nullable=True)

class Ownership(Base, TimestampMixin):
    __tablename__ = "ownership"
    
    id = Column(Integer, primary_key=True, index=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, unique=True)
    
    team_name = Column(String, nullable=False)
    owner_email = Column(String, nullable=True)
    slack_channel = Column(String, nullable=True)
    
    asset = relationship("Asset", backref="ownership")

class AuthoritativeLineage(Base, TimestampMixin):
    __tablename__ = "authoritative_lineage"
    
    id = Column(Integer, primary_key=True, index=True)
    upstream_asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False)
    downstream_asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False)
    
    __table_args__ = (
        UniqueConstraint('upstream_asset_id', 'downstream_asset_id', name='uq_auth_lineage'),
    )
