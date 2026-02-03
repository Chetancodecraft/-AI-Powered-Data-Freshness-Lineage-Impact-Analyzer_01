import uuid
from datetime import datetime
from typing import List, Set, Dict
from sqlalchemy.orm import Session
from app.models.day2 import SLAEvaluation, ImpactResult
from app.models.registry import AuthoritativeLineage, Asset

class ImpactAnalyzer:
    def __init__(self, db: Session):
        self.db = db
        
    def analyze_impact(self, evaluations: List[SLAEvaluation]) -> List[ImpactResult]:
        """
        Traverses downstream lineage for any 'RISKY' assets found in evaluations.
        Uses Registry's AuthoritativeLineage.
        """
        risky_assets = [e for e in evaluations if e.risk_level in ("MEDIUM", "HIGH")]
        if not risky_assets:
            return []
            
        results = []
        
        # 1. Build Adjacency List from Authoritative Registry
        edges = self.db.query(AuthoritativeLineage).all()
        graph: Dict[int, List[int]] = {}
        for edge in edges:
            if edge.upstream_asset_id not in graph:
                graph[edge.upstream_asset_id] = []
            graph[edge.upstream_asset_id].append(edge.downstream_asset_id)
            
        # Helper to map Asset External ID to Internal ID
        asset_map = {a.external_id: a.id for a in self.db.query(Asset).all()}
        reverse_asset_map = {a.id: a.external_id for a in self.db.query(Asset).all()}
        
        for root_eval in risky_assets:
            root_id = asset_map.get(root_eval.asset_external_id)
            if not root_id:
                continue
                
            # 2. BFS Traversal
            queue = [(root_id, 1)] # (id, depth)
            visited = set()
            
            while queue:
                current_id, depth = queue.pop(0)
                
                # If we are deeper than root, record impact
                if current_id != root_id:
                    impact_record = ImpactResult(
                        analysis_id=str(uuid.uuid4()),
                        evaluation_id=root_eval.evaluation_id,
                        root_asset_external_id=root_eval.asset_external_id,
                        impacted_asset_external_id=reverse_asset_map.get(current_id, "UNKNOWN"),
                        inherited_risk=root_eval.risk_level,
                        depth=depth,
                        computed_at=datetime.utcnow()
                    )
                    self.db.add(impact_record)
                    results.append(impact_record)
                
                # Find children
                children = graph.get(current_id, [])
                for child in children:
                    if child not in visited:
                        visited.add(child)
                        queue.append((child, depth + 1))
                        
        self.db.commit()
        return results
