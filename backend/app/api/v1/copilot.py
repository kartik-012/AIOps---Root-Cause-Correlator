"""Evidence-grounded model answers, with no tools or write access."""
import asyncio
import time
import httpx
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings
from app.dependencies import DBSession
from app.security import verify_operator_access, MutationRateLimiter
from app.services import generation
from app.services.privacy import claims, quality
from app.services.copilot import REPLAY, infer, record_facts, provider, InferenceUnavailable


router = APIRouter()
slots = asyncio.Semaphore(1)
quota = MutationRateLimiter(12,60)
probe_lock = asyncio.Lock()
probe_until = 0.0
probe_ready = False


async def local_ready(model):
    # Coalesce concurrent status checks so they cannot flood the inference server.
    global probe_until, probe_ready
    async with probe_lock:
        if time.monotonic() < probe_until:
            return probe_ready
        probe_ready = False
        try:
            async with httpx.AsyncClient(timeout=2.0, trust_env=False) as client:
                response = await client.get("http://127.0.0.1:8093/v1/models")
                response.raise_for_status()
                probe_ready = any(item["id"] == model for item in response.json()["data"])
        finally:
            probe_until = time.monotonic() + (10 if probe_ready else 2)
        return probe_ready


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    incident: UUID | Literal["INC-4821"]
    generate: bool = True
    question: str = Field(min_length=3,max_length=420)

    @field_validator("question")
    @classmethod
    def safe_question(cls,value):
        if any(ord(c)<32 for c in value):
            raise ValueError("Ask one plain-text question")
        return value


@router.get("/copilot/status")
async def copilot_status():
    settings = get_settings()
    try:
        _,model,_ = provider(settings)
        if settings.COPILOT_PROVIDER == "local" and not await local_ready(model):
            raise InferenceUnavailable()
    except (InferenceUnavailable, httpx.HTTPError, KeyError, ValueError, TypeError):
        return {"configured":False,"provider":"off"}
    result = {"configured":True,"provider":settings.COPILOT_PROVIDER,"model":model}
    if generation.enabled(settings):
        result["generator"] = generation.MODEL
    return result


@router.post("/copilot/ask")
async def ask(payload: Question, request: Request, db: DBSession, _operator=Depends(verify_operator_access)):
    await run_in_threadpool(quota.check_or_raise, request.client.host if request.client else "local")
    started = time.monotonic()
    preview = payload.incident == "INC-4821"
    if slots.locked():
        raise HTTPException(429,"Copilot is busy. Please retry shortly.")
    async with slots:
        try:
            if preview:
                facts = list(REPLAY)
            else:
                try:
                    facts = await run_in_threadpool(record_facts, db, payload.incident)
                finally:
                    # Return connections before waiting for model inference.
                    await run_in_threadpool(db.close)
            if not facts:
                raise HTTPException(404, "No stored incident with that ID")
            result = await infer(get_settings(),facts,payload.question,preview)
        except SQLAlchemyError:
            raise HTTPException(503,"Incident evidence unavailable") from None
        except InferenceUnavailable:
            raise HTTPException(503,"No verified model response. Review the incident evidence.") from None
    if payload.generate and generation.enabled(get_settings()):
        result = await generation.generate(get_settings(), facts, result)
    quality.record(result, time.monotonic() - started)
    stats = quality.report()
    alerts = []
    if result.get("encoder_unavailable"):
        alerts.append("Encoder offline. Check the local model before relying on semantic search.")
    if result.get("fallback") in {"generator_unavailable","generator_cooling","no_verified_draft"}:
        alerts.append("Draft unavailable. The answer uses the original evidence.")
    if stats["samples"] >= 5 and stats["slow"] * 5 >= stats["samples"]:
        alerts.append("At least one in five recent requests on this worker took over five seconds.")
    return {**result, "claims": claims(result), "quality": stats, "alerts": alerts,
            "incident":str(payload.incident),"simulated":preview}
