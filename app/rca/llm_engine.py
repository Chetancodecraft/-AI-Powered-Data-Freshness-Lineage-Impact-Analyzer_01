"""
LLM RCA Engine (Stage 2)

Optional AI-powered enrichment of rule-based findings.
This is BEST-EFFORT only and does not affect system correctness.

CRITICAL CONSTRAINTS:
- Triggered ONLY for risk_level = HIGH
- Reads from rca_findings (does not compute root cause)
- Generates human-readable explanations
- Failures do not block alerting
- LLM does NOT determine severity or state
"""
import json
import logging
from typing import Optional, Dict, List
from sqlalchemy.orm import Session
from openai import OpenAI, AzureOpenAI

from app.models.rca_findings import RCAFinding
from app.metadata.models import Asset
from app.core.config import settings

logger = logging.getLogger("llm_rca_engine")

class LLMRCAEngine:
    """
    Stage 2: Optional LLM-powered RCA enrichment
    
    Takes deterministic findings from Stage 1 and generates
    human-readable explanations and remediation suggestions.
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.client = self._init_ai_client()
    
    def _init_ai_client(self):
        """Initialize Azure OpenAI or standard OpenAI client."""
        if settings.AZURE_OPENAI_ENDPOINT and "your-resource" not in settings.AZURE_OPENAI_ENDPOINT:
            return AzureOpenAI(
                api_key=settings.OPENAI_API_KEY,
                api_version=settings.AZURE_OPENAI_API_VERSION,
                azure_endpoint=settings.AZURE_OPENAI_ENDPOINT
            )
        else:
            return OpenAI(api_key=settings.OPENAI_API_KEY)
    
    def enrich_findings(
        self,
        asset_external_id: str,
        findings: List[RCAFinding],
        risk_level: str
    ) -> Optional[Dict]:
        """
        Generate human-readable RCA explanation.
        
        CRITICAL: Only runs if risk_level = HIGH
        Returns None if LLM is unavailable or fails (best-effort).
        """
        # Gate: Only enrich HIGH risk findings
        if risk_level != "HIGH":
            logger.info(f"Skipping LLM enrichment for {risk_level} risk level")
            return None
        
        if not findings:
            return None
        
        # Get asset metadata for context
        asset = self.db.query(Asset).filter(
            Asset.external_id == asset_external_id
        ).first()
        
        if not asset:
            return None
        
        # Build context from findings
        context = self._build_context(asset, findings)
        
        # Call LLM (best-effort)
        try:
            explanation = self._call_llm(context)
            return explanation
        except Exception as e:
            logger.warning(f"LLM enrichment failed (non-blocking): {str(e)}")
            return None  # Graceful degradation
    
    def _build_context(self, asset: Asset, findings: List[RCAFinding]) -> Dict:
        """Build context object for LLM prompt."""
        return {
            "asset_name": asset.asset_name,
            "asset_type": asset.asset_type,
            "criticality": asset.criticality,
            "owner_team": asset.owner_team,
            "findings": [
                {
                    "root_cause_type": f.root_cause_type,
                    "confidence": f.confidence,
                    "evidence": json.loads(f.evidence_json) if f.evidence_json else {},
                    "event_time": f.event_time.isoformat() if f.event_time else None
                }
                for f in findings
            ]
        }
    
    def _call_llm(self, context: Dict) -> Dict:
        """
        Call LLM to generate explanation.
        
        CRITICAL: This is best-effort. Failures are logged but not raised.
        """
        prompt = f"""
        You are a data engineering assistant analyzing a pipeline failure.
        
        Asset: {context['asset_name']} ({context['asset_type']})
        Criticality: {context['criticality']}
        Owner: {context['owner_team']}
        
        Root Cause Findings (from deterministic analysis):
        {json.dumps(context['findings'], indent=2)}
        
        Generate a human-readable explanation in JSON format:
        {{
            "summary": "Brief explanation of what went wrong",
            "root_causes": ["Primary cause", "Secondary cause"],
            "remediation_steps": ["Step 1", "Step 2"],
            "estimated_impact": "Description of business impact"
        }}
        """
        
        model_name = settings.AZURE_OPENAI_DEPLOYMENT or settings.OPENAI_MODEL
        
        response = self.client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": "You are a data engineering assistant. Always respond in JSON format."},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"},
            timeout=30.0
        )
        
        return json.loads(response.choices[0].message.content)
