import sys
import os

# Add project root to path
sys.path.append(os.getcwd())

from app.db.base import Base
from app.db.session import engine
from app.core.config import validate_config

def setup_db():
    print("🛠️ Initializing Database schema...")
    validate_config()
    
    # Import models to ensure they are registered with Base
    import app.models 
    from app.models.registry import Asset, AuthoritativeLineage, Ownership
    from app.db.session import SessionLocal

    Base.metadata.create_all(bind=engine)
    
    # Seeding Production Demo Data (Idempotent)
    db = SessionLocal()
    try:
        # Check if already seeded
        existing = db.query(Asset).filter(Asset.external_id == "finance_orders_pipeline_gold").first()
        if existing:
            print("ℹ️ Database already seeded. Skipping demo data.")
            return

        # 1. High Risk Finance Asset
        finance_asset = Asset(
            external_id="finance_orders_pipeline_gold",
            name="Finance Orders Ingest [GOLD]",
            type="PIPELINE",
            domain="Finance",
            criticality="P1"
        )
        db.add(finance_asset)
        db.flush()
        
        # 1.1 Add Ownership
        owner = Ownership(
            asset_id=finance_asset.id,
            team_name="Finance Data",
            owner_email="finance-reliability@company.com"
        )
        db.add(owner)
        
        # 2. Downstream Table Asset
        table_asset = Asset(
            external_id="finance.curated.net_sales",
            name="finance.curated.net_sales",
            type="TABLE",
            domain="Finance",
            criticality="P1"
        )
        db.add(table_asset)
        db.flush()
        
        # 3. Lineage Edge
        edge = AuthoritativeLineage(
            upstream_asset_id=finance_asset.id,
            downstream_asset_id=table_asset.id
        )
        db.add(edge)
        
        db.commit()
        print("🌱 Seeded Production Demo Data (Finance Assets).")
    except Exception as e:
        db.rollback()
        print(f"⚠️ Seeding failed: {str(e)}")
    finally:
        db.close()
    
    print("✅ Database setup complete.")

if __name__ == "__main__":
    setup_db()
