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
    privacy = tracker.authority
    assert type(privacy) is PrivacyAuthorityStore
    assert privacy.state_snapshot().process_epoch == bridge.process_epoch
    privacy.require_open()
    sessions = SessionManager(
        TurnCoordinator(
            _Budget(),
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
    )
    primary = None
    try:
        yield capture
    except BaseException as error:
        primary = error
        raise
    finally:
        await close_search_subject_capture(capture, record=capture.record, primary=primary)
