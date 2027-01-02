"""Offline comparison for the fixed, synthetic read benchmark. Never changes cloud services."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import uuid


def compare(baseline, candidate):
    reasons = []
    fixture = {"incidents":10000,"anomalies":30000,"services":100,"users":128,"warmup":100}
    for name, report in [("baseline",baseline),("candidate",candidate)]:
        if any(report.get(k)!=v for k,v in fixture.items()):
            reasons.append(f"{name} fixture differs")
        if [(s["concurrency"],s["requests"]) for s in report["stages"]] != [
            (8,1000),(32,3000),(64,4000),(128,4000)
        ]:
            reasons.append(f"{name} incomplete workload")
        for stage in report["stages"]:
            if (stage["errors"] or stage["outcomes"]!={"200":stage["requests"]}
                    or stage["routes"]!={k:stage["requests"]//5 for k in
                        ("auth","investigations","services","correlation","incidents")}):
                reasons.append(f"{name} response validation or route mix failed")
            if not (0 < stage["p50_ms"] <= stage["p95_ms"] <= stage["p99_ms"]
                    and math.isfinite(stage["p99_ms"])):
                reasons.append(f"{name} invalid latency")
    for before, after in zip(baseline["stages"],candidate["stages"]):
        if after["concurrency"]==128 and after["p95_ms"]>1500:
            reasons.append("128 clients exceeded 1500 ms p95")
        for metric in ("p95_ms","p99_ms"):
            if after[metric] > 1.25*before[metric]:
                reasons.append(f"{after['concurrency']} clients regressed over 25% on {metric}")
    return reasons


def record(baseline, candidate, folder):
    result = {"checked_at":datetime.now(timezone.utc).isoformat(),
              "scope":"Local synthetic reads only. No deployment or rollback performed."}
    try:
        raw = [p.read_bytes() for p in (baseline,candidate)]
        result["baseline_sha256"],result["candidate_sha256"] = [
            hashlib.sha256(b).hexdigest() for b in raw]
        reasons = compare(*(json.loads(b) for b in raw))
    except (ValueError, TypeError, KeyError, AttributeError, OSError, OverflowError):
        reasons = ["Unreadable or incomplete report"]
    result.update(reasons=reasons,decision="hold" if reasons else "pass",
                  next_step="Keep the current release and investigate" if reasons else "Review other release checks")
    folder.mkdir(parents=True,exist_ok=True)
    with (folder/(uuid.uuid4().hex+".json")).open("x",encoding="utf8") as output:
        json.dump(result,output,indent=2)
        output.write("\n")
    return result


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline",type=Path)
    parser.add_argument("candidate",type=Path)
    parser.add_argument("--records",type=Path,default=Path(".aiops-local/gates"))
    args=parser.parse_args()
    result=record(args.baseline,args.candidate,args.records)
    print(json.dumps(result))
    raise SystemExit(int(result["decision"]!="pass"))
