"""Incident investigation and versioned, role-checked team handoffs."""

from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, text

from app.api.v1.correlation import incident_with_detail
from app.config import get_settings
from app.dependencies import DBSession
from app.identity import audit, principal
from app.models.db_models import Incident
from app.services import casebook
from app.services.assessment import check_evidence, prior_matches, utc

router = APIRouter(prefix="/investigations")


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    version: int = Field(ge=0)
    kind: Literal["claim", "assign", "note", "monitor", "resolve", "reopen"]
    operation: UUID | None = None
    review: Literal["pin", "unpin", "correct", "accept", "decline", "capture", "confirm_fix", "dispute_fix"] | None = None
    target: int | None = Field(default=None, gt=0)
    evidence: UUID | None = None
    simulation: Literal["propose", "approve", "reject", "run", "verify", "rollback"] | None = None
    owner: str | None = Field(default=None, max_length=48)
    note: str = Field(default="", max_length=1000)


# Keep the append-only activity schema compatible with existing recovery sites.
# This namespace is reserved for the server. No runtime action is invoked.
PREFIX = "[Studio drill v1] "
STEPS = {
    "propose": {"ready", "reject", "rollback"},
    "approve": {"propose"},
    "reject": {"propose"},
    "run": {"approve"},
    "verify": {"run"},
    "rollback": {"approve", "run", "verify"},
}


def drill_state(db, incident_id):
    row = db.execute(text("""
        SELECT actor,note,version FROM incident_activity
        WHERE incident_id=:id AND kind='note' AND note LIKE :pattern
        ORDER BY version DESC LIMIT 1"""), {"id": incident_id, "pattern": PREFIX + "%"}).mappings().first()
    if not row:
        return {"step": "ready"}
    return {"step": row["note"][len(PREFIX):].split(" ", 1)[0],
            "actor": row["actor"], "version": row["version"]}


def drill_note(state, step, actor):
    if state["step"] not in STEPS[step]:
        raise HTTPException(409, "Review the latest simulation step.")
    if step in {"approve", "reject"} and state["actor"] == actor:
        raise HTTPException(403, "Another responder must review this proposal.")
    return PREFIX + step + " · RB-07 v1.1 · isolate candidate traffic in simulation only"


def state_for(row, latest):
    return {
        "version": latest["version"] if latest else 0,
        "phase": "resolved" if row.timestamp_end else (latest["phase"] if latest else "open"),
        "owner": latest["owner_name"] if latest else None,
    }


def transition(current, event, actor, role):
    if role not in {"admin", "operator"}:
        raise HTTPException(403, "Operator access required")
    if event.version != current["version"]:
        raise HTTPException(409, "A teammate updated this incident. Review their entry and retry.")
    owner, phase = current["owner"], current["phase"]
    kind = event.kind
    if kind == "note":
        if not event.note:
            raise HTTPException(422, "Enter a handoff note.")
        return owner, phase
    if phase == "resolved" and kind != "reopen":
        raise HTTPException(409, "Reopen this incident before changing it.")
    if owner and owner != actor and role != "admin":
        raise HTTPException(403, "Only the current owner or an administrator can make this change.")
    if kind == "claim":
        return actor, "investigating" if phase == "open" else phase
    if kind == "assign" and event.owner and event.note:
        return event.owner, "investigating" if phase == "open" else phase
    if kind == "monitor" and phase == "investigating" and event.note:
        return owner, "monitoring"
    if kind == "resolve" and phase == "monitoring" and event.note:
        return owner, "resolved"
    if kind == "reopen" and phase == "resolved" and event.note:
        return actor, "investigating"
    raise HTTPException(422, "Choose a valid transition and include a note.")


def team(db, row, user):
    if not user or db.get_bind().dialect.name != "postgresql":
        return None
    # One snapshot for the visible history, pins and the latest drill, even during edits.
    recovery = getattr(get_settings(), "RECOVERY_ONLY", False)
    projection = "NULL::jsonb" if recovery else (
        "(SELECT payload FROM workspace_actions WHERE id=:book AND expires_at>now())"
    )
    activity, latest, book = db.execute(text(f"""
        SELECT (SELECT jsonb_agg(e ORDER BY e.version DESC) FROM (
          SELECT version,actor,kind,phase,owner_name,note,occurred_at
          FROM incident_activity WHERE incident_id=:id ORDER BY version DESC LIMIT 50
        ) e), (SELECT jsonb_build_object('actor',actor,'version',version,'note',note)
          FROM incident_activity WHERE incident_id=:id AND kind='note' AND note LIKE :pattern
          ORDER BY version DESC LIMIT 1), {projection}
    """), {"id":row.id,"pattern":PREFIX+"%","book":casebook.key(row.id)}).one()
    events = activity or []
    drill = {"step":"ready"}
    if latest:
        drill = {"step": latest["note"][len(PREFIX):].split(" ",1)[0],
                 "actor":latest["actor"], "version":latest["version"]}
    members = []
    if user["role"] != "viewer":
        members = db.scalars(text("""SELECT username FROM workspace_users
            WHERE active AND role IN ('admin','operator') ORDER BY username""")).all()
    return {**state_for(row, events[0] if events else None), "members":members, "events":events,
            "drill":drill, "casebook":None if recovery else book or {}}


@router.get("/{incident_id}")
def investigate(incident_id: UUID, request: Request, db: DBSession):
    result = incident_with_detail(db, incident_id)
    if not result:
        raise HTTPException(404, "Stored incident not found")
    row, detail = result
    user = getattr(request.state, "user", None)
    return {
        "incident": detail,
        "assessment": check_evidence(db, row, detail),
        "previous": prior_matches(db, row),
        "resolved_matches": prior_matches(db, row, resolved=True, reviews=bool(user) and not getattr(get_settings(), "RECOVERY_ONLY", False)),
        "team": team(db, row, user),
        "environment": row.environment,
        "recorded": utc(row.created_at),
    }


@router.post("/{incident_id}/activity", status_code=201)
def update_incident(incident_id: UUID, event: Event, request: Request, db: DBSession):
    actor = principal(request)
    if not get_settings().MULTI_USER or db.get_bind().dialect.name != "postgresql":
        raise HTTPException(403, "Team actions require individual accounts")
    role = db.scalar(
        text("SELECT role FROM workspace_users WHERE username=:u AND active FOR SHARE"), {"u": actor}
    )
    row = db.scalar(select(Incident).where(Incident.id == incident_id).with_for_update())
    if not row:
        raise HTTPException(404, "Stored incident not found")
    if role not in {"operator", "admin"} or getattr(get_settings(), "RECOVERY_ONLY", False):
        raise HTTPException(403, "Operator access required.")
    operation = casebook.receipt_key(incident_id, actor, event.operation) if event.operation else None
    digest = casebook.fingerprint(event)
    existing = casebook.result(db, operation, digest)
    if existing:
        return existing
    latest = (
        db.execute(
            text("""SELECT version,phase,owner_name FROM incident_activity
        WHERE incident_id=:id ORDER BY version DESC LIMIT 1"""),
            {"id": incident_id},
        )
        .mappings()
        .first()
    )
    if event.version != (latest["version"] if latest else 0):
        raise HTTPException(409, "Review the latest activity first.")
    if event.review:
        if len(event.note) > 850:
            raise HTTPException(422, "Limit the correction to 850 characters.")
        book = casebook.get(db, incident_id)
        event.note = casebook.annotate(db, row, book, event, actor)
        casebook.store(db, incident_id, book)
    elif event.target or event.evidence:
        raise HTTPException(422, "Select a review operation.")
    if event.note.startswith(PREFIX):
        raise HTTPException(422, "Reserved simulation prefix.")
    if event.simulation:
        if event.kind != "note" or event.note or event.owner:
            raise HTTPException(422, "Simulation events must be separate from team changes.")
        event.note = drill_note(drill_state(db, incident_id), event.simulation, actor)
    owner, phase = transition(state_for(row, latest), event, actor, role)
    if event.kind == "assign" and not db.scalar(
        text("""SELECT 1 FROM workspace_users
            WHERE username=:u AND active AND role IN ('admin','operator') FOR SHARE"""),
        {"u": owner},
    ):
        raise HTTPException(422, "Select an active responder")
    if event.kind == "resolve":
        now = datetime.now(timezone.utc)
        if utc(row.timestamp_start) > now:
            raise HTTPException(409, "Check the incident start time before resolving.")
        row.timestamp_end = now.replace(tzinfo=None)
        row.resolution_action = event.note
    elif event.kind == "reopen":
        row.timestamp_end = None
        row.resolution_action = None
    if event.kind in {"resolve", "reopen"}:
        book = casebook.get(db, incident_id)
        book.pop("resolution", None)
        if event.kind == "resolve":
            book["resolution"] = {"version": event.version + 1, "actor": actor,
                                  "ended": utc(row.timestamp_end).isoformat(), "status": "pending"}
        casebook.store(db, incident_id, book)
    db.execute(
        text("""INSERT INTO incident_activity
        (incident_id,version,actor,kind,phase,owner_name,note)
        VALUES (:id,:version,:actor,:kind,:phase,:owner,:note)"""),
        dict(
            id=incident_id,
            version=event.version + 1,
            actor=actor,
            kind=event.kind,
            phase=phase,
            owner=owner,
            note=event.note,
        ),
    )
    response = {"version": event.version + 1, "phase": phase, "owner": owner}
    casebook.remember(db, operation, digest, response)
    audit(db, actor, "incident." + (event.review or event.kind), str(incident_id))
    db.commit()
    return response
