from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.db.session import SessionLocal
from app.schemas.event import EventIngest, CloudIngest
from app.models.event import PlatformEvent
from app.models.registry import Asset
from app.services.asset_service import AssetService
from app.services.cloud_fetcher import CloudFetcherService
from app.core.config import settings
import json
import uuid
import requests
from datetime import datetime

router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.post("/events/job-run", status_code=202)
async def ingest_job_event(event: EventIngest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """
    Real-Time Auto-Registration Endpoint.
    
    If asset is not registered, it will be auto-created.
    """
    # 1. Get-or-Create Asset
    asset = AssetService.get_by_external_id(db, event.asset_external_id)
    new_asset_created = False
    
    if not asset:
        # Auto-register the asset
        asset = Asset(
            external_id=event.asset_external_id,
            name=event.asset_name,
            type=event.asset_type,
            criticality="P2",  # Default criticality
            domain=None  # Unknown for now
        )
        db.add(asset)
        db.commit()  # CRITICAL: Commit BEFORE creating PlatformEvent to avoid FK violation
        db.refresh(asset)
        new_asset_created = True
    
    # 2. Create Platform Event
    try:
        db_event = PlatformEvent(
            event_id=event.event_id,
            asset_external_id=event.asset_external_id,
            asset_id=asset.id,
            event_type=event.event_type,
            source_system=event.source_system,
            event_time=event.event_time,
            status=event.status,
            schema_version=event.schema_version,
            metadata_json=json.dumps(event.metadata) if event.metadata else None,
            observed_upstreams_json=json.dumps([u.dict() for u in event.observed_upstreams]) if event.observed_upstreams else None
        )
        db.add(db_event)
        db.commit()
    except IntegrityError:
        db.rollback()
        return {"status": "accepted", "event_id": event.event_id, "message": "Duplicate event ignored"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    
    # 3. Return response with asset status
    response = {
        "status": "accepted",
        "event_id": event.event_id
    }
    
    if new_asset_created:
        response["asset_status"] = "newly_registered"
        response["asset_id"] = asset.external_id
    else:
        response["asset_status"] = "existing"
    
    return response

@router.post("/events/cloud-run", status_code=202)
async def ingest_cloud_event(payload: CloudIngest, db: Session = Depends(get_db)):
    """
    Zero-Touch Ingestion with Auto-Registration.
    """
    # 1. Fetch from Cloud
    try:
        if payload.source_type.upper() == "ADF":
            parts = payload.platform_name.split("/")
            rg = parts[0] if len(parts) > 0 else "demo-rg"
            factory = parts[1] if len(parts) > 1 else "demo-factory"
            raw_details = CloudFetcherService.fetch_adf_run_details(payload.run_id, rg, factory)
        elif payload.source_type.upper() == "DATABRICKS":
            raw_details = CloudFetcherService.fetch_databricks_job_details(payload.run_id)
        else:
            raise HTTPException(status_code=400, detail="Unsupported source type.")
    except ValueError as ve:
        print(f"Cloud Ingestion Fault: {str(ve)}")
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected Cloud Fetch Error: {str(e)}")

    # 2. Normalize to Internal Event
    normalized = CloudFetcherService.parse_to_internal_event(payload.source_type, raw_details)
    
    # 3. Get-or-Create Asset
    asset = AssetService.get_by_external_id(db, normalized["asset_external_id"])
    new_asset_created = False
    
    if not asset:
        # Auto-register from cloud metadata
        asset = Asset(
            external_id=normalized["asset_external_id"],
            name=normalized.get("asset_name", normalized["asset_external_id"]),
            type=normalized.get("asset_type", "PIPELINE"),
            criticality="P2",
            domain=None
        )
        db.add(asset)
        db.commit()
        db.refresh(asset)
        new_asset_created = True

    # 4. Save Event
    try:
        db_event = PlatformEvent(
            event_id=str(uuid.uuid4()),
            asset_external_id=normalized["asset_external_id"],
            asset_id=asset.id,
            event_type="RUN_END",
            source_system=payload.source_type,
            event_time=datetime.fromisoformat(normalized["event_time"]) if isinstance(normalized["event_time"], str) else datetime.utcnow(),
            status=normalized["status"],
            schema_version="1.1.0",
            metadata_json=json.dumps(normalized["metadata"])
        )
        db.add(db_event)
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database Error: {str(e)}")

    response = {
        "status": "accepted",
        "asset_detected": normalized["asset_external_id"],
        "cloud_status": normalized["status"]
    }
    
    if new_asset_created:
        response["asset_status"] = "newly_registered"
        response["asset_id"] = asset.external_id
    else:
        response["asset_status"] = "existing"
    
    return response

