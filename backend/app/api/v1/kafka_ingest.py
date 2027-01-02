"""API routes for Kafka ingestion."""

from fastapi import APIRouter, Depends, HTTPException, Request
from app.config import get_settings
import asyncio
from typing import List

from ...kafka import get_kafka_producer, KafkaProducerService, get_kafka_config
from ...kafka.events import TelemetryEvent

router = APIRouter()

def get_producer() -> KafkaProducerService:
    """FastAPI dependency returning the singleton KafkaProducerService instance."""
    return get_kafka_producer()

@router.post("/kafka/publish-telemetry")
async def publish_telemetry(
    event: TelemetryEvent,
    producer: KafkaProducerService = Depends(get_producer)
):
    """Publish a single telemetry event to Kafka."""
    if producer.producer:
        try:
            record = await producer.publish_telemetry(event, require_ack=True)
            return {**({'record_id': record} if record else {}), "status": "published", "topic": get_kafka_config().TOPIC_TELEMETRY}
        except Exception:
            raise HTTPException(503, "Kafka did not confirm delivery") from None
    if get_settings().KAFKA_ENABLED:
        raise HTTPException(503, "Kafka unavailable")
    return {"status": "simulated", "topic": get_kafka_config().TOPIC_TELEMETRY, "mode": "virtual_event_bus"}

@router.post("/kafka/publish-batch")
async def publish_batch(
    events: List[TelemetryEvent],
    producer: KafkaProducerService = Depends(get_producer)
):
    """Publish multiple telemetry events to Kafka."""
    if producer.producer:
        try:
            for event in events:
                await producer.publish_telemetry(event, require_ack=True)
            return {"status": "published", "count": len(events)}
        except Exception:
            raise HTTPException(503, "Kafka did not confirm delivery") from None
    if get_settings().KAFKA_ENABLED:
        raise HTTPException(503, "Kafka unavailable")
    return {"status": "simulated", "count": len(events), "mode": "virtual_event_bus"}

@router.get("/kafka/topics")
async def get_topics():
    """Return list of configured Kafka topics."""
    return {"topics": get_kafka_config().get_all_topics()}

@router.get("/kafka/status")
async def get_status(request: Request):
    """Return Kafka connection status."""
    producer = get_kafka_producer()
    state = request.app.state
    telemetry = getattr(state, "telemetry_consumer", None)
    audit = getattr(state, "audit_consumer", None)
    broker = getattr(state, "broker", None)
    history = None
    if producer.journal:
        from app.kafka.journal import stats
        history = await asyncio.to_thread(stats)
        history.update(restored=producer.journal.restored, telemetry_skipped=getattr(telemetry, "skipped", 0),
                       audit_skipped=getattr(audit, "skipped", 0))
    return {
        "history": history,
        "producer_connected": producer.producer is not None and (broker is None or broker.returncode is None),
        "telemetry_processed": telemetry.processed if telemetry else 0,
        "telemetry_running": bool(telemetry and telemetry.running),
        "audit_running": bool(audit and audit.running),
        "embedded": get_settings().KAFKA_EMBEDDED,
        "bootstrap_servers": get_kafka_config().BOOTSTRAP_SERVERS
    }
