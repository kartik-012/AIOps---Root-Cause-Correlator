"""Reproducible generated cascade tests, reported separately from curated fixtures."""
import random

from app.engines.evaluation_runner import EvaluationRunner


class StressSuite(EvaluationRunner):
    """Generate directed caller chains with branches, unrelated traffic and delayed alerts."""

    def load_scenarios(self):
        rng = random.Random(4821)
        cases = []
        for index in range(100):
            depth = 1 + index % 5
            width = 1 + index // 25
            size = depth + width + 3
            ids = [f"svc-{index}-{n}" for n in range(size)]
            rng.shuffle(ids)
            root = ids[0]
            nodes = [{"id": name, "name": name, "revenue_weight": rng.randint(1, 10)}
                     for name in ids]
            edges = [{"from": ids[i], "to": ids[i - 1]} for i in range(1, depth + 1)]
            edges.extend({"from": name, "to": root} for name in ids[depth + 1:-2])
            edges.append({"from": ids[-1], "to": ids[-2]})
            cascade = []
            elapsed = 0
            for i, name in enumerate(ids[1:-2], 1):
                elapsed += rng.randint(1, 5)
                cascade.append({
                    "service": name, "metric": rng.choice(["latency_ms", "error_rate"]),
                    "severity": "high", "z_score": rng.uniform(3.6, 7.8),
                    "t_offset": elapsed if i <= depth else rng.randint(1, 6),
                })
            rng.shuffle(nodes)
            rng.shuffle(cascade)
            cases.append({
                "scenario_id": index + 1, "category": "single_root_cause",
                "name": f"depth-{depth}-width-{width}-run-{index}",
                "services": nodes, "dependencies": edges,
                "injected_fault": {"service": root, "metric": "connection_pool",
                                   "severity": "critical", "t_offset": 0,
                                   "z_score": rng.uniform(3.5, 7.5)},
                "cascade": cascade, "ground_truth": {"root_cause_service": root},
            })
        return cases

    def summary(self):
        report = self.run_all()
        return {
            "seed": 4821, "total": report.total_scenarios,
            "passed": report.passed_scenarios, "top1": report.top1_accuracy,
            "baseline": report.naive_baseline_accuracy,
            "p95_ms": report.p95_pipeline_latency_ms,
            "cases": report.details,
        }
