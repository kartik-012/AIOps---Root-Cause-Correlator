import pytest
from fastapi import HTTPException
from app.api.v1.investigation import STEPS, PREFIX, drill_note


@pytest.mark.parametrize("step,allowed", STEPS.items())
def test_simulation_states(step, allowed):
    for before in {"ready", *STEPS}:
        state = {"step": before, "actor": "alice"}
        if before in allowed:
            assert drill_note(state, step, "bob").startswith(PREFIX + step + " ")
        else:
            with pytest.raises(HTTPException) as failure:
                drill_note(state, step, "bob")
            assert failure.value.status_code == 409


@pytest.mark.parametrize("step", ["approve", "reject"])
def test_requires_other_reviewer(step):
    with pytest.raises(HTTPException) as failure:
        drill_note({"step": "propose", "actor": "alice"}, step, "alice")
    assert failure.value.status_code == 403

def test_real_versioned_approval(monkeypatch):
    import os
    from datetime import datetime
    from types import SimpleNamespace
    from uuid import uuid4
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session
    from app.api.v1 import investigation as api
    if os.getenv("ENVIRONMENT") != "test" or not os.getenv("DATABASE_URL", "").startswith("postgresql"):
        pytest.skip("Requires isolated PostgreSQL")
    engine = create_engine(os.environ["DATABASE_URL"])
    monkeypatch.setattr(api, "get_settings", lambda: SimpleNamespace(MULTI_USER=True))
    with engine.connect() as conn, conn.begin() as txn:
        with Session(bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False) as db:
            row = api.Incident(timestamp_start=datetime(2026, 1, 1))
            db.add(row)
            db.flush()
            users = {}
            for role in ["operator", "admin", "viewer"]:
                username = uuid4().hex
                users[role] = SimpleNamespace(state=SimpleNamespace(user={"username": username, "role": role}))
                db.execute(text("INSERT INTO workspace_users (username,role,password_hash) VALUES (:u,:r,'disabled')"),
                           {"u": username, "r": role})

            def post(role, version, action=None, note=""):
                return api.update_incident(row.id, api.Event(version=version, kind="note",
                                           simulation=action, note=note), users[role], db)

            def denied(status, *args):
                with pytest.raises(HTTPException) as exc:
                    post(*args)
                assert exc.value.status_code == status

            denied(403, "viewer", 0, "propose")
            denied(422, "operator", 0, None, PREFIX + "approve")
            assert post("operator", 0, "propose")["version"] == 1
            denied(403, "operator", 1, "approve")
            denied(409, "admin", 0, "reject")
            post("operator", 1, None, "Inspect trace")
            denied(403, "operator", 2, "approve")
            post("admin", 2, "reject")
            denied(409, "operator", 3, "run")
            post("operator", 3, "propose")
            post("admin", 4, "approve")
            post("operator", 5, "run")
            post("operator", 6, "verify")
            post("operator", 7, "rollback")
            final = api.team(db, row, users["viewer"].state.user)
            assert final["drill"]["step"] == "rollback"
            assert [r["version"] for r in final["events"]] == list(range(8, 0, -1))
            assert final["members"] == [] and final["phase"] == "open"
            assert db.scalar(text("SELECT count(*) FROM workspace_audit WHERE subject=:id"), {"id": str(row.id)}) == 8
        txn.rollback()
    engine.dispose()


def test_encoder_outage_reported(monkeypatch):
    import asyncio
    from app.services import semantic, copilot
    from app.config import Settings

    def offline(*args):
        raise RuntimeError("Encoder offline")

    monkeypatch.setattr(semantic, "rank", offline)
    reply = asyncio.run(copilot.infer(Settings(COPILOT_PROVIDER="semantic"),
                        copilot.REPLAY, "What changed?", True))
    assert reply["encoder_unavailable"] and reply["mode"] == "lookup" and reply["citations"]
