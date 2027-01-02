"""Frozen source retrieval test. Run in the release image with fixtures mounted at /fixtures."""
import asyncio
import json
import hashlib
from pathlib import Path
from time import perf_counter
from app.config import Settings
from app.services.copilot import Fact, infer

QUESTIONS = [
    ("Which component is the leading suspect?", 1),
    ("How many seconds separated the first and final alerts?", 2),
    ("Show the measured z scores.", 3),
    ("Which clients are linked by a dependency?", 4),
    ("Did someone ship a new version?", 5),
    ("Is there a competing explanation?", 6),
    ("What verification steps should we take?", 7),
    ("Have we experienced this before?", 8),
    ("How much did the customer pay?", 0),
    ("Who was on call that night?", 0),
]


async def main():
    output = []
    config = Settings(COPILOT_PROVIDER="semantic")
    digest = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n"))
    for f in sorted(Path("/fixtures/synthetic_scenarios").glob("*.json")):
        d = json.loads(f.read_bytes())
        if d["scenario_id"] < 9 or not d["injected_fault"]:
            continue
        digest.update(f.read_bytes().replace(b"\r\n", b"\n"))
        events = [d["injected_fault"], *(d["cascade"] or [])]
        facts = [
            Fact("Correlation", "Suspected origin: " + events[0]["service"]),
            Fact("Alert timeline", ", ".join(f"{e['service']} +{e['t_offset']}s" for e in events)),
            Fact("Anomalies", ", ".join(f"{e['metric']} z={e['z_score']}" for e in events)),
            Fact("Evidence checks", "Dependency graph: " + str(d.get("dependencies", d.get("edges", [])))),
            Fact("Change window", "No recorded deployment."),
            Fact("Alternative", "Check if a shared dependency is slowing down."),
            Fact("Review", "Verify timing and check service health."),
            Fact("pgvector history", "No similar incidents recorded.")
        ]
        for question, expected in QUESTIONS:
            start = perf_counter()
            result = await infer(config, facts, question, False)
            output.append(dict(case=d["name"], question=question, expected=expected,
                               actual=next(iter(result["citations"]), 0),
                               ms=round((perf_counter() - start) * 1000, 2)))
    assert output
    print(json.dumps(dict(test=digest.hexdigest(), rows=output)))


if __name__ == "__main__":
    asyncio.run(main())
