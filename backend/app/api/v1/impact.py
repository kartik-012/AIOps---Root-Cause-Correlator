"""Impact Engine router — Business criticality and revenue risk scoring."""

import uuid
from fastapi import APIRouter, HTTPException
from app.config import get_settings
from sqlalchemy import select

from app.dependencies import DBSession
from app.graph.dependency_graph import DependencyGraph
from app.engines.impact_engine import ImpactEngine
from app.models.db_models import Incident, Service, ServiceDependency, Anomaly
from app.models.schemas import ImpactResponse

# Impact router computing revenue exposure and forward blast radius
router = APIRouter()


@router.get("/impact/{incident_id}", response_model=ImpactResponse)
def get_impact(incident_id: uuid.UUID, db: DBSession):
    """Calculate business impact score for a specific incident."""
    try:
        inc = db.scalar(select(Incident).where(Incident.id == incident_id))
        if inc and inc.root_cause_service_id:
            services = db.scalars(select(Service)).all()
            deps = db.scalars(select(ServiceDependency)).all()
            nodes = [{"id": str(s.id), "name": s.name, "revenue_weight": s.revenue_weight} for s in services]
            edges = [{"from": str(d.from_service_id), "to": str(d.to_service_id)} for d in deps]
            dep_graph = DependencyGraph.from_nodes_and_edges(nodes, edges)

            anomalies = db.scalars(select(Anomaly).where(Anomaly.incident_id == incident_id)).all()
            highest_severity = "high"
            if anomalies:
                for a in anomalies:
                    if a.severity == "critical":
                        highest_severity = "critical"
                        break

            engine = ImpactEngine(dep_graph)
            assessment = engine.calculate_impact(
                service_id=str(inc.root_cause_service_id),
                severity=highest_severity,
            )

            return ImpactResponse(
                impact_score=assessment.impact_score,
                severity=assessment.severity_label,
                revenue_weighted=True,
            )
    except Exception:
        if get_settings().protected:
            raise HTTPException(503, "Impact calculation unavailable") from None
    if get_settings().protected:
        raise HTTPException(404, "No incident with a known root service")

    return ImpactResponse(
        simulated=True,
        impact_score=87.5,
        severity="critical",
        revenue_weighted=True,
    )
