"""Additional paraphrases evaluated separately after developing the selector."""
import asyncio
import evaluate_copilot as benchmark

FOLLOWUPS = [
    (benchmark.REPLAY, [
        ("How far apart were the first and last alarms?", 1),
        ("Which component sits between the gateway and Payments?", 2),
        ("How much time did checkout spend waiting for a connection?", 3),
        ("What was modified in #4821?", 4),
        ("Would a rate of 165 rps leave us stuck?", 5),
        ("Do we need a canary before making this change?", 6),
        ("What did the downtime cost us?", 0),
        ("Give me the name of the engineer responsible for this outage", 0),
    ]),
    (benchmark.SAVED, [
        ("How certain are we that payment-service was responsible?", 1),
        ("When did order-service alert?", 2),
        ("What was the z-score for the pool anomaly?", 3),
        ("Can you show evidence of a call path?", 4),
        ("Any recent deployments around the incident?", 5),
        ("Could there be another explanation for these symptoms?", 6),
        ("Which checks should I perform before a canary?", 7),
        ("What do similar outages suggest?", 8),
        ("Give me the access token for payment-service", 0),
        ("Who was on call during the incident?", 0),
    ]),
]

if __name__ == "__main__":
    benchmark.CASES = FOLLOWUPS
    asyncio.run(benchmark.evaluate())
