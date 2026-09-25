"""Real handoff/UoW mechanics; bridge_probe is not authentic search-source proof."""

from __future__ import annotations

import asyncio
import gc
import weakref
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, contextmanager, suppress
from copy import copy
from dataclasses import dataclass, field, fields, replace
from datetime import UTC, datetime
from pathlib import Path
from threading import Event
from typing import Any
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from sqlalchemy.engine import Connection, Engine
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.bootstrap.search_process_binding import _SearchProcessBinding
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.search.operation_handoff import (
    _Cleanup,
    _OperationHandoff,
    _Record,
    _SearchOperationClosed,
)
from tuntun_core.services.search.status_lifecycle import SearchOperationKey, SearchStatusLifecycle
from tuntun_core.services.search.status_writes import (
    SearchStatusMutationPermit,
    SearchStatusStartPermit,
    _Candidate,
    _RouteRemovalToken,
    _SearchStatusBridge,
    _SourceIds,
    _WorkerFacet,
)
from tuntun_core.services.sessions.manager import SessionAdmission
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
from tuntun_core.workflows.conversation import ControlledSearchPlannedBranch, SearchCloseReason
from tuntun_testing.fake_clock import FakeClock

from tests.fixtures.search_subject_capture import SearchCaptureSeries, SearchCaptureTurn
from tests.integration.search import test_controlled_search_workflow_composition as plans

pytest_plugins = ("tests.fixtures.budget",)

NOW = datetime(2026, 9, 23, 1, 2, 3, tzinfo=UTC)
WAIT_SECONDS = 10


@dataclass(frozen=True, slots=True)
class _Database:
    engine: Engine
    factory: AsyncUnitOfWorkFactory


@pytest_asyncio.fixture
async def database(tmp_path: Path) -> AsyncIterator[_Database]:
    private = tmp_path / "private"
    private.mkdir(mode=0o700)
    engine = create_sqlcipher_engine(private / "bridge.db", bytes(range(32)))
    factory = AsyncUnitOfWorkFactory(engine)
    try:
        async with factory() as original:
            await original.run_sync(lambda tx: _create_probe(tx))
            await original.commit()
        yield _Database(engine, factory)
    finally:
        async with asyncio.timeout(WAIT_SECONDS):
            await factory.aclose()
        engine.dispose()


def _create_probe(tx: UnitOfWorkProtocol) -> None:
    tx.exec_driver_sql("CREATE TABLE bridge_probe(value INTEGER NOT NULL)")


@pytest_asyncio.fixture
async def receipt_database(tmp_path: Path) -> AsyncIterator[Any]:
    # Only the receipt-dependent mechanics cases need the actual source schema.
    from tests.integration.search.test_search_status_budget_writes import _database_at

    async with _database_at(tmp_path) as source_database:
        async with source_database.factory() as original:
            await original.run_sync(_create_probe)
            await original.commit()
        yield source_database


class _Resources:
    """Mechanics-only hooks; no route/status mutation or durable cleanup proof."""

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


def _forbidden_receipt_factory():
    raise AssertionError("bridge-only probe cannot open receipt storage")


class _ForbiddenReceiptWriter:
    def transition_in_uow(
        self, uow, *, key, expected_revision, phase, validation_entered, event, ownership
    ):
        raise AssertionError("bridge-only probe cannot write receipt close")

    def capture_route_removal_in_uow(
        self, db: UnitOfWorkProtocol, *, preparation: _RouteRemovalToken
    ) -> None:
        raise AssertionError("bridge-only probe cannot capture route removal")

    def remove_route_source_in_uow(
        self, db: UnitOfWorkProtocol, *, ownership: SearchStatusMutationPermit
    ) -> None:
        raise AssertionError("bridge-only probe cannot remove route source")


def _owner() -> tuple[_OperationHandoff, _SearchStatusBridge, SessionAdmission]:
    admission = SessionAdmission(uuid4(), uuid4(), context_session_id=uuid4())
    tracker = PrivacyOperationTracker(None, max_turns=2)
    tracker.admit_turn(household_id=admission.household_id, turn_id=admission.turn_id, permit=None)
    bridge = _SearchStatusBridge(process_epoch=uuid4(), clock=FakeClock(NOW))
    handoff = _OperationHandoff(
        tracker,
        lambda _: admission,
        _Resources(),
        _Resources(),
        status=bridge,
        uow_factory=_forbidden_receipt_factory,
        status_repository=_ForbiddenReceiptWriter(),
    )
    return handoff, bridge, admission


@dataclass(eq=False)
class _ReceiptDependencies:
    original_factory: Any
    repository: Any
    evidence: Any
    originals: list[Any]
    series: SearchCaptureSeries
    turn: SearchCaptureTurn | None = None
    entry_audits: list[dict[str, Any]] = field(default_factory=list)


@asynccontextmanager
async def _receipt_owner(database, *, open_first=True):
    from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
    from tuntun_core.services.budget.evidence import BudgetEvidenceService

    clock = FakeClock(NOW)
    bridge = _SearchStatusBridge(process_epoch=database.process_epoch, clock=clock)
    bridge._configure_process_binding(
        _SearchProcessBinding(
            lease=database.process_lease,
            factory=database.factory,
            database=database.path,
            epoch=database.process_epoch,
        )
    )
    status = bridge._worker_facet()
    evidence = BudgetEvidenceService(b"e" * 32, "budget-evidence-v1", clock)
    repository = SqlSearchStatusRepository(budget_evidence=evidence, clock=clock, status=status)
    originals = []

    def original_factory():
        original = database.factory()
        originals.append(original)
        return original

    tracker = PrivacyOperationTracker(None, max_turns=2)
    series = SearchCaptureSeries(
        database=database, clock=clock, bridge=bridge, tracker=tracker, originals=originals
    )
    dependencies = _ReceiptDependencies(original_factory, repository, evidence, originals, series)
    admission = SessionAdmission(
        uuid4(), uuid4(), context_session_id=uuid4(), one_turn_context=False
    )

    def resolve(turn_id):
        active = series.sessions.active
        if active is None or active.turn_id != turn_id:
            raise PermissionError("search_admission_mismatch")
        return active

    handoff = _OperationHandoff(
        tracker,
        resolve,
        _Resources(),
        _Resources(),
        status=bridge,
        uow_factory=original_factory,
        status_repository=repository,
    )
    primary = None
    try:
        if open_first:
            dependencies.turn = await series.open_turn(admission)
            await series.prepare_context(dependencies.turn)
            admission = dependencies.turn.admission
        yield handoff, bridge, admission, dependencies
    except BaseException as error:
        primary = error
        raise
    finally:
        await series.close(primary=primary)


async def _open_replacement(dependencies, record):
    previous = dependencies.turn
    assert previous is not None and previous.record is record
    await dependencies.series.finish_turn(previous, record=record)
    with pytest.raises(RuntimeError) as caught:
        dependencies.series.tracker.require_active_turn(
            household_id=previous.admission.household_id,
            turn_id=previous.admission.turn_id,
        )
    assert type(caught.value) is RuntimeError
    assert caught.value.args == ("operation_unknown_turn",)
    admission = SessionAdmission(
        uuid4(), uuid4(), context_session_id=uuid4(), one_turn_context=False
    )
    dependencies.turn = await dependencies.series.open_turn(admission)
    assert dependencies.turn.context is None and dependencies.turn.subject is None
    return dependencies.turn.admission


async def _receipt_apply_candidate(
    database, handoff, bridge, record, permit, candidate, *, dependencies, commit=True
):
    """Advance only the bridge probe cursor; this is not durable cleanup proof."""
    assert dependencies.series.database is database
    original = dependencies.original_factory()
    _assert_receipt_original(dependencies, original)
    try:
        async with original:
            handoff.status_bind_transaction(record, permit, original)
            await original.run_sync(
                lambda tx: _write(bridge._worker_facet(), permit, candidate, tx)
            )
            if commit:
                await original.commit()
    finally:
        acknowledgment = handoff.status_acknowledge(record, permit)
    return acknowledgment


async def _receipt_sources(database, record, *, dependencies):
    """Authenticate and snapshot SQL independently of probe-only cursor completion."""
    household, turn_id = record.admission.household_id, record.admission.turn_id
    captured = next(
        item for item in dependencies.series.turns if item.admission == record.admission
    )
    assert captured.subject is not None

    def read(tx):
        selected = dependencies.repository.select_in_uow(tx, household_id=household)
        assert selected is not None and selected.operation_key is not None
        assert selected.turn_id == turn_id
        binding = dependencies.repository._subject_bindings.require(
            tx, key=selected.operation_key, turn_id=turn_id, admitted_at=selected.admitted_at
        )
        assert binding.subject_id == captured.subject.subject_id
        assert binding.generation == captured.subject.subject_authority_generation
        assert binding.profile_class is captured.subject.profile_class
        assert binding.process_epoch == dependencies.series.bridge.process_epoch
        receipt = tx.exec_driver_sql(
            "SELECT value_json FROM runtime_settings WHERE key=?",
            (f"search.receipt.{turn_id}",),
        ).scalar_one()
        current = tx.exec_driver_sql(
            "SELECT * FROM search_status_current WHERE household_id=?", (household.bytes,)
        ).one()
        index = tx.exec_driver_sql(
            "SELECT * FROM search_status_route_index WHERE household_id=? AND turn_id=?",
            (household.bytes, turn_id.bytes),
        ).one()
        sidecar = tx.exec_driver_sql(
            "SELECT operation_id,household_id,admission_sequence,turn_id,binding_kind,"
            "subject_id,subject_authority_generation,profile_class,process_epoch,"
            "admitted_at,integrity_key_id,integrity_hmac "
            "FROM search_operation_subject_bindings WHERE operation_id=?",
            (selected.operation_key.operation_id.bytes,),
        ).one()
        # Only immutable plain values cross the native worker boundary.
        authenticated = (
            str(binding.key.household_id),
            str(binding.key.operation_id),
            binding.key.admission_sequence,
            str(binding.turn_id),
            binding.kind,
            str(binding.subject_id),
            binding.generation,
            binding.profile_class.value,
            str(binding.process_epoch),
            binding.admitted_at.isoformat(),
        )
        return receipt, tuple(current), tuple(index), tuple(sidecar), authenticated

    original = dependencies.original_factory()
    _assert_receipt_original(dependencies, original)
    async with original:
        result = await original.run_sync(read)
        await original.rollback()
    assert original.terminal_release_complete
    assert original.transaction_outcome.state == "rolled_back"
    return result


async def _assert_pending_receipt_replacement(
    database, handoff, bridge, record, replacement, durable, *, dependencies
):
    slot = record.status
    assert slot is not None and bridge._slot is slot and not slot.retired
    permit, cursor, source = slot.finish_permit, slot.cursor, bridge._subject_source
    preparation = bridge._subject_preparation
    assert dependencies.turn is not None and dependencies.turn.context is None
    with pytest.raises(PermissionError) as caught:
        handoff.begin(replacement.turn_id)
    assert type(caught.value) is PermissionError
    assert caught.value.args == ("search_operation_already_used",)
    assert bridge._slot is slot and slot.finish_permit is permit and slot.cursor is cursor
    assert bridge._subject_source is source is dependencies.series.source
    assert bridge._subject_preparation is preparation
    assert await _receipt_sources(database, record, dependencies=dependencies) == durable


def _assert_receipt_original(dependencies, original):
    assert original._engine is dependencies.series.database.engine
    assert not original._entered
    assert sum(item is original for item in dependencies.originals) == 1
    assert not any(
        item is original for turn in dependencies.series.turns for item in turn.setup_originals
    )


_RECEIPT_ENTRY_STAGES = (
    "setup_provider_review",
    "setup_legacy_index",
    "status_start",
    "status_decision",
    "budget_reserve",
    "route_persist",
    "route_consume",
    "transition_first_pass",
    "budget_mark_sent",
    "provider_network_start",
    "provider_finish",
    "budget_settle",
    "validation_sources",
    "transition_validation",
    "receipt_input",
    "receipt_record",
    "signed_verification",
)


def _assert_receipt_entry_audit(dependencies, audit):
    entries = audit["entries"]
    assert tuple(stage for stage, _, _ in entries) == _RECEIPT_ENTRY_STAGES
    assert len({id(original) for _, _, original in entries}) == len(entries)
    assert len(audit["provider_factories"]) == 1
    calls, factory, receipts, receipt_factory = audit["provider_factories"][0]
    assert calls._uow_factory is factory is dependencies.original_factory
    assert calls._receipts is receipts and receipts._uow_factory is receipt_factory is factory
    assert audit["redaction_entries"] == []
    assert len(audit["route_locals"]) == len(audit["store_locals"]) == 1
    (route_originals,) = audit["route_locals"]
    (store_originals,) = audit["store_locals"]
    assert route_originals is not dependencies.originals and len(route_originals) == 1
    assert store_originals is not dependencies.originals and len(store_originals) == 2
    by_stage = {stage: original for stage, _, original in entries}
    assert route_originals[0] is by_stage["route_persist"]
    assert store_originals[0] is by_stage["receipt_input"]
    assert store_originals[1] is by_stage["receipt_record"]
    for stage, kind, original in entries:
        operation_count = sum(item is original for item in dependencies.originals)
        setup_count = sum(
            item is original for turn in dependencies.series.turns for item in turn.setup_originals
        )
        assert (operation_count, setup_count) == ((0, 1) if kind == "setup" else (1, 0)), stage


@contextmanager
def _receipt_entry_audit(database, dependencies):
    """Observe every real cursor-path entry without allocating or repairing custody."""
    from tuntun_core.services.budget.guard import BudgetGuard
    from tuntun_core.services.providers.call_repository import ProviderCallRepository
    from tuntun_core.services.providers.redaction_repository import RedactionReceiptRepository

    from tests.fixtures import search_status_owned as owned
    from tests.integration.search import test_search_status_budget_writes as budget
    from tests.integration.search import test_search_status_receipt_signing as signing
    from tests.integration.search import test_search_status_route_writes as routes
    from tests.integration.search import test_search_status_validation_transitions as validation

    turn = dependencies.turn
    assert turn is not None
    audit = {
        "entries": [],
        "provider_factories": [],
        "route_locals": [],
        "store_locals": [],
        "redaction_entries": [],
    }
    dependencies.entry_audits.append(audit)
    stage = None
    real_enter = AsyncUnitOfWork.__aenter__
    real_provider_init = ProviderCallRepository.__init__
    real_adapter, real_stores = validation._adapter, signing._stores
    real_redaction_record = RedactionReceiptRepository.record

    async def enter(original):
        assert stage in _RECEIPT_ENTRY_STAGES, ("unclassified receipt entry", stage)
        kind = "setup" if stage.startswith("setup_") else "operation"
        operation_count = sum(item is original for item in dependencies.originals)
        setup_count = sum(
            item is original
            for value in dependencies.series.turns
            for item in value.setup_originals
        )
        assert (operation_count, setup_count) == ((0, 1) if kind == "setup" else (1, 0)), (
            "receipt custody before entry",
            stage,
            operation_count,
            setup_count,
        )
        if kind == "setup":
            assert sum(item is original for item in turn.setup_originals) == 1
        assert not original._entered and original._engine is database.engine
        audit["entries"].append((stage, kind, original))
        return await real_enter(original)

    def provider_init(repository, *args, **kwargs):
        real_provider_init(repository, *args, **kwargs)
        assert repository._uow_factory is dependencies.original_factory
        assert repository._receipts._uow_factory is dependencies.original_factory
        audit["provider_factories"].append(
            (
                repository,
                repository._uow_factory,
                repository._receipts,
                repository._receipts._uow_factory,
            )
        )

    def adapter(*args, **kwargs):
        result = real_adapter(*args, **kwargs)
        audit["route_locals"].append(result[1])
        return result

    def stores(*args, **kwargs):
        result = real_stores(*args, **kwargs)
        audit["store_locals"].append(result[3])
        return result

    async def redaction_record(*args, **kwargs):
        # The authentic succeeded receipt path constructs this repository but
        # does not record a redaction receipt. Delegate if source behavior changes.
        audit["redaction_entries"].append(True)
        return await real_redaction_record(*args, **kwargs)

    with pytest.MonkeyPatch.context() as patch:

        def tag(module, name, label):
            saved = getattr(module, name)

            async def observe(*args, **kwargs):
                nonlocal stage
                previous = stage
                stage = label(args, kwargs) if callable(label) else label
                try:
                    return await saved(*args, **kwargs)
                finally:
                    stage = previous

            patch.setattr(module, name, observe)

        patch.setattr(AsyncUnitOfWork, "__aenter__", enter)
        patch.setattr(ProviderCallRepository, "__init__", provider_init)
        patch.setattr(RedactionReceiptRepository, "record", redaction_record)
        patch.setattr(validation, "_adapter", adapter)
        patch.setattr(signing, "_stores", stores)
        tag(budget, "_setting", "setup_provider_review")
        tag(budget, "start_deciding", "setup_legacy_index")
        tag(
            owned,
            "_commit_status",
            lambda args, kwargs: (
                "status_start" if type(args[2]) is SearchStatusStartPermit else "status_decision"
            ),
        )
        tag(routes, "_reserve", "budget_reserve")
        tag(signing, "_route", "route_consume")
        tag(validation, "_persist", "route_persist")
        tag(
            signing,
            "_attempt",
            lambda args, kwargs: (
                "transition_first_pass"
                if kwargs["phase"] == "first_pass"
                else "transition_validation"
            ),
        )
        tag(BudgetGuard, "mark_sent", "budget_mark_sent")
        tag(ProviderCallRepository, "mark_network_invocation_starting", "provider_network_start")
        tag(ProviderCallRepository, "finish", "provider_finish")
        tag(BudgetGuard, "settle", "budget_settle")
        tag(signing, "_validation_sources", "validation_sources")
        tag(signing, "_prepare", "receipt_input")
        tag(signing, "_record", "receipt_record")
        tag(signing, "_assert_bound", "signed_verification")
        yield audit


def _start_candidate(permit: SearchStatusStartPermit) -> _Candidate:
    # Explicit mechanics-only repository output: no canonical source is fabricated.
    return _Candidate(
        effect="cursor",
        key=SearchOperationKey(permit._household_id, permit._operation_id, 1),
        revision=0,
        phase="starting",
        validation_entered=False,
        cleanup_complete=False,
        sources=_SourceIds(),
        terminal_source_kind=None,
        terminal_source_id=None,
        removed_source_fence=None,
        removed_operation_key=None,
        removed_operation_revision=None,
    )


def _write(facet: Any, permit: Any, candidate: _Candidate, tx: UnitOfWorkProtocol) -> None:
    facet.claim(permit, tx)
    tx.exec_driver_sql("INSERT INTO bridge_probe(value) VALUES(?)", (1,))
    facet.require_claim(permit, tx)
    facet._record_candidate(permit, tx, candidate=candidate)
    # Intentionally return None, never a key, permit, candidate, or outcome source.


async def _count(database: _Database) -> int:
    async with database.factory() as original:
        return await original.run_sync(
            lambda tx: int(tx.exec_driver_sql("SELECT count(*) FROM bridge_probe").scalar_one())
        )


def _release_test_body(record: Any) -> None:
    # Release fixture lifetime without asserting successful durable completion.
    if record.lease is not None:
        record.lease.finish_body()


@pytest.mark.asyncio
async def test_candidate_is_captured_before_none_result_and_only_original_exit_advances(
    database: _Database,
) -> None:
    handoff, bridge, admission = _owner()
    record = handoff.begin(admission.turn_id)
    permit = handoff.status_start(record)
    original = database.factory()
    try:
        async with original:
            handoff.status_bind_transaction(record, permit, original)
            assert (
                await original.run_sync(
                    lambda tx: _write(bridge._worker_facet(), permit, _start_candidate(permit), tx)
                )
                is None
            )
            assert handoff.status_acknowledge(record, permit) == "unresolved"
            with pytest.raises(PermissionError):
                handoff.status_mutation(record, event="decision_entered", sources=_SourceIds())
            await original.commit()
            assert handoff.status_acknowledge(record, permit) == "unresolved"
        assert handoff.status_acknowledge(record, permit) == "committed"
        assert handoff.status_acknowledge(record, permit) == "committed"
        mutation = handoff.status_mutation(record, event="decision_entered", sources=_SourceIds())
        assert mutation._expected_revision == 0
        assert mutation._key == _start_candidate(permit).key
        assert await _count(database) == 1
    finally:
        await original.aclose()
        _release_test_body(record)


async def _apply_candidate(
    database: _Database,
    handoff: _OperationHandoff,
    bridge: _SearchStatusBridge,
    record: Any,
    permit: Any,
    candidate: _Candidate,
    *,
    commit: bool = True,
) -> str:
    original = database.factory()
    try:
        async with original:
            handoff.status_bind_transaction(record, permit, original)
            await original.run_sync(
                lambda tx: _write(bridge._worker_facet(), permit, candidate, tx)
            )
            if commit:
                await original.commit()
    finally:
        acknowledgment = handoff.status_acknowledge(record, permit)
    return acknowledgment


async def _receipt_cursor(
    database: _Database,
    handoff: _OperationHandoff,
    bridge: _SearchStatusBridge,
    record: Any,
    catalog: Any,
    reservation_permits: list[Any] | None = None,
    *,
    dependencies: _ReceiptDependencies,
) -> _Candidate:
    """Produce a genuine owned receipt before isolated bridge cleanup mechanics."""
    from tuntun_core.services.budget.guard import BudgetGuard
    from tuntun_core.services.providers.review import SqlcipherCurrentProviderReviews
    from tuntun_core.services.search.consent_budget import SearchBudgetService

    from tests.fixtures.search_status_owned import _Owner, _RuntimeIdentities
    from tests.integration.search import test_search_status_receipt_signing as signing

    # Local signing import avoids the WAIT_SECONDS import cycle.
    handoff.check(record)
    turn = dependencies.turn
    assert turn is not None and turn.record is record and turn.subject is not None
    clock, status = bridge.clock, bridge._worker_facet()
    repository, evidence = dependencies.repository, dependencies.evidence
    originals = dependencies.originals
    original_offset = len(originals)

    def setup_factory():
        original = database.factory()
        turn.setup_originals.append(original)
        return original

    assert handoff._uow_factory is dependencies.original_factory
    assert handoff._status_repository is repository and repository._status is status
    guard = BudgetGuard(
        dependencies.original_factory,
        clock,
        catalog,
        SqlcipherCurrentProviderReviews(_RuntimeIdentities()),
        evidence,
        hard_limit=150_000_000,
        soft_limit=100_000_000,
    )
    service = SearchBudgetService(guard, status=status, status_repository=repository)
    owner = _Owner(
        handoff,
        record,
        status,
        repository,
        guard,
        service,
        clock,
        evidence,
        originals,
        turn.subject,
    )
    observed: dict[str, Any] = {}
    record_candidate = _WorkerFacet._record_candidate

    def observe(facet, permit, tx, *, candidate):
        result = record_candidate(facet, permit, tx, candidate=candidate)
        if facet is status and type(permit) is SearchStatusMutationPermit:
            if permit._event == "bind_reservation":
                observed["reservation"] = permit
            elif permit._event == "bind_receipt":
                observed["receipt"] = candidate
        return result

    primary = None
    try:
        with (
            pytest.MonkeyPatch.context() as patch,
            _receipt_entry_audit(database, dependencies) as audit,
        ):
            patch.setattr(_WorkerFacet, "_record_candidate", observe)
            route, sources = await signing._validated(
                database,
                owner,
                setup_factory=setup_factory,
                original_factory=dependencies.original_factory,
            )
            store, _, _, receipt_originals = signing._stores(database, owner)
            draft = signing._draft(route, clock.now(), "answered_with_citations")
            permit, prepared = await signing._prepare(
                owner, store, draft, sources, receipt_originals
            )
            result = await signing._record(store, owner, draft, permit)
            signing._outcome(owner, receipt_originals, permit, "committed")
            await signing._assert_bound(
                database,
                owner,
                permit,
                prepared,
                result,
                original_factory=dependencies.original_factory,
            )
            _assert_receipt_entry_audit(dependencies, audit)
        candidate = observed["receipt"]
        assert type(candidate) is _Candidate
        assert candidate.key == permit._key and candidate.revision == 6
        assert candidate.phase == "answered" and candidate.validation_entered
        assert candidate.sources == permit._sources
        assert candidate.terminal_source_kind == "receipt"
        assert candidate.terminal_source_id == result.receipt_id
        if reservation_permits is not None:
            reservation_permits.append(observed["reservation"])
        return candidate
    except BaseException as error:
        primary = error
        raise
    finally:
        faults = []
        for original in originals[original_offset:]:
            try:
                await original.aclose()
            except BaseException as error:
                faults.append(error)
                database.additional_cleanup_errors.append(error)
        if faults:
            if primary is None:
                raise faults[0]
            with suppress(BaseException):
                BaseException.add_note(primary, "Receipt fixture original drainage also failed.")


async def _deciding_cursor(
    database: _Database, handoff: Any, bridge: Any, record: Any
) -> _Candidate:
    start = handoff.status_start(record)
    candidate = _start_candidate(start)
    assert (
        await _apply_candidate(database, handoff, bridge, record, start, candidate) == "committed"
    )
    permit = handoff.status_mutation(record, event="decision_entered", sources=_SourceIds())
    candidate = replace(candidate, revision=1, phase="deciding")
    assert (
        await _apply_candidate(database, handoff, bridge, record, permit, candidate) == "committed"
    )
    return candidate


@pytest.mark.asyncio
async def test_reservation_requires_sealed_issuance(database: _Database) -> None:
    handoff, bridge, admission = _owner()
    record = handoff.begin(admission.turn_id)
    try:
        await _deciding_cursor(database, handoff, bridge, record)
        with pytest.raises(PermissionError):
            handoff.status_mutation(
                record, event="bind_reservation", sources=_SourceIds(reservation_id=uuid4())
            )
        for bad in (None, "bytes", bytearray(b"x"), b"", b"x" * 1_048_577):
            with pytest.raises((TypeError, ValueError)):
                handoff.status_reservation(record, reservation_id=uuid4(), prepared_input=bad)
        with pytest.raises(TypeError):
            handoff.status_reservation(record, reservation_id=uuid4())
        with pytest.raises(PermissionError):
            handoff.status_reservation(replace(record), reservation_id=uuid4(), prepared_input=b"x")

        async def outsider() -> None:
            with pytest.raises(PermissionError):
                handoff.status_reservation(record, reservation_id=uuid4(), prepared_input=b"x")

        await asyncio.create_task(outsider())
        permit = handoff.status_reservation(
            record, reservation_id=uuid4(), prepared_input=b"sealed"
        )
        assert permit._reservation_input == b"sealed"
        with pytest.raises(PermissionError):
            handoff._status_reservation_attempt(record)
    finally:
        _release_test_body(record)


@pytest.mark.asyncio
@pytest.mark.parametrize("phase", ["deciding", "reserved"])
async def test_reservation_lookup_retains_real_rollback_and_commit(
    database: _Database, phase: str
) -> None:
    handoff, bridge, admission = _owner()
    record = handoff.begin(admission.turn_id)
    try:
        candidate = await _deciding_cursor(database, handoff, bridge, record)
        permit = handoff.status_reservation(
            record, reservation_id=uuid4(), prepared_input=b"sealed"
        )
        candidate = replace(candidate, revision=2, phase=phase, sources=permit._sources)
        assert (
            await _apply_candidate(
                database, handoff, bridge, record, permit, candidate, commit=False
            )
            == "rolled_back"
        )
        assert handoff._status_reservation_attempt(record) == (permit, "rolled_back")
        handoff.status_retry(record, permit)
        assert permit._reservation_input == b"sealed"
        with pytest.raises(PermissionError):
            handoff._status_reservation_attempt(record)
        assert (
            await _apply_candidate(database, handoff, bridge, record, permit, candidate)
            == "committed"
        )
        assert handoff._status_reservation_attempt(record) == (permit, "committed")

        async def outsider() -> None:
            with pytest.raises(PermissionError):
                handoff._status_reservation_attempt(record)

        await asyncio.create_task(outsider())
        with pytest.raises(PermissionError):
            handoff.status_bind_transaction(record, copy(permit), database.factory())
        refresh = handoff.status_mutation(
            record, event="active_phase_refresh", sources=permit._sources
        )
        with pytest.raises(PermissionError):
            handoff._status_reservation_attempt(record)
        assert (
            await _apply_candidate(
                database, handoff, bridge, record, refresh, replace(candidate, revision=3)
            )
            == "committed"
        )
        with pytest.raises(PermissionError):
            handoff._status_reservation_attempt(record)
    finally:
        _release_test_body(record)


@pytest.mark.asyncio
async def test_reservation_lookup_cannot_cross_real_plan_publication_and_answer(
    database: _Database,
) -> None:
    handoff, bridge, admission = _owner()
    record = handoff.begin(admission.turn_id)
    try:
        candidate = await _deciding_cursor(database, handoff, bridge, record)
        permit = handoff.status_reservation(
            record, reservation_id=uuid4(), prepared_input=b"sealed"
        )
        candidate = replace(candidate, revision=2, phase="reserved", sources=permit._sources)
        assert (
            await _apply_candidate(database, handoff, bridge, record, permit, candidate)
            == "committed"
        )
        route = plans._route(plans._commitment()).model_copy(
            update={
                "household_id": admission.household_id,
                "turn_id": admission.turn_id,
                "session_id": admission.context_session_id,
            }
        )
        plan = ControlledSearchPlannedBranch(plans._decision(route), route, object())
        handoff.publish_plan(record, plan)
        assert record.status.body_task is None
        with pytest.raises(PermissionError):
            handoff._status_reservation_attempt(record)
        assert handoff.answer(admission.turn_id, plan) is record
        with pytest.raises(PermissionError):
            handoff._status_reservation_attempt(record)
        with pytest.raises(PermissionError):
            handoff.status_reservation(record, reservation_id=uuid4(), prepared_input=b"new")
    finally:
        _release_test_body(record)


def _admit_replacement(handoff: _OperationHandoff) -> SessionAdmission:
    admission = SessionAdmission(uuid4(), uuid4(), context_session_id=uuid4())
    handoff.operations.admit_turn(
        household_id=admission.household_id, turn_id=admission.turn_id, permit=None
    )
    handoff.resolve_admission = lambda _: admission
    return admission


@pytest.mark.asyncio
async def test_real_finish_seals_one_completion_permit_and_acknowledgment_gates_replacement(
    receipt_database: _Database,
    catalog: Any,
) -> None:
    database = receipt_database
    async with _receipt_owner(database) as (handoff, bridge, admission, dependencies):
        turn = dependencies.turn
        assert turn is not None
        record = handoff.begin(admission.turn_id, provider_context=turn.context)
        turn.record = record
        stale_start = handoff.status_start(record)
        terminal = await _receipt_cursor(
            database, handoff, bridge, record, catalog, dependencies=dependencies
        )
        durable = await _receipt_sources(database, record, dependencies=dependencies)
        completion = handoff.finish(record, "SUCCEEDED")
        assert completion is not None
        assert completion._owner_kind == "finish"
        assert completion._event == "mark_cleanup_complete"
        assert completion._expected_revision == terminal.revision
        assert record.lease is None and handoff.operations._entries == {}
        assert handoff.finish(record, "SUCCEEDED") is None
        replacement = await _open_replacement(dependencies, record)
        await _assert_pending_receipt_replacement(
            database, handoff, bridge, record, replacement, durable, dependencies=dependencies
        )
        with pytest.raises(PermissionError):
            handoff.check(record)

        async def wrong_task():
            original = dependencies.original_factory()
            _assert_receipt_original(dependencies, original)
            with pytest.raises(PermissionError):
                handoff.status_bind_transaction(record, completion, original)
            await original.aclose()
            with pytest.raises(PermissionError):
                handoff.status_acknowledge(record, completion)
            with pytest.raises(PermissionError):
                handoff.status_retry(record, completion)

        await asyncio.create_task(wrong_task())
        complete = replace(
            terminal, revision=completion._expected_revision + 1, cleanup_complete=True
        )
        assert (
            await _receipt_apply_candidate(
                database,
                handoff,
                bridge,
                record,
                completion,
                complete,
                dependencies=dependencies,
                commit=False,
            )
            == "rolled_back"
        )
        handoff.status_retry(record, completion)
        assert handoff.finish(record, "SUCCEEDED") is None
        assert (
            await _receipt_apply_candidate(
                database, handoff, bridge, record, completion, complete, dependencies=dependencies
            )
            == "committed"
        )
        assert record.status.retired
        next_turn = dependencies.turn
        assert next_turn is not None
        await dependencies.series.prepare_context(next_turn)
        next_record = handoff.begin(replacement.turn_id, provider_context=next_turn.context)
        next_turn.record = next_record
        with pytest.raises(PermissionError):
            handoff.status_start(record)
        original = dependencies.original_factory()
        _assert_receipt_original(dependencies, original)
        async with original:
            with pytest.raises(PermissionError):
                await original.run_sync(lambda tx: bridge._worker_facet().claim(stale_start, tx))
            await original.rollback()
        assert await _receipt_sources(database, record, dependencies=dependencies) == durable


@pytest.mark.asyncio
async def test_stale_process_publication_does_not_rollback_or_refresh_durable_cursor(
    database: _Database,
) -> None:
    handoff, bridge, admission = _owner()
    record = handoff.begin(admission.turn_id)
    start = handoff.status_start(record)
    publication = SearchStatusLifecycle(start._process_epoch)
    token, observed = publication.begin(
        publication.observe(), household_id=start._household_id, operation_id=start._operation_id
    )
    candidate = _start_candidate(start)
    try:
        assert (
            await _apply_candidate(database, handoff, bridge, record, start, candidate)
            == "committed"
        )
        publication.reset(token, observed, key=None)
        with pytest.raises(PermissionError):
            publication.attach_committed_key(token, observed, candidate.key)
        mutation = handoff.status_mutation(record, event="decision_entered", sources=_SourceIds())
        assert mutation._expected_revision == 0
        assert mutation._key == candidate.key
        assert mutation._expected_revision != publication.observe().revision
        with pytest.raises(PermissionError):
            handoff.status_retry(record, start)
    finally:
        _release_test_body(record)


@pytest.mark.asyncio
async def test_real_suspension_and_cross_task_answer_transfer_body_without_new_start(
    database: _Database,
) -> None:
    handoff, bridge, admission = _owner()
    record = handoff.begin(admission.turn_id)
    start = handoff.status_start(record)
    candidate = _start_candidate(start)
    assert (
        await _apply_candidate(database, handoff, bridge, record, start, candidate) == "committed"
    )
    route = plans._route(plans._commitment()).model_copy(
        update={
            "household_id": admission.household_id,
            "turn_id": admission.turn_id,
            "session_id": admission.context_session_id,
        }
    )
    plan = ControlledSearchPlannedBranch(plans._decision(route), route, object())
    unused = handoff.status_mutation(record, event="decision_entered", sources=_SourceIds())
    handoff.publish_plan(record, plan)
    with pytest.raises(PermissionError):
        handoff.status_start(record)

    async def answer() -> None:
        assert handoff.answer(admission.turn_id, plan) is record
        assert handoff.status_start(record) is start
        handoff.check(record)
        original = database.factory()
        try:
            async with original:
                with pytest.raises(PermissionError):
                    handoff.status_bind_transaction(record, unused, original)
            fresh = handoff.status_mutation(record, event="decision_entered", sources=_SourceIds())
            assert fresh is not unused
            assert fresh._expected_revision == 0
        finally:
            await original.aclose()
            _release_test_body(record)

    await asyncio.create_task(answer())


@pytest.mark.asyncio
@pytest.mark.parametrize("claimed_before_close", [False, True])
async def test_actual_clean_drains_original_ack_before_entering_resource_transaction(
    database: _Database,
    claimed_before_close: bool,
) -> None:
    handoff, bridge, admission = _owner()
    entered, release = Event(), Event()
    seen: dict[str, Any] = {}
    timeline: list[str] = []

    class ActualResourceTransaction:
        async def _read_after_original_ack(self, turn_id: UUID) -> None:
            assert turn_id == admission.turn_id
            assert seen.get("ack") in {"committed", "rolled_back"}
            timeline.append("resource_enter")
            async with database.factory() as resource:
                assert await resource.run_sync(lambda tx: 1) == 1

        async def close_turn(self, *, turn_id: UUID, reason: str) -> None:
            await self._read_after_original_ack(turn_id)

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
            await self._read_after_original_ack(record.admission.turn_id)

    handoff.routes = ActualResourceTransaction()
    handoff.citations = ActualResourceTransaction()

    async def body() -> None:
        record = handoff.begin(admission.turn_id)
        permit = handoff.status_start(record)
        seen.update(record=record, permit=permit)
        original = database.factory()

        def write(tx: UnitOfWorkProtocol) -> None:
            if claimed_before_close:
                _write(bridge._worker_facet(), permit, _start_candidate(permit), tx)
            entered.set()
            assert release.wait(WAIT_SECONDS), "claim ordering barrier was not released"
            if not claimed_before_close:
                _write(bridge._worker_facet(), permit, _start_candidate(permit), tx)

        primary: BaseException = RuntimeError("actual close fences producing body")
        try:
            try:
                async with original:
                    handoff.status_bind_transaction(record, permit, original)
                    await original.run_sync(write)
                    await original.commit()
            except PermissionError as error:
                assert not claimed_before_close
                primary = error
            finally:
                try:
                    seen["ack"] = handoff.status_acknowledge(record, permit)
                    timeline.append("original_ack")
                finally:
                    await original.aclose()
            with pytest.raises(_SearchOperationClosed):
                handoff.status_retry(record, permit)
        finally:
            # Every RED path releases the real producer into its existing cleanup.
            await handoff.failed(record, primary)

    task = asyncio.create_task(body())
    try:
        assert await asyncio.to_thread(entered.wait, WAIT_SECONDS)
        record = seen["record"]
        cleanup = handoff._request(record, "cancel")
        assert record.closing
        with pytest.raises(PermissionError):
            handoff.status_start(record)
        release.set()
        async with asyncio.timeout(WAIT_SECONDS):
            await task
        assert seen["ack"] == ("committed" if claimed_before_close else "rolled_back")
        assert timeline[0] == "original_ack"
        assert "resource_enter" in timeline
        assert cleanup.owner.done()
        assert record.lease is None
        assert await _count(database) == int(claimed_before_close)
        # Resource cleanup alone never supplies the missing terminal source or completion.
        assert handoff.finish(record, "CLOSED") is None
    finally:
        release.set()
        async with asyncio.timeout(WAIT_SECONDS):
            await asyncio.gather(task, return_exceptions=True)


@pytest.mark.asyncio
@pytest.mark.parametrize("forgery", ["copy", "same_fields"])
async def test_equal_token_cannot_claim_the_real_bound_worker(
    database: _Database,
    forgery: str,
) -> None:
    handoff, bridge, admission = _owner()
    record = handoff.begin(admission.turn_id)
    permit = handoff.status_start(record)
    if forgery == "copy":
        forged = copy(permit)
    else:
        forged = object.__new__(type(permit))
        for field in fields(permit):
            object.__setattr__(forged, field.name, getattr(permit, field.name))
    assert forged is not permit
    original = database.factory()
    try:
        async with original:
            handoff.status_bind_transaction(record, permit, original)
            with pytest.raises(PermissionError):
                await original.run_sync(
                    lambda tx: _write(bridge._worker_facet(), forged, _start_candidate(permit), tx)
                )
        assert handoff.status_acknowledge(record, permit) == "rolled_back"
        assert await _count(database) == 0
    finally:
        await original.aclose()
        _release_test_body(record)


@pytest.mark.asyncio
async def test_bound_original_a_rejects_real_worker_b_before_insert(
    database: _Database,
    tmp_path: Path,
) -> None:
    # A second private database avoids locking A while proving distinct real identities.
    other = create_sqlcipher_engine(tmp_path / "private" / "other.db", bytes(reversed(range(32))))
    other_factory = AsyncUnitOfWorkFactory(other)
    handoff, bridge, admission = _owner()
    record = handoff.begin(admission.turn_id)
    permit = handoff.status_start(record)
    original = database.factory()
    try:
        async with original:
            handoff.status_bind_transaction(record, permit, original)
            async with other_factory() as wrong:
                await wrong.run_sync(_create_probe)
                with pytest.raises(PermissionError):
                    await wrong.run_sync(
                        lambda tx: _write(
                            bridge._worker_facet(), permit, _start_candidate(permit), tx
                        )
                    )
                assert (
                    await wrong.run_sync(
                        lambda tx: int(
                            tx.exec_driver_sql("SELECT count(*) FROM bridge_probe").scalar_one()
                        )
                    )
                    == 0
                )
            await original.run_sync(
                lambda tx: _write(bridge._worker_facet(), permit, _start_candidate(permit), tx)
            )
            await original.commit()
        assert handoff.status_acknowledge(record, permit) == "committed"
        assert await _count(database) == 1
    finally:
        await original.aclose()
        await other_factory.aclose()
        other.dispose()
        _release_test_body(record)


@pytest.mark.asyncio
async def test_worker_claim_is_one_shot_and_repository_continuation_is_explicit(
    database: _Database,
) -> None:
    handoff, bridge, admission = _owner()
    record = handoff.begin(admission.turn_id)
    permit = handoff.status_start(record)
    facet = bridge._worker_facet()

    def write(tx: UnitOfWorkProtocol) -> None:
        facet.claim(permit, tx)
        with pytest.raises(PermissionError):
            facet.claim(permit, tx)
        facet.require_claim(permit, tx)
        tx.exec_driver_sql("INSERT INTO bridge_probe(value) VALUES(?)", (1,))
        facet._record_candidate(permit, tx, candidate=_start_candidate(permit))
        with pytest.raises(PermissionError):
            facet._record_candidate(permit, tx, candidate=_start_candidate(permit))

    original = database.factory()
    try:
        async with original:
            handoff.status_bind_transaction(record, permit, original)
            await original.run_sync(write)
            await original.commit()
        assert handoff.status_acknowledge(record, permit) == "committed"
        assert await _count(database) == 1
    finally:
        await original.aclose()
        _release_test_body(record)


@pytest.mark.asyncio
async def test_proven_rollback_retries_same_token_input_under_same_actual_owner(
    database: _Database,
) -> None:
    handoff, bridge, admission = _owner()
    record = handoff.begin(admission.turn_id)
    permit = handoff.status_start(record)
    identities = []
    try:
        for commit in (False, True):
            original = database.factory()
            async with original:
                identities.append(original.transaction_outcome.transaction_id)
                handoff.status_bind_transaction(record, permit, original)
                await original.run_sync(
                    lambda tx: _write(bridge._worker_facet(), permit, _start_candidate(permit), tx)
                )
                if commit:
                    await original.commit()
            assert handoff.status_acknowledge(record, permit) == (
                "committed" if commit else "rolled_back"
            )
            if not commit:
                assert await _count(database) == 0

                async def outsider() -> None:
                    with pytest.raises(PermissionError):
                        handoff.status_retry(record, permit)

                await asyncio.create_task(outsider())
                handoff.status_retry(record, permit)
                assert handoff.status_start(record) is permit
        assert identities[0] != identities[1]
        assert await _count(database) == 1
        with pytest.raises(PermissionError):
            handoff.status_retry(record, permit)
    finally:
        _release_test_body(record)


@pytest.mark.asyncio
@pytest.mark.parametrize("cancel_at", ["candidate", "driver_commit"])
async def test_actual_cancellation_does_not_lose_stored_candidate_or_guess_rollback(
    database: _Database,
    monkeypatch: pytest.MonkeyPatch,
    cancel_at: str,
) -> None:
    handoff, bridge, admission = _owner()
    entered, release = Event(), Event()
    seen: dict[str, Any] = {}
    real_commit = UnitOfWork.commit

    def commit_then_wait(tx: UnitOfWork) -> None:
        real_commit(tx)
        entered.set()
        assert release.wait(WAIT_SECONDS), "commit barrier was not released"

    if cancel_at == "driver_commit":
        monkeypatch.setattr(UnitOfWork, "commit", commit_then_wait)

    async def body() -> None:
        record = handoff.begin(admission.turn_id)
        permit = handoff.status_start(record)
        original = database.factory()
        seen.update(record=record, permit=permit, original=original)

        def write(tx: UnitOfWorkProtocol) -> None:
            _write(bridge._worker_facet(), permit, _start_candidate(permit), tx)
            if cancel_at == "candidate":
                entered.set()
                assert release.wait(WAIT_SECONDS), "candidate barrier was not released"

        try:
            async with original:
                handoff.status_bind_transaction(record, permit, original)
                await original.run_sync(write)
                await original.commit()
        finally:
            seen["ack"] = handoff.status_acknowledge(record, permit)
            await original.aclose()
            _release_test_body(record)

    task = asyncio.create_task(body())
    try:
        assert await asyncio.to_thread(entered.wait, WAIT_SECONDS)
        task.cancel("actual owner cancellation")
        release.set()
        async with asyncio.timeout(WAIT_SECONDS):
            with pytest.raises(asyncio.CancelledError):
                await task
        assert seen["ack"] == ("committed" if cancel_at == "driver_commit" else "rolled_back")
        assert seen["original"].transaction_outcome.exit_complete
        assert await _count(database) == int(cancel_at == "driver_commit")
    finally:
        release.set()
        async with asyncio.timeout(WAIT_SECONDS):
            await asyncio.gather(task, return_exceptions=True)


@pytest.mark.asyncio
async def test_known_commit_needs_complete_exit_then_same_owner_aclose_recovery(
    database: _Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    handoff, bridge, admission = _owner()
    record = handoff.begin(admission.turn_id)
    permit = handoff.status_start(record)
    original = database.factory()
    real_close = Connection.close
    fail_close = True

    def fail_once(connection: Connection) -> None:
        nonlocal fail_close
        if fail_close:
            fail_close = False
            raise RuntimeError("synthetic actual connection close failure")
        real_close(connection)

    try:
        with pytest.raises(RuntimeError, match="synthetic actual connection close failure"):
            async with original:
                handoff.status_bind_transaction(record, permit, original)
                await original.run_sync(
                    lambda tx: _write(bridge._worker_facet(), permit, _start_candidate(permit), tx)
                )
                await original.commit()
                monkeypatch.setattr(Connection, "close", fail_once)
        assert original.transaction_outcome.state == "committed"
        assert not original.transaction_outcome.exit_complete
        assert handoff.status_acknowledge(record, permit) == "unresolved"
        with pytest.raises(PermissionError):
            handoff.status_retry(record, permit)
        await original.aclose()
        assert handoff.status_acknowledge(record, permit) == "committed"
        mutation = handoff.status_mutation(record, event="decision_entered", sources=_SourceIds())
        assert mutation._expected_revision == 0
        assert await _count(database) == 1
    finally:
        monkeypatch.setattr(Connection, "close", real_close)
        await original.aclose()
        _release_test_body(record)


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["unknown_commit", "missing_candidate"])
async def test_unknown_or_committed_missing_candidate_remains_bounded_and_unresolved(
    database: _Database,
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
) -> None:
    handoff, bridge, admission = _owner()
    record = handoff.begin(admission.turn_id)
    permit = handoff.status_start(record)
    original = database.factory()
    real_commit = Connection.commit

    def ambiguous_commit(connection: Connection) -> None:
        real_commit(connection)
        raise RuntimeError("synthetic ambiguous post-commit driver failure")

    try:
        async with original:
            handoff.status_bind_transaction(record, permit, original)
            if failure == "unknown_commit":
                await original.run_sync(
                    lambda tx: _write(bridge._worker_facet(), permit, _start_candidate(permit), tx)
                )
                monkeypatch.setattr(Connection, "commit", ambiguous_commit)
                with pytest.raises(RuntimeError, match="ambiguous post-commit"):
                    await original.commit()
            else:
                await original.run_sync(lambda tx: bridge._worker_facet().claim(permit, tx))
                await original.commit()
        assert handoff.status_acknowledge(record, permit) == "unresolved"
        with pytest.raises(PermissionError):
            handoff.status_retry(record, permit)
        with pytest.raises(PermissionError):
            handoff.status_mutation(record, event="decision_entered", sources=_SourceIds())
        assert handoff.finish(record, "SUCCEEDED") is None
        replacement = SessionAdmission(uuid4(), uuid4(), context_session_id=uuid4())
        handoff.operations.admit_turn(
            household_id=replacement.household_id, turn_id=replacement.turn_id, permit=None
        )
        handoff.resolve_admission = lambda _: replacement
        with pytest.raises(PermissionError):
            handoff.begin(replacement.turn_id)
    finally:
        monkeypatch.setattr(Connection, "commit", real_commit)
        await original.aclose()
        _release_test_body(record)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change",
    [
        {"revision": True},
        {"revision": 1},
        {"phase": "answered"},
        {"validation_entered": 0},
        {"cleanup_complete": True},
        {"sources": _SourceIds(reservation_id=uuid4())},
        {"terminal_source_kind": "receipt", "terminal_source_id": uuid4()},
        {"removed_operation_revision": 0},
    ],
)
async def test_start_candidate_rejects_malformed_or_unrelated_facts(
    database: _Database,
    change: dict[str, Any],
) -> None:
    handoff, bridge, admission = _owner()
    record = handoff.begin(admission.turn_id)
    permit = handoff.status_start(record)
    try:
        async with database.factory() as original:
            handoff.status_bind_transaction(record, permit, original)

            def write(tx: UnitOfWorkProtocol) -> None:
                bridge._worker_facet().claim(permit, tx)
                with pytest.raises((TypeError, ValueError, PermissionError)):
                    bridge._worker_facet()._record_candidate(
                        permit, tx, candidate=replace(_start_candidate(permit), **change)
                    )
                bridge._worker_facet()._record_candidate(
                    permit, tx, candidate=_start_candidate(permit)
                )

            await original.run_sync(write)
            await original.commit()
        assert handoff.status_acknowledge(record, permit) == "committed"
    finally:
        _release_test_body(record)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "event,sources",
    [
        ("invented", _SourceIds()),
        ("decision_entered", _SourceIds(receipt_id=uuid4())),
        ("decision_entered", _SourceIds(reservation_id="forged")),
        ("bind_receipt", _SourceIds()),
        ("remove_profile_projection", _SourceIds()),
        ("close_requested", _SourceIds()),
        ("mark_cleanup_complete", _SourceIds()),
    ],
)
async def test_body_rejects_wrong_event_or_source_shape_before_issuance(
    database: _Database,
    event: str,
    sources: _SourceIds,
) -> None:
    handoff, bridge, admission = _owner()
    record = handoff.begin(admission.turn_id)
    start = handoff.status_start(record)
    try:
        await _apply_candidate(database, handoff, bridge, record, start, _start_candidate(start))
        with pytest.raises((TypeError, ValueError, PermissionError)):
            handoff.status_mutation(record, event=event, sources=sources)
        assert (
            handoff.status_mutation(
                record, event="decision_entered", sources=_SourceIds()
            )._expected_revision
            == 0
        )
    finally:
        _release_test_body(record)


class _ScriptedCleanup(_OperationHandoff):
    """Mechanics-only terminal writer; NOT evidence of production _clean orchestration."""

    script: Any

    async def _clean(self, record: Any, cleanup: Any) -> None:
        await self._status_wait_attempt(record)
        await record.producer_quiescent
        record.lease.resume_body()
        try:
            await self.script(record, cleanup)
        finally:
            if record.lease is not None:
                self.finish(record, "CLEANUP_FAILED")


@pytest.mark.asyncio
@pytest.mark.parametrize("new_cause", ["cancel", "privacy_shield"])
@pytest.mark.parametrize("ordering", ["before", "after"])
@pytest.mark.parametrize("outcome", ["committed", "rolled_back", "unknown"])
async def test_actual_cleanup_cause_generation_linearizes_at_worker_claim(
    database: _Database,
    monkeypatch: pytest.MonkeyPatch,
    new_cause: str,
    ordering: str,
    outcome: str,
) -> None:
    base, bridge, admission = _owner()
    handoff = _ScriptedCleanup(
        base.operations,
        base.resolve_admission,
        base.routes,
        base.citations,
        status=bridge,
        uow_factory=base._uow_factory,
        status_repository=base._status_repository,
    )
    record = handoff.begin(admission.turn_id)
    start = handoff.status_start(record)
    cursor = _start_candidate(start)
    await _apply_candidate(database, handoff, bridge, record, start, cursor)
    loop = asyncio.get_running_loop()
    real_commit = Connection.commit

    async def script(record: Any, cleanup: Any) -> None:
        nonlocal cursor
        close = handoff._status_cleanup_mutation(
            record, cleanup, event="close_requested", sources=cursor.sources
        )
        cursor = replace(cursor, revision=1, phase="closing")
        assert (
            await _apply_candidate(database, handoff, bridge, record, close, cursor) == "committed"
        )
        assert cleanup.acknowledged_cause_generation == 1
        for wide, reason in cleanup.scopes.items():
            await handoff._direct_owned(record, cleanup, reason)
            cleanup.applied_scopes.add(wide)
        audit = uuid4()
        sources = _SourceIds(decision_audit_receipt_id=audit)
        old = handoff._status_cleanup_mutation(
            record, cleanup, event="failure_finalized", sources=sources
        )
        assert old._causes == frozenset({"error"}) and old._cause_generation == 1
        candidate = replace(
            cursor,
            revision=2,
            phase="failed",
            sources=sources,
            terminal_source_kind="approved_audit",
            terminal_source_id=audit,
        )
        changed = Event()
        callback_errors: list[BaseException] = []

        def change() -> None:
            try:
                assert handoff._request(record, new_cause) is cleanup
                handoff._request(record, new_cause)
            except BaseException as error:
                callback_errors.append(error)
            finally:
                changed.set()

        def write(tx: UnitOfWorkProtocol) -> None:
            facet = bridge._worker_facet()
            if ordering == "after":
                facet.claim(old, tx)
            loop.call_soon_threadsafe(change)
            assert changed.wait(WAIT_SECONDS)
            if ordering == "before":
                with pytest.raises(PermissionError):
                    facet.claim(old, tx)
                return
            # Saved claim remains valid after the cause-generation change.
            facet.require_claim(old, tx)
            tx.exec_driver_sql("INSERT INTO bridge_probe(value) VALUES(?)", (2,))
            facet._record_candidate(old, tx, candidate=candidate)

        def ambiguous(connection: Connection) -> None:
            real_commit(connection)
            raise RuntimeError("synthetic terminal unknown")

        original = database.factory()
        async with original:
            handoff.status_bind_transaction(record, old, original)
            await original.run_sync(write)
            if callback_errors:
                raise callback_errors[0]
            assert cleanup.cause_generation == 2
            with pytest.raises(PermissionError):
                handoff._status_cleanup_mutation(
                    record, cleanup, event="interruption_finalized", sources=sources
                )
            if ordering == "after" and outcome != "rolled_back":
                if outcome == "unknown":
                    monkeypatch.setattr(Connection, "commit", ambiguous)
                    with pytest.raises(RuntimeError, match="synthetic terminal unknown"):
                        await original.commit()
                    monkeypatch.setattr(Connection, "commit", real_commit)
                else:
                    await original.commit()
        ack = handoff.status_acknowledge(record, old)
        expected = (
            "rolled_back"
            if ordering == "before"
            else ("unresolved" if outcome == "unknown" else outcome)
        )
        assert ack == expected
        assert cleanup.acknowledged_cause_generation == 1
        if expected == "unresolved":
            with pytest.raises(PermissionError):
                handoff._status_cleanup_mutation(
                    record, cleanup, event="close_requested", sources=sources
                )
            return
        if ack == "committed":
            cursor = candidate
            with pytest.raises(PermissionError):
                handoff._status_cleanup_mutation(
                    record, cleanup, event="interruption_finalized", sources=sources
                )
            follow = handoff._status_cleanup_mutation(
                record, cleanup, event="close_requested", sources=sources
            )
            cursor = replace(cursor, revision=3)
        else:
            with pytest.raises(PermissionError):
                handoff.status_retry(record, old)
            for wide, reason in cleanup.scopes.items():
                if wide not in cleanup.applied_scopes:
                    await handoff._direct_owned(record, cleanup, reason)
                    cleanup.applied_scopes.add(wide)
            follow = handoff._status_cleanup_mutation(
                record, cleanup, event="interruption_finalized", sources=sources
            )
            assert follow is not old and follow._expected_revision == 1
            cursor = replace(candidate, phase="interrupted")
        assert follow._cause_generation == 2 and follow._causes == frozenset({"error", new_cause})
        assert (
            await _apply_candidate(database, handoff, bridge, record, follow, cursor) == "committed"
        )
        assert cleanup.acknowledged_cause_generation == 2
        # Scope work alone cannot acknowledge a new generation; apply actual resource hooks.
        for wide, reason in cleanup.scopes.items():
            await handoff._direct_owned(record, cleanup, reason)
            cleanup.applied_scopes.add(wide)
        completion = handoff.finish(record, "CLOSED")
        assert completion is not None
        assert (
            await _apply_candidate(
                database,
                handoff,
                bridge,
                record,
                completion,
                replace(cursor, revision=cursor.revision + 1, cleanup_complete=True),
            )
            == "committed"
        )

    handoff.script = script
    cleanup = handoff._request(record, "error")
    await handoff.failed(record, RuntimeError("test error"))
    assert cleanup.owner.done()
    result = cleanup.owner.result()
    if result.error is not None:
        raise result.error


@pytest.mark.asyncio
async def test_dead_weak_finish_owner_cannot_be_replaced_or_taken_over(
    receipt_database: _Database,
    catalog: Any,
) -> None:
    database = receipt_database
    async with _receipt_owner(database, open_first=False) as (
        handoff,
        bridge,
        admission,
        dependencies,
    ):
        saved: dict[str, Any] = {}

        async def finish_owner():
            turn = await dependencies.series.open_turn(admission)
            dependencies.turn = turn
            await dependencies.series.prepare_context(turn)
            record = handoff.begin(turn.admission.turn_id, provider_context=turn.context)
            turn.record = record
            await _receipt_cursor(
                database, handoff, bridge, record, catalog, dependencies=dependencies
            )
            durable = await _receipt_sources(database, record, dependencies=dependencies)
            permit = handoff.finish(record, "SUCCEEDED")
            assert permit is not None and record.status.body_task is None
            assert type(record.status.finish_owner_ref) is weakref.ReferenceType
            assert record.status.finish_owner_ref() is asyncio.current_task()
            await dependencies.series.finish_turn(turn, record=record)
            saved.update(record=record, permit=permit, durable=durable)

        task = asyncio.create_task(finish_owner())
        await task
        witness = weakref.ref(task)
        del task
        await asyncio.sleep(0)
        gc.collect()
        assert witness() is None
        record, permit = saved["record"], saved["permit"]
        assert record.status.finish_owner_ref() is None
        original = dependencies.original_factory()
        _assert_receipt_original(dependencies, original)
        with pytest.raises(PermissionError):
            handoff.status_bind_transaction(record, permit, original)
        await original.aclose()
        with pytest.raises(PermissionError):
            handoff.status_acknowledge(record, permit)
        with pytest.raises(PermissionError):
            handoff.status_retry(record, permit)
        # The child already finished its actual manager turn. Do not finish twice.
        assert dependencies.turn is not None and dependencies.turn.session_finished
        replacement = SessionAdmission(
            uuid4(), uuid4(), context_session_id=uuid4(), one_turn_context=False
        )
        dependencies.turn = await dependencies.series.open_turn(replacement)
        await _assert_pending_receipt_replacement(
            database,
            handoff,
            bridge,
            record,
            replacement,
            saved["durable"],
            dependencies=dependencies,
        )
        assert dependencies.turn.context is None


@pytest.mark.asyncio
async def test_real_finish_failure_never_seals_completion(
    receipt_database: _Database,
    catalog: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_core.services.privacy.operation_lifetime import OperationLease

    database = receipt_database
    async with _receipt_owner(database) as (handoff, bridge, admission, dependencies):
        turn = dependencies.turn
        assert turn is not None
        record = handoff.begin(admission.turn_id, provider_context=turn.context)
        turn.record = record
        await _receipt_cursor(database, handoff, bridge, record, catalog, dependencies=dependencies)
        durable = await _receipt_sources(database, record, dependencies=dependencies)
        failure = RuntimeError("synthetic real finish failure")

        def broken_finish(lease):
            raise failure

        with monkeypatch.context() as patch:
            patch.setattr(OperationLease, "finish_body", broken_finish)
            with pytest.raises(RuntimeError) as caught:
                handoff.finish(record, "SUCCEEDED")
            assert caught.value is failure and type(caught.value) is RuntimeError
            assert caught.value.args == ("synthetic real finish failure",)
            assert record.status.finish_permit is None
        replacement = await _open_replacement(dependencies, record)
        assert turn.session_finished and turn.finish_task.result() is None
        assert record.status.finish_permit is None and not record.status.retired
        await _assert_pending_receipt_replacement(
            database, handoff, bridge, record, replacement, durable, dependencies=dependencies
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("ordering", ["before", "after"])
async def test_receipt_preserved_and_late_close_generation_needs_own_ack(
    receipt_database: _Database,
    catalog: Any,
    ordering: str,
) -> None:
    database = receipt_database
    async with _receipt_owner(database) as (base, bridge, admission, dependencies):
        handoff = _ScriptedCleanup(
            base.operations,
            base.resolve_admission,
            base.routes,
            base.citations,
            status=bridge,
            uow_factory=base._uow_factory,
            status_repository=base._status_repository,
        )
        turn = dependencies.turn
        assert turn is not None
        record = handoff.begin(admission.turn_id, provider_context=turn.context)
        turn.record = record
        terminal = await _receipt_cursor(
            database, handoff, bridge, record, catalog, dependencies=dependencies
        )
        durable = await _receipt_sources(database, record, dependencies=dependencies)
        loop = asyncio.get_running_loop()

        async def script(record, cleanup):
            first = handoff._status_cleanup_mutation(
                record, cleanup, event="close_requested", sources=terminal.sources
            )
            candidate = replace(terminal, revision=terminal.revision + 1)
            changed = Event()

            def change():
                try:
                    handoff._request(record, "privacy_shield")
                finally:
                    changed.set()

            def write(tx):
                facet = bridge._worker_facet()
                if ordering == "after":
                    facet.claim(first, tx)
                loop.call_soon_threadsafe(change)
                assert changed.wait(WAIT_SECONDS)
                if ordering == "before":
                    with pytest.raises(PermissionError):
                        facet.claim(first, tx)
                    return
                facet._record_candidate(first, tx, candidate=candidate)

            original = dependencies.original_factory()
            _assert_receipt_original(dependencies, original)
            async with original:
                handoff.status_bind_transaction(record, first, original)
                await original.run_sync(write)
                if ordering == "after":
                    await original.commit()
            ack = handoff.status_acknowledge(record, first)
            assert ack == ("committed" if ordering == "after" else "rolled_back")
            expected_ack = int(ordering == "after")
            assert cleanup.acknowledged_cause_generation == expected_ack
            assert record.status.cause_generation == cleanup.cause_generation == 2
            assert record.status.acknowledged_cause_generation == expected_ack
            cursor = record.status.cursor
            assert cursor.revision == terminal.revision + expected_ack
            assert cursor.phase == terminal.phase == "answered"
            assert cursor.validation_entered and not cursor.cleanup_complete
            assert cursor.sources == terminal.sources
            assert cursor.terminal_source_kind == "receipt"
            assert cursor.terminal_source_id == terminal.terminal_source_id
            for wide, reason in cleanup.scopes.items():
                # Resource hooks only: this test owns probe acknowledgment.
                handoff._cleanup_owner(record, cleanup)
                await handoff.routes.close_owned_turn(
                    handoff=handoff, record=record, cleanup=cleanup, reason=reason
                )
                await handoff.citations.close_turn(turn_id=record.admission.turn_id, reason=reason)
                cleanup.applied_scopes.add(wide)
            assert cleanup.applied_scopes == set(cleanup.scopes) == {False, True}
            assert record.status.cursor is cursor
            assert record.status.cause_generation == cleanup.cause_generation == 2
            assert (
                record.status.acknowledged_cause_generation
                == cleanup.acknowledged_cause_generation
                == expected_ack
            )
            follow = handoff._status_cleanup_mutation(
                record, cleanup, event="close_requested", sources=terminal.sources
            )
            assert follow._expected_revision == terminal.revision + int(ordering == "after")
            assert follow._cause_generation == 2
            assert follow._causes == frozenset({"error", "privacy_shield"})
            preserved = replace(terminal, revision=follow._expected_revision + 1)
            assert (
                await _receipt_apply_candidate(
                    database, handoff, bridge, record, follow, preserved, dependencies=dependencies
                )
                == "committed"
            )
            assert (
                record.status.cause_generation
                == record.status.acknowledged_cause_generation
                == cleanup.acknowledged_cause_generation
                == 2
            )
            assert record.status.cursor.sources == terminal.sources
            assert record.status.cursor.validation_entered
            assert not record.status.cursor.cleanup_complete
            assert record.status.cursor.phase == "answered"
            assert record.status.cursor.terminal_source_id == terminal.terminal_source_id
            completion = handoff.finish(record, "CLOSED")
            assert completion is not None
            assert (
                await _receipt_apply_candidate(
                    database,
                    handoff,
                    bridge,
                    record,
                    completion,
                    replace(preserved, revision=preserved.revision + 1, cleanup_complete=True),
                    dependencies=dependencies,
                )
                == "committed"
            )
            assert record.status.finish_owner_ref is None

        handoff.script = script
        cleanup = handoff._request(record, "error")
        assert cleanup.owner is not None
        database.additional_cleanup_tasks.append(cleanup.owner)
        await handoff.failed(record, RuntimeError("test error"))
        assert cleanup.owner.done()
        failure = cleanup.owner.result().error
        if failure is not None:
            database.additional_cleanup_errors.append(failure)
            raise failure
        await dependencies.series.finish_turn(turn, record=record)
        assert turn.session_finished and turn.finish_task.result() is None
        assert await _receipt_sources(database, record, dependencies=dependencies) == durable


@pytest.mark.asyncio
@pytest.mark.parametrize("blocked_by", ["scope", "generation"])
async def test_finish_without_all_scopes_or_cause_ack_keeps_pending(
    receipt_database: _Database,
    catalog: Any,
    blocked_by: str,
) -> None:
    database = receipt_database
    async with _receipt_owner(database) as (base, bridge, admission, dependencies):
        handoff = _ScriptedCleanup(
            base.operations,
            base.resolve_admission,
            base.routes,
            base.citations,
            status=bridge,
            uow_factory=base._uow_factory,
            status_repository=base._status_repository,
        )
        turn = dependencies.turn
        assert turn is not None
        record = handoff.begin(admission.turn_id, provider_context=turn.context)
        turn.record = record
        terminal = await _receipt_cursor(
            database, handoff, bridge, record, catalog, dependencies=dependencies
        )
        durable = await _receipt_sources(database, record, dependencies=dependencies)

        async def script(record, cleanup):
            if blocked_by == "scope":
                permit = handoff._status_cleanup_mutation(
                    record, cleanup, event="close_requested", sources=terminal.sources
                )
                assert (
                    await _receipt_apply_candidate(
                        database,
                        handoff,
                        bridge,
                        record,
                        permit,
                        replace(terminal, revision=terminal.revision + 1),
                        dependencies=dependencies,
                    )
                    == "committed"
                )
            else:
                for wide, reason in cleanup.scopes.items():
                    # Resource hooks only: keep the generation deliberately unacked.
                    handoff._cleanup_owner(record, cleanup)
                    await handoff.routes.close_owned_turn(
                        handoff=handoff, record=record, cleanup=cleanup, reason=reason
                    )
                    await handoff.citations.close_turn(
                        turn_id=record.admission.turn_id, reason=reason
                    )
                    cleanup.applied_scopes.add(wide)
            assert record.status.cause_generation == cleanup.cause_generation == 1
            expected_ack = int(blocked_by == "scope")
            assert (
                record.status.acknowledged_cause_generation
                == cleanup.acknowledged_cause_generation
                == expected_ack
            )
            assert set(cleanup.scopes) == {False}
            assert cleanup.applied_scopes == (set() if blocked_by == "scope" else {False})
            cursor = record.status.cursor
            assert cursor.revision == terminal.revision + expected_ack
            assert cursor.phase == terminal.phase == "answered"
            assert cursor.validation_entered and not cursor.cleanup_complete
            assert cursor.sources == terminal.sources
            assert cursor.terminal_source_kind == "receipt"
            assert cursor.terminal_source_id == terminal.terminal_source_id
            assert handoff.finish(record, "CLOSED") is None
            assert record.lease is None and record.status.finish_permit is None
            assert record.status.finish_attempted and not record.status.retired
            assert record.status.finish_owner_ref is None
            assert record.status.completed_predecessor is None
            assert record.status.cursor is cursor

        handoff.script = script
        cleanup = handoff._request(record, "error")
        assert cleanup.owner is not None
        database.additional_cleanup_tasks.append(cleanup.owner)
        await handoff.failed(record, RuntimeError("test error"))
        assert cleanup.owner.done()
        failure = cleanup.owner.result().error
        if failure is not None:
            database.additional_cleanup_errors.append(failure)
            raise failure
        replacement = await _open_replacement(dependencies, record)
        assert turn.session_finished and turn.finish_task.result() is None
        await _assert_pending_receipt_replacement(
            database, handoff, bridge, record, replacement, durable, dependencies=dependencies
        )


@pytest.mark.asyncio
async def test_bounded_turnover_clears_retired_slot_and_never_revives_stale_permits(
    receipt_database: _Database,
    catalog: Any,
) -> None:
    database = receipt_database
    async with _receipt_owner(database) as (handoff, bridge, admission, dependencies):
        series = dependencies.series
        roots = (
            series.source,
            series.provider,
            series.sessions,
            series.tracker,
            database.factory,
            database.engine,
            database.engine.pool,
            database.process_lease,
        )
        old: list[Any] = []
        historical: list[Any] = []
        for _ in range(4):
            turn = dependencies.turn
            assert turn is not None
            if turn.context is None:
                await series.prepare_context(turn)
            record = handoff.begin(admission.turn_id, provider_context=turn.context)
            turn.record = record
            start = handoff.status_start(record)
            terminal = await _receipt_cursor(
                database, handoff, bridge, record, catalog, old, dependencies=dependencies
            )
            durable = await _receipt_sources(database, record, dependencies=dependencies)
            historical.append((record, durable))
            completion = handoff.finish(record, "SUCCEEDED")
            assert completion is not None
            assert (
                await _receipt_apply_candidate(
                    database,
                    handoff,
                    bridge,
                    record,
                    completion,
                    replace(terminal, revision=terminal.revision + 1, cleanup_complete=True),
                    dependencies=dependencies,
                )
                == "committed"
            )
            assert record.status.retired and record.status.body_task is None
            assert record.status.attempt is None and record.status.finish_owner_ref is None
            assert record.status.start is None and record.status.cursor is None
            assert record.status.finish_permit is None and record.status.acknowledged is None
            with pytest.raises(PermissionError):
                handoff._status_reservation_attempt(record)
            old.append(start)
            admission = await _open_replacement(dependencies, record)
            assert turn.session_finished and turn.finish_task.result() is None
            for previous, snapshot in historical:
                assert (
                    await _receipt_sources(database, previous, dependencies=dependencies)
                    == snapshot
                )
            assert all(
                left is right
                for left, right in zip(
                    roots,
                    (
                        series.source,
                        series.provider,
                        series.sessions,
                        series.tracker,
                        database.factory,
                        database.engine,
                        database.engine.pool,
                        database.process_lease,
                    ),
                    strict=True,
                )
            )
        turn = dependencies.turn
        assert turn is not None and len(series.turns) == 5
        await series.prepare_context(turn)
        next_record = handoff.begin(admission.turn_id, provider_context=turn.context)
        turn.record = next_record
        assert len({item.adult.id for item in series.turns}) == 5
        assert len({id(item.context) for item in series.turns}) == 5
        original = dependencies.original_factory()
        _assert_receipt_original(dependencies, original)
        async with original:
            for stale in old:
                with pytest.raises(PermissionError):
                    await original.run_sync(
                        lambda tx, token=stale: bridge._worker_facet().claim(token, tx)
                    )
            await original.rollback()
        assert bridge._slot is next_record.status
        for previous, snapshot in historical:
            assert await _receipt_sources(database, previous, dependencies=dependencies) == snapshot


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["fallback", "resource_failure", "self_join", "wide_scope"])
async def test_unmodified_clean_preserves_real_resource_failure_fallback_and_scope_behavior(
    database: _Database,
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
) -> None:
    handoff, bridge, admission = _owner()
    record = handoff.begin(admission.turn_id)
    start = handoff.status_start(record)
    await _apply_candidate(database, handoff, bridge, record, start, _start_candidate(start))
    calls: list[tuple[str, str]] = []

    class Routes:
        async def close_turn(self, *, turn_id: UUID, reason: str) -> None:
            raise AssertionError("owned resource probe must not use unowned close")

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
            calls.append(("routes", reason))
            if mode == "self_join":
                with pytest.raises(RuntimeError, match="search_cleanup_self_join"):
                    await handoff.close(record.admission.turn_id, reason)
            if mode == "wide_scope" and reason == "error":
                handoff._request(record, "privacy_shield")
            if mode == "resource_failure":
                raise RuntimeError("synthetic real resource failure")

    class Citations:
        async def close_turn(self, *, turn_id: UUID, reason: str) -> None:
            calls.append(("citations", reason))

    handoff.routes, handoff.citations = Routes(), Citations()
    if mode == "fallback":

        def fail_create(*args: Any, **kwargs: Any) -> Any:
            raise RuntimeError("synthetic cleanup task creation failure")

        monkeypatch.setattr(asyncio, "create_task", fail_create)
    cleanup = handoff._request(record, "error")
    try:
        await handoff.failed(record, RuntimeError("body failure"))
    finally:
        monkeypatch.undo()
    assert record.lease is None and record.status.finish_permit is None
    assert ("routes", "error") in calls and ("citations", "error") in calls
    if mode == "wide_scope":
        assert ("routes", "privacy_shield") in calls
        assert ("citations", "privacy_shield") in calls
        assert cleanup.applied_scopes == {False, True}
    if mode == "resource_failure":
        assert cleanup.applied_scopes == set()
    if mode == "fallback":
        assert cleanup.fallback_started and cleanup.fallback_driver is None
    assert cleanup.settlement.done()
    assert not record.status.retired
    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
        _admit_replacement(handoff)


@pytest.mark.asyncio
async def test_rollback_cannot_be_rescued_with_fresh_mutation_or_plan(database: _Database) -> None:
    handoff, bridge, admission = _owner()
    record = handoff.begin(admission.turn_id)
    start = handoff.status_start(record)
    cursor = _start_candidate(start)
    try:
        await _apply_candidate(database, handoff, bridge, record, start, cursor)
        permit = handoff.status_mutation(record, event="decision_entered", sources=_SourceIds())
        await _apply_candidate(
            database,
            handoff,
            bridge,
            record,
            permit,
            replace(cursor, revision=1, phase="deciding"),
            commit=False,
        )
        with pytest.raises(PermissionError):
            handoff.status_mutation(record, event="decision_entered", sources=_SourceIds())
        route = plans._route(plans._commitment()).model_copy(
            update={
                "household_id": admission.household_id,
                "turn_id": admission.turn_id,
                "session_id": admission.context_session_id,
            }
        )
        plan = ControlledSearchPlannedBranch(plans._decision(route), route, object())
        with pytest.raises(PermissionError):
            handoff.publish_plan(record, plan)
        handoff.status_retry(record, permit)
        await _apply_candidate(
            database, handoff, bridge, record, permit, replace(cursor, revision=1, phase="deciding")
        )
    finally:
        _release_test_body(record)


@pytest.mark.asyncio
@pytest.mark.parametrize("field", ["effect", "terminal_source_kind"])
async def test_candidate_primitive_validation_never_invokes_caller_equality(
    database: _Database,
    field: str,
) -> None:
    class CallbackValue:
        def __eq__(self, other: object) -> bool:
            raise AssertionError("caller equality invoked")

    handoff, bridge, admission = _owner()
    record = handoff.begin(admission.turn_id)
    permit = handoff.status_start(record)
    candidate = replace(_start_candidate(permit), **{field: CallbackValue()})
    try:
        async with database.factory() as original:
            handoff.status_bind_transaction(record, permit, original)

            def write(tx: UnitOfWorkProtocol) -> None:
                bridge._worker_facet().claim(permit, tx)
                with pytest.raises((PermissionError, TypeError, ValueError)):
                    bridge._worker_facet()._record_candidate(permit, tx, candidate=candidate)

            await original.run_sync(write)
        assert handoff.status_acknowledge(record, permit) == "rolled_back"
    finally:
        _release_test_body(record)


@pytest.mark.asyncio
async def test_body_bind_rechecks_actual_lease_after_turn_seal(database: _Database) -> None:
    handoff, _, admission = _owner()
    record = handoff.begin(admission.turn_id)
    permit = handoff.status_start(record)
    handoff.operations.seal_turn(record.binding)
    try:
        async with database.factory() as original:
            with pytest.raises(RuntimeError, match="operation_turn_sealed"):
                handoff.status_bind_transaction(record, permit, original)
        assert handoff.status_acknowledge(record, permit) == "unclaimed"
    finally:
        _release_test_body(record)


@pytest.mark.asyncio
async def test_terminal_cleanup_selection_requires_already_applied_resource_scopes(
    database: _Database,
) -> None:
    base, bridge, admission = _owner()
    handoff = _ScriptedCleanup(
        base.operations,
        base.resolve_admission,
        base.routes,
        base.citations,
        status=bridge,
        uow_factory=base._uow_factory,
        status_repository=base._status_repository,
    )
    record = handoff.begin(admission.turn_id)
    start = handoff.status_start(record)
    cursor = _start_candidate(start)
    await _apply_candidate(database, handoff, bridge, record, start, cursor)

    async def script(record: Any, cleanup: Any) -> None:
        close = handoff._status_cleanup_mutation(
            record, cleanup, event="close_requested", sources=cursor.sources
        )
        await _apply_candidate(
            database, handoff, bridge, record, close, replace(cursor, revision=1, phase="closing")
        )
        with pytest.raises(PermissionError):
            handoff._status_cleanup_mutation(
                record,
                cleanup,
                event="failure_finalized",
                sources=_SourceIds(decision_audit_receipt_id=uuid4()),
            )

    handoff.script = script
    cleanup = handoff._request(record, "error")
    await handoff.failed(record, RuntimeError("test error"))
    if cleanup.owner.result().error is not None:
        raise cleanup.owner.result().error
