import asyncio
from unittest.mock import Mock
import pytest
from app.services import continuity as service

SRC = "postgresql://app@east.invalid/app"
DST = "postgresql://aiops_sync:test@west.invalid/db?sslmode=verify-full&channel_binding=require"


@pytest.mark.parametrize("bad", [
    DST.replace("west", "east"), DST.replace("verify-full", "require"),
    DST.replace("aiops_sync", "aiops_app"), DST + "&host=untrusted",
    DST.replace("require", "disable"),
])
def test_reject_unsafe_archive(bad):
    with pytest.raises(ValueError):
        service.validate_target(SRC, bad)


def test_restricted_tables():
    service.validate_target(SRC, DST)
    assert not any(t.startswith("workspace") or "kafka" in t for t in service.TABLES)
    assert "password" not in service.ELIGIBLE and "viewer" in service.ELIGIBLE


@pytest.mark.asyncio
async def test_coalesce_and_republish_changes_during_transfer(monkeypatch):
    publisher = service.Publisher(Mock(DATABASE_URL=SRC, ARCHIVE_URL=DST))
    calls = []
    async def transfer(callback, source, destination):
        calls.append((source, destination))
        if len(calls) == 1:
            publisher.request(changed=True)
    async def immediate(_):
        return
    monkeypatch.setattr(asyncio, "to_thread", transfer)
    monkeypatch.setattr(asyncio, "sleep", immediate)
    publisher.request()
    publisher.request(changed=True)
    await publisher.task
    publisher.request()
    assert calls == [(SRC, DST), (SRC, DST)]
    assert publisher.task.done()
