from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.session import SessionLocal
from app.services.evaluator import SLAEvaluator
from app.services.impact_analyzer import ImpactAnalyzer

router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.post("/ops/trigger-evaluation")
def trigger_evaluation(db: Session = Depends(get_db)):
    """
    Manually triggers the Batch SLA Evaluation & Impact Analysis.
    In production, this would be an Airflow DAG or Cron Job.
    """
    # 1. Evaluate
    evaluator = SLAEvaluator(db)
    evaluations = evaluator.evaluate_all()
    
    # 2. Analyze Impact
    analyzer = ImpactAnalyzer(db)
    impacts = analyzer.analyze_impact(evaluations)
    
    return {
        "status": "completed",
        "evaluations_count": len(evaluations),
        "impacts_count": len(impacts),
        "risky_assets": [e.asset_external_id for e in evaluations if e.risk_level in ("MEDIUM", "HIGH")]
    }
