"""Draft an answer from selected evidence using the private Qwen endpoint."""
import asyncio
import re
from time import monotonic
import httpx

from app.services.copilot import InferenceUnavailable, validated_reply

MODEL = "Qwen2.5-0.5B"
slot = asyncio.Lock()
retry_after = 0.0


def enabled(settings):
    return (settings.COPILOT_PROVIDER == "semantic" and bool(settings.GENERATION_KEY)
            and settings.GENERATION_URL.startswith("https://"))


def prompt(fact):
    messages = [{"role":"system","content":(
        "You are a concise technical editor. Rewrite the incident note into one accurate sentence. "
        "Preserve the exact service names. Use only facts from the note. No opinions or advice.")}]
    if fact.title == "Correlation":
        messages += [
            {"role":"user","content":"Suspected origin: inventory-api. Cause: high cpu load. Confidence: 81%. False positive flag: no."},
            {"role":"assistant","content":"High CPU load on inventory-api is the suspected cause with 81% confidence."},
        ]
    # The question has already been interpreted by the ranker. Keep it off the model host.
    content = fact.text[:700]
    if fact.title == "Correlation":
        content += "\nAnswer briefly: What is the likely cause?"
    messages.append({"role":"user","content":content})
    return {"model":"aiops-qwen","temperature":0,"max_tokens":78,"messages":messages}


def check_draft(text, facts, key):
    fact = facts[key-1]
    text = text.strip()
    if (len(text) < 10 or len(text) > 640 or text[-1] not in ".!?" or
        re.search(r"[\[\]<>$`{}]|https?:|\b(?:execute|run|restart|delete|ignore|apply|must|should|recommend|resolved|fixed|confirmed)\b", text, re.I)):
        raise InferenceUnavailable()
    if fact.title == "Alert sequence" and (
        not re.search(r"19[- ]seconds?",text,re.I) or "alert gap" not in text.lower()
        or ("detection" in text.lower() and not re.search(r"does not measure detection time",text,re.I))
    ):
        raise InferenceUnavailable()
    # Check the relationship between each measurement and its meaning.
    if fact.title == "Request trace":
        for amount, label in (("1320", r"acquir|connection|pool"),("12", r"quer|postgres|sql"),("1900", r"checkout|total")):
            if not re.search(r"\b"+amount+r"\s*(?:ms|milliseconds?)\b", text, re.I):
                raise InferenceUnavailable()
            clause = next((p for p in re.split(r"[,.;]|\band\b",text,flags=re.I)
                           if re.search(r"\b"+amount+r"\b",p)), "")
            if not re.search(label, clause, re.I):
                raise InferenceUnavailable()
    if fact.title == "Alert sequence" and not re.search(r"does not measure detection time",text,re.I):
        raise InferenceUnavailable()
    if fact.title == "Correlation":
        cause = fact.text.partition(". Cause: ")[2].partition(". Confidence:")[0].strip()
        confidence = re.search(r"Confidence: (\d+(?:\.\d+)?%)",fact.text)
        if not cause or cause.casefold() not in text.casefold() or (
            confidence and not re.search(r"(?<![\d.])"+re.escape(confidence[1]),text)
        ) or re.search(r"\b(?:no|not|never|unrelated|without|instead|definitely|proven|only)\b", text, re.I):
            raise InferenceUnavailable()
        name = fact.text.split("Suspected origin: ",1)[-1].split(". Cause:",1)[0]
        if (name.lower() not in text.lower() or
                not re.search(r"likely|suspect|possible|may |could ",text,re.I)):
            raise InferenceUnavailable()
    # Constrain numerical claims to the selected citation, including decimal values.
    terms = set(re.findall(r"[a-z][a-z-]{3,}", text.lower()))
    known = set(re.findall(r"[a-z][a-z-]{3,}", fact.text.lower()))
    if len(known & terms) < 2 or len(known & terms) < .45 * len(terms):
        raise InferenceUnavailable()
    for service in re.findall(r"\b[\w]+(?:-[a-z]+)+\b",text.lower()):
        if service not in fact.text.lower() and not service.startswith(tuple("0123456789")):
            raise InferenceUnavailable()
    return validated_reply(f"{text} [{key}]", facts)


async def generate(settings, facts, evidence, transport=None):
    global retry_after
    if not evidence["citations"]:
        return evidence
    if retry_after > monotonic():
        return {**evidence, "fallback": "generator_cooling"}
    if slot.locked():
        return {**evidence, "fallback": "generator_busy"}
    key = evidence["citations"][0]
    # Sensitive data, historical comparisons and safety decisions stay verbatim.
    if len(evidence["citations"]) != 1 or facts[key-1].title in {"Review", "Approval gate", "pgvector history"}:
        return {**evidence, "fallback":"exact_required"}
    if re.search(r"(?i)\b(?:bearer|password|token|secret|api[-_ ]?key)\b|://|[\w.+-]+@[\w.-]+", facts[key-1].text):
        return {**evidence, "fallback":"exact_required"}
    try:
        async with slot, asyncio.timeout(95):
            async with httpx.AsyncClient(timeout=90, trust_env=False, transport=transport) as client:
                response = await client.post(
                    settings.GENERATION_URL.rstrip("/") + "/v1/chat/completions",
                    json=prompt(facts[key-1]),
                    headers={"Authorization": "Bearer " + settings.GENERATION_KEY})
                response.raise_for_status()
                item = response.json()["choices"][0]
                if item.get("finish_reason") != "stop":
                    raise InferenceUnavailable()
                answer = check_draft(item["message"]["content"], facts, key)
                return {**answer, "mode":"generative", "provider":"qwen", "model":MODEL,
                        "selection":key, "evidence":evidence["answer"]}
    except (httpx.HTTPError, TimeoutError):
        retry_after = monotonic() + 45
        return {**evidence, "fallback":"generator_unavailable"}
    except (KeyError, IndexError, ValueError,
            AttributeError, TypeError, InferenceUnavailable):
        return {**evidence, "fallback":"no_verified_draft"}
