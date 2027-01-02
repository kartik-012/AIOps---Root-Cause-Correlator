"""Remove common personal and credential fields at model and report boundaries."""
import re
from collections import deque
from threading import Lock
from time import monotonic

_SENSITIVE = re.compile(
    r"(?i)\b(?:authorization\s*:\s*)?bearer\s+\S+|"
    r"\b(?:api[-_ ]?key|token|password|secret|access_token|sessionid)\s*[:=]\s*"
    r"(?:\"[^\"]*\"|'[^']*'|\S+)|"
    r"\b(?:https?|postgresql|redis)://[^\s]+|"
    r"[\w.+-]+@[\w.-]+\.[a-z]{2,}|"
    r"(?<!\w)(?:\+?\d[ -]?){10,15}(?!\w)|"
    r"\b(?:\d{1,3}\.){3}\d{1,3}\b"
)


def redact(value):
    return _SENSITIVE.sub("REDACTED", value)


def clean_fact(value):
    return re.sub(r"\[\d{1,3}\]", "(reference removed)", redact(value))


def claims(reply):
    ids = reply["citations"]
    if not ids:
        return []
    if len(ids) == 1:
        blocks = [(reply["answer"], ids[0])]
    else:
        blocks = []
        pos = 0
        for m in re.finditer(r"\[(\d{1,3})\]", reply["answer"]):
            blocks.append((reply["answer"][pos:m.start()], int(m[1])))
            pos = m.end()
        if reply["answer"][pos:].strip(" .!?\n"):
            return []
    results = []
    for block, ref in blocks:
        if ref not in ids:
            return []
        sentences = re.split(r"(?<=[.!?])\s+", re.sub(r"\[\d{1,3}\]", "", block).strip())
        results.extend({"text": s, "source": ref} for s in sentences if s.strip(" .!?"))
    # Keep the original response when adjacent references cannot be attributed separately.
    if set(ids) != {s["source"] for s in results}:
        return []
    return results


class Quality:
    """Bounded process-local counters. No prompts, actor names or case IDs."""
    def __init__(self):
        self.lock = Lock()
        self.history = deque(maxlen=200)

    def record(self, reply, duration):
        with self.lock:
            self.history.append((monotonic(), bool(reply.get("encoder_unavailable")),
                                 bool(reply.get("fallback")), not reply.get("citations"), duration))

    def report(self):
        with self.lock:
            window = [item for item in self.history if monotonic() - item[0] <= 3600]
        return {"samples": len(window), "encoder_errors": sum(r[1] for r in window),
                "fallbacks": sum(r[2] for r in window), "abstentions": sum(r[3] for r in window),
                "slow": sum(r[4] > 5 for r in window)}


quality = Quality()
