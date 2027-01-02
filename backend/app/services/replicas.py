"""Shared coordination for the protected, replicated workspace."""

import asyncio
from datetime import datetime
import hashlib
import json
import logging
import uuid

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.dependencies import get_session_factory

logger = logging.getLogger(__name__)
source = uuid.uuid4().hex


def throttle(client, limit, window, scope):
    key = hashlib.sha256(f"{scope}:{client}".encode()).hexdigest()
    with get_session_factory()() as db:
        db.execute(text("DELETE FROM workspace_limits WHERE expires_at<now()"))
        hits = db.scalar(
            text("""
          INSERT INTO workspace_limits AS l VALUES (:key,1,now()+make_interval(secs=>:w))
          ON CONFLICT(bucket) DO UPDATE SET
          hits=CASE WHEN l.expires_at<=now() THEN 1 ELSE l.hits+1 END,
          expires_at=CASE WHEN l.expires_at<=now() THEN excluded.expires_at ELSE l.expires_at END
          RETURNING hits"""),
            dict(key=key, w=window),
        )
        db.commit()
    if hits > limit:
        raise HTTPException(429, "Too many requests. Try again later.")


def publish(event):
    with get_session_factory()() as db:
        db.execute(text("DELETE FROM workspace_events WHERE created_at<now()-interval '10 minutes'"))
        # Serialize sequence allocation through commit so a cursor cannot skip a late commit.
        db.execute(text("SELECT pg_advisory_xact_lock(87345821)"))
        db.execute(
            text("INSERT INTO workspace_events(source,payload) VALUES(:s,CAST(:p AS jsonb))"),
            dict(s=source, p=json.dumps(event)),
        )
        db.commit()


def read_batch(cursor, cleanup=False):
    with get_session_factory()() as db:
        if cleanup:
            db.execute(text("DELETE FROM workspace_events WHERE created_at<now()-interval '10 minutes'"))
            db.execute(text("DELETE FROM workspace_actions WHERE expires_at<now()"))
            db.execute(text("DELETE FROM workspace_limits WHERE expires_at<now()"))
            db.commit()
        if cursor is None:
            return db.scalar(text("SELECT coalesce(max(id),0) FROM workspace_events"))
        return db.execute(
            text("SELECT id,source,payload FROM workspace_events WHERE id>:id ORDER BY id LIMIT 100"),
            dict(id=cursor),
        ).all()


async def relay(cursor, deliver, listening=lambda: True):
    tick = 0
    while True:
        try:
            if not listening():
                cursor = None
                await asyncio.sleep(1)
                continue
            if cursor is None:
                cursor = await asyncio.to_thread(read_batch, None)
            batch = await asyncio.to_thread(read_batch, cursor, tick > 0 and tick % 120 == 0)
            for seq, origin, payload in batch:
                if origin != source:
                    await deliver(payload)
                cursor = seq
            tick += 1
            await asyncio.sleep(0 if len(batch) == 100 else 0.5)
        except SQLAlchemyError:
            logger.warning("Workspace event relay disconnected, retrying")
            await asyncio.sleep(2)


def save(key, payload, version=None):
    with get_session_factory()() as db:
        db.execute(text("DELETE FROM workspace_actions WHERE expires_at<now()"))
        values = dict(k=key, p=json.dumps(payload), v=version)
        if version is None:
            db.execute(text("INSERT INTO workspace_actions(id,payload) VALUES(:k,CAST(:p AS jsonb))"), values)
        elif not db.scalar(
            text("""UPDATE workspace_actions SET payload=CAST(:p AS jsonb),version=version+1
                    WHERE id=:k AND version=:v AND expires_at>now() RETURNING version"""),
            values,
        ):
            raise ValueError("Another responder updated the action. Refresh before retrying.")
        db.commit()


def load(key):
    if str(key).startswith(("case:v1:", "receipt:v1:")):
        return None
    with get_session_factory()() as db:
        return db.execute(
            text("SELECT payload,version FROM workspace_actions WHERE id=:k AND expires_at>now()"),
            dict(k=key),
        ).first()


def plan_from(data):
    from app.engines.remediation_engine import RemediationPlan

    values = dict(data)
    for name in ("suggested_at", "executed_at"):
        if values[name]:
            values[name] = datetime.fromisoformat(values[name])
    return RemediationPlan(**values)


def record(session, plan):
    return dict(session={k: v for k, v in session.items() if k != "magic_link_token"}, plan=plan.to_dict())


class CoordinatedEngine:
    """Atomic version claims before simulation. Interrupted executions remain under review."""

    def __init__(self, engine):
        self.base = engine
        self.bandit = engine.bandit

    def generate_plan(self, *args, **kwargs):
        engine = type(self.base)()
        plan = engine.generate_plan(*args, **kwargs)
        save(plan.plan_id, dict(plan=plan.to_dict()))
        return plan

    def get_plan(self, plan_id):
        item = load(plan_id)
        return plan_from(item.payload["plan"]) if item and "session" not in item.payload else None

    def get_plans_for_incident(self, incident_id):
        with get_session_factory()() as db:
            rows = db.scalars(
                text("""SELECT payload FROM workspace_actions
                WHERE expires_at>now() AND payload->'plan'->>'incident_id'=:i"""),
                dict(i=str(incident_id)),
            )
            return [plan_from(row["plan"]) for row in rows]

    async def _execute(self, method, plan_id, *args, **kwargs):
        item = await asyncio.to_thread(load, plan_id)
        if not item or "session" in item.payload or item.payload["plan"]["status"] != "PENDING_APPROVAL":
            raise ValueError("No pending standalone plan.")
        engine = type(self.base)()
        plan = plan_from(item.payload["plan"])
        engine._plans[plan_id] = plan
        await asyncio.to_thread(
            save, plan_id, dict(plan={**plan.to_dict(), "status": "EXECUTION_CLAIMED"}), item.version
        )
        result = await getattr(engine, method)(plan_id, *args, **kwargs)
        await asyncio.to_thread(save, plan_id, dict(plan=result.to_dict()), item.version + 1)
        return result

    async def approve_and_execute(self, *args, **kwargs):
        return await self._execute("approve_and_execute", *args, **kwargs)

    async def execute_canary_with_safety_circuit_breaker(self, *args, **kwargs):
        return await self._execute("execute_canary_with_safety_circuit_breaker", *args, **kwargs)

    def create_governance_dossier(self, *args, **kwargs):
        engine = type(self.base)()
        session = engine.create_governance_dossier(*args, **kwargs)
        save(session["session_id"], record(session, engine.get_plan(session["plan_id"])))
        return session

    def _ensure_governance_store(self):
        return self

    def _restore(self, key):
        item = load(key)
        if not item or "session" not in item.payload:
            raise ValueError("Dossier missing or expired.")
        engine = type(self.base)()
        session = item.payload["session"]
        session["magic_link_token"] = engine._compute_hmac_token(
            key, session["incident_id"], session["nonce"]
        )
        engine._ensure_governance_store()[key] = session
        plan = plan_from(item.payload["plan"])
        engine._plans[plan.plan_id] = plan
        return engine, session, plan, item.version

    def get(self, key):
        try:
            return self._restore(key)[1]
        except ValueError:
            return None

    def append_delivery(self, key, event):
        for _ in range(3):
            _, session, plan, version = self._restore(key)
            session["audit_trail"].append(event)
            try:
                save(key, record(session, plan), version)
                return
            except ValueError:
                continue
        raise ValueError("Refresh the dossier to verify delivery.")

    def _change(self, method, session_id, **kwargs):
        engine, session, plan, v = self._restore(session_id)
        if session["nonce_used"]:
            raise ValueError("Dossier already claimed.")
        result = getattr(engine, method)(session_id, **kwargs)
        save(session_id, record(result, plan), v)
        return result

    def acknowledge_and_hold_timer(self, **kwargs):
        return self._change("acknowledge_and_hold_timer", **kwargs)

    def run_shadow_dry_run(self, **kwargs):
        return self._change("run_shadow_dry_run", **kwargs)

    async def _claim(self, method, session_id, **kwargs):
        engine, session, plan, v = await asyncio.to_thread(self._restore, session_id)
        if session["nonce_used"]:
            raise ValueError("Dossier already claimed.")

        # Underlying engine validates the token / pause state before invoking the canary.
        async def claimed():
            session.update(nonce_used=True, status="EXECUTION_CLAIMED")
            await asyncio.to_thread(save, session_id, record(session, plan), v)

        engine.before_canary = claimed
        result = await getattr(engine, method)(session_id, **kwargs)
        await asyncio.to_thread(save, session_id, record(result, plan), v + 1)
        return result

    async def approve_via_magic_link(self, **kwargs):
        return await self._claim("approve_via_magic_link", **kwargs)

    async def execute_break_glass_override(self, **kwargs):
        return await self._claim("execute_break_glass_override", **kwargs)
