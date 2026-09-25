# Search Subject Capture Fixture Implementation Plan

> **For agentic workers:** Use `superpowers:executing-plans` only after ROOT incorporates this recipe into the compatibility appendix and authorizes implementation. This document is source-only; it does not authorize execution, source edits, Git writes, or a new worker.

**Goal:** Replace manual tracker admission in owned search fixtures with a real session and genuine production subject capture before `handoff.begin`.

**Architecture:** Seed an adult through the actual SQL profile repository on the passed factory, open the exact requested session through `SessionManager`/`TurnCoordinator`, and invoke the production subject source through its bound personalized context producer. Return the original context and retained session/source custody. Identity recognition and neutral persona selection are explicitly synthetic upstream inputs; SQL subject authority, capture issuance and one-shot transfer are real.

**Tech Stack:** Python, existing SQLCipher factory/repositories, pytest fixture helpers, production session/context/search classes.

## Global Constraints

- Planning artifact only; no runtime, production or existing test changes in this task.
- Preserve lockout checkpoints `06b25e17…` and `778074d4…` unchanged.
- Caller supplies an already-head SQLCipher database; no migration, facade registration, engine creation or factory replacement here.
- Caller supplies the existing shared database custody lists `additional_cleanup_tasks` and `additional_cleanup_errors`. Setup/cleanup failures register their original exception there; an actual finish task registers before its first wait. The database fixture checks errors first and requires every registered task done and successful before any factory close, disposal, unlink or process-lease release.
- Caller owns the separately planned `_SearchProcessBinding(*, lease, factory, database, epoch)` and calls `bridge._configure_process_binding(binding)` before using this helper. One actual fixture database lease/epoch; this helper neither mints nor copies a process guard.
- No `SearchSubjectSnapshot` or capture constructor, no positive status/cleanup receipt, no private production reset.
- No provider, hardware, browser, network, installed database or credentials.
- All asynchronous setup is bounded by ten seconds and runs inline in the test task. Planned process gates are bounded at 180 seconds by ROOT's existing runner.
- This helper captures a subject; it does **not** establish cloud consent, authenticate a human, complete durable cleanup, quiesce deletion or recover a restart.

## Concrete scope and interface

Create only `tests/fixtures/search_subject_capture.py` when implementation is authorized. ROOT owns `_owner` and other callsite adaptations in its compatibility appendix. No production method is added for this fixture.

The exported async context manager is `search_subject_capture(database, clock, bridge, tracker, admission, *, originals)`. It consumes the caller's mutable list of actual operation UoWs but stores its own setup originals separately, preserving existing operation-count assertions. It yields `CapturedSearchSubject` containing `.sessions`, `.source`, `.provider`, exact `.context`, production-issued `.subject` (`SearchSubjectSnapshot`) and persisted `.adult` (`Profile`). Assign `.record` immediately after the actual handoff begin. The context manager retains the object through body and original-transaction cleanup.

Privacy choice is explicit:

- If `tracker.authority` is real, reuse that **same** `PrivacyAuthorityStore`, require its process epoch to equal `bridge.process_epoch`, and require it already open. Do not reopen a passed authority.
- If it is `None`, keep `TurnCoordinator.privacy_authority=None` and keep the original tracker unchanged. Create a real, isolated source-only privacy store at `bridge.process_epoch` and open its synthetic fixture state using the existing API. This does not turn the None-authority tracker into a valid provider tracker; existing provider-tracker negative tests retain their meaning. The source's full cloud `prepare` is prohibited by the consent tripwire.

ROOT explicitly approved the tiny `test_guest_bootstrap._Budget` and `_Reachy` behaviors as synthetic unrelated teardown dependencies. Their exact bodies are copied locally below: importing that test module would cycle back through `test_search_status_budget_writes` during collection. The actual `SessionManager.finish`/`TurnCoordinator` barrier still runs, but its test Reachy receipt is **not** hardware/safety qualification or evidence for the process/subject/SQL boundary. Teardown never calls `handoff.finish`, fabricates a durable search cleanup receipt, marks status complete, resets private authority, or directly retires the tracker turn. Failed or uncertain teardown retains its exact roots and task.

### Task 1: Add the complete capture helper and adapt owner setup

- [ ] Add this complete helper module.

```python
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

from tuntun_contracts.budget import BudgetReconciliationRequest
from tuntun_contracts.identity import IdentityDecision, IdentityStatus, PersonaProjection
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.identity_repositories import SqlProfileRepository
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.bootstrap.container import _ProductionSearchTurnAuthorityProvider
from tuntun_core.domain.profile import Profile, ProfileClass
from tuntun_core.services.context_builder import ContextBuilder
from tuntun_core.services.identity.runtime import PrivateCommitmentService
from tuntun_core.services.persona_builder import PersonaBuilder
from tuntun_core.services.personalized_turn_context import (
    PersonalizedTurnContextProvider, ProviderTurnContext, SessionLanguageRegistry, TranscribedTurn,
)
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.search.operation_handoff import _Record
from tuntun_core.services.search.status_writes import _SearchStatusBridge
from tuntun_core.services.search.subject_binding import SearchSubjectSnapshot
from tuntun_core.services.sessions.manager import SessionAdmission, SessionManager
from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator
from tuntun_core.services.storage_time import utc_storage

from tests.identity_support import task1_test_identity_keys


# Explicitly synthetic unrelated teardown ports, copied to avoid a test-module
# import cycle. Neither supplies proof for process/subject/SQL admission.
class _Budget:
    def __init__(self) -> None:
        self.reconciliations: list[BudgetReconciliationRequest] = []

    async def reconcile_turn(self, request: BudgetReconciliationRequest) -> tuple[()]:
        self.reconciliations.append(request)
        return ()


class _Reachy:
    def __init__(self) -> None:
        self.stopped_turns: list[UUID | None] = []

    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        self.stopped_turns.append(turn_id)
        return SafetyReceipt(turn_id=turn_id, playback_stopped=True,
                             motion_stopped=True, buffers_cleared=True)


class _UnusedSourceConsent:
    async def require(self, *args, **kwargs):
        raise AssertionError("capture-only fixture cannot authorize cloud reasoning")


class _SyntheticIdentity:
    def __init__(self, turn_id, subject_id, clock):
        self.turn_id, self.subject_id, self.clock = turn_id, subject_id, clock
        self.calls = 0

    async def require_current_for_turn(self, turn_id):
        assert turn_id == self.turn_id
        self.calls += 1
        return IdentityDecision(
            status=IdentityStatus.VERIFIED, subject_id=self.subject_id,
            reason_code="synthetic-upstream-identity-for-sql-capture-fixture",
            expires_at=self.clock.now() + timedelta(minutes=5),
        )


class _NeutralProfiles:
    def __init__(self, factory, keys, originals, adult):
        self.factory, self.keys, self.originals, self.adult = factory, keys, originals, adult
        self.calls = 0

    async def get_persona_projection(self, household_id, subject_id, observed_at):
        assert (household_id, subject_id) == (self.adult.household_id, self.adult.id)
        original = self.factory()
        self.originals.append(original)
        async with original:
            repository = SqlProfileRepository(original, PrivateCommitmentService(self.keys.audit_payload))
            stored = await repository.get_scoped(household_id, subject_id)
            assert stored == self.adult and stored.active and stored.revoked_at is None
            crypto = ProfileCrypto(self.keys.profile.root_key, key_id=self.keys.profile.key_id)
            assert crypto.open_display_label(
                household_id, subject_id, stored.version, stored.encrypted_display_label,
            ) == "Synthetic search adult"
            await original.rollback()
        assert original.terminal_release_complete
        assert original.transaction_outcome.state == "rolled_back"
        self.calls += 1
        # Synthetic neutral persona projection only. The source already performed
        # require_current_search_subject against actual SQL and validates this role.
        return PersonaProjection(role="adult", context="general", tone="neutral",
                                 depth="standard", learning_level="none")


@dataclass(eq=False)
class CapturedSearchSubject:
    database: object
    clock: object
    bridge: _SearchStatusBridge
    tracker: PrivacyOperationTracker
    sessions: SessionManager
    admission: SessionAdmission
    source_privacy: PrivacyAuthorityStore
    originals: list
    setup_originals: list = field(default_factory=list)
    record: _Record | None = None
    adult: Profile | None = None
    source: _ProductionSearchTurnAuthorityProvider | None = None
    provider: PersonalizedTurnContextProvider | None = None
    context: ProviderTurnContext | None = None
    subject: SearchSubjectSnapshot | None = None
    setup_complete: bool = False
    body_released: bool = False
    session_finished: bool = False
    finish_task: asyncio.Task[None] | None = None
    setup_error: BaseException | None = None
    cleanup_errors: list[BaseException] = field(default_factory=list)


# Retain before first await; remove only after the actual session barrier ends.
# Failed setup/cleanup keeps the exact roots and any unfinished finish task.
_CAPTURE_FIXTURE_CUSTODY: list[CapturedSearchSubject] = []


async def prepare_search_subject_capture(*, database, clock, bridge, tracker, admission, originals):
    assert type(database.factory) is AsyncUnitOfWorkFactory
    assert type(bridge) is _SearchStatusBridge and bridge.clock is clock
    assert type(tracker) is PrivacyOperationTracker
    assert type(admission) is SessionAdmission
    assert not admission.one_turn_context or admission.context_session_id == admission.turn_id
    assert bridge._slot is None and bridge._subject_preparation is None
    assert bridge._subject_source is None
    privacy = tracker.authority
    if privacy is None:
        privacy = PrivacyAuthorityStore(bridge.process_epoch)
        privacy.reopen_after_verified_owner(privacy.observe_closed_for_verified_owner())
    else:
        assert type(privacy) is PrivacyAuthorityStore
        assert privacy.state_snapshot().process_epoch == bridge.process_epoch
        privacy.require_open()
    sessions = SessionManager(TurnCoordinator(
        _Budget(), _Reachy(), clock, privacy_authority=tracker.authority, operations=tracker,
    ))
    custody = CapturedSearchSubject(database, clock, bridge, tracker, sessions,
                                    admission, privacy, originals)
    _CAPTURE_FIXTURE_CUSTODY.append(custody)
    try:
        async with asyncio.timeout(10):
            keys = task1_test_identity_keys()
            now, subject_id = clock.now(), uuid4()
            crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
            adult = Profile(
                id=subject_id, household_id=admission.household_id, guardian_id=None,
                guardian_generation=0, profile_class=ProfileClass.ADULT,
                encrypted_display_label=crypto.seal_display_label(
                    admission.household_id, subject_id, 1, "Synthetic search adult",
                ), encrypted_persona_traits=None, current_consent_receipt_ids=(), active=True,
                authority_generation=1, version=1, next_reenrollment_reminder_at=None,
                created_at=now, updated_at=now, revoked_at=None,
            )
            custody.adult = adult
            original = database.factory()
            custody.setup_originals.append(original)
            async with original:
                # Existing households belong to the caller. Never overwrite one.
                def ensure_household(tx):
                    present = tx.exec_driver_sql(
                        "SELECT id FROM households WHERE id=?", (str(admission.household_id),),
                    ).scalar_one_or_none()
                    if present is None:
                        assert tx.exec_driver_sql(
                            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
                            "VALUES(?,?,?,?)",
                            (str(admission.household_id), b"synthetic-household-label",
                             "Asia/Singapore", utc_storage(now)),
                        ).rowcount == 1
                    else:
                        assert present == str(admission.household_id)
                await original.run_sync(ensure_household)
                repository = SqlProfileRepository(original, PrivateCommitmentService(keys.audit_payload))
                await repository.insert(adult)
                assert await repository.get_scoped(adult.household_id, adult.id) == adult
                await original.commit()
            assert original.terminal_release_complete
            assert original.transaction_outcome.state == "committed"
            # This is the sole admission. Delete manual tracker.admit_turn at
            # the callsite; do not retire/re-admit an already opened tracker here.
            opened = await sessions.open(
                admission.household_id, admission.turn_id,
                context_session_id=None if admission.one_turn_context else admission.context_session_id,
            )
            assert opened == admission
            custody.admission = opened
            identity = _SyntheticIdentity(opened.turn_id, adult.id, clock)
            profiles = _NeutralProfiles(database.factory, keys, custody.setup_originals, adult)
            source = _ProductionSearchTurnAuthorityProvider(
                sessions=sessions, identity=identity, profiles=profiles,
                uow_factory=database.factory, privacy_authority=privacy,
                consent_evidence=_UnusedSourceConsent(), clock=clock, status=bridge,
            )
            custody.source = source
            bridge._configure_subject_source(source)
            provider = PersonalizedTurnContextProvider(
                sessions, identity, profiles, SessionLanguageRegistry(),
                ContextBuilder(PersonaBuilder.from_directory(Path("prompts"))), clock,
                search_subjects=source,
            )
            custody.provider = provider
            sessions.register_session_ended_handler(provider.on_session_ended)
            context = await provider.prepare(opened.turn_id, TranscribedTurn("Synthetic fixture query", "en"))
            subject = bridge._subject_for_context(opened.turn_id, context)
            assert subject is not None and subject.subject_id == adult.id
            assert subject.subject_authority_generation == 1 and subject.profile_class is ProfileClass.ADULT
            assert subject.household_id == opened.household_id
            assert subject.context_session_id == opened.context_session_id
            assert identity.calls == profiles.calls == 1
            custody.context, custody.subject = context, subject
            custody.setup_complete = True
            return custody
    except BaseException as error:
        custody.setup_error = error
        # This includes cancellation/timeout before the context manager yields.
        # Global custody alone cannot stop the owning DB fixture's teardown.
        database.additional_cleanup_errors.append(error)
        with suppress(BaseException):
            BaseException.add_note(error, "Search capture fixture roots retained; setup is not cleanup proof.")
        raise


async def close_search_subject_capture(custody, *, record: _Record | None, primary=None):
    try:
        if custody.session_finished:
            return
        assert custody in _CAPTURE_FIXTURE_CUSTODY
        if not custody.setup_complete:
            raise RuntimeError("search_capture_fixture_setup_unproven")
        factory = custody.database.factory
        if (factory.terminal_cleanup_quarantined or factory._active_owner is not None
                or factory._transaction_lock.locked()):
            raise RuntimeError("search_capture_fixture_original_pending")
        if any(not item.terminal_release_complete for item in (*custody.setup_originals, *custody.originals)):
            raise RuntimeError("search_capture_fixture_original_pending")
        if record is not None:
            assert record.admission == custody.admission
            slot = record.status
            if slot is not None and (slot.route_removal is not None
                    or (slot.attempt is not None and slot.attempt.original is not None)):
                raise RuntimeError("search_capture_fixture_status_original_pending")
        assert custody.provider is not None
        if not custody.body_released:
            custody.provider.on_turn_ended(custody.admission.turn_id)
            if record is not None and record.lease is not None:
                record.lease.finish_body()
            custody.body_released = True
        # Do not mutate record.lease/status/cursor/cleanup or directly retire its
        # tracker. The actual manager/coordinator owns the normal session barrier.
        if custody.finish_task is None:
            async def finish_session() -> None:
                assert await custody.sessions.finish(custody.admission.turn_id)
                if not custody.admission.one_turn_context:
                    assert await custody.sessions.end_context_session(custody.admission.context_session_id)
                assert custody.sessions.active is None
                assert custody.sessions.inflight_operation_count == 0
            coroutine = finish_session()
            try:
                custody.finish_task = asyncio.create_task(coroutine)
            except BaseException:
                # Preserve task-construction failure. The outer handler records
                # that exact error as a shared DB hold even though no task exists.
                with suppress(BaseException):
                    coroutine.close()
                raise
            custody.database.additional_cleanup_tasks.append(custody.finish_task)
        done, _ = await asyncio.wait({custody.finish_task}, timeout=10)
        if custody.finish_task not in done:
            raise RuntimeError("search_capture_fixture_finish_pending")
        custody.finish_task.result()
        custody.session_finished = True
        _CAPTURE_FIXTURE_CUSTODY.remove(custody)
    except BaseException as error:
        custody.cleanup_errors.append(error)
        # Includes pending original/body checks, task-construction failure,
        # task failure, timeout and cancellation. Never discard the actual task.
        custody.database.additional_cleanup_errors.append(error)
        if primary is None:
            raise
        with suppress(BaseException):
            BaseException.add_note(primary, f"Search capture fixture custody retained: {type(error).__name__}")


@asynccontextmanager
async def search_subject_capture(database, clock, bridge, tracker, admission, *, originals):
    capture = await prepare_search_subject_capture(
        database=database, clock=clock, bridge=bridge, tracker=tracker,
        admission=admission, originals=originals,
    )
    primary = None
    try:
        yield capture
    except BaseException as error:
        primary = error
        raise
    finally:
        await close_search_subject_capture(capture, record=capture.record, primary=primary)
```

- [ ] ROOT adapts `_owner` from `@contextmanager def` to `@asynccontextmanager async def` and changes callers to `async with`, all inline in each test task. Keep actual factory observation and budget/repository construction. Remove its manual `tracker.admit_turn`; no second admission.

The exact new setup/body block, after `bridge`, `originals`, `guard`, `service` and `original_factory` construction, replaces the current handoff construction, manual admission, begin and body-finally:

```python
async with search_subject_capture(
    database, clock, bridge, tracker, admission, originals=originals,
) as capture:
    def resolve_admission(turn_id):
        current = capture.sessions.active
        return current if current is not None and current.turn_id == turn_id else None
    handoff = _OperationHandoff(
        tracker, resolve_admission, _NoResources(), _NoResources(),
        status=bridge, uow_factory=original_factory, status_repository=repository,
    )
    # No await, context copy, reconstruction or second prepare between capture and begin.
    record = handoff.begin(capture.admission.turn_id, provider_context=capture.context)
    capture.record = record
    assert record.admission == capture.sessions.active
    yield _Owner(handoff, record, status, repository, guard, service, clock, evidence, originals)
```

The actual `handoff.resolve_admission` above returns the real manager's active admission only for the matching turn. Do not retain the old unconditional requested-admission lambda.

The default existing `_owner` admission must be made internally coherent. Its current explicit random `context_session_id` leaves `one_turn_context=True` via the dataclass default, unlike `SessionManager.open`. Replace that construction with:

```python
admission = SessionAdmission(uuid4(), uuid4(), context_session_id=uuid4(), one_turn_context=False)
```

For caller-supplied admissions, preserve the explicit one-turn semantics. A one-turn admission must have `context_session_id == turn_id`; malformed combinations should fail the equality assertion, not be silently rewritten. ROOT inventories such callsites separately.

- [ ] Before dispatch, ROOT source-checks the frozen new process guard against this exact factory/source identity and epoch; the helper never wraps `database.factory`. Ensure no caller creates a second bridge epoch or lease just for capture.
- [ ] After authorized implementation, ROOT runs its selected compatibility nodes with the established 180-second runner, including `test_public_service_binds_every_real_financial_outcome`, `test_status_cas_failure_rolls_back_already_written_source_binding_and_warning`, and `test_financial_cursor_advances_only_after_actual_original_commit_exit_and_ack` in `tests/integration/search/test_search_status_budget_writes.py`. Existing negative provider-tracker cases must retain their original rejection causes. A collection/setup prerequisite failure is not behavioral RED.

## Honest limits and teardown ownership

Successful `provider.prepare` returns only after its production SQL subject read exits and rolls back; the additional direct repository reads are retained in `setup_originals`. The caller's `originals` continues to count only its original operation writes. If preparation raises, source-original termination cannot be inferred from the exception: the complete fixture roots remain retained and the original exception is registered in `database.additional_cleanup_errors` before it propagates, even though `search_subject_capture` has not yielded and cannot reach its body-finally. Caller database teardown must first check that shared error list, then require all registered actual cleanup tasks done and successful, before its known-terminal factory/engine protocol. It must not discard this custody to make an uncertain cleanup pass.

The bounded teardown task is retained both in capture custody and `database.additional_cleanup_tasks` before its first wait; timeout/cancellation of that wait neither discards nor cancels the task. A repeated close uses the same retained task, never a substitute completed token or replacement task. Task-construction failure closes only the unstarted coroutine and registers the exact original error through the outer cleanup handler. All cleanup failures, including pre-finish original/body checks, are registered as shared database error holds. On cleanup failure the original test exception remains primary, with the cleanup failure noted using `BaseException.add_note` and retained. The shared error hold is deliberately sticky: a later finished task or repeated close does not erase a prior setup/cleanup uncertainty or authorize teardown; no recovery/reset protocol is added here.

A successful real session barrier is still not durable search cleanup, nor does synthetic `_Reachy` qualify hardware. There is no new native lease, synthetic financial row or process/subject/SQL receipt. Tests that deliberately retain an unresolved original must first execute their existing authentic resolution/failure ownership protocol; this helper cannot clear it for them. An expected genuine safety/coverage failure must be asserted by the owning test, not swallowed or converted to cleanup success. This bounded plan correction does not make the full capture/compatibility activation ready; ROOT still owns its complete source review and selected runtime gates.
