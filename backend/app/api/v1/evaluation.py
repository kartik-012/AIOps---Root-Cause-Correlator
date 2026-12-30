"""Evaluation API router — Runs the full synthetic scenario test suite and returns live benchmark metrics."""

from fastapi import APIRouter
from app.engines.evaluation_runner import EvaluationRunner
from app.models.schemas import EvaluationMetrics

# Evaluation router benchmarking causal isolation accuracy and pipeline latency
router = APIRouter()


@router.post("/eval/stress")
def run_generated_cascades():
    """Measure generated single-origin graphs separately from the 30 curated cases."""
    from app.engines.stress_suite import StressSuite
    return StressSuite().summary()


@router.post("/eval/run-scenarios", response_model=EvaluationMetrics)
def run_evaluation_scenarios():
    """Run all 30 ground-truth injected scenarios through the real engines and return computed metrics."""
    runner = EvaluationRunner()
    report = runner.run_all()

    return EvaluationMetrics(
        top1_accuracy=report.top1_accuracy,
        top3_accuracy=report.top3_accuracy,
        multi_incident_separation_accuracy=report.multi_incident_separation_accuracy,
        suppression_precision=report.suppression_precision,
        suppression_recall=report.suppression_recall,
        blast_radius_accuracy=report.blast_radius_accuracy,
        mean_detection_time_seconds=report.mean_detection_time_seconds,
        total_scenarios=report.total_scenarios,
        passed=report.passed_scenarios,
        failed=report.failed_scenarios,
        naive_baseline_accuracy=report.naive_baseline_accuracy,
        mean_pipeline_latency_ms=report.mean_pipeline_latency_ms,
        p50_pipeline_latency_ms=report.p50_pipeline_latency_ms,
        p95_pipeline_latency_ms=report.p95_pipeline_latency_ms,
        p99_pipeline_latency_ms=report.p99_pipeline_latency_ms,
        detection_events_processed=report.detection_events_processed,
        suppression_tp=report.suppression_tp,
        suppression_fp=report.suppression_fp,
        suppression_tn=report.suppression_tn,
        suppression_fn=report.suppression_fn,
        suppression_f1=report.suppression_f1,
        top1_confidence_interval_95=list(report.top1_confidence_interval_95),
        top3_confidence_interval_95=list(report.top3_confidence_interval_95),
        overall_pass_confidence_interval_95=list(report.overall_pass_confidence_interval_95),
    )


@router.post("/eval/benchmark-100-node")
def run_100_node_graph_scalability_benchmark(num_nodes: int = 100, iterations: int = 10):
    """Execute 100-node microservice DAG correlation scalability benchmark and return p50/p95/p99 latency."""
    report = EvaluationRunner.benchmark_100_node_graph_latency(
        num_nodes=max(10, min(num_nodes, 500)),
        iterations=max(1, min(iterations, 50)),
    )
    return {
        **report,
        "num_nodes": report["nodes"],
        "num_edges": report["edges"],
        "p50_latency_ms": report["p50_ms"],
        "p95_latency_ms": report["p95_ms"],
        "p99_latency_ms": report["p99_ms"],
    }

