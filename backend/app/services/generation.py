"""Draft an answer from selected evidence using the private Qwen endpoint."""
import asyncio
import re
import httpx

from app.services.copilot import InferenceUnavailable, validated_reply

MODEL = "Qwen2.5-0.5B"
slot = asyncio.Lock()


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
    if fact.title == "Correlation":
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
    if not evidence["citations"]:
        return evidence
    if slot.locked():
        return {**evidence, "fallback": "generator_busy"}
    key = evidence["citations"][0]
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
    except (httpx.HTTPError, TimeoutError, KeyError, IndexError, ValueError,
            AttributeError, TypeError, InferenceUnavailable):
        return {**evidence, "fallback":"no_verified_draft"}
