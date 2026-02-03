from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models.registry import Asset, Ownership, AuthoritativeLineage
from app.models.day2 import SLADefinition
from app.models.event import PlatformEvent
from app.schemas.enums import EventType, EventStatus
import datetime
import json

# Ensure tables exist
Base.metadata.create_all(bind=engine)

db = SessionLocal()

print("🌱 Seeding Master Data for Verification...")

# 1. Assets from all phases
assets = [
    Asset(external_id="adf://finance/f_pipeline", name="Finance Pipeline", type="PIPELINE", criticality="P1", domain="Finance"),
    Asset(external_id="dbx://marketing/m_mart", name="Marketing Mart", type="DATASET", criticality="P2", domain="Marketing"),
    Asset(external_id="pbi://exec/dashboard", name="Exec Dashboard", type="DASHBOARD", criticality="P0", domain="Executive"),
    Asset(external_id="adf://crm/ingest", name="CRM Ingest", type="PIPELINE", criticality="P1", domain="Sales"),
    Asset(external_id="pbi://sales/daily_report", name="Sales Daily", type="DASHBOARD", criticality="P2", domain="Sales"),
    Asset(external_id="adf://demo_adf_pipeline", name="Demo ADF Pipeline", type="PIPELINE", criticality="P1", domain="Finance"),
    Asset(external_id="dbx://demo_databricks_job", name="Demo DBX Job", type="PIPELINE", criticality="P2", domain="DataOps")
]

db.add_all(assets)
db.commit()

# 2. Lineage
# Finance Cluster
l1 = AuthoritativeLineage(upstream_asset_id=assets[0].id, downstream_asset_id=assets[1].id)
l2 = AuthoritativeLineage(upstream_asset_id=assets[1].id, downstream_asset_id=assets[2].id)
# CRM Cluster
l3 = AuthoritativeLineage(upstream_asset_id=assets[3].id, downstream_asset_id=assets[4].id)

db.add_all([l1, l2, l3])
db.commit()

# 3. SLAs
slas = [
    SLADefinition(sla_id="sla-fin-01", asset_id=assets[0].id, sla_type="FRESHNESS", frequency_minutes=60, grace_period_minutes=15),
    SLADefinition(sla_id="sla-crm-01", asset_id=assets[3].id, sla_type="FRESHNESS", frequency_minutes=60, grace_period_minutes=10)
]
db.add_all(slas)
db.commit()

# 4. Failed Event for RCA (CRM Ingest Schema Drift)
fail_time = datetime.datetime.utcnow() - datetime.timedelta(hours=5)
evt = PlatformEvent(
    event_id="evt-drift-fail-001",
    asset_external_id="adf://crm/ingest",
    asset_id=assets[3].id,
    event_type=EventType.RUN_END,
    source_system="ADF",
    event_time=fail_time,
    status=EventStatus.FAILED,
    metadata_json=json.dumps({
        "error_code": "DataWriteError", 
        "error_message": "Operation failed: target column mismatch. Schema change detected in source."
    })
)
db.add(evt)
db.commit()

print("✅ Master Data Seeded.")
db.close()
