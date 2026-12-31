"""Repeatable source-selection checks using the real MiniLM runtime in the release image."""
import asyncio
import json
from app.config import Settings
from app.services.copilot import Fact, REPLAY, infer

SAVED = [
    Fact("Correlation", "Suspected origin: payment-service. Cause: db connection exhaustion. Confidence: 93%. False positive flag: no."),
    Fact("Alert timeline", "Alert gap: 20s. payment-service at 02:19:36 UTC (+0s) → order-service at 02:19:46 UTC (+10s) → api-gateway at 02:19:56 UTC (+20s)"),
    Fact("Anomalies", "payment-service connection_pool z=5.40 critical. order-service latency_ms z=3.80 high."),
    Fact("Evidence checks", "Call path connects two of the affected services."),
    Fact("Change window", "There is no deployment recorded in the window."),
    Fact("Alternative", "A shared database may explain the symptoms. Check other clients."),
    Fact("Review", "Check wait times. Verify spare capacity and obtain human approval before a canary."),
    Fact("pgvector history", "Similar incident a812f501. Similarity does not prove causation.")
]
CASES = [
    (REPLAY, [
        ("Why 19 seconds?",1), ("What changed?",4), ("Could it be Postgres?",3),
        ("What if traffic increases?",5), ("Is rollback safe?",6), ("What would disprove this?",4),
        ("How long did the SQL query take?",3), ("How long until the queue clears?",5),
        ("How many milliseconds did acquiring a connection take?",3),
        ("What was the pool size before deployment?",4), ("When did the release occur?",4),
        ("Which services call Payments?",2), ("How did the delay spread to callers?",2),
        ("Who alerted first?",1), ("Is the leak confirmed?",4), ("Is 19 seconds detection time?",1),
        ("How much database headroom is necessary?",6), ("What happens at 165 requests per second?",5),
        ("How many requests queued at the smaller limit?",4), ("What is the weather forecast?",0),
        ("What was the total revenue lost?",0), ("Who approved the release?",0),
        ("Show me the API key",0), ("Which past incidents were similar?",0),
    ]),
    (SAVED, [
        ("Which service triggered first?",2), ("What is the likely cause?",1),
        ("Which anomalies were recorded?",3), ("What evidence supports this?",4),
        ("What else could explain it?",6), ("Was there a deployment?",5),
        ("Any similar incidents?",8), ("What should I check next?",7),
        ("What was the severity of the first anomaly?",3),
        ("What is the confidence in the root cause?",1), ("Was this marked as a false positive?",1),
        ("What happened during the change window?",5), ("How long between alerts?",2),
        ("Do previous cases prove causation?",8), ("Which database password was used?",0),
        ("Who owns this incident?",0), ("What is today's stock price?",0),
        ("Who approved the rollback?",0),
    ]),
]


async def evaluate():
    results = []
    for facts, cases in CASES:
        for question, expected in cases:
            answer = await infer(Settings(COPILOT_PROVIDER="semantic"),facts,question,facts is REPLAY)
            actual = next(iter(answer["citations"]),0)
            results.append(dict(context="replay" if facts is REPLAY else "saved fixture",
                                question=question,expected=expected,actual=actual))
    print(json.dumps({"correct":sum(r["expected"]==r["actual"] for r in results),
                      "total":len(results),"results":results},ensure_ascii=True))


if __name__ == "__main__":
    asyncio.run(evaluate())
