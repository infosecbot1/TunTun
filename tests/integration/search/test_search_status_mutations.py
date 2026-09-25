"""Real admitted source-less mutations in the bound original SQLCipher UoW."""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from copy import copy
from dataclasses import dataclass, fields, replace
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from sqlalchemy import event
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.search_status_repository import (
    SearchStatusEvidence,
    SearchStatusSourceUnavailable,
    SearchStatusWriteConflict,
    SqlSearchStatusRepository,
)
from tuntun_core.bootstrap.search_process_binding import _SearchProcessBinding
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.search.operation_handoff import _Cleanup, _OperationHandoff, _Record
from tuntun_core.services.search.status_lifecycle import SearchOperationKey
from tuntun_core.services.search.status_writes import (
    SearchStatusMutationPermit,
    SearchStatusStartPermit,
    _SearchStatusBridge,
    _SourceIds,
)
from tuntun_core.services.search.subject_binding import SearchSubjectSnapshot
from tuntun_core.services.sessions.manager import SessionAdmission
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
from tuntun_core.workflows.conversation import SearchCloseReason
from tuntun_testing.fake_clock import FakeClock  # type: ignore[import-untyped]

from tests.fixtures.search_subject_capture import search_subject_capture
from tests.integration.search.test_search_status_budget_writes import _Database, _database_at

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio

_NOW = datetime(2026, 9, 23, 1, 2, 3, 4, tzinfo=UTC)
_MAX_SEQUENCE = (1 << 63) - 1


@asynccontextmanager
async def _scratch_database(tmp_path: Path, name: str) -> AsyncIterator[_Database]:
    root = Path(os.path.realpath(tmp_path)) / name
    root.mkdir(mode=0o700)
    async with _database_at(root) as database:
        yield database


@pytest_asyncio.fixture
async def database(tmp_path: Path) -> AsyncIterator[_Database]:
    async with _scratch_database(tmp_path, "primary") as value:
        yield value


@pytest_asyncio.fixture
async def other_database(tmp_path: Path) -> AsyncIterator[_Database]:
    async with _scratch_database(tmp_path, "other") as value:
        yield value


@pytest.fixture
def route_clock() -> FakeClock:
    # The shared budget_evidence fixture requires this trusted clock dependency.
    return FakeClock(_NOW)


class _UnusedResources:
    """No external resources are created; these tests never claim cleanup proof."""

    async def close_turn(self, *, turn_id: UUID, reason: str) -> None:
        del turn_id, reason

    async def close_owned_turn(
        self,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        assert handoff.routes is self
        raise AssertionError("direct mutation fixture does not run owned route cleanup")


def _forbidden_receipt_factory():
    raise AssertionError("direct mutation fixture does not run receipt cleanup")


@dataclass(frozen=True, slots=True)
class _Owner:
    handoff: _OperationHandoff
    record: _Record
    repository: SqlSearchStatusRepository
    clock: FakeClock
    start: SearchStatusStartPermit
    originals: list[AsyncUnitOfWork]
    subject: SearchSubjectSnapshot


@asynccontextmanager
async def _owner(
    database: _Database,
    budget_evidence: BudgetEvidenceService,
    *,
    household_id: UUID | None = None,
) -> AsyncIterator[_Owner]:
    admission = SessionAdmission(
        household_id or uuid4(),
        uuid4(),
        context_session_id=uuid4(),
        one_turn_context=False,
    )
    tracker = PrivacyOperationTracker(None, max_turns=2)
    clock = FakeClock(_NOW)
    bridge = _SearchStatusBridge(process_epoch=database.process_epoch, clock=clock)
    bridge._configure_process_binding(
        _SearchProcessBinding(
            lease=database.process_lease,
            factory=database.factory,
            database=database.path,
            epoch=database.process_epoch,
        )
    )
    repository = SqlSearchStatusRepository(
        budget_evidence=budget_evidence, clock=clock, status=bridge._worker_facet()
    )
    originals: list[AsyncUnitOfWork] = []
    # Inline in the test task. No manual admission or private slot reset.
    async with search_subject_capture(
        database, clock, bridge, tracker, admission, originals=originals
    ) as capture:
        assert capture.context is not None and capture.subject is not None

        def resolve(turn_id):
            active = capture.sessions.active
            return active if active is not None and active.turn_id == turn_id else None

        handoff = _OperationHandoff(
            tracker,
            resolve,
            _UnusedResources(),
            _UnusedResources(),
            status=bridge,
            uow_factory=_forbidden_receipt_factory,
            status_repository=repository,
        )
        record = handoff.begin(admission.turn_id, provider_context=capture.context)
        capture.record = record
        yield _Owner(
            handoff,
            record,
            repository,
            clock,
            handoff.status_start(record),
            originals,
            capture.subject,
        )


def _owned_original(database: _Database, owner: _Owner) -> AsyncUnitOfWork:
    original = database.factory()
    owner.originals.append(original)
    return original


def _snapshot_in_uow(tx: UnitOfWorkProtocol) -> tuple[Any, ...]:
    """Whole scratch data inventory, including settings/accounting/source tables."""
    names = tx.exec_driver_sql(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    result = []
    for (name,) in names:
        quoted = '"' + name.replace('"', '""') + '"'
        columns = tx.exec_driver_sql(f"SELECT * FROM {quoted} LIMIT 0").keys()
        ordering = ",".join(str(index + 1) for index in range(len(columns)))
        rows = tx.exec_driver_sql(f"SELECT * FROM {quoted} ORDER BY {ordering}").fetchall()
        result.append((name, tuple(tuple(row) for row in rows)))
    return tuple(result)


async def _snapshot(database: _Database) -> tuple[Any, ...]:
    async with database.factory() as original:
        return await original.run_sync(_snapshot_in_uow)


async def _install(database: _Database, owner: _Owner) -> None:
    async with _owned_original(database, owner) as original:
        await original.run_sync(owner.repository.install_legacy_index_in_uow)
        await original.commit()
    rows = dict(await _snapshot(database))
    assert rows["search_status_coverage"] == ((1, 1, 1, "complete", 0, 0, 0),)


def _start_args(permit: SearchStatusStartPermit) -> dict[str, Any]:
    return {
        "household_id": permit._household_id,
        "operation_id": permit._operation_id,
        "turn_id": permit._turn_id,
        "context_session_id": permit._context_session_id,
        "admitted_at": permit._admitted_at,
    }


def _start_write(
    tx: UnitOfWorkProtocol,
    owner: _Owner,
    *,
    permit: SearchStatusStartPermit | None = None,
    changes: dict[str, Any] | None = None,
) -> tuple[UUID, UUID, int]:
    args = _start_args(owner.start)
    args.update(changes or {})
    key = owner.repository.start_in_uow(
        tx, **args, ownership=owner.start if permit is None else permit
    )
    assert type(key) is SearchOperationKey
    # Never return the custom validated key through run_sync quarantine.
    return key.household_id, key.operation_id, key.admission_sequence


def _mutation(owner: _Owner, event: str = "decision_entered") -> SearchStatusMutationPermit:
    return owner.handoff.status_mutation(owner.record, event=event, sources=_SourceIds())


def _transition_write(
    tx: UnitOfWorkProtocol,
    owner: _Owner,
    permit: SearchStatusMutationPermit,
    *,
    phase: str = "deciding",
    validation: bool = False,
    **changes: Any,
) -> int:
    args = {
        "key": permit._key,
        "expected_revision": permit._expected_revision,
        "phase": phase,
        "validation_entered": validation,
        "event": permit._event,
        "ownership": permit,
    }
    args.update(changes)
    revision = owner.repository.transition_in_uow(tx, **args)
    assert type(revision) is int
    return revision


def _cursor(owner: _Owner) -> tuple[Any, ...] | None:
    # Read actual acknowledged state; never write slot fields or make candidates.
    assert owner.record.status is not None
    cursor = owner.record.status.cursor
    if cursor is None:
        return None
    return (
        cursor.key,
        cursor.revision,
        cursor.phase,
        cursor.validation_entered,
        cursor.cleanup_complete,
        cursor.sources,
    )


async def _commit(
    database: _Database,
    owner: _Owner,
    permit: SearchStatusStartPermit | SearchStatusMutationPermit,
    write: Callable[[UnitOfWorkProtocol], Any],
) -> Any:
    previous = _cursor(owner)
    original = _owned_original(database, owner)
    try:
        async with original:
            owner.handoff.status_bind_transaction(owner.record, permit, original)
            result = await original.run_sync(write)
            assert _cursor(owner) == previous
            assert owner.handoff.status_acknowledge(owner.record, permit) == "unresolved"
            await original.commit()
            assert _cursor(owner) == previous
            assert owner.handoff.status_acknowledge(owner.record, permit) == "unresolved"
    finally:
        acknowledgment = owner.handoff.status_acknowledge(owner.record, permit)
    assert acknowledgment == "committed"
    return result


async def _start(database: _Database, owner: _Owner) -> SearchOperationKey:
    primitive_key = await _commit(database, owner, owner.start, lambda tx: _start_write(tx, owner))
    return SearchOperationKey(*primitive_key)


async def _reject(
    database: _Database,
    owner: _Owner,
    permit: SearchStatusStartPermit | SearchStatusMutationPermit,
    write: Callable[[UnitOfWorkProtocol], Any],
    error: type[PermissionError] = PermissionError,
) -> None:
    before = await _snapshot(database)
    cursor = _cursor(owner)

    def reject_in_worker(tx: UnitOfWorkProtocol) -> None:
        immediate_before = _snapshot_in_uow(tx)
        with pytest.raises(error):
            write(tx)
        # Check before outer rollback too: rejection must precede any SQL mutation.
        assert _snapshot_in_uow(tx) == immediate_before

    original = _owned_original(database, owner)
    try:
        async with original:
            owner.handoff.status_bind_transaction(owner.record, permit, original)
            await original.run_sync(reject_in_worker)
    finally:
        acknowledgment = owner.handoff.status_acknowledge(owner.record, permit)
    assert acknowledgment == "rolled_back"
    assert _cursor(owner) == cursor
    assert await _snapshot(database) == before


async def _assert_status(
    database: _Database,
    owner: _Owner,
    key: SearchOperationKey,
    *,
    revision: int,
    phase: str,
    transitioned_at: datetime,
) -> None:
    before = await _snapshot(database)
    rows = dict(before)
    assert rows["search_status_household"] == (
        (
            key.household_id.bytes,
            key.admission_sequence,
            key.operation_id.bytes,
            key.admission_sequence,
        ),
    )
    assert rows["search_status_current"] == (
        (
            key.household_id.bytes,
            key.operation_id.bytes,
            key.admission_sequence,
            owner.start._turn_id.bytes,
            owner.start._context_session_id.bytes,
            revision,
            phase,
            0,
            0,
            utc_storage(owner.start._admitted_at),
            utc_storage(transitioned_at),
            None,
            None,
            None,
            None,
        ),
    )
    assert rows["search_status_route_index"] == ()
    assert _cursor(owner) == (key, revision, phase, False, False, _SourceIds())

    def select(tx: UnitOfWorkProtocol) -> tuple[Any, ...]:
        changes = tx.exec_driver_sql("SELECT total_changes()").scalar_one()
        evidence = owner.repository.select_in_uow(tx, household_id=key.household_id)
        assert type(evidence) is SearchStatusEvidence
        assert evidence.operation_key == key
        assert evidence.legacy_route_key is None
        values = tuple(
            (key.household_id, key.operation_id, key.admission_sequence)
            if field.name == "operation_key"
            else getattr(evidence, field.name)
            for field in fields(evidence)
        )
        assert tx.exec_driver_sql("SELECT total_changes()").scalar_one() == changes
        return values

    async with _owned_original(database, owner) as original:
        values = await original.run_sync(select)
        # Commit the observer transaction, so its no-write assertion is substantive.
        await original.commit()
    observed = dict(
        zip((field.name for field in fields(SearchStatusEvidence)), values, strict=True)
    )
    expected = dict.fromkeys(observed)
    expected.update(
        ordering_kind="admission_sequence",
        operation_key=(key.household_id, key.operation_id, key.admission_sequence),
        admission_sequence=key.admission_sequence,
        revision=revision,
        phase=phase,
        validation_entered=False,
        turn_id=owner.start._turn_id,
        admitted_at=owner.start._admitted_at,
        transitioned_at=transitioned_at,
    )
    assert observed == expected
    assert await _snapshot(database) == before


async def _assert_binding(database: _Database, owner: _Owner, key: SearchOperationKey) -> None:
    before = await _snapshot(database)

    def verify(tx: UnitOfWorkProtocol) -> None:
        changes = tx.exec_driver_sql("SELECT total_changes()").scalar_one()
        bound = owner.repository._subject_bindings.require(
            tx,
            key=key,
            turn_id=owner.start._turn_id,
            admitted_at=owner.start._admitted_at,
        )
        assert bound.key == key
        assert bound.turn_id == owner.subject.turn_id == owner.start._turn_id
        assert bound.kind == owner.subject.kind == "verified"
        assert bound.subject_id == owner.subject.subject_id
        assert bound.generation == owner.subject.subject_authority_generation
        assert bound.profile_class is owner.subject.profile_class
        assert bound.process_epoch == database.process_epoch
        assert bound.admitted_at == owner.start._admitted_at
        assert (
            tx.exec_driver_sql(
                "SELECT COUNT(*) FROM search_operation_subject_bindings WHERE operation_id=?",
                (key.operation_id.bytes,),
            ).scalar_one()
            == 1
        )
        assert tx.exec_driver_sql("SELECT total_changes()").scalar_one() == changes

    original = _owned_original(database, owner)
    async with original:
        await original.run_sync(verify)
        await original.commit()
    assert original.terminal_release_complete
    assert original.transaction_outcome.state == "committed"
    assert original.transaction_outcome.exit_complete
    assert await _snapshot(database) == before


async def test_start_before_install_rejects_without_allocating(database, budget_evidence):
    async with _owner(database, budget_evidence) as owner:
        before = dict(await _snapshot(database))
        assert before["search_status_coverage"] == ((1, 1, 1, "incomplete", 0, None, None),)
        await _reject(
            database,
            owner,
            owner.start,
            lambda tx: _start_write(tx, owner),
            SearchStatusSourceUnavailable,
        )
        assert _cursor(owner) is None
        assert before["search_status_household"] == before["search_status_current"] == ()


async def test_real_admitted_start_allocates_once_and_selection_is_read_only(
    database,
    budget_evidence,
):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        before = dict(await _snapshot(database))
        key = await _start(database, owner)
        assert key == SearchOperationKey(owner.start._household_id, owner.start._operation_id, 1)
        await _assert_status(
            database, owner, key, revision=0, phase="starting", transitioned_at=_NOW
        )
        after = dict(await _snapshot(database))
        for table in before.keys() - {
            "search_status_household",
            "search_status_current",
            "search_operation_subject_bindings",
        }:
            assert after[table] == before[table]
        assert before["search_operation_subject_bindings"] == ()
        assert len(after["search_operation_subject_bindings"]) == 1
        await _assert_binding(database, owner, key)
        next_permit = _mutation(owner)
        assert next_permit._key == key and next_permit._expected_revision == 0


class _ForcedRollback(Exception):
    pass


async def _rollback(
    database: _Database,
    owner: _Owner,
    permit: SearchStatusStartPermit | SearchStatusMutationPermit,
    write: Callable[[UnitOfWorkProtocol], Any],
) -> None:
    before = await _snapshot(database)
    cursor = _cursor(owner)
    original = _owned_original(database, owner)
    with pytest.raises(_ForcedRollback):
        try:
            async with original:
                owner.handoff.status_bind_transaction(owner.record, permit, original)
                await original.run_sync(write)
                assert _cursor(owner) == cursor
                assert owner.handoff.status_acknowledge(owner.record, permit) == "unresolved"
                raise _ForcedRollback
        finally:
            acknowledgment = owner.handoff.status_acknowledge(owner.record, permit)
    assert acknowledgment == "rolled_back"
    assert _cursor(owner) == cursor
    assert await _snapshot(database) == before


async def test_start_rollback_same_permit_retry_allocates_sequence_one(database, budget_evidence):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        await _rollback(database, owner, owner.start, lambda tx: _start_write(tx, owner))
        assert _cursor(owner) is None
        with pytest.raises(PermissionError):
            _mutation(owner)
        owner.handoff.status_retry(owner.record, owner.start)
        assert owner.handoff.status_start(owner.record) is owner.start
        key = await _start(database, owner)
        assert key.admission_sequence == 1
        await _assert_status(
            database, owner, key, revision=0, phase="starting", transitioned_at=_NOW
        )


@pytest.mark.parametrize(
    "field",
    [
        "household_id",
        "operation_id",
        "turn_id",
        "context_session_id",
        "admitted_at",
    ],
)
async def test_start_rejects_each_changed_admission_argument(database, budget_evidence, field):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        replacement = (
            owner.start._admitted_at - timedelta(microseconds=1)
            if field == "admitted_at"
            else uuid4()
        )
        await _reject(
            database,
            owner,
            owner.start,
            lambda tx: _start_write(tx, owner, changes={field: replacement}),
        )


async def test_copied_start_permit_cannot_reach_first_repository_write(database, budget_evidence):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        copied = copy(owner.start)
        assert copied is not owner.start
        await _reject(
            database, owner, owner.start, lambda tx: _start_write(tx, owner, permit=copied)
        )


async def test_worker_of_other_real_transaction_cannot_allocate(
    database,
    other_database,
    budget_evidence,
):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        await _install(other_database, owner)
        before = await _snapshot(database)
        other_before = await _snapshot(other_database)
        original = _owned_original(database, owner)
        try:
            async with original:
                owner.handoff.status_bind_transaction(owner.record, owner.start, original)
                # Distinct factory/database avoids the original factory's serial
                # transaction lock while exercising actual worker identity.
                async with other_database.factory() as wrong:
                    assert original.transaction_outcome is not None
                    assert wrong.transaction_outcome is not None
                    assert (
                        original.transaction_outcome.transaction_id
                        != wrong.transaction_outcome.transaction_id
                    )

                    def wrong_worker(tx):
                        immediate_before = _snapshot_in_uow(tx)
                        with pytest.raises(PermissionError):
                            _start_write(tx, owner)
                        assert _snapshot_in_uow(tx) == immediate_before

                    await wrong.run_sync(wrong_worker)
                assert _cursor(owner) is None
        finally:
            acknowledgment = owner.handoff.status_acknowledge(owner.record, owner.start)
        assert acknowledgment == "rolled_back"
        assert await _snapshot(database) == before
        assert await _snapshot(other_database) == other_before


@pytest.mark.parametrize("phase", ["starting", "deciding"])
async def test_second_actual_owner_cannot_replace_active_current(database, budget_evidence, phase):
    async with _owner(database, budget_evidence) as first:
        await _install(database, first)
        key = await _start(database, first)
        revision = 0
        if phase == "deciding":
            permit = _mutation(first)
            revision = await _commit(
                database, first, permit, lambda tx: _transition_write(tx, first, permit)
            )
        async with _owner(database, budget_evidence, household_id=key.household_id) as second:
            assert second.start._operation_id != first.start._operation_id
            await _reject(
                database,
                second,
                second.start,
                lambda tx: _start_write(tx, second),
                SearchStatusWriteConflict,
            )
            assert _cursor(second) is None
        await _assert_status(
            database, first, key, revision=revision, phase=phase, transitioned_at=_NOW
        )


@pytest.mark.parametrize("last_sequence", [9, _MAX_SEQUENCE])
async def test_empty_pointer_preserves_allocation_watermark(
    database,
    budget_evidence,
    last_sequence,
):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)

        def watermark_only(tx):
            # Mechanical allocation arithmetic, NOT an authorized deletion workflow.
            tx.exec_driver_sql(
                "INSERT INTO search_status_household VALUES(?,?,NULL,NULL)",
                (owner.start._household_id.bytes, last_sequence),
            )

        async with database.factory() as original:
            await original.run_sync(watermark_only)
            await original.commit()
        if last_sequence == _MAX_SEQUENCE:
            await _reject(database, owner, owner.start, lambda tx: _start_write(tx, owner))
        else:
            key = await _start(database, owner)
            assert key.admission_sequence == last_sequence + 1
            await _assert_status(
                database, owner, key, revision=0, phase="starting", transitioned_at=_NOW
            )


async def test_decision_transition_advances_real_sql_and_acknowledged_cursor(
    database,
    budget_evidence,
):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        key = await _start(database, owner)
        permit = _mutation(owner)
        assert permit._key == key and permit._expected_revision == 0
        before = dict(await _snapshot(database))
        owner.clock.advance(2)
        revision = await _commit(
            database, owner, permit, lambda tx: _transition_write(tx, owner, permit)
        )
        assert revision == 1
        await _assert_status(
            database,
            owner,
            key,
            revision=1,
            phase="deciding",
            transitioned_at=_NOW + timedelta(seconds=2),
        )
        after = dict(await _snapshot(database))
        for table in before.keys() - {"search_status_current"}:
            assert after[table] == before[table]
        next_permit = _mutation(owner, "active_phase_refresh")
        assert next_permit._key == key and next_permit._expected_revision == 1


@pytest.mark.parametrize("phase", ["starting", "deciding"])
async def test_equal_active_refresh_advances_only_revision_and_time(
    database,
    budget_evidence,
    phase,
):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        key = await _start(database, owner)
        revision = 0
        if phase == "deciding":
            decision = _mutation(owner)
            revision = await _commit(
                database, owner, decision, lambda tx: _transition_write(tx, owner, decision)
            )
        before = dict(await _snapshot(database))
        refresh = _mutation(owner, "active_phase_refresh")
        owner.clock.advance(1)
        result = await _commit(
            database, owner, refresh, lambda tx: _transition_write(tx, owner, refresh, phase=phase)
        )
        assert result == revision + 1
        await _assert_status(
            database,
            owner,
            key,
            revision=result,
            phase=phase,
            transitioned_at=_NOW + timedelta(seconds=1),
        )
        after = dict(await _snapshot(database))
        for table in before.keys() - {"search_status_current"}:
            assert after[table] == before[table]


@pytest.mark.parametrize(
    ("event", "phase", "validation"),
    [
        ("decision_entered", "reserved", False),
        ("decision_entered", "first_pass", False),
        ("decision_entered", "validating", True),
        ("decision_entered", "answered", True),
        ("decision_entered", "rejected", True),
        ("decision_entered", "starting", False),
        ("decision_entered", "deciding", True),
        ("active_phase_refresh", "deciding", False),
        ("active_phase_refresh", "starting", True),
        ("decision_entered", "no_web", False),
        ("decision_entered", "failed", False),
        ("decision_entered", "interrupted", False),
    ],
)
async def test_legitimate_permit_rejects_illegal_source_less_phase_request(
    database,
    budget_evidence,
    event,
    phase,
    validation,
):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        await _start(database, owner)
        permit = _mutation(owner, event)
        await _reject(
            database,
            owner,
            permit,
            lambda tx: _transition_write(tx, owner, permit, phase=phase, validation=validation),
        )


@pytest.mark.parametrize(("phase", "validation"), [("starting", False), ("deciding", True)])
async def test_deciding_refresh_cannot_change_phase_or_validation(
    database,
    budget_evidence,
    phase,
    validation,
):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        await _start(database, owner)
        decision = _mutation(owner)
        await _commit(database, owner, decision, lambda tx: _transition_write(tx, owner, decision))
        refresh = _mutation(owner, "active_phase_refresh")
        await _reject(
            database,
            owner,
            refresh,
            lambda tx: _transition_write(tx, owner, refresh, phase=phase, validation=validation),
        )


async def test_transition_event_must_equal_captured_permit_event(database, budget_evidence):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        await _start(database, owner)
        permit = _mutation(owner)
        await _reject(
            database,
            owner,
            permit,
            lambda tx: _transition_write(
                tx, owner, permit, phase="starting", event="active_phase_refresh"
            ),
        )


@pytest.mark.parametrize(
    "event",
    [
        "first_pass_entered",
        "validation_entered",
        "no_web_decided",
        "failure_finalized",
        "interruption_finalized",
        "close_requested",
    ],
)
async def test_unavailable_source_or_cleanup_event_rejects_at_owner_issuance(
    database,
    budget_evidence,
    event,
):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        await _start(database, owner)
        before = await _snapshot(database)
        cursor = _cursor(owner)
        # Explicit owner boundary; this test makes NO repository CAS claim.
        with pytest.raises(PermissionError):
            _mutation(owner, event)
        assert _cursor(owner) == cursor
        assert await _snapshot(database) == before


@pytest.mark.parametrize(
    "field", ["household_id", "operation_id", "admission_sequence", "revision"]
)
async def test_transition_rejects_inputs_differing_from_captured_cas(
    database,
    budget_evidence,
    field,
):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        key = await _start(database, owner)
        permit = _mutation(owner)
        if field == "revision":
            changes = {"expected_revision": permit._expected_revision + 1}
        else:
            value = key.admission_sequence + 1 if field == "admission_sequence" else uuid4()
            changes = {"key": replace(key, **{field: value})}
        await _reject(
            database,
            owner,
            permit,
            lambda tx: _transition_write(tx, owner, permit, **changes),
            SearchStatusWriteConflict,
        )


async def test_stale_earlier_token_rejects_before_repository_cas(database, budget_evidence):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        await _start(database, owner)
        earlier = _mutation(owner)
        await _commit(database, owner, earlier, lambda tx: _transition_write(tx, owner, earlier))
        current = _mutation(owner, "active_phase_refresh")
        # Bind the genuine current token, then present the consumed earlier token
        # to the real repository: worker identity must reject before a SQL CAS.
        await _reject(
            database,
            owner,
            current,
            lambda tx: _transition_write(tx, owner, earlier),
        )
        assert earlier._expected_revision == 0 and current._expected_revision == 1


async def test_transition_rollback_same_owner_retry_succeeds_once(database, budget_evidence):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        key = await _start(database, owner)
        permit = _mutation(owner)
        await _rollback(database, owner, permit, lambda tx: _transition_write(tx, owner, permit))
        await _assert_status(
            database, owner, key, revision=0, phase="starting", transitioned_at=_NOW
        )

        async def wrong_retry_task():
            with pytest.raises(PermissionError):
                owner.handoff.status_retry(owner.record, permit)

        async def wrong_bind_task():
            async with database.factory() as wrong_original:
                with pytest.raises(PermissionError):
                    owner.handoff.status_bind_transaction(owner.record, permit, wrong_original)

        before = await _snapshot(database)
        await asyncio.create_task(wrong_retry_task())
        assert await _snapshot(database) == before
        owner.handoff.status_retry(owner.record, permit)
        # Once retry is genuinely authorized, only task identity bars this bind.
        await asyncio.create_task(wrong_bind_task())
        assert await _snapshot(database) == before
        assert (
            await _commit(database, owner, permit, lambda tx: _transition_write(tx, owner, permit))
            == 1
        )
        await _assert_status(
            database, owner, key, revision=1, phase="deciding", transitioned_at=_NOW
        )
        committed = await _snapshot(database)
        with pytest.raises(PermissionError):
            owner.handoff.status_retry(owner.record, permit)
        assert await _snapshot(database) == committed


@pytest.mark.parametrize("boundary", ["admission", "previous_transition"])
async def test_backward_trusted_clock_rejects_without_mutation(database, budget_evidence, boundary):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        if boundary == "admission":
            # FakeClock forbids negative advance; move its mutable start value.
            # This changes only the clock, never any transaction/source authority.
            owner.clock._start = _NOW - timedelta(microseconds=1)
            await _reject(database, owner, owner.start, lambda tx: _start_write(tx, owner))
        else:
            await _start(database, owner)
            owner.clock.advance(10)
            decision = _mutation(owner)
            await _commit(
                database, owner, decision, lambda tx: _transition_write(tx, owner, decision)
            )
            refresh = _mutation(owner, "active_phase_refresh")
            owner.clock._start = _NOW - timedelta(seconds=1)
            await _reject(
                database,
                owner,
                refresh,
                lambda tx: _transition_write(tx, owner, refresh, phase="deciding"),
            )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("household_id", UUID(int=0)),
        ("operation_id", UUID(int=0)),
        ("turn_id", UUID(int=0)),
        ("context_session_id", UUID(int=0)),
        ("household_id", "not-a-uuid"),
        ("admitted_at", _NOW.replace(tzinfo=None)),
        ("admitted_at", _NOW.astimezone(timezone(timedelta(hours=8)))),
        ("admitted_at", _NOW.replace(fold=1)),
    ],
)
async def test_start_rejects_noncanonical_input(database, budget_evidence, field, value):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        await _reject(
            database,
            owner,
            owner.start,
            lambda tx: _start_write(tx, owner, changes={field: value}),
        )


async def test_start_rejects_preexisting_unbound_turn_receipt(database, budget_evidence):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        # Corruption only: this is not a positive terminal/source fixture.
        async with database.factory() as original:
            await original.run_sync(
                lambda tx: (
                    tx.exec_driver_sql(
                        "INSERT INTO runtime_settings(key,value_json,updated_at,version) "
                        "VALUES(?,?,?,1)",
                        (f"search.receipt.{owner.start._turn_id}", "{}", utc_storage(_NOW)),
                    ).rowcount
                )
            )
            await original.commit()
        await _reject(
            database,
            owner,
            owner.start,
            lambda tx: _start_write(tx, owner),
            SearchStatusSourceUnavailable,
        )


async def test_committed_start_cannot_be_rebound_or_reclaimed(database, budget_evidence):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        key = await _start(database, owner)
        before = await _snapshot(database)
        async with database.factory() as original:
            with pytest.raises(PermissionError):
                owner.handoff.status_bind_transaction(owner.record, owner.start, original)

            def old_token(tx):
                immediate = _snapshot_in_uow(tx)
                with pytest.raises(PermissionError):
                    _start_write(tx, owner)
                assert _snapshot_in_uow(tx) == immediate

            await original.run_sync(old_token)
        assert await _snapshot(database) == before
        await _assert_status(
            database, owner, key, revision=0, phase="starting", transitioned_at=_NOW
        )


async def test_second_start_call_in_same_worker_is_rejected(database, budget_evidence):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)

        def write(tx):
            result = _start_write(tx, owner)
            before = _snapshot_in_uow(tx)
            with pytest.raises(PermissionError):
                _start_write(tx, owner)
            assert _snapshot_in_uow(tx) == before
            return result

        result = await _commit(database, owner, owner.start, write)
        await _assert_status(
            database,
            owner,
            SearchOperationKey(*result),
            revision=0,
            phase="starting",
            transitioned_at=_NOW,
        )


@pytest.mark.parametrize("table", ["search_status_current", "search_status_route_index"])
async def test_operation_conflict_rejects_before_first_insert(database, budget_evidence, table):
    async with (
        _owner(database, budget_evidence) as first,
        _owner(database, budget_evidence) as owner,
    ):
        await _install(database, first)
        await _start(database, first)

        def corrupt_conflict(tx):
            # Adversarial identity collision, never authentic retained-source evidence.
            if table == "search_status_current":
                tx.exec_driver_sql(
                    "UPDATE search_status_current SET operation_id=? WHERE household_id=?",
                    (owner.start._operation_id.bytes, first.start._household_id.bytes),
                )
            else:
                tx.exec_driver_sql(
                    "INSERT INTO search_status_route_index VALUES(?,?,?,?,?,NULL,"
                    "'admission_sequence',?,1,0,'reserved',0)",
                    (
                        uuid4().bytes,
                        first.start._household_id.bytes,
                        first.start._turn_id.bytes,
                        uuid4().bytes,
                        utc_storage(_NOW),
                        owner.start._operation_id.bytes,
                    ),
                )

        async with database.factory() as original:
            await original.run_sync(corrupt_conflict)
            await original.commit()
        await _reject(
            database,
            owner,
            owner.start,
            lambda tx: _start_write(tx, owner),
            SearchStatusWriteConflict,
        )


@pytest.mark.parametrize("damage", ["pointer", "revision", "turn", "session", "coverage", "source"])
async def test_transition_reopens_exact_current_state(database, budget_evidence, damage):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        await _start(database, owner)
        permit = _mutation(owner)

        def corrupt(tx):
            if damage == "pointer":
                tx.exec_driver_sql(
                    "UPDATE search_status_household SET current_operation_id=?", (uuid4().bytes,)
                )
            elif damage == "revision":
                tx.exec_driver_sql("UPDATE search_status_current SET revision=revision+1")
            elif damage in {"turn", "session"}:
                column = "turn_id" if damage == "turn" else "context_session_id"
                tx.exec_driver_sql(f"UPDATE search_status_current SET {column}=?", (uuid4().bytes,))
            elif damage == "coverage":
                tx.exec_driver_sql("DELETE FROM search_status_coverage")
            else:
                tx.exec_driver_sql(
                    "UPDATE search_status_current SET reservation_id=?", (uuid4().bytes,)
                )

        async with database.factory() as original:
            await original.run_sync(corrupt)
            await original.commit()
        await _reject(database, owner, permit, lambda tx: _transition_write(tx, owner, permit))


@pytest.mark.parametrize(
    "statement_prefix",
    [
        "INSERT INTO search_status_household",
        "INSERT INTO search_status_current",
        "UPDATE search_status_household",
        "UPDATE search_status_current",
    ],
)
async def test_zero_affected_rows_rolls_back_original_attempt(
    database,
    budget_evidence,
    statement_prefix,
):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        transition = statement_prefix == "UPDATE search_status_current"
        if transition:
            await _start(database, owner)
        permit = _mutation(owner) if transition else owner.start
        before, cursor = await _snapshot(database), _cursor(owner)
        intercepted = []

        def zero_rows(_connection, _cursor, statement, parameters, _context, _many):
            if statement.startswith(statement_prefix):
                intercepted.append(statement)
                return "UPDATE search_status_household SET last_sequence=last_sequence WHERE 0", ()
            return statement, parameters

        event.listen(database.engine, "before_cursor_execute", zero_rows, retval=True)
        original = _owned_original(database, owner)
        try:
            with pytest.raises(SearchStatusWriteConflict):
                try:
                    async with original:
                        owner.handoff.status_bind_transaction(owner.record, permit, original)
                        if transition:
                            await original.run_sync(lambda tx: _transition_write(tx, owner, permit))
                        else:
                            await original.run_sync(lambda tx: _start_write(tx, owner))
                        await original.commit()
                finally:
                    acknowledgment = owner.handoff.status_acknowledge(owner.record, permit)
        finally:
            event.remove(database.engine, "before_cursor_execute", zero_rows)
        assert len(intercepted) == 1
        assert acknowledgment == "rolled_back"
        assert _cursor(owner) == cursor
        assert await _snapshot(database) == before
        owner.handoff.status_retry(owner.record, permit)
        await _commit(
            database,
            owner,
            permit,
            (lambda tx: _transition_write(tx, owner, permit))
            if transition
            else (lambda tx: _start_write(tx, owner)),
        )


@pytest.mark.parametrize("watermark", [None, 9, 10], ids=["absent", "behind", "active_unowned"])
async def test_start_rejects_unbound_retained_new_index_before_owner_check(
    database,
    budget_evidence,
    watermark,
):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)

        def corrupt_retained_index(tx):
            # Negative-only retained metadata: no route/source/terminal success
            # is fabricated. A different operation ID isolates this from the
            # separate cross-table UUID collision guard.
            if watermark is not None:
                tx.exec_driver_sql(
                    "INSERT INTO search_status_household VALUES(?,?,NULL,NULL)",
                    (owner.start._household_id.bytes, watermark),
                )
            tx.exec_driver_sql(
                "INSERT INTO search_status_route_index VALUES(?,?,?,?,?,NULL,"
                "'admission_sequence',?,10,0,'reserved',0)",
                (
                    uuid4().bytes,
                    owner.start._household_id.bytes,
                    uuid4().bytes,
                    uuid4().bytes,
                    utc_storage(_NOW),
                    uuid4().bytes,
                ),
            )

        async with database.factory() as original:
            await original.run_sync(corrupt_retained_index)
            await original.commit()

        def rejected_start(tx):
            try:
                return _start_write(tx, owner)
            except PermissionError as error:
                assert type(error) is PermissionError
                assert str(error) == "search_operation_subject_unavailable"
                raise

        await _reject(database, owner, owner.start, rejected_start)


@pytest.mark.parametrize("watermark", [0, 1], ids=["behind", "active_unowned"])
async def test_start_rejects_authenticated_retained_index_without_current_owner(
    database,
    budget_evidence,
    watermark,
):
    async with _owner(database, budget_evidence) as first:
        await _install(database, first)
        key = await _start(database, first)
        assert key.admission_sequence == 1
        await _assert_binding(database, first, key)
        binding_before = dict(await _snapshot(database))["search_operation_subject_bindings"]

        def corrupt_retained_index(tx):
            # Negative-only metadata corruption: retain the authenticated
            # operation identity but fabricate no route, MAC, or terminal proof.
            tx.exec_driver_sql(
                "INSERT INTO search_status_route_index VALUES(?,?,?,?,?,NULL,"
                "'admission_sequence',?,1,0,'reserved',0)",
                (
                    uuid4().bytes,
                    key.household_id.bytes,
                    first.start._turn_id.bytes,
                    uuid4().bytes,
                    utc_storage(first.start._admitted_at),
                    key.operation_id.bytes,
                ),
            )
            assert (
                tx.exec_driver_sql(
                    "DELETE FROM search_status_current WHERE household_id=? "
                    "AND operation_id=? AND admission_sequence=?",
                    (key.household_id.bytes, key.operation_id.bytes, key.admission_sequence),
                ).rowcount
                == 1
            )
            assert (
                tx.exec_driver_sql(
                    "UPDATE search_status_household SET last_sequence=?,"
                    "current_operation_id=NULL,current_sequence=NULL "
                    "WHERE household_id=? AND current_operation_id=? AND current_sequence=?",
                    (
                        watermark,
                        key.household_id.bytes,
                        key.operation_id.bytes,
                        key.admission_sequence,
                    ),
                ).rowcount
                == 1
            )

        async with database.factory() as original:
            await original.run_sync(corrupt_retained_index)
            await original.commit()

        assert (
            dict(await _snapshot(database))["search_operation_subject_bindings"] == binding_before
        )
        await _assert_binding(database, first, key)

        async with _owner(database, budget_evidence, household_id=key.household_id) as second:
            assert second.start._operation_id != key.operation_id

            def rejected_start(tx):
                try:
                    return _start_write(tx, second)
                except SearchStatusSourceUnavailable as error:
                    assert type(error) is SearchStatusSourceUnavailable
                    assert error.reason == "coverage_mismatch"
                    raise

            await _reject(
                database,
                second,
                second.start,
                rejected_start,
                SearchStatusSourceUnavailable,
            )


async def test_actual_start_requires_configured_process_guard_before_sql_mutation(
    database,
    budget_evidence,
):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        bridge = owner.handoff.status
        retained = bridge._process_binding
        assert type(retained) is _SearchProcessBinding
        # Negative-only adversarial removal, not synthetic positive authority.
        bridge._process_binding = None
        try:
            await _reject(database, owner, owner.start, lambda tx: _start_write(tx, owner))
        finally:
            bridge._process_binding = retained
        assert owner.record.status.cursor is None
        database.process_lease.require_held()


async def test_live_process_guard_cannot_be_reconfigured_by_current_owner(
    database,
    budget_evidence,
):
    async with _owner(database, budget_evidence) as owner:
        bridge = owner.handoff.status
        retained = bridge._process_binding
        with pytest.raises(PermissionError):
            bridge._configure_process_binding(
                _SearchProcessBinding(
                    lease=database.process_lease,
                    factory=database.factory,
                    database=database.path,
                    epoch=database.process_epoch,
                )
            )
        assert bridge._process_binding is retained
        await _install(database, owner)
        key = await _start(database, owner)
        assert key == owner.record.status.cursor.key
