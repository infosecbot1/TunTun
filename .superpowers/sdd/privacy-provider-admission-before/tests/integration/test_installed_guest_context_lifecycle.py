from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Iterator
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast
from uuid import UUID

import pytest
import pytest_asyncio
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Engine
from tuntun_contracts.budget import BudgetReconciliationRequest
from tuntun_contracts.poc.framing import PttErrorReason, PttSafetyReceipt, PttSessionOutcome
from tuntun_core.adapters.poc.local_guest_disclosure import LocalGuestDisclosureCollector
from tuntun_core.adapters.reachy.production_ptt import ReachyLivePttSafetyAuthority
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.connection import (
    QualifiedSQLCipherConnection,
    _registry_snapshot,
)
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.local_guest_disclosure import (
    SqlLocalGuestDisclosurePresentationWriter,
)
from tuntun_core.bootstrap.container import build_task1_sqlcipher_uow_factory
from tuntun_core.bootstrap.installed_live_cloud import (
    InstalledGuestLiveAdmissionService,
    InstalledGuestLiveContext,
)
from tuntun_core.bootstrap.live_voice import SqlGuestVoiceSessions
from tuntun_core.domain.profile import GuestConsentPurpose
from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
from tuntun_core.services.identity.consent import GuestSessionConsentService
from tuntun_core.services.identity.guest_cloud_consent import GuestCloudConsentBootstrapService
from tuntun_core.services.identity.runtime import (
    HmacReceiptSigner,
    IdentityAuditLedger,
    PrivateCommitmentService,
)
from tuntun_core.services.sessions.manager import SessionManager, SessionRejected
from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, TurnCoordinator
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWorkFactory
from tuntun_testing.fake_clock import FakeClock

from tests.identity_support import task1_test_identity_keys

NOW = datetime(2026, 9, 20, 12, tzinfo=UTC)
HOUSEHOLD = UUID(int=501)
DEVICE = UUID(int=502)
CONTEXT = UUID(int=504)
TURN = UUID(int=505)
PURPOSES = ("cloud_stt", "cloud_reasoning", "cloud_tts")


class _Budget:
    def __init__(self) -> None:
        self.requests: list[BudgetReconciliationRequest] = []

    async def reconcile_turn(self, request: BudgetReconciliationRequest) -> tuple[()]:
        self.requests.append(request)
        return ()


class _Resolver:
    async def resolve(self) -> InstalledGuestLiveContext:
        return InstalledGuestLiveContext(HOUSEHOLD, DEVICE, CONTEXT, 1)


class _HumanInput:
    def __init__(self, response: str = "yes") -> None:
        self.response = response
        self.presented: list[GuestConsentPurpose] = []
        self.decided: list[GuestConsentPurpose] = []

    async def present(self, *, purpose: GuestConsentPurpose, text: str) -> None:
        assert text
        self.presented.append(purpose)

    async def decide(self, *, purpose: GuestConsentPurpose, text: str) -> str:
        assert text
        self.decided.append(purpose)
        return self.response


@pytest.fixture
def guest_sqlcipher_engine(tmp_path: Path) -> Iterator[Engine]:
    private = tmp_path / "private"
    private.mkdir(mode=0o700)
    path = private / "guest-context.db"
    config = Config(str(Path(__file__).resolve().parents[2] / "apps/core/alembic.ini"))
    config.attributes["sqlcipher_path"] = path
    config.attributes["sqlcipher_key"] = bytes(range(32))
    command.upgrade(config, "head")
    engine = create_sqlcipher_engine(path, bytes(range(32)))
    try:
        with engine.begin() as connection:
            assert isinstance(connection.connection.driver_connection, QualifiedSQLCipherConnection)
            assert connection.exec_driver_sql("PRAGMA cipher_version").scalar_one()
            assert sorted(
                connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalars()
            ) == sorted(ScriptDirectory.from_config(config).get_heads())
            connection.exec_driver_sql(
                "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
                "VALUES(?,?,?,?)",
                (str(HOUSEHOLD), b"synthetic-household", "Asia/Singapore", utc_storage(NOW)),
            )
            connection.exec_driver_sql(
                "INSERT INTO devices(id,household_id,kind,certificate_fingerprint,"
                "signing_public_key,signing_key_id,last_sequence,paired_at) "
                "VALUES(?,?,?,?,?,?,0,?)",
                (
                    str(DEVICE),
                    str(HOUSEHOLD),
                    "reachy",
                    "synthetic-fingerprint",
                    b"synthetic-public-key",
                    "synthetic-key-v1",
                    utc_storage(NOW),
                ),
            )
        yield engine
    finally:
        engine.dispose()
        assert _registry_snapshot(path) is None


@dataclass
class _Runtime:
    engine: Engine
    uow: AsyncUnitOfWorkFactory
    clock: FakeClock
    budget: _Budget
    authority: ReachyLivePttSafetyAuthority
    coordinator: TurnCoordinator
    manager: SessionManager
    sessions: SqlGuestVoiceSessions
    ended: list[UUID]

    def service(self, human: _HumanInput) -> InstalledGuestLiveAdmissionService:
        keys = task1_test_identity_keys()
        writer = SqlLocalGuestDisclosurePresentationWriter(
            self.uow, self.clock, PrivateCommitmentService(keys.audit_payload)
        )
        consents = GuestSessionConsentService(
            cast(IdentityUnitOfWorkFactory, self.uow),
            IdentityAuditLedger(
                AsyncAuditLedger(
                    AuditLedger(keys.audit_chain.key_id, keys.audit_chain.root_key, self.clock)
                )
            ),
            HmacReceiptSigner(keys.receipt.root_key, key_id=keys.receipt.key_id),
        )
        return InstalledGuestLiveAdmissionService(
            context_resolver=_Resolver(),
            session_factory=lambda _: self.sessions,
            disclosure_collector=LocalGuestDisclosureCollector(human, writer),
            guest_cloud_consents=GuestCloudConsentBootstrapService(
                guest_consents=consents, clock=self.clock
            ),
            clock=self.clock,
        )

    def row(self) -> tuple[object, ...] | None:
        with self.engine.connect() as connection:
            row = connection.exec_driver_sql(
                "SELECT household_id,device_id,state,closed_at FROM sessions WHERE id=?",
                (str(CONTEXT),),
            ).fetchone()
        return None if row is None else tuple(row)


@pytest_asyncio.fixture
async def runtime(guest_sqlcipher_engine: Engine) -> AsyncIterator[_Runtime]:
    clock = FakeClock(NOW)
    budget = _Budget()
    authority = ReachyLivePttSafetyAuthority()
    coordinator = TurnCoordinator(budget=budget, reachy=authority, clock=clock)
    manager = SessionManager(coordinator)
    uow = build_task1_sqlcipher_uow_factory(
        guest_sqlcipher_engine, clock, task1_test_identity_keys()
    )
    ended: list[UUID] = []

    async def on_end(context_id: UUID) -> None:
        ended.append(context_id)

    manager.register_session_ended_handler(on_end)
    sessions = SqlGuestVoiceSessions(
        manager=manager,
        uow_factory=uow,
        clock=clock,
        household_id=HOUSEHOLD,
        device_id=DEVICE,
        context_session_id=CONTEXT,
    )
    try:
        yield _Runtime(
            guest_sqlcipher_engine,
            uow,
            clock,
            budget,
            authority,
            coordinator,
            manager,
            sessions,
            ended,
        )
    finally:
        await uow.aclose()
        assert manager.inflight_operation_count == 0


@pytest.mark.asyncio
async def test_real_installed_consent_keeps_context_without_physical_turn(
    runtime: _Runtime,
) -> None:
    human = _HumanInput()
    admission = await runtime.service(human).admit()

    assert admission.sessions is runtime.sessions
    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "active", None)
    assert runtime.coordinator.state is CoordinatorState.IDLE
    assert runtime.manager.active is None
    assert runtime.budget.requests == []
    assert runtime.ended == []
    assert tuple(human.presented) == PURPOSES
    assert tuple(human.decided) == PURPOSES
    with runtime.engine.connect() as connection:
        rows = connection.exec_driver_sql(
            "SELECT id,purpose,granted FROM guest_session_consent_receipts "
            "WHERE household_id=? AND session_id=?",
            (str(HOUSEHOLD), str(CONTEXT)),
        ).fetchall()
    assert {row[0] for row in rows} == {
        str(value) for value in admission.evidence.consent_receipt_ids
    }
    assert {row[1] for row in rows} == set(PURPOSES)
    assert all(row[2] == 1 for row in rows)


@pytest.mark.asyncio
async def test_declined_local_consent_aborts_without_physical_turn(runtime: _Runtime) -> None:
    human = _HumanInput("no")
    with pytest.raises(PermissionError, match="^installed_guest_cloud_admission_unavailable$"):
        await runtime.service(human).admit()
    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "cancelled", utc_storage(NOW))
    assert runtime.coordinator.state is CoordinatorState.IDLE
    assert runtime.manager.active is None
    assert runtime.budget.requests == []
    assert runtime.ended == []
    assert human.decided == ["cloud_stt"]


@pytest.mark.asyncio
async def test_context_close_before_first_voice_is_durable_and_idempotent(
    runtime: _Runtime,
) -> None:
    await runtime.service(_HumanInput()).admit()
    assert await runtime.sessions.close_context() is True
    assert await runtime.sessions.close_context() is False
    await runtime.sessions.abort_context()
    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "closed", utc_storage(NOW))
    assert runtime.coordinator.state is CoordinatorState.IDLE
    assert runtime.ended == []


@pytest.mark.asyncio
async def test_open_context_scope_and_existing_row_are_not_adopted(runtime: _Runtime) -> None:
    with pytest.raises(PermissionError, match="scope_mismatch"):
        await runtime.sessions.open_context(UUID(int=99), context_session_id=CONTEXT)
    with pytest.raises(PermissionError, match="scope_mismatch"):
        await runtime.sessions.open_context(HOUSEHOLD, context_session_id=UUID(int=99))
    assert runtime.row() is None
    with runtime.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO sessions(id,household_id,device_id,state,opened_at,last_activity_at) "
            "VALUES(?,?,?,'active',?,?)",
            (str(CONTEXT), str(HOUSEHOLD), str(DEVICE), utc_storage(NOW), utc_storage(NOW)),
        )
    before = runtime.row()
    with pytest.raises(PermissionError, match="binding_mismatch"):
        await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
    await runtime.sessions.abort_context()
    assert await runtime.sessions.close_context() is False
    assert runtime.row() == before
    assert runtime.manager.active is None
    assert runtime.coordinator.state is CoordinatorState.IDLE


@pytest.mark.asyncio
async def test_context_cancel_after_real_commit_joins_abort_despite_repeated_cancel(
    runtime: _Runtime,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    committed = asyncio.Event()
    cleanup_committed = asyncio.Event()
    release_cleanup = asyncio.Event()
    original_commit = AsyncUnitOfWork.commit
    commits = 0

    async def gated_commit(uow: AsyncUnitOfWork) -> None:
        nonlocal commits
        await original_commit(uow)
        commits += 1
        if commits == 1:
            committed.set()
            await asyncio.Event().wait()
        elif commits == 2:
            cleanup_committed.set()
            await release_cleanup.wait()

    monkeypatch.setattr(AsyncUnitOfWork, "commit", gated_commit)
    task = asyncio.create_task(runtime.service(_HumanInput()).admit())
    try:
        await asyncio.wait_for(committed.wait(), 2)
        assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "active", None)
        task.cancel("first cancellation")
        await asyncio.wait_for(cleanup_committed.wait(), 2)
        task.cancel("second cancellation")
        await asyncio.sleep(0)
        assert not task.done()
        release_cleanup.set()
        with pytest.raises(asyncio.CancelledError, match="first cancellation"):
            await task
    finally:
        release_cleanup.set()
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    assert commits == 2
    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "cancelled", utc_storage(NOW))
    assert runtime.coordinator.state is CoordinatorState.IDLE
    assert runtime.manager.active is None
    assert runtime.ended == []
    with pytest.raises(PermissionError, match="context_closed"):
        await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)


@pytest.mark.asyncio
async def test_failed_commit_preserves_differently_stamped_replacement(
    runtime: _Runtime,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_commit = AsyncUnitOfWork.commit
    failure = OSError("synthetic commit failure")
    first = True
    replacement_timestamp = utc_storage(NOW + timedelta(seconds=1))

    async def failed_commit(uow: AsyncUnitOfWork) -> None:
        nonlocal first
        if first:
            first = False
            await uow.rollback()
            with runtime.engine.begin() as connection:
                connection.exec_driver_sql(
                    "INSERT INTO sessions(id,household_id,device_id,state,"
                    "opened_at,last_activity_at) "
                    "VALUES(?,?,?,'active',?,?)",
                    (
                        str(CONTEXT),
                        str(HOUSEHOLD),
                        str(DEVICE),
                        replacement_timestamp,
                        replacement_timestamp,
                    ),
                )
            raise failure
        await original_commit(uow)

    monkeypatch.setattr(AsyncUnitOfWork, "commit", failed_commit)
    with pytest.raises(OSError) as captured:
        await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
    assert captured.value is failure
    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "active", None)
    assert "additional live voice context cleanup failure" in failure.__notes__
    assert runtime.coordinator.state is CoordinatorState.IDLE


class _BoundBridge:
    """Synthetic external transport boundary, used only for actual voice turns."""

    def __init__(self, turn_id: UUID) -> None:
        self.turn_id = turn_id
        self.closes = 0
        self.final_outcome: PttSessionOutcome | None = None
        self.final_safety_receipt: PttSafetyReceipt | None = None

    async def close(self, *, reason: PttErrorReason = PttErrorReason.TURN_CANCELLED) -> None:
        self.closes += 1
        self.final_outcome = PttSessionOutcome.CANCELLED
        self.final_safety_receipt = PttSafetyReceipt(
            turn_id=self.turn_id,
            new_capture_rejected=True,
            recording_stopped=True,
            playback_stopped=True,
            motion_stopped=True,
            audio_reactive_disabled=True,
            owned_buffers_cleared=True,
        )


@pytest.mark.asyncio
async def test_first_real_voice_reuses_context_and_keeps_bound_safety(runtime: _Runtime) -> None:
    await runtime.service(_HumanInput()).admit()
    bridge = _BoundBridge(TURN)
    async with runtime.authority.bind(turn_id=TURN, bridge=bridge):
        admission = await runtime.sessions.open(HOUSEHOLD, TURN, context_session_id=CONTEXT)
        assert admission.context_session_id == CONTEXT
        for terminalize in (runtime.sessions.close_context, runtime.sessions.abort_context):
            with pytest.raises(RuntimeError, match="live_voice_turn_active"):
                await terminalize()
        assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "active", None)
        assert await runtime.sessions.finish(TURN) is True
        assert bridge.closes == 1
    assert runtime.coordinator.state is CoordinatorState.IDLE
    assert runtime.ended == []
    assert await runtime.sessions.close_context() is True
    assert await runtime.sessions.close_context() is False
    assert runtime.ended == [CONTEXT]
    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "closed", utc_storage(NOW))


@pytest.mark.asyncio
async def test_actual_unbound_voice_finish_still_fails_closed(runtime: _Runtime) -> None:
    await runtime.service(_HumanInput()).admit()
    await runtime.sessions.open(HOUSEHOLD, TURN, context_session_id=CONTEXT)
    with pytest.raises(PermissionError, match="live_voice_session_persistence_required"):
        await runtime.sessions.finish(TURN)
    assert runtime.coordinator.state is CoordinatorState.SAFETY_BLOCKED
    assert runtime.manager.active is not None
    assert runtime.manager.active.turn_id == TURN
    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "cancelled", utc_storage(NOW))
    assert runtime.ended == []


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ("close", "abort", "rejected_open"))
@pytest.mark.parametrize("had_voice", (False, True))
async def test_unrelated_physical_turn_does_not_strand_owned_context(
    runtime: _Runtime,
    operation: str,
    had_voice: bool,
) -> None:
    await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
    if had_voice:
        previous = _BoundBridge(TURN)
        async with runtime.authority.bind(turn_id=TURN, bridge=previous):
            await runtime.sessions.open(HOUSEHOLD, TURN, context_session_id=CONTEXT)
            assert await runtime.sessions.finish(TURN) is True
    foreign_turn, foreign_context = UUID(int=601), UUID(int=602)
    bridge = _BoundBridge(foreign_turn)
    async with runtime.authority.bind(turn_id=foreign_turn, bridge=bridge):
        await runtime.manager.open(HOUSEHOLD, foreign_turn, context_session_id=foreign_context)
        try:
            if operation == "close":
                assert await runtime.sessions.close_context() is True
            elif operation == "abort":
                await runtime.sessions.abort_context()
            else:
                with pytest.raises(SessionRejected, match="busy"):
                    await runtime.sessions.open(
                        HOUSEHOLD, UUID(int=777), context_session_id=CONTEXT
                    )
            assert runtime.manager.active is not None
            assert runtime.manager.active.turn_id == foreign_turn
            assert bridge.closes == 0
            state = "closed" if operation == "close" else "cancelled"
            assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), state, utc_storage(NOW))
            assert runtime.ended == ([CONTEXT] if had_voice else [])
        finally:
            await runtime.manager.finish(foreign_turn)
            await runtime.manager.end_context_session(foreign_context)


@pytest.mark.asyncio
async def test_busy_manager_rejects_new_context_before_sql_insert(runtime: _Runtime) -> None:
    bridge = _BoundBridge(TURN)
    async with runtime.authority.bind(turn_id=TURN, bridge=bridge):
        await runtime.manager.open(HOUSEHOLD, TURN)
        try:
            with pytest.raises(RuntimeError, match="live_voice_turn_active"):
                await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
            assert runtime.row() is None
        finally:
            await runtime.manager.finish(TURN)


@pytest.mark.asyncio
async def test_context_cannot_reopen_or_open_after_abort(runtime: _Runtime) -> None:
    await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
    with pytest.raises(PermissionError, match="already_open"):
        await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
    await runtime.sessions.abort_context()
    with pytest.raises(PermissionError, match="context_closed"):
        await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
    with pytest.raises(PermissionError, match="context_closed"):
        await runtime.sessions.open(HOUSEHOLD, TURN, context_session_id=CONTEXT)


@pytest.mark.asyncio
async def test_rejected_second_voice_preserves_current_physical_and_sql_ownership(
    runtime: _Runtime,
) -> None:
    await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
    bridge = _BoundBridge(TURN)
    async with runtime.authority.bind(turn_id=TURN, bridge=bridge):
        await runtime.sessions.open(HOUSEHOLD, TURN, context_session_id=CONTEXT)
        try:
            with pytest.raises(SessionRejected, match="busy"):
                await runtime.sessions.open(HOUSEHOLD, UUID(int=999), context_session_id=CONTEXT)
            assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "active", None)
            assert runtime.manager.active is not None
            assert runtime.manager.active.turn_id == TURN
            assert bridge.closes == 0
            assert await runtime.sessions.finish(TURN) is True
        finally:
            if runtime.manager.active is not None:
                await runtime.manager.cancel(TURN, "workflow_cancelled")
    assert await runtime.sessions.close_context() is True
    assert runtime.ended == [CONTEXT]


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ("close_context", "abort_context"))
async def test_context_terminalization_preserves_internal_commit_cancellation(
    runtime: _Runtime,
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
) -> None:
    await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
    original_commit = AsyncUnitOfWork.commit
    cancellation = asyncio.CancelledError("synthetic internal commit cancellation")

    async def cancelling_commit(uow: AsyncUnitOfWork) -> None:
        await original_commit(uow)
        raise cancellation

    monkeypatch.setattr(AsyncUnitOfWork, "commit", cancelling_commit)
    with pytest.raises(asyncio.CancelledError) as captured:
        await getattr(runtime.sessions, operation)()
    assert captured.value is cancellation
    state = "closed" if operation == "close_context" else "cancelled"
    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), state, utc_storage(NOW))
    assert runtime.manager.active is None
    assert await runtime.sessions.close_context() is False


@pytest.mark.asyncio
async def test_first_voice_commit_failure_cleans_both_existing_sql_and_physical_owners(
    runtime: _Runtime,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await runtime.service(_HumanInput()).admit()
    original_commit = AsyncUnitOfWork.commit
    first = True

    async def failing_commit(uow: AsyncUnitOfWork) -> None:
        nonlocal first
        if first:
            first = False
            raise OSError("synthetic first voice commit failure")
        await original_commit(uow)

    monkeypatch.setattr(AsyncUnitOfWork, "commit", failing_commit)
    bridge = _BoundBridge(TURN)
    async with runtime.authority.bind(turn_id=TURN, bridge=bridge):
        with pytest.raises(PermissionError, match="live_voice_session_persistence_required"):
            await runtime.sessions.open(HOUSEHOLD, TURN, context_session_id=CONTEXT)
    assert bridge.closes == 1
    assert runtime.manager.active is None
    assert runtime.coordinator.state is CoordinatorState.IDLE
    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "cancelled", utc_storage(NOW))
    assert runtime.ended == [CONTEXT]
    assert await runtime.sessions.close_context() is False


@pytest.mark.parametrize("control_type", (SystemExit, KeyboardInterrupt))
def test_context_open_preserves_primary_when_owned_cleanup_raises_process_control(
    guest_sqlcipher_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    control_type: type[BaseException],
) -> None:
    # Isolate the event loop so a regression cannot interrupt pytest's own loop.
    primary = OSError("synthetic primary commit failure")
    cleanup_error = control_type("synthetic owned cleanup control flow")
    original_commit = AsyncUnitOfWork.commit
    commits = 0
    completed: list[str] = []

    async def failing_commit(uow: AsyncUnitOfWork) -> None:
        nonlocal commits
        await original_commit(uow)
        commits += 1
        raise primary if commits == 1 else cleanup_error

    monkeypatch.setattr(AsyncUnitOfWork, "commit", failing_commit)

    async def exercise() -> None:
        clock = FakeClock(NOW)
        coordinator = TurnCoordinator(
            budget=_Budget(), reachy=ReachyLivePttSafetyAuthority(), clock=clock
        )
        manager = SessionManager(coordinator)
        uow = AsyncUnitOfWorkFactory(guest_sqlcipher_engine)
        sessions = SqlGuestVoiceSessions(
            manager=manager,
            uow_factory=uow,
            clock=clock,
            household_id=HOUSEHOLD,
            device_id=DEVICE,
            context_session_id=CONTEXT,
        )
        try:
            with pytest.raises(OSError) as captured:
                await sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
            assert captured.value is primary
            assert "additional live voice context cleanup failure" in primary.__notes__
            assert commits == 2
            assert await sessions.close_context() is False
            assert coordinator.state is CoordinatorState.IDLE
            with guest_sqlcipher_engine.connect() as connection:
                assert (
                    connection.exec_driver_sql(
                        "SELECT state FROM sessions WHERE id=?", (str(CONTEXT),)
                    ).scalar_one()
                    == "cancelled"
                )
            assert not [
                task
                for task in asyncio.all_tasks()
                if task is not asyncio.current_task() and not task.done()
            ]
            completed.append("caller_observed_cleanup")
        finally:
            await uow.aclose()
            completed.append("uow_closed")

    escaped: BaseException | None = None
    try:
        asyncio.run(exercise())
    except (SystemExit, KeyboardInterrupt) as error:
        escaped = error
    assert escaped is None, "owned cleanup process control escaped its observing caller"
    assert completed == ["caller_observed_cleanup", "uow_closed"]


@pytest.mark.asyncio
async def test_context_internal_cancellation_identity_after_handled_caller_cancellation(
    runtime: _Runtime,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
    original_commit = AsyncUnitOfWork.commit
    cancellation = asyncio.CancelledError("internal cancellation after handled caller cancel")

    async def cancelling_commit(uow: AsyncUnitOfWork) -> None:
        await original_commit(uow)
        raise cancellation

    monkeypatch.setattr(AsyncUnitOfWork, "commit", cancelling_commit)

    async def caller() -> None:
        task = asyncio.current_task()
        assert task is not None
        task.cancel("previous caller cancellation")
        with suppress(asyncio.CancelledError):
            await asyncio.sleep(0)
        assert task.cancelling() == 1
        with pytest.raises(asyncio.CancelledError) as captured:
            await runtime.sessions.close_context()
        assert captured.value is cancellation

    await asyncio.create_task(caller())
    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "closed", utc_storage(NOW))
