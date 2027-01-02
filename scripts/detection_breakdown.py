"""Replay labeled fixtures through the raw detector and a fixed threshold baseline.
No network or production input. Run with PYTHONPATH=backend.
"""
import json
from datetime import datetime, timedelta, timezone
from collections import defaultdict
from statistics import median
from app.engines.evaluation_runner import DetectionEngine, EvaluationRunner


def summarize(cases, method):
    positives = [c for c in cases if c["expected"]]
    negatives = [c for c in cases if not c["expected"]]
    delays = [c[method] for c in positives if c[method] is not None]
    return {"cases": len(cases), "positives": len(positives), "negatives": len(negatives),
            "false_alarms": sum(c[method] is not None for c in negatives),
            "missed": len(positives) - len(delays),
            "median_signal_delay_s": median(delays) if delays else None}


def evaluate():
    cases = []
    groups = defaultdict(list)
    runner = EvaluationRunner()
    for case in runner.load_scenarios():
        truth = case["ground_truth"]
        rows = sorted(([case["injected_fault"]] if case.get("injected_fault") else [])
                      + (case.get("injected_faults") or []) + (case.get("cascade") or []),
                      key=lambda r: r["t_offset"])
        if not rows:
            raise ValueError(case["name"])
        ref = rows[0]["t_offset"]
        engine = DetectionEngine(alpha=0.3, base_threshold=2.0, min_samples=3)
        result = {"id": case["scenario_id"], "name": case["name"], "type": case["category"],
                  "expected": not truth.get("is_false_positive", False),
                  "detector": None, "fixed": None}
        for row in rows:
            at = datetime(2026, 8, 25, 10, tzinfo=timezone.utc) + timedelta(seconds=row["t_offset"])
            sample, _ = runner._ingest_fault_through_detector(
                engine, row["service"], row["metric"], float(row["z_score"]), at)
            for key, match in (("detector", sample.is_anomaly), ("fixed", abs(row["z_score"]) >= 3)):
                if match and result[key] is None:
                    result[key] = row["t_offset"] - ref
        cases.append(result)
        groups[result["type"]].append(result)
    groups["all"] = cases
    return {"scope": "Synthetic raw detector before suppression. Positive unless labeled false alarm. "
                     "Delay from first injected event to first detection, in fixture seconds. "
                     "Fixed baseline uses absolute injected z >= 3. No ingestion or wall-clock latency.",
            "groups": {group: {name: summarize(rows, name) for name in ("detector", "fixed")}
                       for group, rows in groups.items()}, "cases": cases}


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
