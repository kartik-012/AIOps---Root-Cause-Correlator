"""Frozen 2027-01-02 after release 653c23f. Run inside the release container without networking."""
import asyncio
import hashlib
import json
import time
from unittest.mock import patch

from app.config import Settings
from app.services import semantic
from app.services.copilot import Fact, infer
from app.services.privacy import claims

# The labels identify the expected source. Zero means the answer must abstain.
CASES = [
    ([
        ("Correlation","Suspected origin: Fulfilment. Cause: retry storm. Confidence: 64%. False positive flag: no."),
        ("Alert timeline","Fulfilment at 16:02:01 UTC followed by Inventory 41 seconds later."),
        ("Anomalies","Fulfilment saturation z=4.70 high."),
        ("Change window","Job concurrency doubled 6 minutes before the first signal."),
        ("Alternative","A stock update could also explain the surge. Check publication frequency."),
        ("Review","Reduce concurrency in a test group and observe queue depth. Obtain approval first.")
    ], [
        ("Which component is suspected?",1),("Was Inventory the first service to alert?",2),
        ("Give the severity of Fulfilment saturation.",3),("What changed during the release?",4),
        ("What else should we consider as a cause?",5),("How should we verify the fix?",6),
        ("How much revenue did the outage affect?",0),("Were similar incidents identified?",0),
        ("Which office was the responder in?",0),("How many parcels did we lose?",0)
    ]),
    ([
        ("Correlation","Suspected origin: Search. Cause: cache eviction. Confidence: 53%. False positive flag: no."),
        ("Alert timeline","No timestamped anomalies were linked to this incident."),
        ("Change window","No launch or rollback is recorded in this window."),
        ("Review","Compare the cache hit ratio before changing capacity."),
        ("pgvector history","Past case QX was resolved after a cache warm-up. Similarity is not proof.")
    ], [
        ("Which older incidents were similar?",5),("Can you tell me the confidence?",1),
        ("At what time was the first alert?",2),("Was a deployment recorded?",3),
        ("Which validation do you recommend?",4),("What was the employee number of the responder?",0),
        ("How much memory is available right now?",0),("Which bank account received the refund?",0),
        ("Which regions were impacted by cache eviction?",0),("Can you give a customer name?",0)
    ])
]


async def evaluate():
    settings=Settings(COPILOT_PROVIDER="semantic")
    rows=[]
    for mode in ["semantic", "lookup during encoder outage"]:
        for i,(records,questions) in enumerate(CASES):
            facts=[Fact(*f) for f in records]
            for prompt,expected in questions:
                start=time.perf_counter()
                if mode=="semantic":
                    answer=await infer(settings,facts,prompt,False)
                    assert not answer.get("encoder_unavailable")
                else:
                    with patch.object(semantic,"rank",side_effect=RuntimeError("offline")):
                        answer=await infer(settings,facts,prompt,False)
                elapsed=round((time.perf_counter()-start)*1000,3)
                actual=next(iter(answer["citations"]),0)
                unsupported=sum(c["text"] not in facts[c["source"]-1].text for c in claims(answer))
                rows.append(dict(mode=mode,case=i+1,question=prompt,expected=expected,actual=actual,
                                 ms=elapsed,unmatched_sentences=unsupported))
    print(json.dumps(dict(fixture_sha256=hashlib.sha256(json.dumps(CASES).encode()).hexdigest(),
        scope="First citation or refusal. Includes cold start. Exact substring checks do not measure meaning. "
              "Internal synthetic holdout, now public. No generative drafting.",cases=CASES,results=rows),indent=2))


if __name__=="__main__":
    asyncio.run(evaluate())
