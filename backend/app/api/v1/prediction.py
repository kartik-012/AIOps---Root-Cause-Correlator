"""Prediction Engine router — Forecasts blast radius and cascade propagation."""

import uuid
from fastapi import APIRouter, HTTPException
from app.config import get_settings
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import DBSession
from app.graph.dependency_graph import DependencyGraph
from app.engines.prediction_engine import PredictionEngine
from app.models.db_models import Incident, Service, ServiceDependency, IncidentAffectedService
from app.models.schemas import BlastRadiusResponse, BlastRadiusPredictionOut
from app.api.v1.ws import broadcast_event

router = APIRouter()


def _compute_blast_radius_sync(db: Session, incident_id: uuid.UUID) -> list[BlastRadiusPredictionOut] | None:
    """Fetch topology and affected services synchronously in worker threadpool and predict blast radius."""
    try:
        inc = db.scalar(select(Incident).where(Incident.id == incident_id))
        if inc and inc.root_cause_service_id:
            services = db.scalars(select(Service)).all()
            deps = db.scalars(select(ServiceDependency)).all()
            nodes = [{"id": str(s.id), "name": s.name, "revenue_weight": s.revenue_weight} for s in services]
            edges = [{"from": str(d.from_service_id), "to": str(d.to_service_id)} for d in deps]
            dep_graph = DependencyGraph.from_nodes_and_edges(nodes, edges)

            ias = db.scalars(
                select(IncidentAffectedService).where(IncidentAffectedService.incident_id == incident_id)
            ).all()
            already_affected = [str(a.service_id) for a in ias]

            engine = PredictionEngine(dep_graph)
            result = engine.predict_blast_radius(
                incident_id=str(incident_id),
                root_cause_service_id=str(inc.root_cause_service_id),
                already_affected_service_ids=already_affected,
            )

            out_items: list[BlastRadiusPredictionOut] = []
            for p in result.predictions:
                p_uuid = uuid.UUID(p.service_id)
                out_items.append(
                    BlastRadiusPredictionOut(
                        service=p.service_name,
                        service_id=p_uuid,
                        eta_seconds=p.eta_seconds,
                        confidence=p.confidence,
                    )
                )
            return out_items
    except Exception:
        pass
    return None


@router.get("/prediction/blast-radius/{incident_id}", response_model=BlastRadiusResponse)
async def get_blast_radius(incident_id: uuid.UUID, db: DBSession):
    """Predict blast radius and estimated time of cascade propagation."""
    out_items = await run_in_threadpool(_compute_blast_radius_sync, db, incident_id)

    simulated = out_items is None
    if simulated and get_settings().protected:
        raise HTTPException(503, "Insufficient data to predict the blast radius")
    if simulated:
        out_items = [
            BlastRadiusPredictionOut(
                service="order-service",
                service_id=uuid.UUID("c1a10001-0000-0000-0000-000000000005"),
                eta_seconds=12,
                confidence=0.88,
            ),
            BlastRadiusPredictionOut(
                service="api-gateway",
                service_id=uuid.UUID("c1a10001-0000-0000-0000-000000000001"),
                eta_seconds=24,
                confidence=0.79,
            ),
        ]

    # Push updated blast-radius ETAs to connected WebSocket and GraphQL subscribers
    await broadcast_event({
        "type": "blast_radius_updated",
        "simulated": simulated,
        "incident_id": str(incident_id),
        "predictions": [
            {"service": p.service, "eta_seconds": p.eta_seconds, "confidence": p.confidence}
            for p in out_items
        ],
    })

    return BlastRadiusResponse(predictions=out_items, simulated=simulated)
