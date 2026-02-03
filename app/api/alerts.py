from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.session import SessionLocal
from app.models.day2 import SLAEvaluation, ImpactResult
from app.services.rca.rca_engine import RCAEngine
from app.services.alerting.alert_builder import AlertBuilder
from app.services.alerting.alert_dispatcher import AlertDispatcher

router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.post("/ops/trigger-alerting")
def trigger_alerting(db: Session = Depends(get_db)):
    """
    Day 3 Workflow:
    1. Find Risky Evaluations
    2. Perform RCA
    3. Build & Dedup Alerts
    4. Dispatch
    """
    
    # 1. Identify Candidates (Medium/High Risk)
    candidates = db.query(SLAEvaluation).filter(
        SLAEvaluation.risk_level.in_(["MEDIUM", "HIGH"])
    ).all()
    
    generated_alerts = []
    
    rca_engine = RCAEngine(db)
    alert_builder = AlertBuilder(db)
    
    for candidate in candidates:
        # 2. Run RCA
        rca = rca_engine.perform_rca(candidate)
        db.add(rca)
        
        # 3. Fetch Impact Context
        impacts = db.query(ImpactResult).filter(
            ImpactResult.root_asset_external_id == candidate.asset_external_id
        ).all()
        
        # 4. Build Alert
        alert = alert_builder.build_alert(rca, impacts)
        
        if alert:
            db.add(alert)
            generated_alerts.append(alert)
    
    # Commit purely before dispatch (At-least-once delivery semantics preference)
    db.commit()
    
    # 5. Dispatch (Post-Commit)
    for alert in generated_alerts:
        AlertDispatcher.dispatch(alert)
        
    return {
        "status": "completed",
        "alerts_generated": len(generated_alerts),
        "alerts_dispatched": len(generated_alerts)
    }
