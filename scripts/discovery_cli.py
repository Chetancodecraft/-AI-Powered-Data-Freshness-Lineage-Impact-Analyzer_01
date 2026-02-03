import sys
import os

# Add project root to path
sys.path.append(os.getcwd())

from app.services.cloud_fetcher import CloudFetcherService
from app.core.config import validate_config
from app.db.session import SessionLocal
from app.services.rca.rca_engine import RCAEngine
from app.services.impact_analyzer import ImpactAnalyzer
from app.models.day2 import SLAEvaluation
from datetime import datetime, timedelta

def main():
    print("🚀 Starting Lineage Discovery & Debugger CLI...")
    validate_config()
    
    debug_mode = "--debug" in sys.argv
    if debug_mode:
        print("🐞 DEBUG MODE ENABLED: Printing raw JSON payloads")
    
    # 1. ADF Discovery
    CloudFetcherService.discover_adf_activity(debug=debug_mode)
    
    # 2. Databricks Discovery
    CloudFetcherService.discover_databricks_activity(debug=debug_mode)
    
    # 3. Unified Mapping Demo
    CloudFetcherService.discover_lineage(run_id="adf-demo-run-123")
    
    # 4. Production Alerting & RCA Demo
    print("\n🚨 --- PRODUCTION RCA & TEAMS ALERTING DEMO ---")
    db = SessionLocal()
    try:
        rca = RCAEngine(db)
        
        # We simulate a "Finance" breach to trigger the Teams alert logic
        # and see the [REPORT_READY] output.
        mock_eval = SLAEvaluation(
            evaluation_id=f"demo-eval-{datetime.utcnow().strftime('%M%S')}",
            asset_external_id="finance_orders_pipeline_gold",
            status="MISSED",
            risk_level="HIGH",
            sla_breached=True,
            # Set expected_end_time to 12 hours ago for high risk score
            expected_end_time=datetime.utcnow() - timedelta(hours=12)
        )
        db.add(mock_eval)
        db.commit()
        
        # Run Real Impact Analysis
        analyzer = ImpactAnalyzer(db)
        analyzer.analyze_impact([mock_eval])
        
        # Trigger Production RCA
        rca.perform_rca(mock_eval)
        
    finally:
        db.close()
    
    print("\n✅ Discovery Complete.")

if __name__ == "__main__":
    main()
