from sqlalchemy.orm import Session
from app.models.registry import Asset

class AssetService:
    @staticmethod
    def get_by_external_id(db: Session, external_id: str) -> Asset:
        return db.query(Asset).filter(Asset.external_id == external_id).first()
    
    @staticmethod
    def get_or_create(db: Session, external_id: str, name: str, asset_type: str, domain: str = None) -> Asset:
        # Check first
        asset = AssetService.get_by_external_id(db, external_id)
        if not asset:
            # For Day 1 we allowed auto-creation. For Registry Mode strictly, we might block.
            # But the prompt says "Reject or flag events if the asset is not registered" for Ingestion.
            # So this method might be used by Seeding scripts, but Ingestion should use 'get_by_external_id'.
            asset = Asset(external_id=external_id, name=name, type=asset_type, domain=domain)
            db.add(asset)
            db.commit()
            db.refresh(asset)
        return asset
