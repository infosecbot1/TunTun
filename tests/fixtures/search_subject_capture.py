from __future__ import annotations

import asyncio
import inspect
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from types import CoroutineType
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
    PersonalizedTurnContextProvider,
    ProviderTurnContext,
    SessionLanguageRegistry,
    TranscribedTurn,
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
        return SafetyReceipt(
            turn_id=turn_id, playback_stopped=True, motion_stopped=True, buffers_cleared=True
        )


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
            status=IdentityStatus.VERIFIED,
            subject_id=self.subject_id,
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
            repository = SqlProfileRepository(
                original, PrivateCommitmentService(self.keys.audit_payload)
            )
            stored = await repository.get_scoped(household_id, subject_id)
            assert stored == self.adult and stored.active and stored.revoked_at is None
            crypto = ProfileCrypto(self.keys.profile.root_key, key_id=self.keys.profile.key_id)
            assert (
                crypto.open_display_label(
                    household_id,
                    subject_id,
                    stored.version,
                    stored.encrypted_display_label,
                )
                == "Synthetic search adult"
            )
            await original.rollback()
        assert original.terminal_release_complete
        assert original.transaction_outcome.state == "rolled_back"
        self.calls += 1
        # Synthetic neutral persona projection only. The source already performed
        # require_current_search_subject against actual SQL and validates this role.
        return PersonaProjection(
            role="adult", context="general", tone="neutral", depth="standard", learning_level="none"
        )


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
    sessions = SessionManager(
        TurnCoordinator(
            _Budget(),
            _Reachy(),
            clock,
            privacy_authority=tracker.authority,
            operations=tracker,
        )
    )
    custody = CapturedSearchSubject(
        database, clock, bridge, tracker, sessions, admission, privacy, originals
    )
    _CAPTURE_FIXTURE_CUSTODY.append(custody)
    try:
        async with asyncio.timeout(10):
            keys = task1_test_identity_keys()
            now, subject_id = clock.now(), uuid4()
            crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
            adult = Profile(
                id=subject_id,
                household_id=admission.household_id,
                guardian_id=None,
                guardian_generation=0,
                profile_class=ProfileClass.ADULT,
                encrypted_display_label=crypto.seal_display_label(
                    admission.household_id,
                    subject_id,
                    1,
                    "Synthetic search adult",
                ),
                encrypted_persona_traits=None,
                current_consent_receipt_ids=(),
                active=True,
                authority_generation=1,
                version=1,
                next_reenrollment_reminder_at=None,
                created_at=now,
                updated_at=now,
                revoked_at=None,
            )
            custody.adult = adult
            original = database.factory()
            custody.setup_originals.append(original)
            async with original:
                # Existing households belong to the caller. Never overwrite one.
                def ensure_household(tx):
                    present = tx.exec_driver_sql(
                        "SELECT id FROM households WHERE id=?",
                        (str(admission.household_id),),
                    ).scalar_one_or_none()
                    if present is None:
                        assert (
                            tx.exec_driver_sql(
                                "INSERT INTO households("
                                "id,display_label_ciphertext,timezone,created_at) "
                                "VALUES(?,?,?,?)",
                                (
                                    str(admission.household_id),
                                    b"synthetic-household-label",
                                    "Asia/Singapore",
                                    utc_storage(now),
                                ),
                            ).rowcount
                            == 1
                        )
                    else:
                        assert present == str(admission.household_id)

                await original.run_sync(ensure_household)
                repository = SqlProfileRepository(
                    original, PrivateCommitmentService(keys.audit_payload)
                )
                await repository.insert(adult)
                assert await repository.get_scoped(adult.household_id, adult.id) == adult
                await original.commit()
            assert original.terminal_release_complete
            assert original.transaction_outcome.state == "committed"
            # This is the sole admission. Delete manual tracker.admit_turn at
            # the callsite; do not retire/re-admit an already opened tracker here.
            opened = await sessions.open(
                admission.household_id,
                admission.turn_id,
                context_session_id=None
                if admission.one_turn_context
                else admission.context_session_id,
            )
            assert opened == admission
            custody.admission = opened
            identity = _SyntheticIdentity(opened.turn_id, adult.id, clock)
            profiles = _NeutralProfiles(database.factory, keys, custody.setup_originals, adult)
            source = _ProductionSearchTurnAuthorityProvider(
                sessions=sessions,
                identity=identity,
                profiles=profiles,
                uow_factory=database.factory,
                privacy_authority=privacy,
                consent_evidence=_UnusedSourceConsent(),
                clock=clock,
                status=bridge,
            )
            custody.source = source
            bridge._configure_subject_source(source)
            provider = PersonalizedTurnContextProvider(
                sessions,
                identity,
                profiles,
                SessionLanguageRegistry(),
                ContextBuilder(PersonaBuilder.from_directory(Path("prompts"))),
                clock,
                search_subjects=source,
            )
            custody.provider = provider
            sessions.register_session_ended_handler(provider.on_session_ended)
            context = await provider.prepare(
                opened.turn_id, TranscribedTurn("Synthetic fixture query", "en")
            )
            subject = bridge._subject_for_context(opened.turn_id, context)
            assert subject is not None and subject.subject_id == adult.id
            assert (
                subject.subject_authority_generation == 1
                and subject.profile_class is ProfileClass.ADULT
            )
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
            BaseException.add_note(
                error, "Search capture fixture roots retained; setup is not cleanup proof."
            )
        raise


async def close_search_subject_capture(custody, *, record: _Record | None, primary=None):
    try:
        if custody.session_finished:
            return
        assert custody in _CAPTURE_FIXTURE_CUSTODY
        if not custody.setup_complete:
            raise RuntimeError("search_capture_fixture_setup_unproven")
        factory = custody.database.factory
        if (
            factory.terminal_cleanup_quarantined
            or factory._active_owner is not None
            or factory._transaction_lock.locked()
        ):
            raise RuntimeError("search_capture_fixture_original_pending")
        if any(
            not item.terminal_release_complete
            for item in (*custody.setup_originals, *custody.originals)
        ):
            raise RuntimeError("search_capture_fixture_original_pending")
        if record is not None:
            assert record.admission == custody.admission
            slot = record.status
            if slot is not None and (
                slot.route_removal is not None
                or (slot.attempt is not None and slot.attempt.original is not None)
            ):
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
                    assert await custody.sessions.end_context_session(
                        custody.admission.context_session_id
                    )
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
            BaseException.add_note(
                primary, f"Search capture fixture custody retained: {type(error).__name__}"
            )


@asynccontextmanager
async def search_subject_capture(database, clock, bridge, tracker, admission, *, originals):
    capture = await prepare_search_subject_capture(
        database=database,
        clock=clock,
        bridge=bridge,
        tracker=tracker,
        admission=admission,
        originals=originals,
    )
    primary = None
    try:
        yield capture
    except BaseException as error:
        primary = error
        raise
    finally:
        await close_search_subject_capture(capture, record=capture.record, primary=primary)


async def prepare_existing_search_subject_capture(
    *,
    database,
    clock,
    bridge,
    tracker,
    admission,
    originals,
    subject_id,
    profile_source,
    consent_evidence,
    expected_display_label,
    budget=None,
    on_capture=None,
):
    assert type(database.factory) is AsyncUnitOfWorkFactory
    assert type(bridge) is _SearchStatusBridge and bridge.clock is clock
    assert type(tracker) is PrivacyOperationTracker
    assert type(admission) is SessionAdmission
    assert not admission.one_turn_context or admission.context_session_id == admission.turn_id
    assert type(subject_id) is UUID and subject_id.int != 0
    assert type(expected_display_label) is str and expected_display_label
    assert bridge._slot is None and bridge._subject_preparation is None
    assert bridge._subject_source is None
    if on_capture is not None:
        if not callable(on_capture):
            raise TypeError("search_capture_observer_callable_required")
        observer_forms = (
            on_capture,
            # Callability is checked above; inspect async __call__ metadata here.
            getattr(type(on_capture), "__call__", None),  # noqa: B004
        )
        if any(
            inspect.iscoroutinefunction(value) or inspect.isasyncgenfunction(value)
            for value in observer_forms
        ):
            raise TypeError("search_capture_synchronous_observer_required")
        if asyncio.get_running_loop().get_task_factory() is not None:
            raise RuntimeError("search_capture_default_task_factory_required")
    privacy = tracker.authority
    assert type(privacy) is PrivacyAuthorityStore
    assert privacy.state_snapshot().process_epoch == bridge.process_epoch
    privacy.require_open()
    sessions = SessionManager(
        TurnCoordinator(
            _Budget() if budget is None else budget,
            _Reachy(),
            clock,
            privacy_authority=privacy,
            operations=tracker,
        )
    )
    custody = CapturedSearchSubject(
        database, clock, bridge, tracker, sessions, admission, privacy, originals
    )
    _CAPTURE_FIXTURE_CUSTODY.append(custody)
    try:
        if on_capture is not None:
            observer_result = on_capture(custody)
            if observer_result is not None:
                if (
                    type(observer_result) is CoroutineType
                    and inspect.getcoroutinestate(observer_result) == inspect.CORO_CREATED
                ):
                    observer_result.close()
                raise TypeError("search_capture_observer_must_return_none")
        async with asyncio.timeout(10):
            keys = task1_test_identity_keys()
            original = database.factory()
            custody.setup_originals.append(original)
            async with original:
                repository = SqlProfileRepository(
                    original, PrivateCommitmentService(keys.audit_payload)
                )
                adult = await repository.get_scoped(admission.household_id, subject_id)
                assert adult.id == subject_id and adult.household_id == admission.household_id
                assert adult.profile_class is ProfileClass.ADULT
                assert adult.active and adult.revoked_at is None
                assert adult.authority_generation >= 1
                crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
                assert (
                    crypto.open_display_label(
                        adult.household_id, adult.id, adult.version, adult.encrypted_display_label
                    )
                    == expected_display_label
                )
                await original.rollback()
            assert original.terminal_release_complete
            assert original.transaction_outcome.state == "rolled_back"
            custody.adult = adult
            opened = await sessions.open(
                admission.household_id,
                admission.turn_id,
                context_session_id=None
                if admission.one_turn_context
                else admission.context_session_id,
            )
            assert opened == admission
            custody.admission = opened
            identity = _SyntheticIdentity(opened.turn_id, adult.id, clock)
            source = _ProductionSearchTurnAuthorityProvider(
                sessions=sessions,
                identity=identity,
                profiles=profile_source,
                uow_factory=database.factory,
                privacy_authority=privacy,
                consent_evidence=consent_evidence,
                clock=clock,
                status=bridge,
            )
            custody.source = source
            bridge._configure_subject_source(source)
            provider = PersonalizedTurnContextProvider(
                sessions,
                identity,
                profile_source,
                SessionLanguageRegistry(),
                ContextBuilder(PersonaBuilder.from_directory(Path("prompts"))),
                clock,
                search_subjects=source,
            )
            custody.provider = provider
            sessions.register_session_ended_handler(provider.on_session_ended)
            context = await provider.prepare(
                opened.turn_id, TranscribedTurn("current synthetic weather", "en")
            )
            subject = bridge._subject_for_context(opened.turn_id, context)
            assert subject is not None and subject.subject_id == adult.id
            assert subject.subject_authority_generation == adult.authority_generation
            assert subject.profile_class is adult.profile_class
            assert subject.household_id == opened.household_id
            assert subject.context_session_id == opened.context_session_id
            assert identity.calls == 1
            custody.context, custody.subject = context, subject
            custody.setup_complete = True
            return custody
    except BaseException as error:
        custody.setup_error = error
        database.additional_cleanup_errors.append(error)
        with suppress(BaseException):
            BaseException.add_note(
                error, "Existing-subject capture roots retained; setup is not cleanup proof."
            )
        raise


@asynccontextmanager
async def existing_search_subject_capture(
    database,
    clock,
    bridge,
    tracker,
    admission,
    *,
    originals,
    subject_id,
    profile_source,
    consent_evidence,
    expected_display_label,
    budget=None,
    on_capture=None,
):
    capture = await prepare_existing_search_subject_capture(
        database=database,
        clock=clock,
        bridge=bridge,
        tracker=tracker,
        admission=admission,
        originals=originals,
        subject_id=subject_id,
        profile_source=profile_source,
        consent_evidence=consent_evidence,
        expected_display_label=expected_display_label,
        budget=budget,
        on_capture=on_capture,
    )
    primary = None
    try:
        yield capture
    except BaseException as error:
        primary = error
        raise
    finally:
        await close_search_subject_capture(capture, record=capture.record, primary=primary)


@dataclass(eq=False)
class SearchCaptureTurn:
    admission: SessionAdmission
    setup_originals: list = field(default_factory=list)
    adult: Profile | None = None
    context: ProviderTurnContext | None = None
    subject: SearchSubjectSnapshot | None = None
    record: _Record | None = None
    opened: bool = False
    body_released: bool = False
    session_finished: bool = False
    finish_task: asyncio.Task[None] | None = None
    setup_error: BaseException | None = None
    cleanup_errors: list[BaseException] = field(default_factory=list)
    identity_calls: int = 0
    projection_calls: int = 0


_CAPTURE_SERIES_CUSTODY: list[SearchCaptureSeries] = []


class _SeriesIdentity:
    def __init__(self, series):
        self.series = series

    async def require_current_for_turn(self, turn_id):
        turn = self.series._selected_turn()
        assert turn.admission.turn_id == turn_id and turn.adult is not None
        turn.identity_calls += 1
        return IdentityDecision(
            status=IdentityStatus.VERIFIED,
            subject_id=turn.adult.id,
            reason_code="synthetic-upstream-identity-for-sql-capture-fixture",
            expires_at=self.series.clock.now() + timedelta(minutes=5),
        )


class _SeriesProfiles:
    def __init__(self, series):
        self.series = series

    async def get_persona_projection(self, household_id, subject_id, observed_at):
        turn = self.series._selected_turn()
        assert turn.adult is not None
        reader = _NeutralProfiles(
            self.series.database.factory,
            self.series.keys,
            turn.setup_originals,
            turn.adult,
        )
        result = await reader.get_persona_projection(household_id, subject_id, observed_at)
        assert reader.calls == 1
        turn.projection_calls += 1
        return result


async def _finish_series_turn(series, turn):
    assert await series.sessions.finish(turn.admission.turn_id)
    if not turn.admission.one_turn_context:
        assert await series.sessions.end_context_session(turn.admission.context_session_id)
    assert series.sessions.active is None
    assert series.sessions.inflight_operation_count == 0


class SearchCaptureSeries:
    def __init__(self, *, database, clock, bridge, tracker, originals):
        assert type(database.factory) is AsyncUnitOfWorkFactory
        assert type(bridge) is _SearchStatusBridge and bridge.clock is clock
        assert type(tracker) is PrivacyOperationTracker
        assert bridge._slot is None and bridge._subject_preparation is None
        assert bridge._subject_source is None
        self.database, self.clock, self.bridge = database, clock, bridge
        self.tracker, self.originals = tracker, originals
        self.turns: list[SearchCaptureTurn] = []
        self.current: SearchCaptureTurn | None = None
        self.closed = False
        self.keys = task1_test_identity_keys()
        privacy = tracker.authority
        if privacy is None:
            privacy = PrivacyAuthorityStore(bridge.process_epoch)
            privacy.reopen_after_verified_owner(privacy.observe_closed_for_verified_owner())
        else:
            assert type(privacy) is PrivacyAuthorityStore
            assert privacy.state_snapshot().process_epoch == bridge.process_epoch
            privacy.require_open()
        self.source_privacy = privacy
        self.sessions = SessionManager(
            TurnCoordinator(
                _Budget(),
                _Reachy(),
                clock,
                privacy_authority=tracker.authority,
                operations=tracker,
            )
        )
        self.identity, self.profiles = _SeriesIdentity(self), _SeriesProfiles(self)
        _CAPTURE_SERIES_CUSTODY.append(self)
        try:
            self.source = _ProductionSearchTurnAuthorityProvider(
                sessions=self.sessions,
                identity=self.identity,
                profiles=self.profiles,
                uow_factory=database.factory,
                privacy_authority=privacy,
                consent_evidence=_UnusedSourceConsent(),
                clock=clock,
                status=bridge,
            )
            bridge._configure_subject_source(self.source)
            self.provider = PersonalizedTurnContextProvider(
                self.sessions,
                self.identity,
                self.profiles,
                SessionLanguageRegistry(),
                ContextBuilder(PersonaBuilder.from_directory(Path("prompts"))),
                clock,
                search_subjects=self.source,
            )
            self.sessions.register_session_ended_handler(self.provider.on_session_ended)
        except BaseException as error:
            database.additional_cleanup_errors.append(error)
            raise

    def _require_turn(self, turn):
        if (
            self.closed
            or type(turn) is not SearchCaptureTurn
            or not any(item is turn for item in self.turns)
            or self.current is not turn
            or turn.session_finished
        ):
            raise RuntimeError("search_capture_series_wrong_or_closed_turn")

    def _selected_turn(self):
        turn = self.current
        self._require_turn(turn)
        assert turn is not None and turn.opened
        assert self.sessions.active is turn.admission
        return turn

    def _require_originals_drained(self):
        factory = self.database.factory
        if (
            factory.terminal_cleanup_quarantined
            or factory._active_owner is not None
            or factory._transaction_lock.locked()
            or any(not original.terminal_release_complete for original in self.originals)
            or any(
                not original.terminal_release_complete
                for turn in self.turns
                for original in turn.setup_originals
            )
        ):
            raise RuntimeError("search_capture_fixture_original_pending")

    async def open_turn(self, admission):
        if self.closed:
            raise RuntimeError("search_capture_series_closed")
        if len(self.turns) >= 5:
            raise RuntimeError("search_capture_series_turn_limit")
        if self.database.additional_cleanup_errors:
            raise RuntimeError("search_capture_series_cleanup_held")
        assert type(admission) is SessionAdmission
        assert not admission.one_turn_context or admission.context_session_id == admission.turn_id
        if self.current is not None and not self.current.session_finished:
            raise RuntimeError("search_capture_series_turn_open")
        assert self.sessions.active is None
        assert all(
            old.admission.turn_id != admission.turn_id
            and old.admission.context_session_id != admission.context_session_id
            for old in self.turns
        )
        self._require_originals_drained()
        turn = SearchCaptureTurn(admission)
        self.turns.append(turn)
        self.current = turn
        try:
            async with asyncio.timeout(10):
                now, subject_id = self.clock.now(), uuid4()
                crypto = ProfileCrypto(self.keys.profile.root_key, key_id=self.keys.profile.key_id)
                turn.adult = Profile(
                    id=subject_id,
                    household_id=admission.household_id,
                    guardian_id=None,
                    guardian_generation=0,
                    profile_class=ProfileClass.ADULT,
                    encrypted_display_label=crypto.seal_display_label(
                        admission.household_id, subject_id, 1, "Synthetic search adult"
                    ),
                    encrypted_persona_traits=None,
                    current_consent_receipt_ids=(),
                    active=True,
                    authority_generation=1,
                    version=1,
                    next_reenrollment_reminder_at=None,
                    created_at=now,
                    updated_at=now,
                    revoked_at=None,
                )
                original = self.database.factory()
                turn.setup_originals.append(original)
                async with original:

                    def ensure_household(tx):
                        present = tx.exec_driver_sql(
                            "SELECT id FROM households WHERE id=?",
                            (str(admission.household_id),),
                        ).scalar_one_or_none()
                        if present is None:
                            assert (
                                tx.exec_driver_sql(
                                    "INSERT INTO households("
                                    "id,display_label_ciphertext,timezone,created_at)"
                                    " VALUES(?,?,?,?)",
                                    (
                                        str(admission.household_id),
                                        b"synthetic-household-label",
                                        "Asia/Singapore",
                                        utc_storage(now),
                                    ),
                                ).rowcount
                                == 1
                            )
                        else:
                            assert present == str(admission.household_id)

                    await original.run_sync(ensure_household)
                    repository = SqlProfileRepository(
                        original, PrivateCommitmentService(self.keys.audit_payload)
                    )
                    await repository.insert(turn.adult)
                    assert (
                        await repository.get_scoped(turn.adult.household_id, turn.adult.id)
                        == turn.adult
                    )
                    await original.commit()
                assert original.terminal_release_complete
                assert original.transaction_outcome.state == "committed"
                opened = await self.sessions.open(
                    admission.household_id,
                    admission.turn_id,
                    context_session_id=None
                    if admission.one_turn_context
                    else admission.context_session_id,
                )
                assert opened == admission
                turn.admission = opened
                turn.opened = True
                return turn
        except BaseException as error:
            turn.setup_error = error
            self.database.additional_cleanup_errors.append(error)
            raise

    async def prepare_context(self, turn):
        self._require_turn(turn)
        assert turn.opened and self.sessions.active is turn.admission
        if turn.setup_error is not None or turn.context is not None or turn.record is not None:
            raise RuntimeError("search_capture_series_context_unavailable")
        self._require_originals_drained()
        # Expected predecessor refusal occurs before SQL or context preparation.
        # No fixture error is recorded for this intentional ordering denial.
        slot = self.bridge._slot
        if slot is not None and (
            not slot.retired
            or slot.route_removal is not None
            or (slot.attempt is not None and slot.attempt.original is not None)
        ):
            raise PermissionError("search_capture_series_predecessor_pending")
        assert self.bridge._subject_source is self.source
        try:
            async with asyncio.timeout(10):
                context = await self.provider.prepare(
                    turn.admission.turn_id, TranscribedTurn("Synthetic fixture query", "en")
                )
                subject = self.bridge._subject_for_context(turn.admission.turn_id, context)
                assert turn.adult is not None and subject is not None
                assert subject.subject_id == turn.adult.id
                assert subject.subject_authority_generation == turn.adult.authority_generation
                assert subject.profile_class is ProfileClass.ADULT
                assert subject.household_id == turn.admission.household_id
                assert subject.context_session_id == turn.admission.context_session_id
                assert turn.identity_calls == turn.projection_calls == 1
                assert all(old.context is not context for old in self.turns if old is not turn)
                turn.context, turn.subject = context, subject
                return context
        except BaseException as error:
            turn.setup_error = error
            self.database.additional_cleanup_errors.append(error)
            raise

    async def finish_turn(self, turn, *, record, primary=None):
        # Caller misuse is rejected without modifying another turn's custody.
        self._require_turn(turn)
        try:
            if not turn.opened or turn.setup_error is not None:
                raise RuntimeError("search_capture_fixture_setup_unproven")
            assert record is turn.record
            self._require_originals_drained()
            if record is not None:
                assert record.admission == turn.admission
                slot = record.status
                if slot is not None and (
                    slot.route_removal is not None
                    or (slot.attempt is not None and slot.attempt.original is not None)
                ):
                    raise RuntimeError("search_capture_fixture_status_original_pending")
            if not turn.body_released:
                self.provider.on_turn_ended(turn.admission.turn_id)
                if record is not None and record.lease is not None:
                    record.lease.finish_body()
                turn.body_released = True
            if turn.finish_task is None:
                coroutine = _finish_series_turn(self, turn)
                try:
                    turn.finish_task = asyncio.create_task(coroutine)
                except BaseException:
                    with suppress(BaseException):
                        coroutine.close()
                    raise
                self.database.additional_cleanup_tasks.append(turn.finish_task)
            done, _ = await asyncio.wait({turn.finish_task}, timeout=10)
            if turn.finish_task not in done:
                raise RuntimeError("search_capture_fixture_finish_pending")
            turn.finish_task.result()
            turn.session_finished = True
        except BaseException as error:
            turn.cleanup_errors.append(error)
            self.database.additional_cleanup_errors.append(error)
            if primary is None:
                raise
            with suppress(BaseException):
                BaseException.add_note(
                    primary, f"Search capture series custody retained: {type(error).__name__}"
                )

    async def close(self, primary=None):
        if self.closed:
            return
        turn = self.current
        if turn is not None and not turn.session_finished:
            await self.finish_turn(turn, record=turn.record, primary=primary)
        if self.database.additional_cleanup_errors:
            if primary is None:
                raise RuntimeError("search_capture_series_cleanup_held")
            with suppress(BaseException):
                BaseException.add_note(primary, "Search capture series roots remain held.")
            return
        assert all(
            item.session_finished
            and item.finish_task is not None
            and item.finish_task.done()
            and not item.finish_task.cancelled()
            and item.finish_task.exception() is None
            for item in self.turns
        )
        assert self.sessions.active is None and self.sessions.inflight_operation_count == 0
        self.closed = True
        _CAPTURE_SERIES_CUSTODY.remove(self)


# Borrowed ownership is intentionally separate from every accepted owner above.
# Imports are local to this append-only addition to preserve their exact bytes.
import threading as _borrowed_threading  # noqa: E402
from contextlib import contextmanager as _borrowed_contextmanager  # noqa: E402

from tuntun_core.adapters.sqlcipher.async_unit_of_work import (  # noqa: E402
    AsyncUnitOfWork as _BorrowedUow,
)
from tuntun_core.bootstrap.search_process_binding import (  # noqa: E402
    _SearchProcessBinding as _BorrowedProcessBinding,
)
from tuntun_core.services.sessions.turn_coordinator import (  # noqa: E402
    CoordinatorState as _BorrowedCoordinatorState,
)

_BORROWED_NATIVE_TASK = asyncio.Task
_BORROWED_CAPTURE_CUSTODY: list[BorrowedSearchSubject] = []


def _borrowed_require(condition):
    if not condition:
        raise AssertionError("search_borrowed_capture_roots_mismatch")


@dataclass(eq=False)
class BorrowedSearchSubject:
    database: object
    clock: object
    bridge: _SearchStatusBridge
    sessions: SessionManager
    coordinator: TurnCoordinator
    tracker: PrivacyOperationTracker
    source_privacy: PrivacyAuthorityStore
    admission: SessionAdmission
    turn_binding: object
    originals: list
    setup_originals: list = field(default_factory=list)
    adult: Profile | None = None
    source: _ProductionSearchTurnAuthorityProvider | None = None
    provider: PersonalizedTurnContextProvider | None = None
    context: ProviderTurnContext | None = None
    subject: SearchSubjectSnapshot | None = None
    record: _Record | None = None
    setup_complete: bool = False
    setup_error: BaseException | None = None
    cleanup_errors: list[BaseException] = field(default_factory=list)
    body_released: bool = False
    closed: bool = False
    observing_tasks: bool = False
    cleanup_tasks: dict[str, list] = field(
        default_factory=lambda: {
            role: [] for role in ("outer", "manager", "barrier", "reconciliation")
        }
    )
    auxiliary_tasks: list = field(default_factory=list)
    body_tasks: list = field(default_factory=list)
    manager_kinds: dict = field(default_factory=dict)

    def _require_held(self):
        _borrowed_require(
            not self.closed and any(item is self for item in _BORROWED_CAPTURE_CUSTODY)
        )

    def _retain_error(self, error):
        self.cleanup_errors.append(error)
        self.database.additional_cleanup_errors.append(error)

    def retain_cleanup_task(self, task, *, role):
        try:
            self._require_held()
            _borrowed_require(self.observing_tasks and role in self.cleanup_tasks)
            _borrowed_require(type(task) is _BORROWED_NATIVE_TASK)
            _borrowed_require(task.get_loop() is self.tracker._loop)
            _borrowed_require(not any(item is task for item in self.body_tasks))
            _borrowed_require(
                not any(item is task for tasks in self.cleanup_tasks.values() for item in tasks)
            )
            _borrowed_require(
                not any(item is task for item in self.database.additional_cleanup_tasks)
            )
            if role == "manager":
                _borrowed_require(
                    any(
                        selected_turn == self.admission.turn_id and item is task
                        for (selected_turn, _), item in self.sessions._operations.items()
                    )
                )
            elif role == "barrier":
                _borrowed_require(self.coordinator._cancelling.get(self.admission.turn_id) is task)
            elif role == "reconciliation":
                _borrowed_require(
                    any(
                        item is task
                        for item in self.coordinator._reconciliation_tasks.get(
                            self.admission.turn_id, ()
                        )
                    )
                )
            self.cleanup_tasks[role].append(task)
            self.database.additional_cleanup_tasks.append(task)
        except BaseException as error:
            self._retain_error(error)
            raise

    def retain_body_task(self, task):
        try:
            self._require_held()
            _borrowed_require(type(task) is _BORROWED_NATIVE_TASK)
            _borrowed_require(task.get_loop() is self.tracker._loop)
            _borrowed_require(not any(item is task for item in self.body_tasks))
            _borrowed_require(
                not any(item is task for tasks in self.cleanup_tasks.values() for item in tasks)
            )
            _borrowed_require(
                not any(item is task for item in self.database.additional_cleanup_tasks)
            )
            self.body_tasks.append(task)
        except BaseException as error:
            self._retain_error(error)
            raise


def _require_borrowed_roots(
    database, clock, bridge, sessions, coordinator, tracker, privacy, admission
):
    _borrowed_require(type(database.factory) is AsyncUnitOfWorkFactory)
    _borrowed_require(type(bridge) is _SearchStatusBridge)
    _borrowed_require(type(sessions) is SessionManager and type(coordinator) is TurnCoordinator)
    _borrowed_require(
        type(tracker) is PrivacyOperationTracker and type(privacy) is PrivacyAuthorityStore
    )
    _borrowed_require(type(admission) is SessionAdmission)
    _borrowed_require(sessions._coordinator is coordinator and sessions._active is admission)
    _borrowed_require(coordinator._operations is tracker)
    _borrowed_require(coordinator._privacy_authority is tracker.authority is privacy)
    _borrowed_require(coordinator._clock is clock and bridge.clock is clock)
    _borrowed_require(coordinator._active == admission.turn_id)
    _borrowed_require(coordinator.state is _BorrowedCoordinatorState.ACTIVE)
    _borrowed_require(coordinator._operation_drain is None)
    _borrowed_require(
        bridge.process_epoch == database.process_epoch == privacy.state_snapshot().process_epoch
    )
    process_binding = bridge._process_binding
    _borrowed_require(type(process_binding) is _BorrowedProcessBinding)
    _borrowed_require(process_binding._lease is database.process_lease)
    _borrowed_require(process_binding._factory is database.factory)
    _borrowed_require(process_binding._database == database.path)
    _borrowed_require(process_binding._epoch == database.process_epoch)
    _borrowed_require(bridge._subject_source is bridge._subject_preparation is bridge._slot is None)
    factory = database.factory
    _borrowed_require(not factory._closing and not factory._closed)
    _borrowed_require(not factory.terminal_cleanup_quarantined and factory._active_owner is None)
    _borrowed_require(not factory._transaction_lock.locked())
    _borrowed_require(
        all(
            type(value) is UUID
            for value in (admission.household_id, admission.turn_id, admission.context_session_id)
        )
    )
    _borrowed_require(
        not admission.one_turn_context or admission.context_session_id == admission.turn_id
    )
    privacy.require_open()
    database.process_lease.require_held()
    # Native validators can mutate affinity/release state. Correlate first.
    _borrowed_require(tracker._loop is asyncio.get_running_loop())
    _borrowed_require(tracker._thread == _borrowed_threading.get_ident())
    turn_binding = tracker.require_active_turn(
        household_id=admission.household_id, turn_id=admission.turn_id
    )
    _borrowed_require(turn_binding is coordinator._operation_binding)
    _borrowed_require(sessions.active is admission)
    return turn_binding


@_borrowed_contextmanager
def _observe_borrowed_setup(capture, monkeypatch):
    factory, owner = capture.database.factory, asyncio.current_task()
    make, enter = AsyncUnitOfWorkFactory.__call__, _BorrowedUow.__aenter__

    def observe_make(selected, *args, **kwargs):
        original = make(selected, *args, **kwargs)
        if selected is factory and asyncio.current_task() is owner:
            if any(item is original for item in (*capture.setup_originals, *capture.originals)):
                raise AssertionError("search_borrowed_capture_setup_original_multiplicity")
            # Sole insertion point, before returning to any native entry.
            capture.setup_originals.append(original)
        return original

    async def observe_enter(original):
        if original._engine is factory._engine and asyncio.current_task() is owner:
            if sum(item is original for item in capture.setup_originals) != 1:
                raise AssertionError("search_borrowed_capture_setup_original_multiplicity")
            _borrowed_require(not any(item is original for item in capture.originals))
        return await enter(original)

    with monkeypatch.context() as patch:
        patch.setattr(AsyncUnitOfWorkFactory, "__call__", observe_make)
        patch.setattr(_BorrowedUow, "__aenter__", observe_enter)
        yield


class _BorrowedProfiles:
    """Actual scoped encrypted read; allocation observer alone owns insertion."""

    def __init__(self, capture, keys):
        self.capture, self.keys, self.calls = capture, keys, 0

    async def get_persona_projection(self, household_id, subject_id, observed_at):
        capture, keys = self.capture, self.keys
        adult = capture.adult
        assert adult is not None and (household_id, subject_id) == (adult.household_id, adult.id)
        original = capture.database.factory()
        async with original:
            repository = SqlProfileRepository(
                original, PrivateCommitmentService(keys.audit_payload)
            )
            stored = await repository.get_scoped(household_id, subject_id)
            assert stored == adult and stored.active and stored.revoked_at is None
            crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
            assert (
                crypto.open_display_label(
                    household_id, subject_id, stored.version, stored.encrypted_display_label
                )
                == "Synthetic search adult"
            )
            await original.rollback()
        assert (
            original.terminal_release_complete
            and original.transaction_outcome.state == "rolled_back"
        )
        self.calls += 1
        return PersonaProjection(
            role="adult", context="general", tone="neutral", depth="standard", learning_level="none"
        )


async def _seed_borrowed_adult(capture, keys):
    now, subject_id = capture.clock.now(), uuid4()
    household_id = capture.admission.household_id
    crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
    adult = Profile(
        id=subject_id,
        household_id=household_id,
        guardian_id=None,
        guardian_generation=0,
        profile_class=ProfileClass.ADULT,
        encrypted_display_label=crypto.seal_display_label(
            household_id, subject_id, 1, "Synthetic search adult"
        ),
        encrypted_persona_traits=None,
        current_consent_receipt_ids=(),
        active=True,
        authority_generation=1,
        version=1,
        next_reenrollment_reminder_at=None,
        created_at=now,
        updated_at=now,
        revoked_at=None,
    )
    capture.adult = adult
    original = capture.database.factory()
    async with original:

        def ensure_household(tx):
            present = tx.exec_driver_sql(
                "SELECT id FROM households WHERE id=?", (str(household_id),)
            ).scalar_one_or_none()
            if present is None:
                assert (
                    tx.exec_driver_sql(
                        "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
                        "VALUES(?,?,?,?)",
                        (
                            str(household_id),
                            b"synthetic-household-label",
                            "Asia/Singapore",
                            utc_storage(now),
                        ),
                    ).rowcount
                    == 1
                )
            else:
                assert present == str(household_id)

        await original.run_sync(ensure_household)
        repository = SqlProfileRepository(original, PrivateCommitmentService(keys.audit_payload))
        await repository.insert(adult)
        assert await repository.get_scoped(household_id, subject_id) == adult
        await original.commit()
    assert original.terminal_release_complete and original.transaction_outcome.state == "committed"


async def prepare_borrowed_search_subject_capture(
    *,
    database,
    clock,
    bridge,
    sessions,
    coordinator,
    tracker,
    privacy,
    admission,
    originals,
    monkeypatch,
):
    turn_binding = _require_borrowed_roots(
        database, clock, bridge, sessions, coordinator, tracker, privacy, admission
    )
    _borrowed_require(type(originals) is list)
    capture = BorrowedSearchSubject(
        database,
        clock,
        bridge,
        sessions,
        coordinator,
        tracker,
        privacy,
        admission,
        turn_binding,
        originals,
    )
    _BORROWED_CAPTURE_CUSTODY.append(capture)
    try:
        with _observe_borrowed_setup(capture, monkeypatch):
            async with asyncio.timeout(10):
                keys = task1_test_identity_keys()
                await _seed_borrowed_adult(capture, keys)
                identity = _SyntheticIdentity(admission.turn_id, capture.adult.id, clock)
                profiles = _BorrowedProfiles(capture, keys)
                source = _ProductionSearchTurnAuthorityProvider(
                    sessions=sessions,
                    identity=identity,
                    profiles=profiles,
                    uow_factory=database.factory,
                    privacy_authority=privacy,
                    consent_evidence=_UnusedSourceConsent(),
                    clock=clock,
                    status=bridge,
                )
                capture.source = source
                bridge._configure_subject_source(source)
                provider = PersonalizedTurnContextProvider(
                    sessions,
                    identity,
                    profiles,
                    SessionLanguageRegistry(),
                    ContextBuilder(PersonaBuilder.from_directory(Path("prompts"))),
                    clock,
                    search_subjects=source,
                )
                capture.provider = provider
                context = await provider.prepare(
                    admission.turn_id, TranscribedTurn("Synthetic fixture query", "en")
                )
                subject = bridge._subject_for_context(admission.turn_id, context)
                assert subject is not None and subject.subject_id == capture.adult.id
                assert subject.subject_authority_generation == capture.adult.authority_generation
                assert subject.profile_class is ProfileClass.ADULT
                assert subject.household_id == admission.household_id
                assert subject.context_session_id == admission.context_session_id
                assert identity.calls == profiles.calls == 1
                assert all(item.terminal_release_complete for item in capture.setup_originals)
                assert (
                    sessions.active is admission and coordinator._operation_binding is turn_binding
                )
                capture.context, capture.subject = context, subject
                capture.setup_complete = True
        return capture
    except BaseException as error:
        capture.setup_error = error
        database.additional_cleanup_errors.append(error)
        with suppress(BaseException):
            BaseException.add_note(
                error,
                "Borrowed search capture setup retained; caller session remains caller-owned.",
            )
        raise


def release_borrowed_search_subject_context(capture):
    try:
        capture._require_held()
        if not capture.setup_complete or capture.provider is None:
            raise RuntimeError("search_capture_fixture_setup_unproven")
        if not capture.body_released:
            capture.provider.on_turn_ended(capture.admission.turn_id)
            capture.body_released = True
    except BaseException as error:
        capture._retain_error(error)
        raise


@_borrowed_contextmanager
def observe_borrowed_cleanup_tasks(capture, monkeypatch):
    capture._require_held()
    sessions, coordinator, turn_id = (
        capture.sessions,
        capture.coordinator,
        capture.admission.turn_id,
    )
    try:
        _borrowed_require(not capture.observing_tasks)
        # An eager/custom task factory could run or remove a task before the
        # synchronous native return seam. Do not substitute a task factory.
        _borrowed_require(asyncio.get_running_loop().get_task_factory() is None)
        _borrowed_require(not sessions._operations and not coordinator._cancelling)
        _borrowed_require(not coordinator._background and not coordinator._reconciliation_tasks)
        spawn, barrier = sessions._spawn_operation, coordinator._create_barrier
        reconciliation, background = (
            coordinator._retain_reconciliation,
            coordinator._retain_background,
        )
        health = coordinator.health.record_task_factory_failure

        def observe_spawn(selected_turn, kind, factory, *, name):
            _borrowed_require(selected_turn == turn_id and kind in {"cancel", "finish"})
            try:
                task = spawn(selected_turn, kind, factory, name=name)
            except BaseException as error:
                # Native manager may run inline after this error; keep it visible.
                capture._retain_error(error)
                raise
            _borrowed_require(sessions._operations[(selected_turn, kind)] is task)
            capture.retain_cleanup_task(task, role="manager")
            capture.manager_kinds[task] = kind
            return task

        def observe_barrier(selected_turn, reason):
            _borrowed_require(selected_turn == turn_id)
            task = barrier(selected_turn, reason)
            _borrowed_require(coordinator._cancelling[selected_turn] is task)
            capture.retain_cleanup_task(task, role="barrier")
            return task

        def observe_reconciliation(selected_turn, task):
            _borrowed_require(selected_turn == turn_id)
            result = reconciliation(selected_turn, task)
            _borrowed_require(
                result is task and task in coordinator._reconciliation_tasks[selected_turn]
            )
            capture.retain_cleanup_task(task, role="reconciliation")
            return result

        def observe_background(task):
            result = background(task)
            _borrowed_require(result is task and type(task) is _BORROWED_NATIVE_TASK)
            _borrowed_require(not any(item is task for item in capture.auxiliary_tasks))
            capture.auxiliary_tasks.append(task)
            return result

        def observe_health(name, error):
            # The actual recorder deliberately discards the exception argument.
            capture._retain_error(error)
            health(name, error)

        capture.observing_tasks = True
        with monkeypatch.context() as patch:
            patch.setattr(sessions, "_spawn_operation", observe_spawn)
            patch.setattr(coordinator, "_create_barrier", observe_barrier)
            patch.setattr(coordinator, "_retain_reconciliation", observe_reconciliation)
            patch.setattr(coordinator, "_retain_background", observe_background)
            patch.setattr(coordinator.health, "record_task_factory_failure", observe_health)
            yield
    except BaseException as error:
        capture._retain_error(error)
        raise
    finally:
        capture.observing_tasks = False


async def close_borrowed_search_subject_capture(capture, *, record, primary=None):
    try:
        if capture.closed:
            return
        capture._require_held()
        if record is not None or capture.record is not None or capture.bridge._slot is not None:
            raise RuntimeError("search_borrowed_capture_terminal_proof_unavailable")
        if not capture.setup_complete:
            raise RuntimeError("search_capture_fixture_setup_unproven")
        factory = capture.database.factory
        if (
            factory.terminal_cleanup_quarantined
            or factory._active_owner is not None
            or factory._transaction_lock.locked()
            or any(
                not item.terminal_release_complete
                for item in (*capture.setup_originals, *capture.originals)
            )
        ):
            raise RuntimeError("search_capture_fixture_original_pending")
        if not capture.cleanup_tasks["manager"]:
            raise RuntimeError("search_borrowed_capture_manager_task_unproven")
        if not capture.cleanup_tasks["outer"] or not capture.cleanup_tasks["barrier"]:
            raise RuntimeError("search_borrowed_capture_cleanup_unproven")
        cleanup = tuple(task for tasks in capture.cleanup_tasks.values() for task in tasks)
        if any(
            not task.done() for task in (*cleanup, *capture.auxiliary_tasks, *capture.body_tasks)
        ):
            raise RuntimeError("search_borrowed_capture_cleanup_pending")
        for task in cleanup:
            task.result()
        for task in capture.cleanup_tasks["manager"]:
            result = task.result()
            kind = capture.manager_kinds[task]
            _borrowed_require(result is None if kind == "cancel" else result is True)
        _borrowed_require(all(task.result() is None for task in capture.cleanup_tasks["barrier"]))
        for task in capture.auxiliary_tasks:
            task.result()
        for task in capture.body_tasks:
            if not task.cancelled():
                task.result()
        # No native result, including inline cancellation, repairs an old hold.
        if (
            capture.database.additional_cleanup_errors
            or capture.cleanup_errors
            or capture.setup_error is not None
        ):
            raise RuntimeError("search_borrowed_capture_cleanup_held")
        _borrowed_require(
            all(
                item.transaction_outcome is not None
                and item.transaction_outcome.exit_complete
                and item.transaction_outcome.state in {"committed", "rolled_back"}
                for item in (*capture.setup_originals, *capture.originals)
            )
        )
        sessions, coordinator, tracker = capture.sessions, capture.coordinator, capture.tracker
        _borrowed_require(capture.body_released and capture.bridge._subject_preparation is None)
        _borrowed_require(capture.bridge._subject_source is capture.source)
        _borrowed_require(capture.source._uow_factory is factory)
        _borrowed_require(
            capture.source._sessions is sessions and capture.provider._sessions is sessions
        )
        _borrowed_require(
            sessions._coordinator is coordinator and coordinator.operations is tracker
        )
        _borrowed_require(
            coordinator.privacy_authority is tracker.authority is capture.source_privacy
        )
        _borrowed_require(sessions._active is None and sessions.inflight_operation_count == 0)
        _borrowed_require(
            not sessions._context_leases
            and not sessions._ending_turns
            and not sessions._ending_context_sessions
        )
        context_id = capture.admission.context_session_id
        if not capture.admission.one_turn_context and (
            context_id not in sessions._ended_context_sessions
            or context_id not in sessions._notified_context_sessions
        ):
            raise RuntimeError("search_borrowed_capture_context_session_pending")
        _borrowed_require(coordinator.state is _BorrowedCoordinatorState.IDLE)
        _borrowed_require(
            coordinator._active
            is coordinator._operation_binding
            is coordinator._operation_drain
            is None
        )
        _borrowed_require(
            not any(state.binding is capture.turn_binding for state in tracker._turns.values())
        )
        _borrowed_require(
            not any(
                entry.lease._binding is capture.turn_binding for entry in tracker._entries.values()
            )
        )
        _borrowed_require(tracker._fault is None)
        _borrowed_require(not factory._closing and not factory._closed)
        capture.database.process_lease.require_held()
        capture.closed = True
        _BORROWED_CAPTURE_CUSTODY.remove(capture)
    except BaseException as error:
        capture._retain_error(error)
        if primary is None:
            raise
        with suppress(BaseException):
            BaseException.add_note(
                primary, f"Borrowed search capture custody retained: {type(error).__name__}"
            )
