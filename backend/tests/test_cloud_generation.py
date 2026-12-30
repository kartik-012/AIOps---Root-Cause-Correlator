from types import SimpleNamespace
import json
import httpx
import pytest

from app.services.generation import check_draft, generate
from app.services.copilot import REPLAY, Fact, InferenceUnavailable


@pytest.mark.parametrize("bad", [
    "The 19-second alert gap is the detection time.",
    "The alert gap was 99 seconds.",
    "The alert gap was 19 seconds. Restart the gateway.",
    "The alert gap was 19 seconds [2].",
    "The alert gap was 19 seconds. https://example.org",
])
def test_reject_misleading_replay_draft(bad):
    with pytest.raises(InferenceUnavailable):
        check_draft(bad, REPLAY, 1)


@pytest.mark.asyncio
async def test_generation_and_closed_fallback():
    facts = [Fact("Correlation","Suspected origin: payment-service. Cause: db connection exhaustion. Confidence: 93%."),
             Fact("Review","secret unrelated source")]
    settings = SimpleNamespace(GENERATION_URL="https://model.example.org",GENERATION_KEY="test-token")
    evidence = {"mode":"extractive","answer":facts[0].text,"citations":[1]}

    def success(req):
        assert req.headers["Authorization"] == "Bearer test-token"
        assert "secret unrelated source" not in json.dumps(json.loads(req.content))
        return httpx.Response(200,json={"choices":[{"finish_reason":"stop","message":{
            "content":"Payment-service db connection exhaustion is the suspected cause with 93% confidence."}}]})

    good = await generate(settings, facts, evidence, httpx.MockTransport(success))
    assert good["mode"] == "generative" and good["citations"] == [1]
    assert good["evidence"] == facts[0].text
    bad = await generate(settings, facts, evidence, httpx.MockTransport(lambda req: httpx.Response(503)))
    assert bad["mode"] == "extractive" and bad["fallback"] == "no_verified_draft"
