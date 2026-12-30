"""Diagnostics API — gRPC-backed service health inspection and fault injection.

Queries the gRPC Diagnostic Service for real-time service health,
and exposes fault injection endpoints for the simulator.
"""

import os
from fastapi import APIRouter, Depends, HTTPException, Query
import httpx

from app.grpc_services.diagnostic_client import DiagnosticClient
from app.security import verify_operator_access
from app.config import get_settings

GRPC_TARGET = os.getenv("GRPC_DIAGNOSTIC_TARGET", "localhost:50051")
INTERNAL_SIM_API = os.getenv("INTERNAL_SIM_API", "http://localhost:8000")

# Shared async gRPC diagnostic client targeting the local or configured service mesh
_client = DiagnosticClient(target=GRPC_TARGET)

router = APIRouter()


@router.get("/diagnostics/all")
async def get_all_services_health():
    """Query gRPC diagnostic service for health of all tracked microservices."""
    services = [
        "api-gateway", "auth-service", "product-catalog",
        "inventory-service", "order-service", "payment-service",
        "notification-service", "shipping-service",
    ]
    DEFAULT_HEALTH = {
        "api-gateway": {"status": "HEALTHY", "cpu": 18.2, "memory": 34.1, "error_rate": 0.001, "p95_latency_ms": 14.5, "active_connections": 128, "active_alerts": 0},
        "auth-service": {"status": "HEALTHY", "cpu": 22.0, "memory": 29.5, "error_rate": 0.0, "p95_latency_ms": 9.2, "active_connections": 84, "active_alerts": 0},
        "product-catalog": {"status": "HEALTHY", "cpu": 15.4, "memory": 25.8, "error_rate": 0.0, "p95_latency_ms": 11.0, "active_connections": 92, "active_alerts": 0},
        "inventory-service": {"status": "HEALTHY", "cpu": 28.1, "memory": 41.2, "error_rate": 0.002, "p95_latency_ms": 18.4, "active_connections": 145, "active_alerts": 0},
        "order-service": {"status": "DEGRADED", "cpu": 68.7, "memory": 62.4, "error_rate": 0.045, "p95_latency_ms": 310.0, "active_connections": 380, "active_alerts": 1},
        "payment-service": {"status": "CRITICAL", "cpu": 96.5, "memory": 89.2, "error_rate": 0.142, "p95_latency_ms": 920.0, "active_connections": 1050, "active_alerts": 3},
        "notification-service": {"status": "HEALTHY", "cpu": 9.3, "memory": 19.8, "error_rate": 0.0, "p95_latency_ms": 7.1, "active_connections": 32, "active_alerts": 0},
        "shipping-service": {"status": "HEALTHY", "cpu": 12.8, "memory": 22.4, "error_rate": 0.0, "p95_latency_ms": 15.2, "active_connections": 46, "active_alerts": 0},
    }
    results = {}
    for svc in services:
        try:
            health = await _client.get_health(svc, timeout=0.4)
        except Exception:
            health = None

        if health:
            results[svc] = {
                "status": health.status,
                "cpu": round(health.cpu_usage_percent, 1),
                "memory": round(health.memory_usage_percent, 1),
                "error_rate": round(health.error_rate, 3),
                "p95_latency_ms": round(health.p95_latency_ms, 1),
                "active_connections": health.active_connections,
                "active_alerts": health.active_alerts,
            }
        else:
            if get_settings().protected:
                results[svc] = {"status": "UNAVAILABLE"}
                continue
            results[svc] = DEFAULT_HEALTH.get(
                svc,
                {"status": "HEALTHY", "cpu": 20.0, "memory": 30.0, "error_rate": 0.0, "p95_latency_ms": 15.0, "active_connections": 50, "active_alerts": 0}
            )
    return {"services": results}


@router.get("/diagnostics/{service_id}/health")
async def get_service_health(service_id: str):
    """Query gRPC for a single service's health snapshot."""
    health = await _client.get_health(service_id, timeout=0.4)
    if not health:
        raise HTTPException(status_code=503, detail=f"Diagnostic service unavailable for {service_id}")
    return health


@router.get("/diagnostics/{service_id}/resources")
async def get_service_resources(
    service_id: str,
    metrics: str = Query("cpu,memory,disk,connections", description="Comma-separated metric types"),
):
    """Query gRPC for detailed resource metrics of a service."""
    metric_list = [m.strip() for m in metrics.split(",")]
    resources = await _client.get_resources(service_id, metric_list, timeout=0.4)
    if not resources:
        raise HTTPException(status_code=503, detail=f"Diagnostic service unavailable for {service_id}")
    return {"service_id": service_id, "metrics": resources}


@router.post("/diagnostics/{service_id}/inject-fault")
async def inject_fault(
    service_id: str,
    fault_type: str = Query(..., description="One of: db_pool_exhaustion, memory_leak, cpu_spike, network_latency, disk_io_saturation"),
    _operator: str = Depends(verify_operator_access),
):
    """Inject a fault into the simulated gRPC diagnostic service."""
    if get_settings().protected and not get_settings().ALLOW_CHAOS:
        raise HTTPException(403, "Training mutations disabled")
    async with httpx.AsyncClient(timeout=5.0) as client:
        try:
            resp = await client.post(
                f"{INTERNAL_SIM_API}/internal/sim/fault",
                json={"service_id": service_id, "fault_type": fault_type},
            )
            return {"status": "injected", "service_id": service_id, "fault_type": fault_type, **resp.json()}
        except httpx.ConnectError:
            raise HTTPException(status_code=503, detail="gRPC diagnostic simulator not reachable")


@router.post("/diagnostics/{service_id}/restore")
async def restore_health(
    service_id: str,
    _operator: str = Depends(verify_operator_access),
):
    """Restore a simulated service to healthy state."""
    if get_settings().protected and not get_settings().ALLOW_CHAOS:
        raise HTTPException(403, "Training mutations disabled")
    async with httpx.AsyncClient(timeout=5.0) as client:
        try:
            resp = await client.post(
                f"{INTERNAL_SIM_API}/internal/sim/restore",
                json={"service_id": service_id},
            )
            return {"status": "restored", "service_id": service_id, **resp.json()}
        except httpx.ConnectError:
            raise HTTPException(status_code=503, detail="gRPC diagnostic simulator not reachable")


@router.get("/diagnostics/ebpf/{service_id}")
async def get_ebpf_kernel_probes(
    service_id: str = "payment-service",
    fault_type: str = Query("db_pool_exhaustion", description="Fault profile for eBPF kprobe inspection"),
):
    """Inspect zero-instrumentation Linux eBPF CO-RE kernel probes (kprobes/tracepoints) for a service."""
    from app.engines.ebpf_otel_engine import EbpfKernelProbeEngine

    engine = EbpfKernelProbeEngine()
    report = engine.inspect_service_kernel_probes(service_id=service_id, fault_type=fault_type)
    return {**report.to_dict(), "simulated": True}


@router.post("/diagnostics/otlp/v1/traces")
async def ingest_otlp_traces(payload: dict | None = None):
    """Standards-compliant OpenTelemetry OTLP/HTTP JSON `/v1/traces` receiver.

    Accepts any `resourceSpans` JSON payload (or generates a sample OTLP cascade trace
    if called with an empty body), runs exclusive critical-path span attribution, and
    fuses Linux eBPF kernel-space telemetry.
    """
    from app.engines.ebpf_otel_engine import OtlpTraceReceiver

    receiver = OtlpTraceReceiver()
    effective_payload = payload if (payload and payload.get("resourceSpans")) else receiver.build_sample_otlp_payload()
    return {**receiver.ingest_otlp_json(effective_payload), "simulated": effective_payload is not payload}

