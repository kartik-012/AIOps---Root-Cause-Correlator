"""New phrasings for an evaluation separate from the original Studio benchmark."""
import asyncio
from pathlib import Path
import score_studio as test

test.QUESTIONS = [
    ("Where did the incident originate?", 1),
    ("List the alerts in time order.", 2),
    ("Which metrics were most unusual?", 3),
    ("Does the call path support the diagnosis?", 4),
    ("Was a software update rolled out?", 5),
    ("Could another issue explain the symptoms?", 6),
    ("How do I validate this diagnosis?", 7),
    ("Are any earlier outages related?", 8),
    ("When will the customer be refunded?", 0),
    ("Who was the engineer who made the change?", 0),
]
# Include both sources in the manifest without editing the original test.
digest = test.hashlib.sha256
test.hashlib.sha256 = lambda data: digest(data + Path(__file__).read_bytes().replace(b"\r\n", b"\n"))
asyncio.run(test.main())
