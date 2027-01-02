from datetime import datetime, timedelta
from types import SimpleNamespace as Item
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.api.v1.investigation import Event, transition
from app.services.assessment import check_evidence


@pytest.mark.parametrize(
    "kind,role,actor,version,note,status",
    [
        ("note", "viewer", "alex", 2, "hi", 403),
        ("note", "operator", "alex", 2, "  ", 422),
        ("claim", "operator", "alex", 1, "", 409),
        ("monitor", "operator", "kim", 2, "passed", 403),
        ("resolve", "admin", "kim", 2, "passed", 422),
        ("reopen", "operator", "alex", 2, "passed", 422),
        ("assign", "operator", "alex", 2, "", 422),
    ],
)
def test_rejected_update(kind, role, actor, version, note, status):
    state = dict(version=2, phase="investigating", owner="alex")
    with pytest.raises(HTTPException) as exc:
        transition(state, Event(kind=kind, version=version, note=note), actor, role)
    assert exc.value.status_code == status


def test_non_owner_can_document_without_reassigning():
    state = dict(version=2, phase="investigating", owner="alex")
    assert transition(state, Event(kind="note", version=2, note="trace"), "kim", "operator") == (
        "alex",
        "investigating",
    )


@pytest.mark.parametrize("delay,order", [(-1, "support"), (0, "missing"), (1, "conflict")])
def test_evidence_precedence_and_cyclic_graph(delay, order):
    db = Mock()
    root, upstream, edge = uuid4(), uuid4(), uuid4()
    now = datetime(2026, 1, 2, 0, 0, 0)
    db.execute.return_value.all.return_value = [(edge, upstream, now), (upstream, root, None), (upstream, edge, now)]
    db.scalar.return_value = Item(deployed_at=now - timedelta(seconds=15), git_sha="acb124")
    row = Item(
        root_cause_service_id=root,
        timestamp_start=now,
        environment="training",
        root_cause_type="cpu_spike",
        is_multi_root_cause=True,
        was_false_positive=True,
    )
    detail = Item(
        root_cause_service_name="origin",
        affected_services=[Item(service_id=i, service_name=str(i)) for i in (root, upstream, edge)],
        anomalies=[
            Item(service_id=upstream, detected_at=now),
            Item(service_id=root, detected_at=now + timedelta(seconds=delay)),
        ],
    )
    result = check_evidence(db, row, detail)
    assert [c["state"] for c in result["checks"]] == [
        order,
        "support",
        "context",
        "conflict",
        "conflict",
    ]
    assert "15 seconds" in result["checks"][2]["text"]
    assert "request rate" in result["test"]
    db.execute.return_value.all.return_value = [(root, upstream, now)]
    detail.anomalies = []
    db.scalar.return_value = None
    assert [c["state"] for c in check_evidence(db, row, detail)["checks"]][:3] == [
        "missing",
        "conflict",
        "missing",
    ]
