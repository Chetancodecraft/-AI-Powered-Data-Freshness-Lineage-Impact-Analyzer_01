import uuid
from datetime import datetime, timedelta
from typing import List, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.day2 import SLADefinition, SLAEvaluation
from app.models.event import PlatformEvent
from app.models.registry import Asset
from app.schemas.enums import EventType, EventStatus

class SLAEvaluator:
    def __init__(self, db: Session):
        self.db = db

    def evaluate_all(self) -> List[SLAEvaluation]:
        """
        Registry-Driven Evaluation.
        Uses SLADefinition.frequency_minutes + grace_period_minutes.
        """
        slas = self.db.query(SLADefinition).join(Asset).all()
        results = []
        evaluation_time = datetime.utcnow()
        
        for sla in slas:
            # 1. Get Watermark
            # Note: We query by asset_id (FK) which is stable
            last_event = (self.db.query(PlatformEvent)
                .filter(PlatformEvent.asset_id == sla.asset_id)
                .filter(PlatformEvent.event_type == EventType.RUN_END)
                .filter(PlatformEvent.status == EventStatus.SUCCESS)
                .order_by(PlatformEvent.event_time.desc())
                .first())
            
            last_success_time = last_event.event_time if last_event else None
            
            # 2. Compute Delay
            if last_success_time:
                delay_delta = evaluation_time - last_success_time
                delay_minutes = int(delay_delta.total_seconds() / 60)
            else:
                 delay_minutes = 999999
            
            # 3. Classify Risk using Registry Metadata
            # Logic: Expected = Frequency. Breach = Frequency + Grace. Warning = Frequency + (Grace/2)?
            # Or Prompt implies: "grace_period_minutes (Integer, buffer before high risk)"
            # So High Risk Threshold = frequency + grace_period
            
            threshold_high = sla.frequency_minutes + sla.grace_period_minutes
            threshold_med = sla.frequency_minutes # If it's late but within grace
            
            risk_level = "LOW"
            sla_breached = False
            
            if delay_minutes > threshold_high:
                risk_level = "HIGH"
                sla_breached = True
            elif delay_minutes > threshold_med:
                risk_level = "MEDIUM"
                
            # 4. Create Result Record
            eval_record = SLAEvaluation(
                evaluation_id=str(uuid.uuid4()),
                asset_external_id=sla.asset.external_id,
                evaluation_time=evaluation_time,
                last_success_time=last_success_time,
                delay_minutes=delay_minutes,
                risk_level=risk_level,
                sla_breached=sla_breached,
                calculation_metadata_json=f"{{'threshold_high': {threshold_high}, 'threshold_med': {threshold_med}}}"
            )
            
            self.db.add(eval_record)
            results.append(eval_record)
            
        self.db.commit()
        return results
