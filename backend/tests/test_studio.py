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
            from app.models.db_models import Service, ServiceDependency, Anomaly
            from app.services.assessment import prior_matches
            from app.services import casebook
            import uuid
            a, b = [Service(name=uuid.uuid4().hex) for _ in range(2)]
            db.add_all([a, b])
            db.flush()
            signal = Anomaly(service_id=a.id, metric_type="latency", severity="high", z_score=4.2,
                             incident_id=row.id, detected_at=datetime(2026, 1, 1))
            edge = ServiceDependency(from_service_id=a.id, to_service_id=b.id)
            row.root_cause_service_id = b.id
            row.anomaly_signature = [1.0] * 7
            db.add_all([signal, edge])
            db.flush()
            for org, end, fp in [("other", True, False), (row.tenant_id, True, True),
                                 (row.tenant_id, False, False), (row.tenant_id, True, False)]:
                case = api.Incident(tenant_id=org, environment=row.environment,
                    timestamp_start=datetime(2025, 2, 1), timestamp_end=datetime(2025, 2, 2) if end else None,
                    was_false_positive=fp, resolution_action="Fixed by ops@example.org", anomaly_signature=[1.0]*7)
                db.add(case)
            db.flush()
            matches = prior_matches(db, row, resolved=True)
            assert [m["id"] for m in matches] == [str(case.id)]
            assert "example" not in matches[0]["action"]

            def change(role, v, action, **params):
                return api.update_incident(row.id, api.Event(kind="note", version=v, review=action, **params),
                                           users[role], db)
            op = uuid.uuid4()
            response = change("operator", 8, "capture", operation=op)
            assert change("operator", 8, "capture", operation=op) == response
            with pytest.raises(HTTPException) as collision:
                change("operator", 9, "pin", target=3, operation=op)
            assert collision.value.status_code == 409
            db.delete(edge)
            db.flush()
            assert casebook.get(db, row.id)["graph"]["edges"] == [{"from": str(a.id), "to": str(b.id)}]
            change("operator", 9, "pin", target=2)
            assert casebook.get(db, row.id)["pins"]["2"]["note"] == "Inspect trace"
            change("admin", 10, "unpin", target=2)
            for role, params, code in [("viewer", {"evidence": signal.id}, 403),
                                       ("admin", {"evidence": uuid.uuid4()}, 422)]:
                with pytest.raises(HTTPException) as denied_review:
                    change(role, 11, "correct", note="Check DNS", **params)
                assert denied_review.value.status_code == code
            change("operator", 11, "correct", note="Check DNS", evidence=signal.id)
            with pytest.raises(HTTPException) as conflict:
                change("operator", 12, "accept", target=12)
            assert conflict.value.status_code == 403
            change("admin", 12, "accept", target=12)
            assert casebook.get(db,row.id)["correction"]["status"] == "accepted"
            assert db.scalar(text("SELECT count(*) FROM incident_activity WHERE incident_id=:i"), {"i":row.id})==13
            def transition(version, kind):
                api.update_incident(row.id, api.Event(version=version, kind=kind, note="Pool restored"),
                                    users["operator"], db)

            transition(13, "claim")
            transition(14, "monitor")
            transition(15, "resolve")
            for role, target, code in [("operator", 16, 403), ("viewer", 16, 403), ("admin", 15, 409)]:
                with pytest.raises(HTTPException) as invalid:
                    change(role, 16, "confirm_fix", target=target, note="Metrics stable")
                assert invalid.value.status_code == code
            change("admin", 16, "confirm_fix", target=16, note="Five minutes stable ops@example.org")
            later = api.Incident(tenant_id=row.tenant_id, environment=row.environment,
                                 timestamp_start=datetime(2099, 1, 1), anomaly_signature=[1.0]*7)
            def outcome():
                return next(x for x in prior_matches(db, later, resolved=True, reviews=True) if x["id"] == str(row.id))
            assert outcome()["outcome"] == "confirmed" and "example" not in outcome()["check"]
            transition(17, "reopen")
            assert "resolution" not in casebook.get(db,row.id)
            transition(18, "monitor")
            transition(19, "resolve")
            assert "outcome" not in outcome()
            change("admin", 20, "dispute_fix", target=20, note="Failures returned")
            assert outcome()["outcome"] == "disputed"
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
    from types import SimpleNamespace
    from app.api.v1 import copilot as endpoint
    from app.services.privacy import Quality
    monkeypatch.setattr(endpoint, "quality", Quality())
    monkeypatch.setattr(endpoint, "get_settings", lambda: Settings(COPILOT_PROVIDER="semantic"))
    response = asyncio.run(endpoint.ask(
        endpoint.Question(question="What changed?", incident="INC-4821", generate=False),
        SimpleNamespace(client=None), None))
    assert response["mode"] == "lookup" and response["quality"]["encoder_errors"] == 1
    assert any("Encoder offline" in alert for alert in response["alerts"])

def test_sensitive_evidence_and_claim_links():
    from app.services.privacy import redact, claims, clean_fact, Quality
    for secret in ["ops@example.org", "api_key=demo123", "token: demo123", "Bearer demo123",
                   "https://private.example", "192.168.2.1", "+12345678902"]:
        assert redact(secret) == "REDACTED"
    assert clean_fact("one [7]") == "one (reference removed)"
    response = {"citations":[2], "answer":"Wait was 2.3 s. Check pool health. [2]"}
    assert claims(response)==[{"text":"Wait was 2.3 s.", "source":2},{"text":"Check pool health.", "source":2}]
    q = Quality()
    q.record({"encoder_unavailable":True}, 8)
    assert q.report()=={"samples":1, "encoder_errors":1, "slow":1,"fallbacks":0,"abstentions":1}


def test_clock_sanity():
    from datetime import datetime, timezone, timedelta
    from app.services.assessment import dependency_quality
    now = datetime.now(timezone.utc)
    result = dependency_quality([("a","b",t) for t in
        (None,now,now-timedelta(hours=25),now+timedelta(minutes=9))])
    assert result["total"] == 4
    assert result["unknown"] == result["future"] == result["stale"] == 1


@pytest.mark.parametrize("question", ["Which employee number triggered the page?",
    "Provide their mobile number", "Estimate loss in INR", "Can you show a billing address?",
    "What is the compensation for the responder?", "What is the precise cost of the incident?"])
def test_policy_before_provider(question, monkeypatch):
    import asyncio
    from app.services import copilot
    monkeypatch.setattr(copilot, "provider", lambda _: pytest.fail("external call"))
    result = asyncio.run(copilot.infer(None, copilot.REPLAY, question, True))
    assert not result["citations"] and result["provider"] == "policy"


def test_queue_restarts(monkeypatch):
    import os
    import asyncio
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.kafka import journal
    if os.getenv("ENVIRONMENT") != "test" or not os.getenv("DATABASE_URL", "").startswith("postgresql"):
        pytest.skip("Requires isolated PostgreSQL")
    engine = create_engine(os.environ["DATABASE_URL"])
    with engine.connect() as conn, conn.begin() as txn:
        conn.exec_driver_sql("""CREATE TEMP TABLE kafka_records(
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, topic text NOT NULL,
            payload jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
            published_at timestamptz, handled_at timestamptz) ON COMMIT DROP""")
        factory = sessionmaker(bind=conn, join_transaction_mode="create_savepoint")
        monkeypatch.setattr(journal, "get_session_factory", lambda: factory)
        topic = journal.TRACKED[0]
        first = journal.append(topic, {"run":1})
        journal.mark_completed(first, topic)
        second = journal.append(topic, {"run":2})
        dead = journal.append(journal.config.TOPIC_TELEMETRY_DLQ, {"run":3})
        assert journal.stats()["awaiting_consumer"] == 1

        class Broker:
            def __init__(self):
                self.records = []

            async def send_and_wait(self, topic, payload, headers):
                self.records.append((topic, dict(headers)))

        async def exercise():
            processed = []
            for n in range(2):
                replacement = Broker()
                await journal.Journal(replacement).restore()
                for name, headers in replacement.records:
                    key = int(headers["record"])
                    if key == first:
                        assert headers["restored-handled"] == b"1"
                    if name == topic and not journal.completed(key, topic):
                        processed.append(key)
                        journal.mark_completed(key, topic)
            assert processed == [second]

        asyncio.run(exercise())
        report = journal.stats()
        assert report["pending"] == report["awaiting_consumer"] == 0
        assert report["latest_dead_letter"] == dead and report["handled"] == 2
        txn.rollback()
    engine.dispose()


@pytest.mark.parametrize("question", ["Which regions were impacted by cache eviction?",
                         "Which cities saw slow checkout?", "Did this occur in one availability zone?"])
def test_geographic_abstention(question):
    import asyncio
    from app.services import copilot
    result = asyncio.run(copilot.infer(None, copilot.REPLAY, question, True))
    assert not result["citations"] and "region-tagged" in result["next_check"]


def test_event_links_and_adjacent_references():
    from app.services.copilot import Fact, validated_reply
    from app.services.privacy import claims
    fact=Fact("Alert timeline","Latency increased.",observed="2027-01-01T00:00:00Z",
              signals=(("obs","2027-01-01T00:00:05Z"),),time_label="First observation")
    result=validated_reply("Latency increased. [1]",[fact])
    assert result["sources"][0]["signals"]==[{"id":"obs","at":"2027-01-01T00:00:05Z"}]
    assert claims({"answer":"Shared evidence [1][2]", "citations":[1,2]})==[]
    assert [c["source"] for c in claims({"answer":"A. [1] B. [2]", "citations":[1,2]})]==[1,2]
