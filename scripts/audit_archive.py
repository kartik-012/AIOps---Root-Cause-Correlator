"""Append redacted incident events to a local archive with an independently held checkpoint.

Use a private destination and an externally retained checkpoint. The chain detects modification
relative to that checkpoint. A local file alone is neither immutable nor independently retained.
"""
import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path

import recovery

ACTIONS = {"claim","assign","note","monitor","resolve","reopen","pin","unpin",
           "correct","accept","decline","capture"}
ZERO = "0"*64


def encoded(value):
    return json.dumps(value,sort_keys=True,separators=(",",":")).encode()


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def anonymize(value, key):
    return hmac.new(key,value.encode(),hashlib.sha256).hexdigest()


def read_events(key):
    # Exclude free text and unrelated authentication activity at the SQL boundary.
    values = recovery.sql("aiops", """SELECT coalesce(json_agg(x ORDER BY id),'[]') FROM
        (SELECT id,happened_at,actor,subject,action,outcome FROM workspace_audit
         WHERE action LIKE 'incident.%') x""")
    for row in json.loads(values):
        kind = row["action"][len("incident."):]
        yield {"id":row["id"],"at":row["happened_at"],
               "actor":anonymize("actor/"+row["actor"],key),
               "case":anonymize("case/"+row["subject"],key),
               "action":kind if kind in ACTIONS else "other",
               "outcome":"ok" if row["outcome"]=="ok" else "other"}


def verify(path,checkpoint):
    previous = ZERO
    events = {}
    with path.open("rb") as handle:
        for line in handle:
            item = json.loads(line)
            event = item["event"]
            if (item["previous"] != previous or event["id"] in events
                    or line != encoded(item)+b"\n"):
                raise ValueError("Archive chain or record format differs")
            events[event["id"]] = event
            previous = digest(item)
    if not hmac.compare_digest(previous,checkpoint):
        raise ValueError("Archive does not match the independently retained checkpoint")
    return events


def export(path,checkpoint,key):
    if len(key) < 32:
        raise ValueError("Supply a dedicated random key of at least 32 bytes")
    if path.exists():
        existing = verify(path,checkpoint)
    elif checkpoint == ZERO:
        existing = {}
    else:
        raise ValueError("Previous archive missing")
    additions = []
    for item in read_events(key):
        prior = existing.get(item["id"])
        if prior is not None:
            if item != prior:
                raise ValueError("Audit source diverged or the pseudonym key changed")
            continue
        additions.append(item)
    with path.open("ab" if existing or path.exists() else "xb") as handle:
        for event in additions:
            record = {"event":event,"previous":checkpoint}
            handle.write(encoded(record)+b"\n")
            checkpoint = digest(record)
        handle.flush()
        os.fsync(handle.fileno())
    return checkpoint,len(verify(path,checkpoint))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("append","verify"))
    parser.add_argument("archive", type=Path)
    parser.add_argument("--checkpoint",required=True,help="Prior digest or 'empty' on first export")
    parser.add_argument("--key-file",type=Path)
    args=parser.parse_args()
    head=ZERO if args.checkpoint=="empty" else args.checkpoint
    if args.action=="append":
        if not args.key_file:
            parser.error("A separate pseudonym key file is required")
        head,count=export(args.archive,head,args.key_file.read_bytes())
    else:
        count=len(verify(args.archive,head))
    print(json.dumps({"events":count,"checkpoint":head}))
