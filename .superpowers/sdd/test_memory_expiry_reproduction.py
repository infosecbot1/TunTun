"""Ignored diagnostic only: real synthetic SQLCipher, no production changes."""

from datetime import timedelta
import socket
import subprocess
from uuid import uuid4

import pytest

from tests.integration.memory import test_sql_memory as fixture
from tuntun_contracts.memory import DecideMemoryProposal, MemoryKind, MemoryReadContext
from tuntun_core.adapters.sqlcipher.local_memory import (
    LocalMemoryProposalService,
    LocalMemoryQueryService,
)
from tuntun_core.adapters.sqlcipher.memory_repository import SqlMemoryRepository
from tuntun_core.services.storage_time import utc_storage


memory_database = fixture.memory_database


@pytest.fixture(autouse=True)
def forbid_external_io(monkeypatch):
    def denied(*args, **kwargs):
        raise AssertionError("diagnostic attempted external I/O")

    for name in ("connect", "connect_ex", "bind", "listen"):
        monkeypatch.setattr(socket.socket, name, denied)
    monkeypatch.setattr(socket, "getaddrinfo", denied)
    monkeypatch.setattr(subprocess, "Popen", denied)


def decision_and_auth(draft, *, edit):
    command = DecideMemoryProposal(
        proposal_id=draft.proposal_id,
        decision="approve",
        edited_content=fixture._content(MemoryKind.SEMANTIC, 2) if edit else None,
        expected_version=1,
    )
    if not edit:
        return command, fixture._auth(proposal_id=draft.proposal_id)
    commitment = fixture._decision_commitment(command)
    return (
        command.model_copy(update={"decision_parameter_commitment": commitment}),
        fixture._auth(
            "memory.edit_approve",
            proposal_id=draft.proposal_id,
            parameter_commitment=commitment,
        ),
    )


@pytest.mark.asyncio
async def test_finite_expiry_is_enforced_without_replacement(memory_database):
    clock = fixture._Clock()
    factory = fixture._uow_factory(memory_database)
    repository = SqlMemoryRepository(factory, clock)
    queries = LocalMemoryQueryService(factory, clock)
    expiry = fixture.NOW + timedelta(days=90)
    try:
        record = await repository.create(fixture._approved_memory(valid_until=expiry))
        assert record.valid_until == expiry
        clock.current = expiry
        records = await queries.query(
            fixture._query(),
            MemoryReadContext(
                household_id=fixture.HOUSEHOLD_ID,
                actor_subject_id=fixture.SUBJECT_ID,
            ),
        )
        assert records == ()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("edit", [False, True], ids=["approve", "edit_approve"])
async def test_replacement_preserves_finite_expiry(memory_database, edit):
    clock = fixture._Clock()
    factory = fixture._uow_factory(memory_database)
    repository = SqlMemoryRepository(factory, clock)
    service = LocalMemoryProposalService(
        factory, repository, clock,
        decision_parameter_verifier=fixture._decision_verifier(),
    )
    queries = LocalMemoryQueryService(factory, clock)
    expiry = fixture.NOW + timedelta(days=90)
    try:
        created = await repository.create(fixture._approved_memory(valid_until=expiry))
        assert created.valid_until == expiry
        draft = fixture._draft(proposal_id=uuid4(), operation="replace").model_copy(
            update={
                "target_memory_id": created.memory_id,
                "expected_version": created.version,
            },
        )
        staged = await service.stage(draft, fixture._context())
        assert staged.status == "pending"
        command, auth = decision_and_auth(draft, edit=edit)
        decided = await service.decide(command, auth)
        assert decided.status == "approved"
        with memory_database.engine.connect() as connection:
            row = connection.exec_driver_sql(
                "SELECT version,valid_until FROM memory_records WHERE memory_id=?",
                (str(created.memory_id),),
            ).one()
        assert row.version == 2
        clock.current = expiry
        records_after_original_expiry = await queries.query(
            fixture._query(),
            MemoryReadContext(
                household_id=fixture.HOUSEHOLD_ID,
                actor_subject_id=fixture.SUBJECT_ID,
            ),
        )
        observed = (row.valid_until, len(records_after_original_expiry))
        assert observed == (utc_storage(expiry), 0), (
            "replacement must keep the stored deadline and exclude the record at expiry; "
            f"actual (stored deadline, readable records)={observed!r}"
        )
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_new_episodic_proposal_gets_accepted_180_day_default(memory_database):
    clock = fixture._Clock()
    factory = fixture._uow_factory(memory_database)
    repository = SqlMemoryRepository(factory, clock)
    service = LocalMemoryProposalService(
        factory, repository, clock,
        decision_parameter_verifier=fixture._decision_verifier(),
    )
    try:
        draft = fixture._draft(proposal_id=uuid4()).model_copy(
            update={"content": fixture._content(MemoryKind.EPISODIC, 1)},
        )
        await service.stage(draft, fixture._context())
        command, auth = decision_and_auth(draft, edit=False)
        decided = await service.decide(command, auth)
        assert decided.status == "approved"
        with memory_database.engine.connect() as connection:
            row = connection.exec_driver_sql(
                "SELECT kind,created_at,valid_until FROM memory_records "
                "WHERE approved_proposal_id=?",
                (str(draft.proposal_id),),
            ).one()
        assert row.kind == "episodic"
        assert row.created_at == utc_storage(fixture.NOW)
        assert row.valid_until == utc_storage(fixture.NOW + timedelta(days=180))
    finally:
        await factory.aclose()
