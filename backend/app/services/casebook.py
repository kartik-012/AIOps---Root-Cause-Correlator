"""Versioned case metadata. Stored inside the same transaction as incident activity."""
import hashlib
import json
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select, text
from app.models.db_models import ServiceDependency, Anomaly


def key(incident):
    return f"case:v1:{incident}"


def get(db, incident):
    return db.scalar(text("""
        SELECT payload FROM workspace_actions WHERE id=:id AND expires_at>now()
    """), {"id": key(incident)}) or {}


def store(db, incident, data):
    db.execute(text("""
        INSERT INTO workspace_actions (id,payload,expires_at)
        VALUES(:id, CAST(:payload AS jsonb), 'infinity')
        ON CONFLICT (id) DO UPDATE SET payload=excluded.payload,
        version=workspace_actions.version+1,expires_at='infinity'
    """), {"id": key(incident), "payload": json.dumps(data)})


def snapshot(db, services, origin):
    edges = db.execute(select(ServiceDependency.from_service_id, ServiceDependency.to_service_id)
                       .where(ServiceDependency.from_service_id.in_(services),
                              ServiceDependency.to_service_id.in_(services))).all()
    return {"origin": origin, "at": datetime.now(timezone.utc).isoformat(),
            "edges": [{"from": str(a), "to": str(b)} for a, b in sorted(edges)]}


def receipt_key(incident_id, actor, op):
    return f"receipt:v1:{incident_id}:{actor}:{op}"


def fingerprint(event):
    return hashlib.sha256(event.model_dump_json().encode()).hexdigest()


def result(db, key, digest):
    if not key:
        return None
    saved = db.scalar(text("SELECT payload FROM workspace_actions WHERE id=:k AND expires_at>now()"),
                      {"k": key})
    if not saved:
        return None
    if saved.get("fingerprint") != digest:
        raise HTTPException(409, "Operation ID already used for a different update.")
    return saved["result"]


def remember(db, key, digest, response):
    if key:
        db.execute(text("""
            INSERT INTO workspace_actions(id,payload,expires_at)
            VALUES(:k,CAST(:json AS jsonb),now()+interval '7 days')
            ON CONFLICT (id) DO UPDATE SET payload=excluded.payload,expires_at=excluded.expires_at
            WHERE workspace_actions.expires_at<=now()
        """), {"k": key, "json": json.dumps({"fingerprint": digest, "result": response})})


def annotate(db, row, data, event, actor):
    version = event.version + 1
    action = event.review
    if event.kind != "note" or event.owner or event.simulation:
        raise HTTPException(422, "Submit a separate review action.")
    if action in {"pin", "unpin"}:
        if not event.target or event.note or event.evidence:
            raise HTTPException(422, "Select the decision to pin.")
        target = db.execute(text("""
            SELECT version,actor,note,kind,occurred_at FROM incident_activity
            WHERE incident_id=:i AND version=:v
        """), {"i": row.id, "v": event.target}).mappings().first()
        if not target:
            raise HTTPException(404, "Decision unavailable.")
        pins = data.setdefault("pins", {})
        ref = str(event.target)
        if action == "pin":
            if len(pins) >= 5 or ref in pins:
                raise HTTPException(409, "Select an unpinned decision and keep at most five pins.")
            pins[ref] = {"actor": target["actor"], "note": target["note"] or target["kind"],
                         "at": target["occurred_at"].isoformat(), "pinned_by": actor}
        elif pins.pop(ref, None) is None:
            raise HTTPException(409, "Decision is not pinned.")
        return f"{action.title()} · activity v{event.target}"
    if action == "correct":
        if not event.note or event.target or not event.evidence:
            raise HTTPException(422, "Include a correction and an incident signal.")
        signal = db.scalar(select(Anomaly.id).where(Anomaly.id == event.evidence,
                                                   Anomaly.incident_id == row.id))
        if signal is None:
            raise HTTPException(422, "Choose an observation from this incident.")
        if data.get("correction", {}).get("status") == "pending":
            raise HTTPException(409, "Review the previous correction first.")
        data["correction"] = {"version": version, "actor": actor, "signal": str(signal),
                              "status": "pending", "note": event.note}
        return f"Correction · signal {signal} · {event.note}"
    if action in {"accept", "decline"}:
        item = data.get("correction", {})
        if not event.target or event.evidence or event.note:
            raise HTTPException(422, "Choose the pending correction.")
        if item.get("version") != event.target or item.get("status") != "pending":
            raise HTTPException(409, "Correction is no longer pending.")
        if actor == item["actor"]:
            raise HTTPException(403, "A different responder must review the correction.")
        item.update(status="accepted" if action == "accept" else "declined",
                    reviewer=actor, review_version=version)
        return f"Correction v{event.target} · {item['status']}"
    if action in {"confirm_fix", "dispute_fix"}:
        from app.services.assessment import utc
        item = data.get("resolution", {})
        if not event.target or not event.note or event.evidence:
            raise HTTPException(422, "Choose a resolution and describe the recovery check.")
        if (not row.timestamp_end or item.get("ended") != utc(row.timestamp_end).isoformat()
                or item.get("status") != "pending" or item.get("version") != event.target):
            raise HTTPException(409, "This resolution is no longer awaiting review.")
        if actor == item["actor"]:
            raise HTTPException(403, "Another responder must review this resolution.")
        item.update(reviewer=actor, review_version=version, note=event.note,
                    status="confirmed" if action == "confirm_fix" else "disputed")
        return f"Resolution v{event.target} · {item['status']} · {event.note}"
    if action == "capture":
        if event.target or event.evidence or event.note:
            raise HTTPException(422, "Capture takes no additional fields.")
        if "graph" in data:
            raise HTTPException(409, "The graph is already captured.")
        services = set(db.scalars(text("""
            SELECT service_id FROM incident_affected_services WHERE incident_id=:id
            UNION SELECT service_id FROM anomalies WHERE incident_id=:id
        """), {"id": row.id}))
        if row.root_cause_service_id:
            services.add(row.root_cause_service_id)
        data["graph"] = snapshot(db, services, "manual")
        return "Captured current service dependencies for future comparison."
    raise HTTPException(422, "Unknown review action.")
