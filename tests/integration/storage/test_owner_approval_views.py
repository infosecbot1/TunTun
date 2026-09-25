"""Connected storage specifications for the owner approval list reader.

The production module is intentionally imported only by ``_reader``.  This keeps
the signed HTTP empty-source test as the first connected RED while Task 6 source is
absent, rather than turning collection into an import-error substitute.
"""

from __future__ import annotations

import asyncio
import importlib
import sys
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError
from tuntun_contracts.actions import IdentityActionDraft, MemoryActionDraft
from tuntun_contracts.base import Sensitivity, canonical_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.provider import RouteAuthorization
from tuntun_core.adapters.sqlcipher.approval_action_history import SqlActionApprovalClosureWriter
from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.identity_repositories import (
    task1_revocation_accounting_repository_facades,
)
from tuntun_core.adapters.sqlcipher.owner_approval_history import (
    ApprovalHistoryVerificationKeys,
)
from tuntun_core.adapters.sqlcipher.owner_approval_tokens import (
    ApprovalHandleTarget,
    OwnerApprovalTokenCipher,
)
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.api.memory_action_mapper import MemoryApproveIntent, MemoryRejectIntent
from tuntun_core.api.owner_admin_dtos import ApprovalFilter
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.bootstrap.action_memory import (
    build_sqlcipher_action_memory_runtime,
    build_sqlcipher_lifecycle_external_action_provider,
    install_lifecycle_external_action_provider,
)
from tuntun_core.bootstrap.container import build_task1_identity_container
from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_runtime
from tuntun_core.domain.profile import ConsentPurpose
from tuntun_core.services.actions.approval_closures import ApprovalClosureHistory
from tuntun_core.services.actions.approval_evidence import ApprovalRequestKey
from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.identity.consent import ConsentService
from tuntun_core.services.providers.output_pipeline import OutputContext, ValidatedAssistantOutput
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage

from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import (
    close_owner_original,
    owner_original,
    owner_sync_connection,
    require_owner_observation,
    require_owner_originals_released,
)
from tests.identity_support import build_test_budget_guard
from tests.integration.data_lifecycle.test_export_delete import (
    _CompletingManagedBackupCatalog,
    _profile_export_verifier,
    _profile_export_writer,
)
from tests.integration.storage import test_child_trial_consent as consent_support
from tests.integration.storage import test_owner_approval_evidence_producers as evidence
from tests.integration.storage import test_production_owner_passkeys as passkeys
from tests.integration.storage.test_owner_memory_mutations import (
    OwnerMemoryHarness,
    _insert_lifecycle_subject,
    _prepare,
    _provider_budget_sources,
    _verify,
)
from tests.owner_privacy_read_support import disabled_owner_privacy_read_bundles
from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources

pytest_plugins = ("tests.owner_lockout_support",)

pytestmark = pytest.mark.asyncio


async def _accepted_owner_memory_harness(case: Any, profile_class: str = "k2") -> Any:
    assert case.phase == "guest_identity_services_only_inputs"
    assert case.custody["factory"] is case.factory
    assert case.custody["originals"] == []
    assert not case.factory._registration_closed
    assert case.factory._commit_signals == {}
    before_facades = set(case.factory._repository_facades)
    assert (
        not {
            "provider_calls",
            "owner_lockout",
            "action_proposals",
            "action_receipts",
            "action_execution_claims",
            "action_results",
        }
        & before_facades
    )
    case.scope_authority.require_uow_factory(case.factory)
    assert case.clock.now() == passkeys._NOW

    engine = case.custody["engine"]
    database = SimpleNamespace(engine=engine, path=case.custody["paths"][0])
    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, owner_id = passkeys._seed_owner_and_passkey(
        engine,
        private_key,
        custody=case.custody,
    )
    principal = passkeys._principal(household_id, owner_id)
    context = OwnerRequestContext(principal=principal)
    passkeys._seed_admin_session(engine, principal, custody=case.custody)
    passkeys._seed_webauthn_session_authority(engine, principal, custody=case.custody)
    child_id = uuid4()
    with owner_sync_connection(case.custody, commit=True) as connection:
        connection.exec_driver_sql(
            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
            (
                ProfileCrypto(
                    case.keys.profile.root_key,
                    key_id=case.keys.profile.key_id,
                ).seal_display_label(household_id, owner_id, 1, "Owner"),
                str(owner_id),
            ),
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=child_id,
            profile_class=profile_class,
            guardian_id=owner_id,
            guardian_generation=1,
            authority_generation=1,
            version=1,
        )
    assert case.custody["originals"] == []
    require_owner_observation(case.custody)

    budget_guard = build_test_budget_guard(case.factory, case.clock, case.keys)
    assert budget_guard._uow_factory is case.factory
    case.factory.register_repository_facades(
        task1_revocation_accounting_repository_facades(case.clock.now, budget_guard)
    )
    assert set(case.factory._repository_facades) - before_facades == {"provider_calls"}
    identity = build_task1_identity_container(
        case.factory,
        case.clock,
        case.keys,
        owner_lockout_authority=case.scope_authority,
        budget_guard=budget_guard,
        action_authorities_installed=True,
    )
    assert identity.uow_factory is case.factory
    assert identity.budget_guard is budget_guard
    services = identity.identity_services
    services.authentication.require_uow_factory(case.factory)
    services.enrollment_mutations.mutation_scope.require_uow_factory(case.factory)
    assert set(case.factory._repository_facades) - before_facades == {
        "provider_calls",
        "owner_lockout",
    }
    assert set(case.factory._commit_signals) == {
        "subject_revocation",
        "search_route_revocation",
    }

    before_action_facades = set(case.factory._repository_facades)
    actions = build_sqlcipher_action_memory_runtime(
        case.factory,
        case.clock,
        case.keys,
        identity_services=services,
        budget_evidence=BudgetEvidenceService(
            bytes(range(32)),
            "budget-evidence-v1",
            case.clock,
        ),
    )
    assert set(case.factory._repository_facades) - before_action_facades == {
        "action_proposals",
        "action_receipts",
        "action_execution_claims",
        "action_results",
    }
    assert actions.memory_proposals._authentication is services.authentication
    assert actions.child_memory_consents is services.consents
    assert actions.action_mutations._scope is services.enrollment_mutations.mutation_scope
    assert case.custody["originals"] == []
    assert not case.factory._registration_closed

    command = consent_support._runtime_grant_command(
        case.keys,
        household_id=household_id,
        guardian_id=owner_id,
        child_id=child_id,
        purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
    )
    consent = await services.consents.grant(
        command,
        consent_support._runtime_auth(command, case.clock.now()),
    )
    assert (
        await services.consents.require_current(
            child_id,
            ConsentPurpose.CHILD_DURABLE_MEMORY,
            case.clock.now(),
        )
        == consent
    )

    lifecycle = build_sqlcipher_lifecycle_external_action_provider(
        case.factory,
        case.clock,
        case.keys,
        budget_guard=budget_guard,
        receipts=actions.action_receipts,
        action_results=actions.action_results,
        memory_queries=actions.memory_queries,
        subject_revocations=identity.subject_revocation_cascade,
        backups=_CompletingManagedBackupCatalog(),
        profile_export_verifier=_profile_export_verifier(),
        profile_export_writer=_profile_export_writer(database.path.parent),
    )
    install_lifecycle_external_action_provider(actions.action_provider_registry, lifecycle)
    privacy_sources = disabled_owner_privacy_read_bundles(
        factory=case.factory,
        clock=case.clock,
        boundary=_reachy_access_sources(privacy_authority=None).boundary,
    )
    owner = build_owner_profile_mutation_runtime(
        household_id=household_id,
        async_uow_factory=case.factory,
        clock=case.clock,
        keys=case.keys,
        action_memory=actions,
        authentication=services.authentication,
        relying_party=WebAuthnRelyingParty(
            rp_id=passkeys._RP_ID,
            origin=passkeys._ORIGIN,
            rp_name="Tuntun",
        ),
        provider_budget_read_sources=_provider_budget_sources(),
        reachy_access_read_sources=privacy_sources.reachy_access,
        offline_read_sources=privacy_sources.offline,
        privacy_read_sources=privacy_sources.privacy,
    )
    harness = OwnerMemoryHarness(
        database,
        private_key,
        context,
        child_id,
        case.keys,
        case.clock,
        case.factory,
        identity,
        actions,
        owner,
        consent,
        None,
    )
    harness.custody = case.custody
    harness.proposal_id = await _accepted_stage_preference(harness)
    with owner_sync_connection(case.custody) as connection:
        assert (
            connection.exec_driver_sql("SELECT count(*) FROM authentication_grants").scalar_one()
            == 0
        )
        assert connection.exec_driver_sql("SELECT count(*) FROM memory_records").scalar_one() == 0
    require_owner_observation(case.custody)
    return harness


async def _accepted_stage_preference(harness: Any) -> Any:
    principal = harness.context.principal
    session_id, turn_id = uuid4(), uuid4()
    route = RouteAuthorization(
        authorization_id=uuid4(),
        request_id=uuid4(),
        attempt_id=uuid4(),
        purpose="cloud_reasoning",
        household_id=principal.household_id,
        subject_id=harness.child_id,
        session_id=session_id,
        turn_id=turn_id,
        provider="openai",
        model="gpt-5.6-sol",
        request_commitment=commit_private(
            harness.keys.action_parameters.root_key,
            harness.keys.action_parameters.key_id,
            "test.request",
            b"request",
        ),
        max_input_bytes=32000,
        max_input_units=8000,
        privacy_receipt_id=uuid4(),
        consent_receipt_ids=(harness.consent.id,),
        budget_reservation_id=uuid4(),
        maximum_sensitivity=Sensitivity.PERSONAL,
        expires_at=harness.clock.now() + timedelta(minutes=5),
    )
    turn = AssistantTurn.model_validate(
        {
            "answer_text": "Okay",
            "answer_language": "en",
            "memory_proposals": (
                {
                    "kind": "remember_preference",
                    "subject_ref": "subject:current",
                    "category": "voice",
                    "key": "detail",
                    "value": "brief",
                    "confidence_micros": 900000,
                    "reason": "asked",
                },
            ),
            "action_proposals": (),
            "uncertainty_micros": 100000,
        }
    )
    commitment = commit_private(
        harness.keys.receipt.root_key,
        harness.keys.receipt.key_id,
        "provider.response.assistant-turn.v1",
        canonical_bytes(turn),
    )
    receipt = harness.actions.provider_response_receipts._build_receipt(
        route,
        commitment,
        harness.clock.now(),
    )
    evidence._accepted_child_store_receipt(harness.custody, receipt)
    staged = await harness.actions.proposal_stager.stage(
        ValidatedAssistantOutput(
            turn=turn,
            route=route,
            response_receipt=VerifiedProviderResponseReceipt(receipt),
        ),
        OutputContext(
            household_id=principal.household_id,
            subject_id=harness.child_id,
            session_id=session_id,
            turn_id=turn_id,
        ),
    )
    (proposal_id,) = staged.memory_proposal_ids
    return proposal_id


def _accepted_producer(harness: Any) -> Any:
    principal = harness.context.principal
    session_id = getattr(harness, "owner_approval_action_session_id", None)
    if session_id is None:
        device_id, session_id = uuid4(), uuid4()
        with owner_sync_connection(harness.custody, commit=True) as connection:
            connection.exec_driver_sql(
                "INSERT INTO devices "
                "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
                "signing_key_id,last_sequence,paired_at,revoked_at) "
                "VALUES(?,?,?,?,?,?,0,?,NULL)",
                (
                    str(device_id),
                    str(principal.household_id),
                    "reachy-mini",
                    f"owner-approval-{device_id}",
                    b"o" * 32,
                    "owner-approval-action-test-v1",
                    utc_storage(harness.clock.now()),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO sessions "
                "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
                "last_activity_at,closed_at) VALUES(?,?,?,'active',?,?,?,NULL)",
                (
                    str(session_id),
                    str(principal.household_id),
                    str(device_id),
                    str(principal.subject_id),
                    utc_storage(harness.clock.now()),
                    utc_storage(harness.clock.now()),
                ),
            )
        harness.owner_approval_action_session_id = session_id
    return SimpleNamespace(
        factory=harness.factory,
        identity=harness.identity,
        runtime=harness.actions,
        clock=harness.clock,
        household=principal.household_id,
        actor=principal.subject_id,
        session=session_id,
    )


async def _accepted_stage_action(harness: Any, kind: str) -> Any:
    producer = _accepted_producer(harness)
    async with owner_original(harness.factory) as uow:
        try:
            draft = await _stage_action_in_uow(
                harness,
                uow,
                kind,
                producer=producer,
            )
            await uow.commit()
        except BaseException:
            await uow.rollback()
            raise
    outcome = uow.transaction_outcome
    assert outcome is not None and outcome.state == "committed"
    assert outcome.exit_complete and uow.terminal_release_complete
    return draft


def _history_keys(harness: Any) -> ApprovalHistoryVerificationKeys:
    return ApprovalHistoryVerificationKeys(harness.keys.action_parameters)


def _reader(harness: Any) -> Any:
    # Deferred until the Task 6 production path is released.
    from tuntun_core.adapters.sqlcipher.owner_approval_views import (  # noqa: PLC0415
        SqlOwnerApprovalReader,
    )

    return SqlOwnerApprovalReader(
        household_id=harness.context.principal.household_id,
        async_uow_factory=harness.factory,
        clock=harness.clock,
        keys=harness.keys,
        authority=harness.owner.auth.sessions,
        consents=harness.identity.identity_services.consents,
        history_keys=_history_keys(harness),
    )


def _cipher(harness: Any) -> OwnerApprovalTokenCipher:
    material = harness.keys.action_parameters
    return OwnerApprovalTokenCipher(
        material.root_key,
        source_key_id=material.key_id,
        household_id=harness.context.principal.household_id,
    )


def _producer(harness: Any) -> Any:
    principal = harness.context.principal
    session_id = getattr(harness, "owner_approval_action_session_id", None)
    if session_id is None:
        device_id, session_id = uuid4(), uuid4()
        with harness.database.engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO devices "
                "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
                "signing_key_id,last_sequence,paired_at,revoked_at) "
                "VALUES(?,?,?,?,?,?,0,?,NULL)",
                (
                    str(device_id),
                    str(principal.household_id),
                    "reachy-mini",
                    f"owner-approval-{device_id}",
                    b"o" * 32,
                    "owner-approval-action-test-v1",
                    utc_storage(harness.clock.now()),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO sessions "
                "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
                "last_activity_at,closed_at) VALUES(?,?,?,'active',?,?,?,NULL)",
                (
                    str(session_id),
                    str(principal.household_id),
                    str(device_id),
                    str(principal.subject_id),
                    utc_storage(harness.clock.now()),
                    utc_storage(harness.clock.now()),
                ),
            )
        harness.owner_approval_action_session_id = session_id
    return SimpleNamespace(
        engine=harness.database.engine,
        factory=harness.factory,
        identity=harness.identity,
        runtime=harness.actions,
        clock=harness.clock,
        household=principal.household_id,
        actor=principal.subject_id,
        session=session_id,
    )


def _action_draft(harness: Any, kind: str, producer: Any) -> tuple[Any, Any]:
    context = evidence._context_for(producer, actorless=kind == "sensitive_change")
    if kind in {"memory.delete", "memory.export"}:
        target = uuid4()
        draft = MemoryActionDraft(
            proposal_id=uuid4(),
            schema_version="1.0",
            resource_type="memory",
            resource_id=target,
            parameters_commitment=evidence._commitment(),
            uncertainty_micros=0,
            expires_at=harness.clock.now() + timedelta(minutes=5),
            idempotency_key=uuid4(),
            action_name=kind,
            subject_id=harness.context.principal.subject_id,
            memory_id=target,
            expected_version=1,
            export_format="json" if kind == "memory.export" else None,
        )
    else:
        draft = evidence._action(producer, kind)
    return draft, context


async def _stage_action_in_uow(
    harness: Any,
    uow: Any,
    kind: str,
    *,
    producer: Any,
) -> Any:
    draft, context = _action_draft(harness, kind, producer)
    receipt = await producer.runtime.local_action_sources.issue_in_uow(
        uow,
        context,
        origin="local",
    )
    producer.runtime.action_provenance.attach_local(
        draft,
        context,
        source_receipt_id=receipt,
        origin="local",
    )
    await producer.runtime.action_proposals.stage_in_uow(uow, draft, context)
    return draft


async def _stage_action(harness: Any, kind: str) -> Any:
    producer = _producer(harness)
    async with harness.factory() as uow:
        try:
            draft = await _stage_action_in_uow(
                harness,
                uow,
                kind,
                producer=producer,
            )
            await uow.commit()
            return draft
        except BaseException:
            await uow.rollback()
            raise


async def _decide_child(harness: Any, *, reject: bool = False) -> Any:
    intent, key, prepared = await _prepare(
        harness,
        intent_type=MemoryRejectIntent if reject else MemoryApproveIntent,
    )
    grant = await _verify(harness, prepared, key)
    receipt = await harness.owner.mutations.execute(
        harness.context,
        intent,
        key,
        grant.step_up_grant_id,
    )
    return grant, receipt


async def _finish_pending_tasks(
    *tasks: asyncio.Task[Any] | None,
    handled: set[asyncio.Task[Any]] | frozenset[asyncio.Task[Any]] = frozenset(),
) -> None:
    primary = sys.exception()
    owned = tuple(dict.fromkeys(task for task in tasks if task is not None))
    unhandled = tuple(task for task in owned if task not in handled)
    for task in unhandled:
        if task.done():
            continue
        task.cancel()
    results = await asyncio.gather(*unhandled, return_exceptions=True)
    failures = [
        result
        for result in results
        if isinstance(result, BaseException) and not isinstance(result, asyncio.CancelledError)
    ]
    if not failures:
        return
    if primary is not None:
        for failure in failures:
            primary.add_note(
                f"owner approval task cleanup raised {type(failure).__name__}: {failure}"
            )
        return
    first, *rest = failures
    for failure in rest:
        first.add_note(
            f"additional owner approval task cleanup raised {type(failure).__name__}: {failure}"
        )
    raise first


async def _exit_after_gate(
    real_exit: Any,
    uow: Any,
    args: tuple[Any, ...],
    gate: asyncio.Event,
    *,
    entered: asyncio.Event | None = None,
    exit_attempted: asyncio.Event | None = None,
    exit_done: asyncio.Event | None = None,
    after_exit: asyncio.Event | None = None,
) -> Any:
    if entered is not None:
        entered.set()
    try:
        await gate.wait()
    except BaseException as primary:
        if exit_attempted is not None:
            exit_attempted.set()
        try:
            await real_exit(uow, *args)
        except BaseException as cleanup:
            primary.add_note(f"exit cleanup raised {type(cleanup).__name__}: {cleanup}")
        finally:
            if exit_done is not None:
                exit_done.set()
        raise
    if exit_attempted is not None:
        exit_attempted.set()
    try:
        result = await real_exit(uow, *args)
    finally:
        if exit_done is not None:
            exit_done.set()
    if after_exit is not None:
        await after_exit.wait()
    return result


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize("wrapper_shape", ("deadline", "contender", "cleanup_error"))
async def test_pre_exit_gate_cancellation_always_delegates_real_exit_in_owner_task(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
    wrapper_shape: str,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        gate = asyncio.Event()
        entered = asyncio.Event()
        exit_attempted = asyncio.Event()
        exit_done = asyncio.Event()
        publication = asyncio.Event()
        original_exit = AsyncUnitOfWork.__aexit__
        skipped_before_rescue = False
        reader_uow: AsyncUnitOfWork | None = None

        async def delegated_exit(self: Any, *args: Any) -> Any:
            result = await original_exit(self, *args)
            if wrapper_shape == "cleanup_error":
                raise RuntimeError("forced real-exit cleanup error")
            return result

        async def gated_exit(self: Any, *args: Any) -> Any:
            nonlocal reader_uow, skipped_before_rescue
            if reader_uow is None:
                reader_uow = self
            if self is not reader_uow:
                return await original_exit(self, *args)
            try:
                return await _exit_after_gate(
                    delegated_exit,
                    self,
                    args,
                    gate,
                    entered=entered,
                    exit_attempted=exit_attempted,
                    exit_done=exit_done,
                    after_exit=publication if wrapper_shape == "contender" else None,
                )
            finally:
                if not exit_attempted.is_set():
                    skipped_before_rescue = True
                    exit_attempted.set()
                    primary = sys.exception()
                    try:
                        await delegated_exit(self, *args)
                    except BaseException as cleanup:
                        if primary is None:
                            raise
                        primary.add_note(f"exit cleanup raised {type(cleanup).__name__}: {cleanup}")
                    finally:
                        exit_done.set()

        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", gated_exit)
        task: asyncio.Task[Any] | None = None
        controller_error: BaseException | None = None
        operation_error: BaseException | None = None
        settlement_error: BaseException | None = None
        try:
            task = lockout_support._tracked_worker(
                h.factory,
                _reader(h).approvals(h.context, ApprovalFilter()),
            )
            await asyncio.wait_for(entered.wait(), 2)
            task.cancel("forced approval pre-exit cancellation")
            # Observe the named cancellation without injecting another one.
            # The outer canonical wait retains its ten-second bound.
            await asyncio.wait((task,))
        except BaseException as error:
            controller_error = error
        finally:
            gate.set()
            publication.set()
            if task is not None:
                try:
                    await lockout_support._settle_worker(
                        h.factory,
                        task,
                        gate,
                        controller_error,
                    )
                except BaseException as error:
                    settlement_error = error
                if task.done():
                    try:
                        task.result()
                    except BaseException as error:
                        operation_error = error

        primary = controller_error
        for phase, error in (
            ("controller", controller_error),
            ("operation", operation_error),
            ("settlement", settlement_error),
        ):
            if error is None:
                continue
            case.custody["diagnostics"].append(error)
            if phase == "operation" and isinstance(error, asyncio.CancelledError):
                continue
            if primary is None:
                primary = error
            elif error is not primary:
                lockout_support._cleanup_note(
                    primary,
                    f"pre_exit_reader_{phase}_secondary:{type(error).__name__}",
                )
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)

        assert task is not None and task.done()
        with pytest.raises(asyncio.CancelledError) as caught:
            if operation_error is not None:
                raise operation_error.with_traceback(operation_error.__traceback__)
        assert caught.value is operation_error
        assert caught.value.args == ("forced approval pre-exit cancellation",)
        if wrapper_shape == "cleanup_error":
            assert any(
                "exit cleanup raised RuntimeError: forced real-exit cleanup error" in note
                for note in getattr(caught.value, "__notes__", ())
            )
        assert exit_done.is_set()

        async def acquire_after_cancel() -> None:
            async with owner_original(h.factory) as probe:
                await probe.rollback()
            outcome = probe.transaction_outcome
            assert outcome is not None and outcome.state == "rolled_back"
            assert outcome.exit_complete and probe.terminal_release_complete

        probe_task: asyncio.Task[Any] | None = None
        probe_release = asyncio.Event()
        probe_controller_error: BaseException | None = None
        probe_operation_error: BaseException | None = None
        probe_settlement_error: BaseException | None = None
        try:
            probe_task = lockout_support._tracked_worker(
                h.factory,
                acquire_after_cancel(),
            )
            await asyncio.wait_for(probe_task, 2)
        except BaseException as error:
            probe_controller_error = error
        finally:
            probe_release.set()
            if probe_task is not None:
                try:
                    await lockout_support._settle_worker(
                        h.factory,
                        probe_task,
                        probe_release,
                        probe_controller_error,
                    )
                except BaseException as error:
                    probe_settlement_error = error
                if probe_task.done():
                    try:
                        probe_task.result()
                    except BaseException as error:
                        probe_operation_error = error

        probe_primary = probe_controller_error
        for phase, error in (
            ("controller", probe_controller_error),
            ("operation", probe_operation_error),
            ("settlement", probe_settlement_error),
        ):
            if error is None:
                continue
            case.custody["diagnostics"].append(error)
            if probe_primary is None:
                probe_primary = error
            elif error is not probe_primary:
                lockout_support._cleanup_note(
                    probe_primary,
                    f"pre_exit_probe_{phase}_secondary:{type(error).__name__}",
                )
        if probe_primary is not None:
            raise probe_primary.with_traceback(probe_primary.__traceback__)

        assert probe_task is not None and probe_task.done()
        assert not skipped_before_rescue

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


async def test_finish_pending_tasks_observes_done_and_secondary_failures() -> None:
    async def fail(message: str) -> None:
        raise RuntimeError(message)

    early = asyncio.create_task(fail("early worker failure"))
    await asyncio.sleep(0)
    assert early.done()
    with pytest.raises(RuntimeError, match="early worker failure"):
        await _finish_pending_tasks(early)

    first = asyncio.create_task(fail("first cleanup failure"))
    second = asyncio.create_task(fail("second cleanup failure"))
    await asyncio.sleep(0)
    captured_primary: ValueError | None = None
    try:
        raise ValueError("primary gate failure")
    except ValueError as primary:
        captured_primary = primary
        await _finish_pending_tasks(first, second)
    assert captured_primary is not None
    notes = tuple(getattr(captured_primary, "__notes__", ()))
    assert any("first cleanup failure" in note for note in notes)
    assert any("second cleanup failure" in note for note in notes)

    release = asyncio.Event()

    async def wait_for_release() -> None:
        await release.wait()

    cancelled = asyncio.create_task(wait_for_release())
    handled: set[asyncio.Task[Any]] = set()
    cancelled.cancel()
    release.set()
    try:
        with pytest.raises(asyncio.CancelledError):
            await cancelled
    finally:
        handled.add(cancelled)
    await _finish_pending_tasks(cancelled, handled=handled)


@pytest.mark.parametrize(
    ("count", "expected"),
    (
        (None, "unavailable"),
        (0, "none"),
        (1, "single"),
        (2, "few"),
        (3, "few"),
        (4, "few"),
        (5, "few"),
        (6, "few"),
        (7, "few"),
        (8, "few"),
        (9, "few"),
        (10, "many"),
        (4096, "many"),
    ),
)
async def test_reader_count_impact_mapping_only(count: int | None, expected: str) -> None:
    # Mapping vocabulary is broader than today's signed producer cohorts. Keep this
    # private-helper test separate from the real producer integration below.
    views = importlib.import_module("tuntun_core.adapters.sqlcipher.owner_approval_views")
    assert views._count_impact(count) == expected


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_real_pending_child_hint_is_body_free_and_new_handle_resolves(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        statements: list[str] = []

        def before_cursor_execute(
            _conn: Any,
            _cursor: Any,
            statement: str,
            _parameters: Any,
            _context: Any,
            _executemany: bool,
        ) -> None:
            statements.append(statement.lower())

        event.listen(h.database.engine, "before_cursor_execute", before_cursor_execute)
        try:
            view = await _reader(h).approvals(h.context, ApprovalFilter())
        finally:
            event.remove(h.database.engine, "before_cursor_execute", before_cursor_execute)

        assert len(view.items) == 1
        item = view.items[0]
        assert item.kind == "memory"
        assert item.state == "pending"
        assert item.summary == "approval.memory.guardian_review"
        assert item.consent_health == "ok"
        assert item.requires_step_up is True
        assert item.approval_id.startswith("appr_r1_")
        assert len(item.approval_id) == 114
        target = _cipher(h).open_request(h.context, item.approval_id, now=h.clock.now())
        assert target.key == ApprovalRequestKey("memory", h.proposal_id, 1)
        assert target.target_id == h.child_id and target.pending_at_issuance is True
        assert target.expires_at == min(
            h.clock.now() + timedelta(minutes=5),
            h.context.principal.idle_expires_at,
            h.context.principal.absolute_expires_at,
            item.expires_at,
        )
        # The GET preflight is metadata-only.  Mutation resolution remains the
        # whole-draft/authority boundary and must accept this still-current hint.
        async with owner_original(h.factory) as uow:
            try:
                resolved = await h.owner.memory_approvals.resolve_in_uow(
                    uow, h.context, item.approval_id
                )
                assert resolved.proposal.proposal_id == h.proposal_id
            finally:
                await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete
        sql = "\n".join(statements)
        assert "encrypted_content" not in sql
        assert "content_json" not in sql
        assert not any(word in sql for word in (" insert ", " update ", " delete ", " replace "))

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_actual_staging_projects_all_five_kinds_and_exact_filters_and_cursor(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        for kind in ("identity_enrollment", "budget", "provider", "sensitive_change"):
            await _accepted_stage_action(h, kind)

        reader = _reader(h)
        page = await reader.approvals(h.context, ApprovalFilter(limit=100))
        assert {item.kind for item in page.items} == {
            "memory",
            "identity_enrollment",
            "budget",
            "provider",
            "sensitive_change",
        }
        assert all(item.state == "pending" for item in page.items)
        assert [item.created_at for item in page.items] == sorted(
            item.created_at for item in page.items
        )
        assert len({item.approval_id for item in page.items}) == len(page.items)
        ordered = tuple(
            (
                item.created_at,
                target.key.namespace,
                target.key.request_id.bytes,
                target.key.version,
            )
            for item in page.items
            for target in (_cipher(h).open_request(h.context, item.approval_id, now=h.clock.now()),)
        )
        assert len({value[0] for value in ordered}) == 1
        assert ordered == tuple(sorted(ordered))
        assert {value[3] for value in ordered} == {1}

        by_kind = {item.kind: item for item in page.items}
        assert by_kind["memory"].count_impact == "single"
        assert by_kind["identity_enrollment"].count_impact == "single"
        assert {
            by_kind[kind].count_impact for kind in ("budget", "provider", "sensitive_change")
        } == {"unavailable"}
        elevated = {
            "confirmed",
            "pin_verified",
            "passkey_verified",
            "recovery_verified",
        }
        non_guardian_step_up: list[bool] = []
        for item in page.items:
            target = _cipher(h).open_request(
                h.context,
                item.approval_id,
                now=h.clock.now(),
            )
            signed = evidence._open(
                await evidence._accepted_action_sealed(
                    _accepted_producer(h),
                    target.key.namespace,
                    target.key.request_id,
                )
            )
            assert (item.risk, item.sensitivity, item.storage_impact) == (
                signed.risk,
                signed.sensitivity,
                signed.storage_impact,
            )
            assert signed.storage_impact == "unavailable"
            assert signed.direct_target_count in (None, 1)
            assert item.count_impact == (
                "single" if signed.direct_target_count == 1 else "unavailable"
            )
            if target.key.namespace == "action":
                expected_step_up = signed.required_assurance.value in elevated
                assert item.requires_step_up is expected_step_up
                non_guardian_step_up.append(expected_step_up)
        assert any(non_guardian_step_up)

        one = ApprovalFilter(limit=1)
        first = await reader.approvals(h.context, one)
        assert len(first.items) == 1 and first.next_cursor is not None
        first_key = (
            _cipher(h).open_request(h.context, first.items[0].approval_id, now=h.clock.now()).key
        )
        traversed = [
            (
                first.items[0].created_at,
                first_key.namespace,
                first_key.request_id.bytes,
                first_key.version,
            )
        ]
        cursor = first.next_cursor
        first_boundary = _cipher(h).open_cursor(h.context, one, cursor, now=h.clock.now())
        assert first_boundary.created_at == first.items[0].created_at
        assert first_boundary.key == first_key
        while cursor is not None:
            current = await reader.approvals(h.context, ApprovalFilter(limit=1, cursor=cursor))
            traversed.extend(
                (
                    item.created_at,
                    target.key.namespace,
                    target.key.request_id.bytes,
                    target.key.version,
                )
                for item in current.items
                for target in (
                    _cipher(h).open_request(
                        h.context,
                        item.approval_id,
                        now=h.clock.now(),
                    ),
                )
            )
            cursor = current.next_cursor
            if cursor is not None:
                current_key = (
                    _cipher(h)
                    .open_request(h.context, current.items[-1].approval_id, now=h.clock.now())
                    .key
                )
                boundary = _cipher(h).open_cursor(h.context, one, cursor, now=h.clock.now())
                assert boundary.created_at == current.items[-1].created_at
                assert boundary.key == current_key
        assert tuple(traversed) == ordered
        assert len(traversed) == len(set(traversed)) == len(page.items)

        pending = await reader.approvals(h.context, ApprovalFilter(state="pending", limit=100))
        assert len(pending.items) == len(page.items)
        approved = await reader.approvals(h.context, ApprovalFilter(state="approved", limit=100))
        assert approved.items == ()
        known_risk = next(item.risk for item in page.items if item.risk != "unavailable")
        selected_risk = await reader.approvals(
            h.context,
            ApprovalFilter(risk=known_risk, limit=100),
        )
        assert selected_risk.items
        assert {item.risk for item in selected_risk.items} == {known_risk}

        changed_principal = h.context.principal.model_copy(update={"admin_session_id": uuid4()})
        changed_context = type(h.context)(principal=changed_principal)
        with pytest.raises((PermissionError, ValueError)):
            await reader.approvals(
                changed_context,
                ApprovalFilter(limit=1, cursor=first.next_cursor),
            )

        for kind in (
            "memory",
            "identity_enrollment",
            "budget",
            "provider",
            "sensitive_change",
        ):
            selected = await reader.approvals(h.context, ApprovalFilter(kind=kind, limit=100))
            assert selected.items and {item.kind for item in selected.items} == {kind}
        unavailable = await reader.approvals(
            h.context,
            ApprovalFilter(risk="unavailable", limit=100),
        )
        assert unavailable.items and all(item.risk == "unavailable" for item in unavailable.items)
        unfiltered = await reader.approvals(h.context, ApprovalFilter(limit=100))
        assert any(item.risk == "unavailable" for item in unfiltered.items)
        with pytest.raises((PermissionError, ValueError)):
            await reader.approvals(
                h.context,
                ApprovalFilter(kind="provider", limit=1, cursor=first.next_cursor),
            )

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_identity_enrollment_create_and_cancellation_remain_distinct(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        producer = _accepted_producer(h)
        context = evidence._context_for(producer)
        create = IdentityActionDraft(
            proposal_id=uuid4(),
            schema_version="1.0",
            resource_type="identity",
            resource_id=h.child_id,
            parameters_commitment=evidence._commitment(),
            uncertainty_micros=0,
            expires_at=h.clock.now() + timedelta(minutes=5),
            idempotency_key=uuid4(),
            action_name="identity.enroll",
            subject_id=h.child_id,
            modality="face",
            expected_profile_version=1,
            expected_consent_receipt_id=h.consent.id,
            reenrollment_days=365,
        )
        await evidence._accepted_action_attach(producer, create, context)
        await h.actions.action_proposals.stage(create, context)
        await _accepted_stage_action(h, "identity_enrollment")

        page = await _reader(h).approvals(
            h.context,
            ApprovalFilter(kind="identity_enrollment", limit=100),
        )

        assert len(page.items) == 2
        assert {item.summary for item in page.items} == {
            "approval.identity.enroll",
            "approval.identity.cancel",
        }

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize("reject", (False, True))
async def test_actual_child_decision_uses_consumed_grant_and_is_immutable_after_closure(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
    reject: bool,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        current = h.clock.now()
        monkeypatch.setattr(h.clock, "now", lambda: current)
        intent, key, prepared = await _prepare(
            h,
            intent_type=MemoryRejectIntent if reject else MemoryApproveIntent,
        )
        issued_at = current
        current += timedelta(seconds=1)
        grant = await _verify(h, prepared, key)
        current += timedelta(seconds=1)
        receipt = await h.owner.mutations.execute(
            h.context,
            intent,
            key,
            grant.step_up_grant_id,
        )
        with owner_sync_connection(h.custody) as tx:
            consumed = tx.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?",
                (str(grant.step_up_grant_id),),
            ).scalar_one()
        page = await _reader(h).approvals(h.context, ApprovalFilter())
        (item,) = page.items
        expected_state = "rejected" if reject else "approved"
        assert item.state == expected_state
        selected = await _reader(h).approvals(
            h.context,
            ApprovalFilter(state=expected_state),
        )
        assert len(selected.items) == 1 and selected.items[0].state == expected_state
        other = await _reader(h).approvals(
            h.context,
            ApprovalFilter(state="approved" if reject else "rejected"),
        )
        assert other.items == ()
        assert item.reviewed_at is not None
        assert (
            item.reviewed_at.isoformat(timespec="microseconds").replace("+00:00", "Z") == consumed
        )
        assert issued_at < item.reviewed_at == current
        assert item.requires_step_up is False
        assert item.expires_at is not None
        target = _cipher(h).open_request(h.context, item.approval_id, now=h.clock.now())
        assert target.pending_at_issuance is False
        assert target.expires_at == min(
            h.clock.now() + timedelta(minutes=5),
            h.context.principal.idle_expires_at,
            h.context.principal.absolute_expires_at,
        )

        current += timedelta(seconds=1)
        retry_at = current
        assert (
            await h.owner.mutations.execute(
                h.context,
                intent,
                key,
                grant.step_up_grant_id,
            )
            == receipt
        )

        # A later closure cannot rewrite an authenticated human decision.
        current += timedelta(seconds=1)
        closure_at = current
        writer = ApprovalClosureHistory(
            evidence=ApprovalEvidenceRepository(commitments=evidence._signer()),
            commitments=evidence._signer(),
        )
        async with owner_original(h.factory) as uow:
            try:
                await uow.run_sync(
                    lambda tx: writer.preserve_first_closure_in_tx(
                        tx,
                        namespace="memory",
                        request_id=h.proposal_id,
                        request_version=1,
                        household_id=h.context.principal.household_id,
                        cause="consent_revoked",
                        actor_subject_id=h.context.principal.subject_id,
                        closed_at=closure_at,
                    )
                )
                await uow.commit()
            except BaseException:
                await uow.rollback()
                raise
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "committed"
        assert outcome.exit_complete and uow.terminal_release_complete
        again = await _reader(h).approvals(h.context, ApprovalFilter())
        assert item.reviewed_at < retry_at < closure_at
        assert again.items[0].state == item.state
        assert again.items[0].reviewed_at == item.reviewed_at

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_expired_closed_and_independent_memory_actions_are_not_folded_incorrectly(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        delete = await _accepted_stage_action(h, "memory.delete")
        export = await _accepted_stage_action(h, "memory.export")
        producer = _accepted_producer(h)
        closer = SqlActionApprovalClosureWriter(
            evidence=ApprovalEvidenceRepository(commitments=evidence._signer()),
            commitments=evidence._signer(),
        )
        async with owner_original(h.factory) as uow:
            try:
                await uow.run_sync(
                    lambda tx: closer.close_pending_actor_requests_in_tx(
                        tx,
                        household_id=producer.household,
                        actor_subject_id=producer.actor,
                        through_generation=h.context.principal.owner_generation,
                        closed_at=h.clock.now(),
                    )
                )
                await uow.commit()
            except BaseException:
                await uow.rollback()
                raise
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "committed"
        assert outcome.exit_complete and uow.terminal_release_complete
        cancel = await _accepted_stage_action(h, "identity_enrollment")
        budget = await _accepted_stage_action(h, "budget")
        later = h.clock.now() + timedelta(minutes=6)
        monkeypatch.setattr(h.clock, "now", lambda: later)
        page = await _reader(h).approvals(h.context, ApprovalFilter(limit=100))
        by_target = {
            _cipher(h)
            .open_request(h.context, item.approval_id, now=h.clock.now())
            .key.request_id: item
            for item in page.items
        }
        assert delete.proposal_id in by_target and export.proposal_id in by_target
        assert by_target[delete.proposal_id].kind == by_target[export.proposal_id].kind == "memory"
        assert cancel.proposal_id in by_target and budget.proposal_id in by_target
        states = {item.state for item in page.items}
        assert {"expired", "closed"} <= states
        assert all(
            item.reviewed_at is None for item in page.items if item.state in {"expired", "closed"}
        )
        for state in ("expired", "closed"):
            selected = await _reader(h).approvals(
                h.context,
                ApprovalFilter(state=state, limit=100),
            )
            assert selected.items and {item.state for item in selected.items} == {state}

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_inactive_history_stays_visible_but_corrupt_current_metadata_fails_page(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        with owner_sync_connection(h.custody, commit=True) as tx:
            changed = tx.exec_driver_sql(
                "UPDATE subjects SET active=0 WHERE id=?", (str(h.child_id),)
            ).rowcount
            assert changed == 1
        page = await _reader(h).approvals(h.context, ApprovalFilter())
        (historical,) = page.items
        assert historical.summary != "approval.memory.guardian_review"
        assert historical.consent_health == "unavailable"
        assert historical.requires_step_up is False

        with owner_sync_connection(h.custody, commit=True) as tx:
            tx.exec_driver_sql("UPDATE subjects SET active=1 WHERE id=?", (str(h.child_id),))
            tx.exec_driver_sql(
                "UPDATE memory_proposal_child_authorities SET commitment_json='{}' "
                "WHERE proposal_id=?",
                (str(h.proposal_id),),
            )
        with pytest.raises((PermissionError, ValueError)):
            await _reader(h).approvals(h.context, ApprovalFilter())

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_stale_issued_hint_is_denied_by_actual_resolver_after_status_change(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        first = await _reader(h).approvals(h.context, ApprovalFilter())
        handle = first.items[0].approval_id
        await _decide_child(h)
        async with owner_original(h.factory) as uow:
            try:
                with pytest.raises(PermissionError):
                    await h.owner.memory_approvals.resolve_in_uow(uow, h.context, handle)
            finally:
                await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize(
    "change",
    ("guardian", "authority_generation"),
)
async def test_stale_issued_hint_is_denied_after_guardian_or_authority_change(
    lockout_case: Any,
    change: str,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        first = await _reader(h).approvals(h.context, ApprovalFilter())
        handle = first.items[0].approval_id
        with owner_sync_connection(h.custody, commit=True) as tx:
            if change == "guardian":
                other = uuid4()
                _insert_lifecycle_subject(
                    tx,
                    household_id=h.context.principal.household_id,
                    subject_id=other,
                )
                changed = tx.exec_driver_sql(
                    "UPDATE subjects SET guardian_id=? WHERE id=?",
                    (str(other), str(h.child_id)),
                ).rowcount
            else:
                changed = tx.exec_driver_sql(
                    "UPDATE subjects SET authority_generation=authority_generation+1 WHERE id=?",
                    (str(h.child_id),),
                ).rowcount
            assert changed == 1
        historical = await _reader(h).approvals(h.context, ApprovalFilter())
        assert historical.items[0].summary != "approval.memory.guardian_review"
        assert historical.items[0].requires_step_up is False
        async with owner_original(h.factory) as uow:
            try:
                with pytest.raises(PermissionError):
                    await h.owner.memory_approvals.resolve_in_uow(uow, h.context, handle)
            finally:
                await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_immutable_captured_operation_conflict_fails_whole_page(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        target = uuid4()
        with owner_sync_connection(h.custody, commit=True) as tx:
            changed = tx.exec_driver_sql(
                "UPDATE memory_proposal_child_authorities "
                "SET operation='replace',target_memory_id=?,target_memory_version=1 "
                "WHERE proposal_id=? AND proposal_version=1",
                (str(target), str(h.proposal_id)),
            ).rowcount
            assert changed == 1
        with pytest.raises((PermissionError, ValueError)):
            await _reader(h).approvals(h.context, ApprovalFilter())

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_large_valid_current_authority_generation_is_ordinary_history(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        large_generation = 2**53 + 1
        with owner_sync_connection(h.custody, commit=True) as tx:
            changed = tx.exec_driver_sql(
                "UPDATE subjects SET authority_generation=? WHERE id=?",
                (large_generation, str(h.child_id)),
            ).rowcount
            assert changed == 1
        page = await _reader(h).approvals(h.context, ApprovalFilter())
        (historical,) = page.items
        assert historical.summary != "approval.memory.guardian_review"
        assert historical.requires_step_up is False

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_large_raw_guardian_generation_is_ordinary_without_consent_hint(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        large_generation = 2**53 + 1
        with owner_sync_connection(h.custody, commit=True) as tx:
            changed = tx.exec_driver_sql(
                "UPDATE subjects SET guardian_generation=? WHERE id=?",
                (large_generation, str(h.child_id)),
            ).rowcount
            assert changed == 1
        page = await _reader(h).approvals(h.context, ApprovalFilter())
        (historical,) = page.items
        assert historical.summary != "approval.memory.guardian_review"
        assert historical.consent_health == "unavailable"
        assert historical.requires_step_up is False

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_current_schema_rejects_version_two_and_preserves_version_one_handle(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        first = await _reader(h).approvals(h.context, ApprovalFilter())
        handle = first.items[0].approval_id

        def relational_snapshot() -> tuple[tuple[Any, ...], ...]:
            with owner_sync_connection(h.custody) as tx:
                return tuple(
                    tuple(row)
                    for row in tx.exec_driver_sql(
                        "SELECT 'proposal',proposal_version FROM memory_proposals "
                        "WHERE proposal_id=? UNION ALL "
                        "SELECT 'authority',proposal_version "
                        "FROM memory_proposal_child_authorities WHERE proposal_id=? UNION ALL "
                        "SELECT 'evidence',request_version "
                        "FROM memory_approval_request_evidence WHERE request_id=? "
                        "ORDER BY 1",
                        (str(h.proposal_id), str(h.proposal_id), str(h.proposal_id)),
                    ).all()
                )

        before = relational_snapshot()
        assert before == (("authority", 1), ("evidence", 1), ("proposal", 1))
        with pytest.raises(IntegrityError), owner_sync_connection(h.custody, commit=True) as tx:
            tx.exec_driver_sql(
                "UPDATE memory_proposals SET proposal_version=2 WHERE proposal_id=?",
                (str(h.proposal_id),),
            )
        assert relational_snapshot() == before

        invalid_key = object.__new__(ApprovalRequestKey)
        object.__setattr__(invalid_key, "namespace", "memory")
        object.__setattr__(invalid_key, "request_id", h.proposal_id)
        object.__setattr__(invalid_key, "version", 2)
        with pytest.raises(ValueError):
            invalid_key.__post_init__()
        invalid_target = object.__new__(ApprovalHandleTarget)
        object.__setattr__(invalid_target, "key", invalid_key)
        object.__setattr__(invalid_target, "target_id", h.child_id)
        object.__setattr__(invalid_target, "pending_at_issuance", True)
        object.__setattr__(
            invalid_target,
            "expires_at",
            min(
                h.clock.now() + timedelta(minutes=1),
                h.context.principal.idle_expires_at,
                h.context.principal.absolute_expires_at,
            ),
        )
        with pytest.raises(ValueError):
            _cipher(h).seal_request(h.context, invalid_target)

        async with owner_original(h.factory) as uow:
            try:
                current = await h.owner.memory_approvals.resolve_in_uow(uow, h.context, handle)
                assert current.proposal.proposal_id == h.proposal_id
            finally:
                await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_consent_revocation_removes_hint_and_actual_resolver_authority(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        initial = await _reader(h).approvals(h.context, ApprovalFilter())
        handle = initial.items[0].approval_id
        principal = h.context.principal
        command = consent_support._runtime_revoke_command(
            h.keys,
            household_id=principal.household_id,
            guardian_id=principal.subject_id,
            child_id=h.child_id,
            current=h.consent,
        )
        revoked = await h.identity.identity_services.consents.revoke(
            command,
            consent_support._runtime_auth(command, h.clock.now()),
        )
        assert revoked.granted is False
        monkeypatch.setattr(h.clock, "now", lambda: revoked.created_at)

        page = await _reader(h).approvals(h.context, ApprovalFilter())
        (historical,) = page.items
        assert historical.summary != "approval.memory.guardian_review"
        assert historical.consent_health == "needs_attention"
        assert historical.requires_step_up is False
        async with owner_original(h.factory) as uow:
            try:
                with pytest.raises(PermissionError):
                    await h.owner.memory_approvals.resolve_in_uow(uow, h.context, handle)
            finally:
                await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_full_projected_pending_deadline_gates_empty_filtered_publication(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)

        # Fetch the same setup-persisted scalar before reader launch. The later
        # reader is read-only and no writer can change this proposal deadline.
        deadline = await lockout_support._canonical_sql(
            case.factory,
            lambda tx: tx.exec_driver_sql(
                "SELECT expires_at FROM memory_proposals WHERE proposal_id=?",
                (str(h.proposal_id),),
            ).scalar_one(),
        )
        boundary = parse_utc_storage(deadline)

        entered = asyncio.Event()
        release = asyncio.Event()
        original_exit = AsyncUnitOfWork.__aexit__

        async def gated_exit(self: Any, *args: Any) -> Any:
            return await _exit_after_gate(
                original_exit,
                self,
                args,
                release,
                entered=entered,
            )

        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", gated_exit)
        task: asyncio.Task[Any] | None = None
        controller_error: BaseException | None = None
        operation_error: BaseException | None = None
        settlement_error: BaseException | None = None
        try:
            task = lockout_support._tracked_worker(
                h.factory,
                _reader(h).approvals(
                    h.context,
                    ApprovalFilter(state="approved", kind="provider"),
                ),
            )
            await asyncio.wait_for(entered.wait(), 2)
            # The filtered page is empty, but the excluded pending child deadline
            # belongs to the full projected publication boundary.
            monkeypatch.setattr(h.clock, "now", lambda: boundary)
            release.set()
            # Observe completion without cancelling the reader on controller
            # interruption. The outer canonical wait retains its ten-second bound.
            await asyncio.wait((task,))
        except BaseException as error:
            controller_error = error
        finally:
            release.set()
            if task is not None:
                try:
                    await lockout_support._settle_worker(
                        h.factory,
                        task,
                        release,
                        controller_error,
                    )
                except BaseException as error:
                    settlement_error = error
                if task.done():
                    try:
                        task.result()
                    except BaseException as error:
                        operation_error = error

        primary = controller_error
        for phase, error in (
            ("controller", controller_error),
            ("operation", operation_error),
            ("settlement", settlement_error),
        ):
            if error is None:
                continue
            case.custody["diagnostics"].append(error)
            if phase == "operation" and isinstance(error, PermissionError):
                continue
            if primary is None:
                primary = error
            elif error is not primary:
                lockout_support._cleanup_note(
                    primary,
                    f"projected_deadline_{phase}_secondary:{type(error).__name__}",
                )
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)

        assert task is not None and task.done()
        with pytest.raises(PermissionError):
            if operation_error is not None:
                raise operation_error.with_traceback(operation_error.__traceback__)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_same_presentation_with_changed_exact_current_facts_is_rejected(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        original = ConsentService.assess_latest_in_uow
        calls = 0

        async def drift_after_first_assessment(
            self: Any,
            uow: Any,
            *args: Any,
            **kwargs: Any,
        ) -> Any:
            nonlocal calls
            assessment = await original(self, uow, *args, **kwargs)
            calls += 1
            if calls == 1:
                changed = await uow.run_sync(
                    lambda tx: (
                        tx.exec_driver_sql(
                            "UPDATE subjects SET authority_generation=authority_generation+1 "
                            "WHERE id=?",
                            (str(h.context.principal.subject_id),),
                        ).rowcount
                    )
                )
                assert changed == 1
            return assessment

        monkeypatch.setattr(
            ConsentService,
            "assess_latest_in_uow",
            drift_after_first_assessment,
        )
        with pytest.raises(PermissionError):
            await _reader(h).approvals(h.context, ApprovalFilter())
        assert calls == 2

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_consent_next_change_equality_after_actual_exit_never_publishes(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        assert h.consent.expires_at is not None
        boundary = h.consent.expires_at
        assert boundary - h.consent.created_at == timedelta(days=365)
        current = boundary - timedelta(minutes=1)
        principal = h.context.principal.model_copy(
            update={
                "admin_session_id": uuid4(),
                "authenticated_at": current,
                "idle_expires_at": current + timedelta(minutes=15),
                "absolute_expires_at": current + timedelta(hours=8),
            }
        )
        with owner_sync_connection(h.custody, commit=True) as tx:
            credential_id, credential_version = tx.exec_driver_sql(
                "SELECT id,credential_version FROM webauthn_credentials "
                "WHERE household_id=? AND subject_id=? AND revoked_at IS NULL",
                (str(principal.household_id), str(principal.subject_id)),
            ).one()
            tx.exec_driver_sql(
                "INSERT INTO admin_sessions "
                "(id,household_id,subject_id,auth_grant_id,owner_generation,profile_version,"
                "session_version,access_mode,authenticated_at,idle_expires_at,"
                "absolute_expires_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,NULL)",
                (
                    str(principal.admin_session_id),
                    str(principal.household_id),
                    str(principal.subject_id),
                    None,
                    principal.owner_generation,
                    principal.profile_version,
                    principal.session_version,
                    principal.access_mode,
                    utc_storage(principal.authenticated_at),
                    utc_storage(principal.idle_expires_at),
                    utc_storage(principal.absolute_expires_at),
                ),
            )
            tx.exec_driver_sql(
                "INSERT INTO webauthn_session_authorities "
                "(admin_session_id,credential_id,credential_version,created_at) "
                "VALUES (?,?,?,?)",
                (
                    str(principal.admin_session_id),
                    str(credential_id),
                    credential_version,
                    utc_storage(current),
                ),
            )
        h.context = type(h.context)(principal=principal)
        monkeypatch.setattr(h.clock, "now", lambda: current)
        h.proposal_id = await _accepted_stage_preference(h)
        with owner_sync_connection(h.custody) as tx:
            fresh_deadline = parse_utc_storage(
                tx.exec_driver_sql(
                    "SELECT expires_at FROM memory_proposals WHERE proposal_id=?",
                    (str(h.proposal_id),),
                ).scalar_one()
            )
            all_deadlines = tuple(
                parse_utc_storage(str(row[0]))
                for row in tx.exec_driver_sql(
                    "SELECT expires_at FROM memory_proposals WHERE household_id=? "
                    "UNION ALL SELECT expires_at FROM action_proposals WHERE household_id=?",
                    (str(principal.household_id), str(principal.household_id)),
                ).all()
            )
        live_request_deadlines = tuple(deadline for deadline in all_deadlines if deadline > current)
        assert fresh_deadline in live_request_deadlines
        assert live_request_deadlines
        assert all(deadline > boundary for deadline in live_request_deadlines)
        assert principal.idle_expires_at > boundary
        assert principal.absolute_expires_at > boundary

        entered = asyncio.Event()
        release = asyncio.Event()
        original_exit = AsyncUnitOfWork.__aexit__

        async def gated_exit(self: Any, *args: Any) -> Any:
            result = await original_exit(self, *args)
            entered.set()
            await release.wait()
            return result

        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", gated_exit)
        task: asyncio.Task[Any] | None = None
        controller_error: BaseException | None = None
        operation_error: BaseException | None = None
        settlement_error: BaseException | None = None
        try:
            task = lockout_support._tracked_worker(
                h.factory,
                _reader(h).approvals(h.context, ApprovalFilter()),
            )
            await asyncio.wait_for(entered.wait(), 2)
            monkeypatch.setattr(h.clock, "now", lambda: boundary)
            release.set()
            # Observe completion without cancelling the reader on controller
            # interruption. The outer canonical wait retains its ten-second bound.
            await asyncio.wait((task,))
        except BaseException as error:
            controller_error = error
        finally:
            release.set()
            if task is not None:
                try:
                    await lockout_support._settle_worker(
                        h.factory,
                        task,
                        release,
                        controller_error,
                    )
                except BaseException as error:
                    settlement_error = error
                if task.done():
                    try:
                        task.result()
                    except BaseException as error:
                        operation_error = error

        primary = controller_error
        for phase, error in (
            ("controller", controller_error),
            ("operation", operation_error),
            ("settlement", settlement_error),
        ):
            if error is None:
                continue
            case.custody["diagnostics"].append(error)
            if phase == "operation" and isinstance(error, PermissionError):
                continue
            if primary is None:
                primary = error
            elif error is not primary:
                lockout_support._cleanup_note(
                    primary,
                    f"consent_boundary_{phase}_secondary:{type(error).__name__}",
                )
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)

        assert task is not None and task.done()
        with pytest.raises(PermissionError):
            if operation_error is not None:
                raise operation_error.with_traceback(operation_error.__traceback__)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize("failure", ("rollback", "exit", "cancel"))
async def test_cleanup_failure_or_cancellation_never_publishes_a_model(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        rollback = AsyncUnitOfWork.rollback
        exit_ = AsyncUnitOfWork.__aexit__
        entered = asyncio.Event()
        release = asyncio.Event()

        async def failing_rollback(self: Any) -> Any:
            if failure == "rollback":
                raise RuntimeError("rollback gate")
            return await rollback(self)

        async def failing_exit(self: Any, *args: Any) -> Any:
            try:
                entered.set()
                if failure == "cancel":
                    try:
                        await release.wait()
                    except asyncio.CancelledError as primary:
                        try:
                            await exit_(self, *args)
                        except BaseException as cleanup:
                            primary.add_note(
                                "owner approval cancellation cleanup raised "
                                f"{type(cleanup).__name__}: {cleanup}"
                            )
                        raise primary
                result = await exit_(self, *args)
                if failure == "exit":
                    raise RuntimeError("exit gate")
                return result
            finally:
                entered.set()

        monkeypatch.setattr(AsyncUnitOfWork, "rollback", failing_rollback)
        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", failing_exit)
        task: asyncio.Task[Any] | None = None
        controller_error: BaseException | None = None
        operation_error: BaseException | None = None
        settlement_error: BaseException | None = None
        try:
            task = lockout_support._tracked_worker(
                h.factory,
                _reader(h).approvals(h.context, ApprovalFilter()),
            )
            await asyncio.wait_for(entered.wait(), 2)
            if failure == "cancel":
                task.cancel()
                release.set()
            # Observe the original injected outcome without asking settlement to
            # manufacture it. The outer canonical wait retains its ten-second bound.
            await asyncio.wait((task,))
        except BaseException as error:
            controller_error = error
        finally:
            release.set()
            if task is not None:
                try:
                    await lockout_support._settle_worker(
                        h.factory,
                        task,
                        release,
                        controller_error,
                    )
                except BaseException as error:
                    settlement_error = error
                if task.done():
                    try:
                        task.result()
                    except BaseException as error:
                        operation_error = error

        primary = controller_error
        for phase, error in (
            ("controller", controller_error),
            ("operation", operation_error),
            ("settlement", settlement_error),
        ):
            if error is None:
                continue
            case.custody["diagnostics"].append(error)
            expected_operation = phase == "operation" and (
                isinstance(error, asyncio.CancelledError)
                if failure == "cancel"
                else isinstance(error, RuntimeError) and error.args == (f"{failure} gate",)
            )
            if expected_operation:
                continue
            if primary is None:
                primary = error
            elif error is not primary:
                lockout_support._cleanup_note(
                    primary,
                    f"cleanup_reader_{phase}_secondary:{type(error).__name__}",
                )
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)

        assert task is not None and task.done()
        if failure == "cancel":
            with pytest.raises(asyncio.CancelledError) as caught:
                if operation_error is not None:
                    raise operation_error.with_traceback(operation_error.__traceback__)
            assert caught.value is operation_error
        else:
            with pytest.raises(RuntimeError, match=f"{failure} gate") as caught:
                if operation_error is not None:
                    raise operation_error.with_traceback(operation_error.__traceback__)
            assert caught.value is operation_error

        if failure == "cancel":

            async def acquire_after_cancel() -> None:
                async with owner_original(h.factory) as probe:
                    await probe.rollback()
                outcome = probe.transaction_outcome
                assert outcome is not None and outcome.state == "rolled_back"
                assert outcome.exit_complete and probe.terminal_release_complete

            probe_task: asyncio.Task[Any] | None = None
            probe_release = asyncio.Event()
            probe_controller_error: BaseException | None = None
            probe_operation_error: BaseException | None = None
            probe_settlement_error: BaseException | None = None
            try:
                probe_task = lockout_support._tracked_worker(
                    h.factory,
                    acquire_after_cancel(),
                )
                await asyncio.wait_for(probe_task, 2)
            except BaseException as error:
                probe_controller_error = error
            finally:
                probe_release.set()
                if probe_task is not None:
                    try:
                        await lockout_support._settle_worker(
                            h.factory,
                            probe_task,
                            probe_release,
                            probe_controller_error,
                        )
                    except BaseException as error:
                        probe_settlement_error = error
                    if probe_task.done():
                        try:
                            probe_task.result()
                        except BaseException as error:
                            probe_operation_error = error

            probe_primary = probe_controller_error
            for phase, error in (
                ("controller", probe_controller_error),
                ("operation", probe_operation_error),
                ("settlement", probe_settlement_error),
            ):
                if error is None:
                    continue
                case.custody["diagnostics"].append(error)
                if probe_primary is None:
                    probe_primary = error
                elif error is not probe_primary:
                    lockout_support._cleanup_note(
                        probe_primary,
                        f"cleanup_probe_{phase}_secondary:{type(error).__name__}",
                    )
            if probe_primary is not None:
                raise probe_primary.with_traceback(probe_primary.__traceback__)

            assert probe_task is not None and probe_task.done()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize(
    "operation",
    ("load_approval_evidence_data", "load_approval_support_data"),
)
async def test_stage_worker_failure_never_publishes_a_model(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        views = importlib.import_module("tuntun_core.adapters.sqlcipher.owner_approval_views")
        original_run_sync = AsyncUnitOfWork.run_sync
        inside_worker_boundary = False
        observed_failure = False

        async def marked_run_sync(self: Any, work: Any) -> Any:
            nonlocal inside_worker_boundary
            inside_worker_boundary = True
            try:
                return await original_run_sync(self, work)
            finally:
                inside_worker_boundary = False

        def fail_in_worker(*_args: Any, **_kwargs: Any) -> Any:
            nonlocal observed_failure
            assert inside_worker_boundary
            observed_failure = True
            raise RuntimeError(f"{operation} worker gate")

        monkeypatch.setattr(AsyncUnitOfWork, "run_sync", marked_run_sync)
        monkeypatch.setattr(views, operation, fail_in_worker)
        with pytest.raises(RuntimeError, match=f"{operation} worker gate"):
            await _reader(h).approvals(h.context, ApprovalFilter())
        assert observed_failure is True

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_corruption_beyond_first_page_and_candidate_overflow_fail_whole_read(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        for _ in range(2):
            await _accepted_stage_action(h, "budget")
        with owner_sync_connection(h.custody, commit=True) as tx:
            row = tuple(
                tx.exec_driver_sql(
                    "SELECT request_id,request_version,payload,key_id,mac "
                    "FROM action_approval_request_evidence "
                    "ORDER BY request_id DESC LIMIT 1"
                ).one()
            )
            deleted = tx.exec_driver_sql(
                "DELETE FROM action_approval_request_evidence WHERE request_id=?",
                (row[0],),
            ).rowcount
            assert deleted == 1
            tx.exec_driver_sql(
                "INSERT INTO action_approval_request_evidence "
                "(request_id,request_version,payload,key_id,mac) VALUES(?,?,?,?,?)",
                (*row[:-1], "A" * 43 + "="),
            )
        with pytest.raises(ValueError):
            await _reader(h).approvals(h.context, ApprovalFilter(limit=1))

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize("damage", ("detached_prepared_binding", "changed_grant_time"))
async def test_stage_two_dangling_or_tampered_support_fails_whole_read(
    lockout_case: Any,
    damage: str,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        grant, _receipt = await _decide_child(h)
        with owner_sync_connection(h.custody, commit=True) as tx:
            if damage == "detached_prepared_binding":
                changed = tx.exec_driver_sql(
                    "UPDATE prepared_mutations SET idempotency_key=?",
                    (str(uuid4()),),
                ).rowcount
            else:
                consumed = tx.exec_driver_sql(
                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
                    (str(grant.step_up_grant_id),),
                ).scalar_one()
                changed = tx.exec_driver_sql(
                    "UPDATE authentication_grants SET consumed_at=? WHERE id=?",
                    (
                        utc_storage(parse_utc_storage(consumed) + timedelta(microseconds=1)),
                        str(grant.step_up_grant_id),
                    ),
                ).rowcount
            assert changed >= 1
        with pytest.raises(ValueError):
            await _reader(h).approvals(h.context, ApprovalFilter(limit=1))

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_real_reader_order_keeps_publication_after_rollback_and_actual_exit(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        reader = _reader(h)
        views = importlib.import_module("tuntun_core.adapters.sqlcipher.owner_approval_views")
        events: list[str] = []

        def wrap_sync(name: str, label: str) -> None:
            original = getattr(views, name)

            def observed(*args: Any, **kwargs: Any) -> Any:
                events.append(label)
                return original(*args, **kwargs)

            monkeypatch.setattr(views, name, observed)

        wrap_sync("load_approval_evidence_data", "stage1")
        wrap_sync("approval_history_support_selection", "selection")
        wrap_sync("load_approval_support_data", "stage2")
        wrap_sync("verify_approval_history", "verify")
        wrap_sync("project_approval_requests", "project")

        authority_type = type(h.owner.auth.sessions)
        original_auth = authority_type.require_sole_current_owner_in_uow

        async def observed_auth(self: Any, *args: Any, **kwargs: Any) -> Any:
            events.append("auth")
            return await original_auth(self, *args, **kwargs)

        original_assess = ConsentService.assess_latest_in_uow

        async def observed_assess(self: Any, *args: Any, **kwargs: Any) -> Any:
            events.append("consent")
            return await original_assess(self, *args, **kwargs)

        original_rollback = AsyncUnitOfWork.rollback

        async def observed_rollback(self: Any) -> Any:
            events.append("rollback")
            return await original_rollback(self)

        original_exit = AsyncUnitOfWork.__aexit__

        async def observed_exit(self: Any, *args: Any) -> Any:
            result = await original_exit(self, *args)
            events.append("exit")
            return result

        original_seal = OwnerApprovalTokenCipher.seal_request

        def observed_seal(self: Any, *args: Any, **kwargs: Any) -> Any:
            events.append("seal")
            return original_seal(self, *args, **kwargs)

        monkeypatch.setattr(authority_type, "require_sole_current_owner_in_uow", observed_auth)
        monkeypatch.setattr(ConsentService, "assess_latest_in_uow", observed_assess)
        monkeypatch.setattr(AsyncUnitOfWork, "rollback", observed_rollback)
        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", observed_exit)
        monkeypatch.setattr(OwnerApprovalTokenCipher, "seal_request", observed_seal)

        result = await reader.approvals(h.context, ApprovalFilter())
        events.append("returned")

        assert result.items
        assert events.count("auth") == 2
        assert events.count("consent") == 2
        expected = (
            "auth",
            "stage1",
            "selection",
            "stage2",
            "verify",
            "project",
            "consent",
            "consent",
            "auth",
            "rollback",
            "exit",
            "seal",
            "returned",
        )
        positions: list[int] = []
        start = 0
        for label in expected:
            position = events.index(label, start)
            positions.append(position)
            start = position + 1
        assert positions == sorted(positions)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize("mutation", ("context", "filter"))
async def test_in_place_caller_mutation_during_read_is_rejected(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
    mutation: str,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        filters = ApprovalFilter()
        authority_type = type(h.owner.auth.sessions)
        original = authority_type.require_sole_current_owner_in_uow
        calls = 0

        async def mutate_after_first(self: Any, *args: Any, **kwargs: Any) -> Any:
            nonlocal calls
            exact = await original(self, *args, **kwargs)
            calls += 1
            if calls == 1:
                if mutation == "filter":
                    object.__setattr__(filters, "limit", 2)
                else:
                    principal = h.context.principal
                    object.__setattr__(principal, "session_version", principal.session_version + 1)
            return exact

        monkeypatch.setattr(
            authority_type,
            "require_sole_current_owner_in_uow",
            mutate_after_first,
        )
        with pytest.raises((PermissionError, ValueError)):
            await _reader(h).approvals(h.context, filters)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize(
    "movement",
    ("backward", "non_utc", "idle_expired", "absolute_expired"),
)
async def test_post_exit_clock_movement_never_publishes(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
    movement: str,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        initial = h.clock.now()
        current = initial
        monkeypatch.setattr(h.clock, "now", lambda: current)
        original_exit = AsyncUnitOfWork.__aexit__

        async def move_after_exit(self: Any, *args: Any) -> Any:
            nonlocal current
            result = await original_exit(self, *args)
            current = {
                "backward": initial - timedelta(microseconds=1),
                "non_utc": datetime(2026, 9, 22),
                "idle_expired": h.context.principal.idle_expires_at,
                "absolute_expired": h.context.principal.absolute_expires_at,
            }[movement]
            return result

        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", move_after_exit)
        with pytest.raises((PermissionError, ValueError)):
            await _reader(h).approvals(h.context, ApprovalFilter())

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize(
    "samples",
    (
        (timedelta(0), timedelta(seconds=2), timedelta(seconds=1), timedelta(seconds=1)),
        (timedelta(0), timedelta(seconds=1), timedelta(seconds=3), timedelta(seconds=2)),
    ),
)
async def test_every_clock_sample_is_chained_to_its_immediate_predecessor(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
    samples: tuple[timedelta, timedelta, timedelta, timedelta],
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        initial = h.clock.now()
        clock_samples = iter(initial + offset for offset in samples)
        monkeypatch.setattr(h.clock, "now", lambda: next(clock_samples))
        with pytest.raises(PermissionError):
            await _reader(h).approvals(h.context, ApprovalFilter())

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize("minted", ("handle", "cursor"))
async def test_final_sample_cannot_equal_any_minted_token_expiry(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
    minted: str,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        initial = h.clock.now()
        observed = initial
        filters = ApprovalFilter()
        if minted == "handle":
            await _decide_child(h)
        else:
            await _accepted_stage_action(h, "budget")
            await _accepted_stage_action(h, "provider")
            observed += timedelta(minutes=6)
            filters = ApprovalFilter(limit=1)
        samples = iter((observed, observed, observed, observed + timedelta(minutes=5)))
        monkeypatch.setattr(h.clock, "now", lambda: next(samples))
        with pytest.raises(PermissionError):
            await _reader(h).approvals(h.context, filters)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_queued_contender_waits_for_real_exit_but_can_run_before_public_return(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        require_owner_observation(case.custody)
        exit_entered = asyncio.Event()
        allow_exit = asyncio.Event()
        actual_exit_done = asyncio.Event()
        allow_publication = asyncio.Event()
        contender_started = asyncio.Event()
        contender_acquired = asyncio.Event()
        original_exit = AsyncUnitOfWork.__aexit__
        reader_uow: AsyncUnitOfWork | None = None

        async def gated_exit(self: Any, *args: Any) -> Any:
            nonlocal reader_uow
            if reader_uow is None:
                reader_uow = self
            if self is not reader_uow:
                return await original_exit(self, *args)
            return await _exit_after_gate(
                original_exit,
                self,
                args,
                allow_exit,
                entered=exit_entered,
                exit_done=actual_exit_done,
                after_exit=allow_publication,
            )

        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", gated_exit)
        reader_task: asyncio.Task[Any] | None = None
        contender_task: asyncio.Task[Any] | None = None
        controller_error: BaseException | None = None
        operation_errors: list[tuple[str, BaseException]] = []
        settlement_errors: list[tuple[str, BaseException]] = []
        result: Any = None

        async def contend() -> None:
            contender_started.set()
            original = h.factory()
            entered = False
            operation_error: BaseException | None = None
            exit_error: BaseException | None = None
            close_error: BaseException | None = None
            release_error: BaseException | None = None
            try:
                owners = [owner for value, owner in case.custody["originals"] if value is original]
                assert len(owners) == 1 and owners[0] is asyncio.current_task()
                await original.__aenter__()
                entered = True
                contender_acquired.set()
                await original.rollback()
            except BaseException as error:
                operation_error = error
            finally:
                if entered:
                    try:
                        await original.__aexit__(
                            type(operation_error) if operation_error is not None else None,
                            operation_error,
                            operation_error.__traceback__ if operation_error is not None else None,
                        )
                    except BaseException as error:
                        exit_error = error
                close_primary = operation_error if operation_error is not None else exit_error
                try:
                    await close_owner_original(h.factory, original, close_primary)
                except BaseException as error:
                    close_error = error
                try:
                    require_owner_originals_released(
                        case.custody,
                        worker=asyncio.current_task(),
                    )
                except BaseException as error:
                    release_error = error
                    case.custody["errors"].append(error)

            primary = None
            for phase, error in (
                ("operation", operation_error),
                ("exit", exit_error),
                ("close", close_error),
                ("release", release_error),
            ):
                if error is None:
                    continue
                case.custody["diagnostics"].append(error)
                if primary is None:
                    primary = error
                elif error is not primary:
                    lockout_support._cleanup_note(
                        primary,
                        f"queued_contender_{phase}_secondary:{type(error).__name__}",
                    )
            if primary is not None:
                raise primary.with_traceback(primary.__traceback__)

            outcome = original.transaction_outcome
            assert outcome is not None and outcome.state == "rolled_back"
            assert outcome.exit_complete and original.terminal_release_complete

        try:
            reader_task = lockout_support._tracked_worker(
                h.factory,
                _reader(h).approvals(h.context, ApprovalFilter()),
            )
            await asyncio.wait_for(exit_entered.wait(), 2)
            contender_task = lockout_support._tracked_worker(h.factory, contend())
            await asyncio.wait_for(contender_started.wait(), 2)
            await asyncio.sleep(0)
            assert not contender_acquired.is_set()
            allow_exit.set()
            await asyncio.wait_for(actual_exit_done.wait(), 2)
            await asyncio.wait_for(contender_acquired.wait(), 2)
            # Complete the actual contender rollback/exit while publication is gated.
            await asyncio.wait((contender_task,))
            assert contender_task.done()
            assert reader_task is not None and not reader_task.done()
            allow_publication.set()
            # Observe completion without propagating controller cancellation.
            await asyncio.wait((reader_task,))
        except BaseException as error:
            controller_error = error
        finally:
            allow_exit.set()
            allow_publication.set()
            for phase, task in (("reader", reader_task), ("contender", contender_task)):
                if task is None:
                    continue
                try:
                    await lockout_support._settle_worker(
                        h.factory,
                        task,
                        allow_exit,
                        controller_error,
                    )
                except BaseException as error:
                    settlement_errors.append((f"{phase}_settlement", error))
            # The first child may finish while the second settlement is awaited.
            for phase, task in (("reader", reader_task), ("contender", contender_task)):
                if task is not None and task.done():
                    try:
                        value = task.result()
                        if phase == "reader":
                            result = value
                    except BaseException as error:
                        operation_errors.append((f"{phase}_operation", error))

        primary = controller_error
        for phase, error in (
            ("controller", controller_error),
            *operation_errors,
            *settlement_errors,
        ):
            if error is None:
                continue
            case.custody["diagnostics"].append(error)
            if primary is None:
                primary = error
            elif error is not primary:
                lockout_support._cleanup_note(
                    primary,
                    f"queued_contender_{phase}_secondary:{type(error).__name__}",
                )
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)

        assert reader_task is not None and reader_task.done()
        assert contender_task is not None and contender_task.done()
        assert result.items

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_candidate_overflow_at_4097_fails_before_support_loading(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        views = importlib.import_module("tuntun_core.adapters.sqlcipher.owner_approval_views")
        original_stage_one = views.load_approval_evidence_data
        original_support = views.load_approval_support_data
        original_selection = views.approval_history_support_selection
        stage_one_started = False
        stage_one_completed = False
        selection_called = False
        support_called = False

        def observed_stage_one(*args: Any, **kwargs: Any) -> Any:
            nonlocal stage_one_started, stage_one_completed
            stage_one_started = True
            result = original_stage_one(*args, **kwargs)
            stage_one_completed = True
            return result

        def observed_selection(*args: Any, **kwargs: Any) -> Any:
            nonlocal selection_called
            selection_called = True
            return original_selection(*args, **kwargs)

        def observed_support(*args: Any, **kwargs: Any) -> Any:
            nonlocal support_called
            support_called = True
            return original_support(*args, **kwargs)

        monkeypatch.setattr(views, "load_approval_evidence_data", observed_stage_one)
        monkeypatch.setattr(views, "approval_history_support_selection", observed_selection)
        monkeypatch.setattr(views, "load_approval_support_data", observed_support)
        draft = await _accepted_stage_action(h, "budget")

        def seed_overflow(tx: Any) -> None:
            baseline_candidates = int(
                tx.exec_driver_sql(
                    "SELECT (SELECT COUNT(*) FROM action_proposals)+"
                    "(SELECT COUNT(*) FROM memory_proposals)"
                ).scalar_one()
            )
            assert 1 <= baseline_candidates < 4097
            persisted_columns = tuple(
                str(row[1])
                for row in tx.exec_driver_sql("PRAGMA table_xinfo(action_proposals)").all()
                if row[1] != "id" and row[6] == 0
            )
            source = dict(
                tx.exec_driver_sql(
                    f"SELECT {','.join(persisted_columns)} FROM action_proposals WHERE id=?",
                    (str(draft.proposal_id),),
                )
                .mappings()
                .one()
            )
            # Bounded-source negative: these copies deliberately have no success evidence.
            columns = ("id", *persisted_columns)
            for _ in range(4097 - baseline_candidates):
                values = tuple(
                    str(uuid4()) if name == "idempotency_key" else source[name]
                    for name in persisted_columns
                )
                tx.exec_driver_sql(
                    f"INSERT INTO action_proposals ({','.join(columns)}) VALUES "
                    f"({','.join('?' for _ in columns)})",
                    (str(uuid4()), *values),
                )
            exact_candidates = int(
                tx.exec_driver_sql(
                    "SELECT (SELECT COUNT(*) FROM action_proposals)+"
                    "(SELECT COUNT(*) FROM memory_proposals)"
                ).scalar_one()
            )
            assert exact_candidates == 4097

        await lockout_support._canonical_sql(case.factory, seed_overflow, commit=True)
        with pytest.raises(ValueError):
            await _reader(h).approvals(h.context, ApprovalFilter(limit=1))
        assert stage_one_started is True
        assert stage_one_completed is False
        assert selection_called is False
        assert support_called is False

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_cumulative_support_overflow_at_4097_uses_actual_signed_producers(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def compose() -> tuple[Any, Any]:
        h = await _accepted_owner_memory_harness(case)
        await _decide_child(h)
        producer = _accepted_producer(h)
        surface = SimpleNamespace(
            factory=h.factory,
            context=h.context,
            clock=h.clock,
            keys=h.keys,
            owner=SimpleNamespace(
                auth=SimpleNamespace(sessions=h.owner.auth.sessions),
            ),
            identity=SimpleNamespace(
                identity_services=SimpleNamespace(
                    consents=h.identity.identity_services.consents,
                ),
            ),
        )
        return surface, producer

    surface, producer = await lockout_support._canonical_await(case.factory, compose())
    require_owner_observation(case.custody)
    assert case.factory._active_owner is None

    def counts(tx: Any) -> tuple[int, int, int]:
        candidates = tx.exec_driver_sql(
            "SELECT (SELECT COUNT(*) FROM action_proposals)+(SELECT COUNT(*) FROM memory_proposals)"
        ).scalar_one()
        evidence_rows = tx.exec_driver_sql(
            "SELECT (SELECT COUNT(*) FROM action_approval_request_evidence)+"
            "(SELECT COUNT(*) FROM action_approval_event_evidence)+"
            "(SELECT COUNT(*) FROM memory_approval_request_evidence)+"
            "(SELECT COUNT(*) FROM memory_approval_event_evidence)"
        ).scalar_one()
        selected_support = tx.exec_driver_sql(
            "SELECT (SELECT COUNT(*) FROM prepared_mutations)+"
            "(SELECT COUNT(*) FROM authentication_grants)"
        ).scalar_one()
        return int(candidates), int(evidence_rows), int(selected_support)

    candidates, evidence_rows, selected_support = await lockout_support._canonical_await(
        case.factory,
        lockout_support._canonical_sql(case.factory, counts),
    )
    require_owner_observation(case.custody)
    assert case.factory._active_owner is None
    assert candidates <= evidence_rows < 4096
    assert selected_support >= 1

    # Every filler is staged through the real local-source and proposal
    # producers, which create its authenticated request envelope. No copied or
    # forged success evidence is used to reach the stage-1 support ceiling.
    remaining = 4096 - evidence_rows
    batch_index = 0
    while remaining:
        batch = min(remaining, 128)
        batch_index += 1

        async def stage_batch(batch_size: int) -> None:
            async with owner_original(case.factory) as uow:
                try:
                    for _ in range(batch_size):
                        await _stage_action_in_uow(
                            surface,
                            uow,
                            "budget",
                            producer=producer,
                        )
                    await uow.commit()
                except BaseException:
                    await uow.rollback()
                    raise
            outcome = uow.transaction_outcome
            assert outcome is not None and outcome.state == "committed"
            assert outcome.exit_complete and uow.terminal_release_complete

        try:
            await lockout_support._canonical_await(case.factory, stage_batch(batch))
        except BaseException as error:
            error.add_note(
                "owner_approval_cumulative_batch_failed:"
                f"index={batch_index}:size={batch}:remaining_before={remaining}"
            )
            raise
        require_owner_observation(case.custody)
        assert case.factory._active_owner is None
        remaining -= batch

    candidates, evidence_rows, selected_support = await lockout_support._canonical_await(
        case.factory,
        lockout_support._canonical_sql(case.factory, counts),
    )
    require_owner_observation(case.custody)
    assert case.factory._active_owner is None
    assert candidates <= 4096
    assert evidence_rows == 4096
    assert selected_support >= 1

    async def direct_support_overflow() -> None:
        views = importlib.import_module("tuntun_core.adapters.sqlcipher.owner_approval_views")
        async with owner_original(case.factory) as uow:
            try:

                def load(tx: Any) -> None:
                    stage_one = views.load_approval_evidence_data(
                        tx,
                        surface.context.principal.household_id,
                        surface.clock.now(),
                    )
                    selection = views.approval_history_support_selection(
                        views.approval_history_snapshot_from_data(stage_one),
                        keys=_history_keys(surface),
                    )
                    assert selection[2] == 4096
                    assert any(selection[3:])
                    with pytest.raises(
                        ValueError,
                        match="owner_approval_snapshot_support_overflow",
                    ):
                        views.load_approval_support_data(tx, selection)

                await uow.run_sync(load)
            finally:
                await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete

    await lockout_support._canonical_await(case.factory, direct_support_overflow())
    require_owner_observation(case.custody)
    assert case.factory._active_owner is None

    async def full_reader_overflow() -> None:
        with pytest.raises(
            ValueError,
            match="owner_approval_snapshot_support_overflow",
        ):
            await _reader(surface).approvals(surface.context, ApprovalFilter(limit=1))

    await lockout_support._canonical_await(case.factory, full_reader_overflow())
    require_owner_observation(case.custody)
    assert case.factory._active_owner is None
