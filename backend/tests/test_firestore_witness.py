"""Exercise the optional witness with a local HTTP transport and no cloud access."""
from unittest.mock import Mock
from uuid import uuid4

import httpx
import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.services.failback import Failback, P, S, W, Version, advance, latest
from app.services.firestore_witness import FirestoreWitness, PendingVote, mounted_token, values

URL = "firestore://project-test/recovery"
STAMP = (7, str(uuid4()))


def test_conditional_write_and_lost_race():
    current = {"fields": values(*STAMP), "updateTime": "v1"}

    def server(req):
        assert req.url.host == "firestore.googleapis.com"
        assert req.headers["authorization"] == "Bearer temporary"
        if req.method == "GET":
            return httpx.Response(200, json=current)
        assert req.method == "PATCH"
        if req.url.params.get("currentDocument.updateTime") != current["updateTime"]:
            return httpx.Response(412)
        current["updateTime"] = "v2"
        return httpx.Response(200, json=current)

    voter = FirestoreWitness(URL, lambda: "temporary", httpx.MockTransport(server))
    first = PendingVote(voter, STAMP, voter.read()[1])
    second = PendingVote(voter, STAMP, voter.read()[1])
    for change in (first, second):
        advance(change, W, (8, str(uuid4())))
    first.commit()
    with pytest.raises(SQLAlchemyError):
        second.commit()
    with pytest.raises(SQLAlchemyError):
        advance(first, W, STAMP)


@pytest.mark.parametrize("code", [302, 401, 403, 404, 429, 500])
def test_witness_failure_blocks_progress(code):
    transport = httpx.MockTransport(lambda _: httpx.Response(code, text="private"))
    with pytest.raises(SQLAlchemyError) as error:
        FirestoreWitness(URL, lambda: "temporary", transport).read()
    assert "private" not in str(error.value)


def test_newer_witness_rejects_agreeing_stale_pair():
    peer = Version(*STAMP, False)
    with pytest.raises(SQLAlchemyError):
        latest({P: Version(*STAMP, True), S: peer, W: Version(8, str(uuid4()), True)})
    router = Failback.__new__(Failback)
    router.control = {W: FirestoreWitness(URL)}
    router.reconcile = Mock(side_effect=SQLAlchemyError("ahead"))
    with pytest.raises(SQLAlchemyError, match="ahead"):
        router.select()


def test_token_reload_and_path_validation(tmp_path, monkeypatch):
    for bad in ("firestore://example.invalid/test", URL + "/extra", URL + "?key=1", URL + "#bad"):
        with pytest.raises(ValueError):
            FirestoreWitness(bad)
    path = tmp_path / "access"
    monkeypatch.setenv("WITNESS_TOKEN_FILE", str(path))
    with pytest.raises(SQLAlchemyError):
        mounted_token()
    for token in ["one", "two"]:
        path.write_text(token)
        assert mounted_token() == token


def test_missing_or_malformed_fields():
    for fields in [{}, {"epoch": {"integerValue": "8"}}, {**values(*STAMP), "unexpected": True}]:
        reply = httpx.Response(200, json={"fields": fields, "updateTime": "v1"})
        with pytest.raises(SQLAlchemyError):
            FirestoreWitness(URL, lambda: "temporary", httpx.MockTransport(lambda _: reply)).read()


def test_rotation_during_read_and_ambiguous_write():
    calls = []
    credentials = iter(["expired", "renewed", "renewed"])

    def respond(req):
        calls.append(req.method)
        if req.method == "PATCH":
            raise httpx.ReadTimeout("lost acknowledgement")
        if req.headers["authorization"] == "Bearer expired":
            return httpx.Response(401)
        return httpx.Response(200, json={"fields": values(*STAMP), "updateTime": "v2"})

    voter = FirestoreWitness(URL, lambda: next(credentials), httpx.MockTransport(respond))
    version, rev = voter.read()
    assert version == Version(*STAMP, True)
    with pytest.raises(SQLAlchemyError):
        voter.compare_and_set(rev, STAMP)
    assert calls == ["GET", "GET", "PATCH"]
