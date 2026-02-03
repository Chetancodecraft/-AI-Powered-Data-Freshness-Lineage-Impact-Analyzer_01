"""
Metadata Migration and Seeding Script

Populates the metadata registry with:
1. Existing assets from legacy tables
2. Default SLA versions for all pipelines
3. Alert policies for all criticality/risk combinations
4. Escalation rules from environment config
"""
import sys
import os
sys.path.append(os.getcwd())

from datetime import datetime
from app.db.session import SessionLocal
from app.metadata.services import MetadataService
from app.models.registry import Asset as LegacyAsset
from app.core.config import settings

def migrate_assets(db, metadata_service: MetadataService):
    """Migrate existing assets to new metadata registry."""
    print("🔄 Migrating assets to metadata registry...")
    
    # Get all legacy assets
    legacy_assets = db.query(LegacyAsset).all()
    
    migrated_count = 0
    for legacy in legacy_assets:
        # Check if already migrated
        existing = metadata_service.get_asset(legacy.external_id)
        if existing:
            print(f"  ⏭️  Skipping {legacy.external_id} (already exists)")
            continue
        
        # Migrate to new registry
        new_asset = metadata_service.register_asset(
            asset_external_id=legacy.external_id,
            asset_type=legacy.type,
            asset_name=legacy.name,
            criticality=legacy.criticality or "MEDIUM",
            owner_team=legacy.domain
        )
        migrated_count += 1
        print(f"  ✅ Migrated {legacy.external_id}")
    
    print(f"✅ Migrated {migrated_count} assets\n")

def seed_sla_versions(db, metadata_service: MetadataService):
    """Create default SLA versions for all assets."""
    print("🌱 Seeding default SLA versions...")
    
    from app.metadata.models import Asset as MetadataAsset
    assets = db.query(MetadataAsset).all()
    
    seeded_count = 0
    for asset in assets:
        # Check if SLA already exists
        existing_sla = metadata_service.get_active_sla(asset.asset_id)
        if existing_sla:
            print(f"  ⏭️  Skipping {asset.asset_external_id} (SLA exists)")
            continue
        
        # Create default SLA based on criticality
        if asset.criticality == "HIGH":
            frequency = 60  # Every hour
            max_delay = 15  # 15 min grace
        elif asset.criticality == "MEDIUM":
            frequency = 240  # Every 4 hours
            max_delay = 30  # 30 min grace
        else:  # LOW
            frequency = 1440  # Daily
            max_delay = 60  # 1 hour grace
        
        metadata_service.create_sla_version(
            asset_id=asset.asset_id,
            expected_frequency_minutes=frequency,
            max_delay_minutes=max_delay,
            effective_from=datetime.utcnow(),
            created_by="migration_script"
        )
        seeded_count += 1
        print(f"  ✅ Created SLA for {asset.asset_external_id} (freq={frequency}min, delay={max_delay}min)")
    
    print(f"✅ Seeded {seeded_count} SLA versions\n")

def seed_alert_policies(db, metadata_service: MetadataService):
    """Create alert policies for all criticality/risk combinations."""
    print("🌱 Seeding alert policies...")
    
    policies = [
        # HIGH criticality
        ("HIGH", "HIGH", True, 30),    # Notify, 30min suppression
        ("HIGH", "MEDIUM", True, 60),  # Notify, 1hr suppression
        ("HIGH", "LOW", False, 0),     # Don't notify
        
        # MEDIUM criticality
        ("MEDIUM", "HIGH", True, 60),   # Notify, 1hr suppression
        ("MEDIUM", "MEDIUM", True, 120), # Notify, 2hr suppression
        ("MEDIUM", "LOW", False, 0),    # Don't notify
        
        # LOW criticality
        ("LOW", "HIGH", True, 120),     # Notify, 2hr suppression
        ("LOW", "MEDIUM", False, 0),    # Don't notify
        ("LOW", "LOW", False, 0),       # Don't notify
    ]
    
    seeded_count = 0
    for criticality, risk_level, notify, suppression in policies:
        # Check if policy exists
        existing = metadata_service.get_alert_policy(criticality, risk_level)
        if existing:
            print(f"  ⏭️  Skipping {criticality}/{risk_level} (exists)")
            continue
        
        metadata_service.create_alert_policy(
            criticality=criticality,
            risk_level=risk_level,
            notify=notify,
            suppression_minutes=suppression
        )
        seeded_count += 1
        print(f"  ✅ Created policy {criticality}/{risk_level} (notify={notify})")
    
    print(f"✅ Seeded {seeded_count} alert policies\n")

def seed_escalation_rules(db, metadata_service: MetadataService):
    """Create escalation rules from environment config."""
    print("🌱 Seeding escalation rules...")
    
    rules = [
        # HIGH criticality: immediate Teams + Email
        ("HIGH", "TEAMS", settings.TEAMS_WEBHOOK_URL, 0),
        ("HIGH", "EMAIL", "oncall@company.com", 0),
        
        # MEDIUM criticality: Teams after 15min
        ("MEDIUM", "TEAMS", settings.TEAMS_WEBHOOK_URL, 15),
        
        # LOW criticality: Email only after 1hr
        ("LOW", "EMAIL", "team@company.com", 60),
    ]
    
    seeded_count = 0
    for criticality, channel, target, delay in rules:
        if not target or "your-" in str(target):
            print(f"  ⏭️  Skipping {criticality}/{channel} (no target configured)")
            continue
        
        metadata_service.create_escalation_rule(
            criticality=criticality,
            channel_type=channel,
            target=target,
            escalation_delay_minutes=delay
        )
        seeded_count += 1
        print(f"  ✅ Created rule {criticality}/{channel} (delay={delay}min)")
    
    print(f"✅ Seeded {seeded_count} escalation rules\n")

def main():
    print("🚀 Starting Metadata Migration & Seeding...\n")
    
    db = SessionLocal()
    try:
        metadata_service = MetadataService(db)
        
        # Run migrations
        migrate_assets(db, metadata_service)
        seed_sla_versions(db, metadata_service)
        seed_alert_policies(db, metadata_service)
        seed_escalation_rules(db, metadata_service)
        
        print("✅ Migration complete!\n")
        
    except Exception as e:
        print(f"❌ Migration failed: {str(e)}")
        db.rollback()
        raise
    finally:
        db.close()

if __name__ == "__main__":
    main()
