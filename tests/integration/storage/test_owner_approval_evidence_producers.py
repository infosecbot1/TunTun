from __future__ import annotations

import asyncio
import json
import threading
from dataclasses import replace
from datetime import timedelta
from inspect import getcoroutinestate
from types import SimpleNamespace
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy.exc import IntegrityError
from tuntun_contracts.actions import (
    ChildMemoryDecisionEvidence,
    DiagnosticActionDraft,
    IdentityActionDraft,
    MemoryActionDraft,
    ProviderActionDraft,
    TimerCreateActionDraft,
)
from tuntun_contracts.memory import MemoryProposalDraft, ProposalContext
from tuntun_contracts.policy import AssuranceLevel, RiskTier
from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
from tuntun_core.adapters.sqlcipher.identity_repositories import (
    task1_revocation_accounting_repository_facades,
)
from tuntun_core.adapters.sqlcipher.memory_repository import SqlMemoryRepository
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.bootstrap.action_memory import build_sqlcipher_action_memory_runtime
from tuntun_core.bootstrap.container import (
    build_task1_identity_container,
)
from tuntun_core.services.actions.approval_evidence import (
    ApprovalEvidenceCommitments,
    ApprovalRequestKey,
    CommitmentValue,
    SealedApprovalEvidence,
    approval_rule_digest,
)
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.identity.runtime import PrivateCommitmentService
from tuntun_core.services.policy.action_registry import ActionRegistry
from tuntun_core.services.storage_time import utc_storage

from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import (
    owner_cleanup_note,
    owner_original,
    owner_sync_connection,
    require_owner_observation,
    require_owner_originals_released,
)
from tests.identity_support import (
    build_test_budget_guard,
    build_test_task1_accounting_factory,
    task1_test_identity_keys,
)
from tests.integration.actions.test_external_execution import (
    _NOW as _NOW,
)
from tests.integration.actions.test_external_execution import (
    _Clock as _ActionClock,
)
from tests.integration.actions.test_external_execution import (
    _commitment,
    _seed_owner_authority,
)
from tests.integration.actions.test_external_execution import (
    head_sqlcipher_engine as head_sqlcipher_engine,
)
from tests.integration.memory import test_child_memory_proposal_authority as child_support
from tests.integration.memory import test_sql_memory as memory_support
from tests.integration.memory.test_child_memory_proposal_authority import (
    _actual_mapped_draft as _actual_mapped_draft,
)
from tests.integration.memory.test_child_memory_proposal_authority import (
    _actual_provider_output as _actual_provider_output,
)
from tests.integration.memory.test_child_memory_proposal_authority import (
    child_runtime as child_runtime,
)
from tests.integration.memory.test_sql_memory import (
    _approved_memory,
    _Clock,
    _context,
    _draft,
    _proposal_service,
)

pytest_plugins = ("tests.owner_lockout_support",)


@pytest_asyncio.fixture
async def production(head_sqlcipher_engine):
    engine = head_sqlcipher_engine
    household, actor, session = _seed_owner_authority(engine)
    keys = task1_test_identity_keys()
    clock = _ActionClock()
    factory, factory_budget_guard = build_test_task1_accounting_factory(engine, clock, keys)
    try:
        identity = build_task1_identity_container(
            factory,
            clock,
            keys,
            budget_guard=factory_budget_guard,
            action_authorities_installed=True,
        )
        runtime = build_sqlcipher_action_memory_runtime(
            factory,
            clock,
            keys,
            identity_services=identity.identity_services,
            budget_evidence=BudgetEvidenceService(bytes(range(32)), "budget-evidence-v1", clock),
        )
        yield SimpleNamespace(
            engine=engine,
            factory=factory,
            identity=identity,
            runtime=runtime,
            clock=clock,
            household=household,
            actor=actor,
            session=session,
        )
    finally:
        await factory.aclose()


def _signer():
    return ApprovalEvidenceCommitments(
        PrivateCommitmentService(task1_test_identity_keys().action_parameters)
    )


def _context_for(harness, *, actorless=False):
    return ProposalContext(
        household_id=harness.household,
        subject_id=None if actorless else harness.actor,
        actor_subject_id=None if actorless else harness.actor,
        session_id=harness.session,
        turn_id=uuid4(),
    )


def _action(harness, kind, *, nested=None, target=None):
    base = dict(
        proposal_id=uuid4(),
        schema_version="1.0",
        parameters_commitment=_commitment(),
        uncertainty_micros=0,
        expires_at=harness.clock.now() + timedelta(minutes=5),
        idempotency_key=uuid4(),
    )
    target = harness.actor if target is None else target
    if kind in {"memory.approve", "memory.edit_approve", "memory.reject", "memory.expire"}:
        proposal = uuid4()
        return MemoryActionDraft(
            **base,
            action_name=kind,
            resource_type="memory",
            resource_id=proposal,
            subject_id=target,
            proposal_id_ref=proposal,
            expected_version=1,
            decision=None
            if kind == "memory.expire"
            else "reject"
            if kind == "memory.reject"
            else "approve",
            edited_content=_draft().content if kind == "memory.edit_approve" else None,
        )
    if kind == "memory.propose":
        return MemoryActionDraft(
            **base,
            action_name=kind,
            resource_type="memory",
            resource_id=nested.proposal_id,
            subject_id=nested.subject_id,
            memory_proposal=nested,
        )
    if kind == "identity_enrollment":
        enrollment = uuid4()
        return IdentityActionDraft(
            **base,
            action_name="identity.enrollment.cancel",
            resource_type="identity",
            resource_id=enrollment,
            subject_id=target,
            modality=None,
            enrollment_id=enrollment,
        )
    if kind == "budget":
        return ProviderActionDraft(
            **base,
            action_name="budget.change",
            resource_type="budget",
            resource_id=None,
            hard_limit_micros_sgd=100_000,
            expected_budget_version=1,
        )
    if kind == "provider":
        return ProviderActionDraft(
            **base,
            action_name="provider.review",
            resource_type="provider",
            resource_id=None,
            provider="openai",
            expected_provider_version=1,
        )
    return TimerCreateActionDraft(
        **base,
        action_name="timer.create",
        resource_type="timer",
        resource_id=uuid4(),
        duration_seconds=60,
        label="synthetic timer",
    )


async def _attach(harness, draft, context):
    async with harness.factory() as uow:
        receipt = await harness.runtime.local_action_sources.issue_in_uow(
            uow, context, origin="local"
        )
        await uow.commit()
    harness.runtime.action_provenance.attach_local(
        draft, context, source_receipt_id=receipt, origin="local"
    )
    return receipt


async def _sealed(harness, namespace, request_id):
    repo = ApprovalEvidenceRepository(commitments=_signer())
    async with harness.factory() as uow:
        data = await repo.load_request_data_in_uow(
            uow, ApprovalRequestKey(namespace, request_id, 1)
        )
        await uow.rollback()
    assert data is not None
    return data


async def _accepted_action_production(case):
    assert case.phase == "action_evidence"
    assert case.custody["factory"] is case.factory
    assert case.evidence.authentication is case.authentication
    case.authentication.require_uow_factory(case.factory)
    device, session = uuid4(), uuid4()

    def seed(tx):
        now = utc_storage(case.clock.now())
        # Preserve the original action fixture's generation-seven authority.
        tx.exec_driver_sql(
            "UPDATE subjects SET authority_generation=7 WHERE id=? AND household_id=?",
            (str(case.owner_subject_id), str(case.household_id)),
        )
        tx.exec_driver_sql(
            "UPDATE current_owner_authority SET owner_generation=7 "
            "WHERE household_id=? AND subject_id=?",
            (str(case.household_id), str(case.owner_subject_id)),
        )
        assert (
            tx.exec_driver_sql(
                "SELECT authority_generation FROM subjects WHERE id=? AND household_id=?",
                (str(case.owner_subject_id), str(case.household_id)),
            ).scalar_one()
            == 7
        )
        assert (
            tx.exec_driver_sql(
                "SELECT owner_generation FROM current_owner_authority "
                "WHERE household_id=? AND subject_id=?",
                (str(case.household_id), str(case.owner_subject_id)),
            ).scalar_one()
            == 7
        )
        tx.exec_driver_sql(
            "INSERT INTO devices "
            "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
            "signing_key_id,last_sequence,paired_at,revoked_at) "
            "VALUES (?,?,?,?,?,?,0,?,NULL)",
            (
                str(device),
                str(case.household_id),
                "reachy-mini",
                f"fixture-{device}",
                b"p" * 32,
                "reachy-signing-test-v1",
                now,
            ),
        )
        tx.exec_driver_sql(
            "INSERT INTO sessions "
            "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
            "last_activity_at,closed_at) VALUES (?,?,?,?,?,?,?,NULL)",
            (
                str(session),
                str(case.household_id),
                str(device),
                "active",
                str(case.owner_subject_id),
                now,
                now,
            ),
        )

    await lockout_support._canonical_sql(case.factory, seed, commit=True)
    return SimpleNamespace(
        runtime=case.evidence,
        factory=case.factory,
        keys=case.keys,
        clock=case.clock,
        household=case.household_id,
        actor=case.owner_subject_id,
        session=session,
    )


async def _accepted_action_memory_production(case):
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

    household_id, subject_id, device_id, session_id = uuid4(), uuid4(), uuid4(), uuid4()
    initial_time = case.clock.now()
    guard = build_test_budget_guard(case.factory, case.clock, case.keys)
    assert guard._uow_factory is case.factory
    case.factory.register_repository_facades(
        task1_revocation_accounting_repository_facades(case.clock.now, guard)
    )
    assert set(case.factory._repository_facades) - before_facades == {"provider_calls"}
    identity = build_task1_identity_container(
        case.factory,
        case.clock,
        case.keys,
        owner_lockout_authority=case.scope_authority,
        budget_guard=guard,
        action_authorities_installed=True,
    )
    assert identity.uow_factory is case.factory
    assert identity.budget_guard is guard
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
    runtime = build_sqlcipher_action_memory_runtime(
        case.factory,
        case.clock,
        case.keys,
        identity_services=services,
        budget_evidence=BudgetEvidenceService(bytes(range(32)), "budget-evidence-v1", case.clock),
    )
    assert set(case.factory._repository_facades) - before_action_facades == {
        "action_proposals",
        "action_receipts",
        "action_execution_claims",
        "action_results",
    }
    assert runtime.memory_proposals._authentication is services.authentication
    assert runtime.child_memory_consents is services.consents
    assert runtime.action_mutations._scope is services.enrollment_mutations.mutation_scope
    assert case.custody["originals"] == []
    assert not case.factory._registration_closed

    def seed(connection):
        connection.exec_driver_sql(
            "INSERT INTO households (id,display_label_ciphertext,timezone,created_at) "
            "VALUES (?,?,?,?)",
            (
                str(household_id),
                b"encrypted-household",
                "Asia/Singapore",
                utc_storage(initial_time),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO devices "
            "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
            "signing_key_id,last_sequence,paired_at,revoked_at) "
            "VALUES (?,?,?,?,?,?,0,?,NULL)",
            (
                str(device_id),
                str(household_id),
                "reachy-mini",
                f"fixture-{device_id}",
                b"p" * 32,
                "reachy-signing-test-v1",
                utc_storage(initial_time),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO sessions "
            "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
            "last_activity_at,closed_at) VALUES (?,?,?,?,?,?,?,NULL)",
            (
                str(session_id),
                str(household_id),
                str(device_id),
                "active",
                str(subject_id),
                utc_storage(initial_time),
                utc_storage(initial_time),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES (?,?,NULL,0,'owner',?,NULL,?,1,?,1,NULL,?,?,NULL)",
            (
                str(subject_id),
                str(household_id),
                b"encrypted-owner-label-fixture-v1",
                b"[]",
                7,
                utc_storage(initial_time),
                utc_storage(initial_time),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,?,?)",
            (
                str(household_id),
                str(subject_id),
                7,
                utc_storage(initial_time),
            ),
        )

    await lockout_support._canonical_sql(case.factory, seed, commit=True)
    return SimpleNamespace(
        factory=case.factory,
        identity=identity,
        runtime=runtime,
        keys=case.keys,
        clock=case.clock,
        household=household_id,
        actor=subject_id,
        session=session_id,
        initial_time=initial_time,
    )


async def _accepted_action_attach(harness, draft, context):
    async with owner_original(harness.factory) as uow:
        receipt = await harness.runtime.local_action_sources.issue_in_uow(
            uow, context, origin="local"
        )
        await uow.commit()
    outcome = uow.transaction_outcome
    assert outcome is not None and outcome.state == "committed"
    assert outcome.exit_complete and uow.terminal_release_complete
    harness.runtime.action_provenance.attach_local(
        draft, context, source_receipt_id=receipt, origin="local"
    )
    return receipt


async def _accepted_action_sealed(harness, namespace, request_id):
    repo = ApprovalEvidenceRepository(commitments=_signer())
    async with owner_original(harness.factory) as uow:
        data = await repo.load_request_data_in_uow(
            uow, ApprovalRequestKey(namespace, request_id, 1)
        )
        await uow.rollback()
    outcome = uow.transaction_outcome
    assert outcome is not None and outcome.state == "rolled_back"
    assert outcome.exit_complete and uow.terminal_release_complete
    assert data is not None
    return data


def _open(data):
    payload, key_id, mac = data
    return _signer().open_request(
        SealedApprovalEvidence(payload, CommitmentValue("HMAC-SHA-256", key_id, mac))
    )


def _memory(harness, context, operation="create"):
    data = _draft(operation=operation).model_dump(mode="python")
    data.update(
        household_id=harness.household,
        subject_id=harness.actor,
        session_id=context.session_id,
        turn_id=context.turn_id,
        proposal_id=uuid4(),
        expires_at=harness.clock.now() + timedelta(minutes=4),
    )
    return MemoryProposalDraft.model_validate(data)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
@pytest.mark.parametrize(
    "kind", ("memory.approve", "identity_enrollment", "budget", "provider", "sensitive_change")
)
async def test_real_production_five_kinds_capture_selected_rule_and_scope(
    lockout_case: SimpleNamespace, kind, monkeypatch
):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_production(case)
        target = uuid4()
        context = _context_for(production, actorless=kind == "sensitive_change")
        draft = _action(production, kind, target=target)
        selected = ActionRegistry.default().get(draft.action_name)
        calls = []
        original = ActionRegistry.get

        def counted(self, name):
            calls.append(name)
            return original(self, name)

        await _accepted_action_attach(production, draft, context)
        monkeypatch.setattr(ActionRegistry, "get", counted)
        staged = await production.runtime.action_proposals.stage(draft, context)
        assert calls == [draft.action_name]
        value = _open(await _accepted_action_sealed(production, "action", draft.proposal_id))
        assert value.kind == ("memory" if kind.startswith("memory.") else kind)
        assert value.policy_digest == approval_rule_digest(selected)
        assert value.risk == selected.risk.value
        assert value.required_assurance.value == staged.validated.required_assurance
        assert value.actor_subject_id == context.actor_subject_id
        assert value.actor_authority_generation == (None if context.actor_subject_id is None else 7)
        assert value.target_subject_id == (
            target if kind in {"memory.approve", "identity_enrollment"} else None
        )
        assert value.resource_id == draft.resource_id
        assert value.created_at == staged.created_at and value.expires_at == draft.expires_at
        assert value.sensitivity == "unavailable" and value.storage_impact == "unavailable"
        assert value.memory_target_version is None and value.memory_source_sensitivity is None

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("operation", ("create", "replace", "delete"))
async def test_real_underlying_memory_records_exact_facts_and_full_draft(lockout_case, operation):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        context = _context_for(production)
        draft = _memory(production, context, operation)
        if operation != "create":
            await production.runtime.memory_proposals._repository.create(
                _approved_memory(
                    memory_id=draft.target_memory_id,
                    household_id=production.household,
                    subject_id=production.actor,
                )
            )
        result = await production.runtime.memory_proposals.stage(draft, context)
        assert result.status == "pending"
        sealed = await _accepted_action_sealed(production, "memory", draft.proposal_id)
        value = _open(sealed)
        metadata = json.loads(sealed[0])["payload"]
        assert (
            not {"content", "reason", "audience", "draft", "source_receipt_ids"} & metadata.keys()
        )
        assert value.key == ApprovalRequestKey("memory", draft.proposal_id, 1)
        assert value.action == f"memory.{operation}" and value.actor_subject_id == production.actor
        assert (
            value.resource_id == draft.target_memory_id
            and value.target_subject_id == production.actor
        )
        assert value.required_assurance is None and value.policy_digest is None
        assert value.risk == value.storage_impact == "unavailable"
        assert value.sensitivity == "moderate" and value.direct_target_count == 1
        assert value.memory_target_version == draft.expected_version
        assert value.memory_source_sensitivity == draft.sensitivity.value
        assert value.memory_draft_commitment == _signer().commit_memory_draft(draft)

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("operation", ("create", "replace", "delete"))
async def test_retained_memory_metadata_drift_is_rejected(lockout_case, operation):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        context = _context_for(production)
        draft = _memory(production, context, operation)
        if operation != "create":
            await production.runtime.memory_proposals._repository.create(
                _approved_memory(
                    memory_id=draft.target_memory_id,
                    household_id=production.household,
                    subject_id=production.actor,
                )
            )
        await production.runtime.memory_proposals.stage(draft, context)
        repository = ApprovalEvidenceRepository(commitments=_signer())
        async with owner_original(production.factory) as uow:
            try:
                if operation == "create":
                    await uow.run_sync(
                        lambda tx: (
                            tx.exec_driver_sql(
                                "UPDATE memory_proposals SET sensitivity='household' "
                                "WHERE proposal_id=?",
                                (str(draft.proposal_id),),
                            ).rowcount
                        )
                    )
                else:
                    await uow.run_sync(
                        lambda tx: (
                            tx.exec_driver_sql(
                                "UPDATE memory_proposals SET expected_memory_version=? "
                                "WHERE proposal_id=?",
                                (draft.expected_version + 1, str(draft.proposal_id)),
                            ).rowcount
                        )
                    )
                with pytest.raises(ValueError):
                    await repository.require_existing_request_in_uow(
                        uow,
                        key=ApprovalRequestKey("memory", draft.proposal_id, 1),
                        household_id=production.household,
                    )
            finally:
                await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
@pytest.mark.parametrize(
    "action", ("memory.approve", "memory.edit_approve", "memory.reject", "memory.expire")
)
async def test_actual_reference_actions_capture_exact_original_key(
    lockout_case: SimpleNamespace, action
):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_production(case)
        context = _context_for(production)
        draft = _action(production, action)
        await _accepted_action_attach(production, draft, context)
        await production.runtime.action_proposals.stage(draft, context)
        value = _open(await _accepted_action_sealed(production, "action", draft.proposal_id))
        assert value.memory_request == ApprovalRequestKey("memory", draft.proposal_id_ref, 1)
        assert value.memory_link_kind == "reference" and value.memory_draft_commitment is None

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_intended_stage_and_independent_underlying_writer_agree(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        context = _context_for(production)
        nested = _memory(production, context)
        action = _action(production, "memory.propose", nested=nested)
        await _accepted_action_attach(production, action, context)
        await production.runtime.action_proposals.stage(action, context)
        intention = _open(await _accepted_action_sealed(production, "action", action.proposal_id))
        assert intention.memory_link_kind == "intended_stage"
        assert intention.memory_request == ApprovalRequestKey("memory", nested.proposal_id, 1)

        def require_no_memory_proposal(tx):
            assert tx.exec_driver_sql("SELECT COUNT(*) FROM memory_proposals").scalar_one() == 0

        await lockout_support._canonical_sql(production.factory, require_no_memory_proposal)
        await production.runtime.memory_proposals.stage(nested, context)
        underlying = _open(await _accepted_action_sealed(production, "memory", nested.proposal_id))
        assert intention.memory_draft_commitment == underlying.memory_draft_commitment
        for update in (
            {"reason": "different"},
            {"expires_at": nested.expires_at + timedelta(seconds=1)},
            {"session_id": uuid4()},
            {"subject_id": uuid4()},
        ):
            changed = MemoryProposalDraft.model_validate(nested.model_dump(mode="python") | update)
            assert _signer().commit_memory_draft(changed) != underlying.memory_draft_commitment

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_production_composition_shares_exact_signer_repository_and_factory(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = production.runtime.action_proposals
        memory = production.runtime.memory_proposals
        assert type(action._approval_evidence) is ApprovalEvidenceRepository
        assert action._approval_evidence is memory._approval_evidence
        assert action._approval_commitments is memory._approval_commitments
        assert action._approval_evidence._commitments is action._approval_commitments
        assert action._uow_factory is memory._uow_factory is production.factory
        assert (
            action._approval_commitments._commitments
            is production.runtime.action_parameter_commitments
        )
        context = _context_for(production)
        assert (
            action._approval_commitments.commit_memory_draft(_memory(production, context)).key_id
            == task1_test_identity_keys().action_parameters.key_id
        )

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
async def test_retry_preserves_signed_bytes_and_original_time(lockout_case, namespace, monkeypatch):
    case = lockout_case

    with monkeypatch.context() as patch:

        async def exercise():
            production = await _accepted_action_memory_production(case)
            context = _context_for(production)
            draft = (
                _action(production, "budget")
                if namespace == "action"
                else _memory(production, context)
            )
            service = (
                production.runtime.action_proposals
                if namespace == "action"
                else production.runtime.memory_proposals
            )
            if namespace == "action":
                await _accepted_action_attach(production, draft, context)
            await service.stage(draft, context)
            original_bytes = await _accepted_action_sealed(production, namespace, draft.proposal_id)
            production.clock.advance(timedelta(seconds=1))
            if namespace == "action":
                original_get = ActionRegistry.get

                def changed_risk(self, name):
                    rule = original_get(self, name)
                    return replace(rule, risk=RiskTier.LOW) if rule is not None else None

                patch.setattr(ActionRegistry, "get", changed_risk)
            await service.stage(draft, context)
            assert (
                await _accepted_action_sealed(production, namespace, draft.proposal_id)
                == original_bytes
            )
            assert _open(original_bytes).created_at == production.initial_time

        await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize(
    "state", ("legacy", "zero_with_evidence", "one_without_evidence", "bad_mac", "source_mismatch")
)
async def test_retry_marker_integrity_and_legacy_no_backfill(lockout_case, namespace, state):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        context = _context_for(production)
        draft = (
            _action(production, "budget") if namespace == "action" else _memory(production, context)
        )
        service = (
            production.runtime.action_proposals
            if namespace == "action"
            else production.runtime.memory_proposals
        )
        if namespace == "action":
            await _accepted_action_attach(production, draft, context)
        await service.stage(draft, context)
        table = f"{namespace}_approval_request_evidence"

        def corrupt(tx):
            if state in {"legacy", "one_without_evidence"}:
                tx.exec_driver_sql(f"DELETE FROM {table}")
            if state in {"legacy", "zero_with_evidence"}:
                tx.exec_driver_sql(f"UPDATE {namespace}_proposals SET approval_evidence_format=0")
            if state == "bad_mac":
                tx.exec_driver_sql(f"DROP TRIGGER {table}_no_update")
                tx.exec_driver_sql(f"UPDATE {table} SET mac=?", ("A" * 43 + "=",))
            if state == "source_mismatch":
                tx.exec_driver_sql(
                    f"UPDATE {namespace}_proposals SET created_at=?",
                    ("2026-09-04T11:59:59.000000Z",),
                )

        await lockout_support._canonical_sql(production.factory, corrupt, commit=True)
        if state == "legacy":
            await service.stage(draft, context)

            def require_no_backfill(tx):
                assert tx.exec_driver_sql(f"SELECT COUNT(*) FROM {table}").scalar_one() == 0
                assert (
                    tx.exec_driver_sql(
                        f"SELECT approval_evidence_format FROM {namespace}_proposals"
                    ).scalar_one()
                    == 0
                )

            await lockout_support._canonical_sql(production.factory, require_no_backfill)
        else:
            with pytest.raises((ValueError, PermissionError)):
                await service.stage(draft, context)

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("failure", ("evidence_insert", "marker_update", "caller_rollback"))
async def test_actual_staging_failure_rolls_back_entire_request(lockout_case, namespace, failure):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        context = _context_for(production)
        draft = (
            _action(production, "budget") if namespace == "action" else _memory(production, context)
        )
        service = (
            production.runtime.action_proposals
            if namespace == "action"
            else production.runtime.memory_proposals
        )
        if namespace == "action":
            await _accepted_action_attach(production, draft, context)

        def install_failure(tx):
            audit_before = tx.exec_driver_sql("SELECT COUNT(*) FROM audit_receipts").scalar_one()
            if failure != "caller_rollback":
                table = (
                    f"{namespace}_approval_request_evidence"
                    if failure == "evidence_insert"
                    else f"{namespace}_proposals"
                )
                operation = (
                    "INSERT"
                    if failure == "evidence_insert"
                    else "UPDATE OF approval_evidence_format"
                )
                tx.exec_driver_sql(
                    f"CREATE TRIGGER poison BEFORE {operation} ON {table} "
                    "BEGIN SELECT RAISE(ABORT,'poison evidence'); END"
                )
            return audit_before

        audit_before = await lockout_support._canonical_sql(
            production.factory, install_failure, commit=True
        )
        if failure == "caller_rollback":
            async with owner_original(production.factory) as uow:
                await service.stage_in_uow(uow, draft, context)
                await uow.rollback()
        else:
            with pytest.raises(IntegrityError, match="poison evidence"):
                await service.stage(draft, context)

        def require_rolled_back(tx):
            for table in (f"{namespace}_proposals", f"{namespace}_approval_request_evidence"):
                assert tx.exec_driver_sql(f"SELECT COUNT(*) FROM {table}").scalar_one() == 0
            assert (
                tx.exec_driver_sql("SELECT COUNT(*) FROM audit_receipts").scalar_one()
                == audit_before
            )

        await lockout_support._canonical_sql(production.factory, require_rolled_back)

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_expired_memory_return_inserts_neither_source_nor_evidence(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        context = _context_for(production)
        draft = _memory(production, context)
        production.clock.advance(draft.expires_at - production.clock.now())
        assert production.clock.now() == draft.expires_at
        result = await production.runtime.memory_proposals.stage(draft, context)
        assert result.status == "expired"

        def require_no_proposal(tx):
            for table in ("memory_proposals", "memory_approval_request_evidence"):
                assert tx.exec_driver_sql(f"SELECT COUNT(*) FROM {table}").scalar_one() == 0

        await lockout_support._canonical_sql(production.factory, require_no_proposal)

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
async def test_actual_action_staging_preserves_sql_authority_generation_above_jcs_count_range(
    lockout_case: SimpleNamespace,
):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_production(case)
        generation = 2**53

        def update_generation(tx):
            tx.exec_driver_sql(
                "UPDATE subjects SET authority_generation=? WHERE id=?",
                (generation, str(production.actor)),
            )

        await lockout_support._canonical_sql(production.factory, update_generation, commit=True)
        context = _context_for(production)
        draft = _action(production, "budget")
        await _accepted_action_attach(production, draft, context)
        staged = await production.runtime.action_proposals.stage(draft, context)
        assert staged.subject_authority_generation == generation
        sealed = await _accepted_action_sealed(production, "action", draft.proposal_id)
        evidence = _open(sealed)
        assert evidence.actor_authority_generation == generation
        assert json.loads(sealed[0])["payload"]["actor_authority_generation"] == str(generation)
        await production.runtime.action_proposals.stage(draft, context)
        assert await _accepted_action_sealed(production, "action", draft.proposal_id) == sealed

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
async def test_cancellation_after_actual_evidence_write_rolls_back_request(lockout_case, namespace):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        context = _context_for(production)
        draft = (
            _action(production, "budget") if namespace == "action" else _memory(production, context)
        )
        service = (
            production.runtime.action_proposals
            if namespace == "action"
            else production.runtime.memory_proposals
        )
        if namespace == "action":
            await _accepted_action_attach(production, draft, context)
        entered = asyncio.Event()
        release = threading.Event()
        loop = asyncio.get_running_loop()
        original = ApprovalEvidenceRepository.put_request_in_tx
        callback_errors = []

        def pause_after_write(self, tx, value):
            try:
                original(self, tx, value)
                loop.call_soon_threadsafe(entered.set)
                if not release.wait(5):
                    raise TimeoutError("evidence cancellation gate timed out")
            except BaseException as error:
                callback_errors.append(error)
                raise

        # Independent patch: never enrolled in the shared fixture's later undo.
        patch = pytest.MonkeyPatch()
        task = None
        stage_coroutine = None
        creation_attempted = False
        primary = None
        try:
            patch.setattr(ApprovalEvidenceRepository, "put_request_in_tx", pause_after_write)
            stage_coroutine = service.stage(draft, context)
            creation_attempted = True
            task = lockout_support._tracked_worker(production.factory, stage_coroutine)
            await asyncio.wait_for(entered.wait(), 5)
            task.cancel()
            release.set()
            with pytest.raises(asyncio.CancelledError):
                await task
            if callback_errors:
                raise callback_errors[0]
        except BaseException as error:
            primary = error
            raise
        finally:
            release.set()
            try:
                if creation_attempted and task is None:
                    raise RuntimeError("approval_evidence_child_creation_ownership_unresolved")
                if task is not None:
                    await lockout_support._settle_worker(production.factory, task, release, primary)
                    if not task.done():
                        raise RuntimeError("approval_evidence_cancellation_child_unresolved")
                    require_owner_originals_released(case.custody, worker=task)
                    if not task.cancelled():
                        child_error = task.exception()
                        if child_error is not None and child_error is not primary:
                            case.custody["diagnostics"].append(child_error)
                            if primary is not None:
                                owner_cleanup_note(
                                    primary,
                                    "approval_evidence_child_secondary:"
                                    f"{type(child_error).__name__}",
                                )
                patch.undo()
            except BaseException as cleanup:
                retained = RuntimeError("approval_evidence_cancellation_cleanup_retained")
                retained.__dict__["test_retention"] = SimpleNamespace(
                    patch=patch,
                    worker=task,
                    stage_coroutine=stage_coroutine,
                    coroutine_state=(
                        None if stage_coroutine is None else getcoroutinestate(stage_coroutine)
                    ),
                    callback_errors=callback_errors,
                    cleanup=cleanup,
                )
                case.custody["errors"].append(retained)
                if primary is None:
                    raise retained from cleanup
                owner_cleanup_note(
                    primary,
                    f"approval_evidence_cancellation_cleanup_secondary:{type(cleanup).__name__}",
                )
            finally:
                for callback_error in callback_errors:
                    case.custody["diagnostics"].append(callback_error)
                    if primary is not None and callback_error is not primary:
                        owner_cleanup_note(
                            primary,
                            f"approval_evidence_callback_secondary:{type(callback_error).__name__}",
                        )

        async with owner_original(production.factory) as uow:
            for table in (f"{namespace}_proposals", f"{namespace}_approval_request_evidence"):
                assert (
                    await uow.run_sync(
                        lambda tx, table=table: tx.exec_driver_sql(
                            f"SELECT COUNT(*) FROM {table}"
                        ).scalar_one()
                    )
                    == 0
                )
            await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
async def test_async_existing_request_authenticates_after_primitive_worker_transfer(
    lockout_case: SimpleNamespace, monkeypatch
):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_production(case)
        context = _context_for(production)
        draft = _action(production, "budget")
        await _accepted_action_attach(production, draft, context)
        await production.runtime.action_proposals.stage(draft, context)
        calls = []
        original = ApprovalEvidenceCommitments.open_request

        def observed(self, value):
            calls.append(threading.get_ident())
            return original(self, value)

        monkeypatch.setattr(ApprovalEvidenceCommitments, "open_request", observed)
        async with owner_original(production.factory) as uow:
            runs = []
            run_sync = uow.run_sync

            async def transfer(operation):
                data = await run_sync(operation)
                assert type(data) is tuple and type(data[0]) is dict
                assert all(
                    type(value) in (str, int, bytes, type(None)) for value in data[0].values()
                )
                assert type(data[1]) is tuple
                runs.append(data)
                return data

            monkeypatch.setattr(uow, "run_sync", transfer)
            repository = production.runtime.action_proposals._approval_evidence
            result = await repository.require_existing_request_in_uow(
                uow,
                key=ApprovalRequestKey("action", draft.proposal_id, 1),
                household_id=production.household,
            )
            assert result.key.request_id == draft.proposal_id
            assert len(runs) == 1 and calls == [threading.get_ident()]
            await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete

    await lockout_support._canonical_await(case.factory, exercise())


async def _accepted_child_production(case, profile_class):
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

    child_clock = child_support._Clock()
    guard = build_test_budget_guard(case.factory, child_clock, case.keys)
    assert guard._uow_factory is case.factory
    case.factory.register_repository_facades(
        task1_revocation_accounting_repository_facades(child_clock.now, guard)
    )
    assert set(case.factory._repository_facades) - before_facades == {"provider_calls"}
    identity = build_task1_identity_container(
        case.factory,
        child_clock,
        case.keys,
        owner_lockout_authority=case.scope_authority,
        budget_guard=guard,
        action_authorities_installed=True,
    )
    assert identity.uow_factory is case.factory
    assert identity.budget_guard is guard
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
    runtime = build_sqlcipher_action_memory_runtime(
        case.factory,
        child_clock,
        case.keys,
        identity_services=services,
        budget_evidence=BudgetEvidenceService(bytes(range(32)), "budget-evidence-v1", child_clock),
    )
    assert set(case.factory._repository_facades) - before_action_facades == {
        "action_proposals",
        "action_receipts",
        "action_execution_claims",
        "action_results",
    }
    assert runtime.memory_proposals._authentication is services.authentication
    assert runtime.child_memory_consents is services.consents
    assert runtime.action_mutations._scope is services.enrollment_mutations.mutation_scope
    assert case.custody["originals"] == []
    assert not case.factory._registration_closed

    household_id, guardian_id, child_id = uuid4(), uuid4(), uuid4()
    current_consent_id, session_id, turn_id = uuid4(), uuid4(), uuid4()
    expires_at = child_support._NOW + timedelta(days=365)
    signer = child_support.HmacReceiptSigner(
        case.keys.receipt.root_key, key_id=case.keys.receipt.key_id
    )
    commitment_key_id, receipt_hmac = signer.sign_fields(
        "subject_consent_receipt",
        child_support._subject_consent_receipt_fields(
            household_id=household_id,
            subject_id=child_id,
            purpose=child_support.ConsentPurpose.CHILD_DURABLE_MEMORY,
            actor_id=guardian_id,
            guardian_id=guardian_id,
            guardian_generation=1,
            granted=True,
            policy_version="phase1-v1",
            disclosure_version="phase1-disclosure-v1",
            created_at=child_support._NOW,
            expires_at=expires_at,
        ),
    )

    def seed(connection):
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (str(household_id), b"household", "Asia/Singapore", utc_storage(child_support._NOW)),
        )
        for subject_id, seeded_profile_class, parent_id, parent_generation in (
            (guardian_id, "adult", None, 0),
            (child_id, profile_class, guardian_id, 1),
        ):
            connection.exec_driver_sql(
                "INSERT INTO subjects "
                "(id,household_id,guardian_id,guardian_generation,profile_class,"
                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
                "active,authority_generation,version,next_reenrollment_reminder_at,"
                "created_at,updated_at,revoked_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(subject_id),
                    str(household_id),
                    None if parent_id is None else str(parent_id),
                    parent_generation,
                    seeded_profile_class,
                    b"p" * 28,
                    None,
                    b"[]",
                    1,
                    1,
                    1,
                    None,
                    utc_storage(child_support._NOW),
                    utc_storage(child_support._NOW),
                    None,
                ),
            )
        connection.exec_driver_sql(
            "INSERT INTO consent_receipts "
            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
            "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
            "created_at,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(current_consent_id),
                str(household_id),
                str(child_id),
                str(guardian_id),
                str(guardian_id),
                1,
                child_support.ConsentPurpose.CHILD_DURABLE_MEMORY.value,
                1,
                "phase1-v1",
                "phase1-disclosure-v1",
                commitment_key_id,
                receipt_hmac,
                utc_storage(child_support._NOW),
                utc_storage(expires_at),
            ),
        )
        connection.exec_driver_sql(
            "UPDATE subjects SET current_consent_receipt_ids=? WHERE id=?",
            (f'["{current_consent_id}"]'.encode("ascii"), str(child_id)),
        )

    await lockout_support._canonical_sql(case.factory, seed, commit=True)
    return SimpleNamespace(
        factory=case.factory,
        runtime=runtime,
        household_id=household_id,
        guardian_id=guardian_id,
        child_id=child_id,
        current_consent_id=current_consent_id,
        session_id=session_id,
        turn_id=turn_id,
        clock=child_clock,
        consents=services.consents,
        keys=case.keys,
        custody=case.custody,
    )


def _accepted_child_store_receipt(custody, receipt):
    # A signed historical orphan is intentional; this is not provider dispatch.
    primary = None
    diagnostic_start = len(custody["diagnostics"])

    def retain_cleanup(error):
        nonlocal primary
        if not any(error is existing for existing in custody["errors"]):
            custody["errors"].append(error)
        if not any(error is existing for existing in custody["diagnostics"]):
            custody["diagnostics"].append(error)
        if primary is None:
            primary = error
        elif error is not primary:
            owner_cleanup_note(primary, f"child_receipt_cleanup_secondary:{type(error).__name__}")

    try:
        with owner_sync_connection(custody) as connection:
            try:
                assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
                connection.commit()
                # finally is already active before OFF is attempted.
                connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
                connection.commit()
                assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 0
                connection.commit()
                connection.exec_driver_sql("BEGIN IMMEDIATE")
                connection.exec_driver_sql(
                    "INSERT INTO provider_response_receipts "
                    "(id,request_id,attempt_id,authorization_id,household_id,subject_id,session_id,"
                    "turn_id,provider,model,output_schema_version,response_hmac_key_id,"
                    "response_hmac_b64,receipt_hmac_key_id,receipt_hmac_b64,produced_at) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        str(receipt.receipt_id),
                        str(receipt.request_id),
                        str(receipt.attempt_id),
                        str(receipt.authorization_id),
                        str(receipt.household_id),
                        str(receipt.subject_id),
                        str(receipt.session_id),
                        str(receipt.turn_id),
                        receipt.provider,
                        receipt.model,
                        receipt.output_schema_version,
                        receipt.response_commitment.key_id,
                        receipt.response_commitment.value_b64,
                        receipt.receipt_hmac_key_id,
                        receipt.receipt_hmac_b64,
                        utc_storage(receipt.produced_at),
                    ),
                )
                connection.commit()
            except BaseException as error:
                primary = error
            finally:
                try:
                    connection.rollback()
                except BaseException as error:
                    retain_cleanup(error)
                # Attempt ON even if rollback failed. Any failure remains sticky.
                try:
                    connection.exec_driver_sql("PRAGMA foreign_keys=ON")
                    connection.commit()
                    assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
                    connection.commit()
                except BaseException as error:
                    retain_cleanup(error)
            if primary is not None:
                raise primary.with_traceback(primary.__traceback__)
    except BaseException as error:
        if primary is None:
            # Context entry/exit failure, including release failure.
            retain_cleanup(error)
        elif error is not primary:
            retain_cleanup(error)
    finally:
        # owner_sync_connection retains close errors in diagnostics even when
        # terminal observation subsequently succeeds. Make these sticky too.
        for error in tuple(custody["diagnostics"][diagnostic_start:]):
            retain_cleanup(error)
        try:
            require_owner_observation(custody)
        except BaseException as error:
            retain_cleanup(error)
    if primary is not None:
        raise primary.with_traceback(primary.__traceback__)


def _accepted_child_provider_output(harness):
    keys = harness.keys
    route = child_support.RouteAuthorization(
        authorization_id=uuid4(),
        request_id=uuid4(),
        attempt_id=uuid4(),
        purpose="cloud_reasoning",
        household_id=harness.household_id,
        subject_id=harness.child_id,
        session_id=harness.session_id,
        turn_id=harness.turn_id,
        provider="openai",
        model="gpt-5.6-sol",
        request_commitment=child_support.commit_private(
            keys.action_parameters.root_key,
            keys.action_parameters.key_id,
            "test.request",
            b"request",
        ),
        max_input_bytes=32_000,
        max_input_units=8_000,
        privacy_receipt_id=uuid4(),
        consent_receipt_ids=(harness.current_consent_id,),
        budget_reservation_id=uuid4(),
        maximum_sensitivity=child_support.Sensitivity.PERSONAL,
        expires_at=child_support._NOW + timedelta(minutes=5),
    )
    turn = child_support.AssistantTurn.model_validate(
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
                    "confidence_micros": 900_000,
                    "reason": "asked",
                },
            ),
            "action_proposals": (),
            "uncertainty_micros": 100_000,
        }
    )
    response_commitment = child_support.commit_private(
        keys.receipt.root_key,
        keys.receipt.key_id,
        "provider.response.assistant-turn.v1",
        child_support.canonical_bytes(turn),
    )
    receipt = harness.runtime.provider_response_receipts._build_receipt(  # type: ignore[attr-defined]
        route,
        response_commitment,
        child_support._NOW,
    )
    # Provider-call persistence is outside this test's memory boundary. Seed a real,
    # production-signed receipt while deliberately omitting the unrelated call graph.
    _accepted_child_store_receipt(harness.custody, receipt)
    return (
        child_support.ValidatedAssistantOutput(
            turn=turn,
            route=route,
            response_receipt=child_support.VerifiedProviderResponseReceipt(receipt),
        ),
        child_support.OutputContext(
            household_id=harness.household_id,
            subject_id=harness.child_id,
            session_id=harness.session_id,
            turn_id=harness.turn_id,
        ),
    )


async def _accepted_child_mapped_draft(
    harness,
    output: child_support.ValidatedAssistantOutput,
    context: child_support.OutputContext,
) -> tuple[MemoryProposalDraft, ProposalContext]:
    async with owner_original(harness.factory) as uow:
        verified = await harness.runtime.provider_response_receipts.require_exact_turn_in_uow(
            uow,
            output.response_receipt.receipt_id,
            output.route,
            output.turn,
        )
        mapper = await harness.runtime.proposal_stager._mapper_factory.create(  # type: ignore[attr-defined]
            uow,
            verified,
            output,
            context,
        )
        draft = mapper.map_memory(
            output.turn.memory_proposals[0],
            context.household_id,
            context.subject_id,
            context.session_id,
            context.turn_id,
            index=0,
        )
        await uow.rollback()
    return draft, ProposalContext(
        household_id=context.household_id,
        subject_id=context.subject_id,
        actor_subject_id=context.subject_id,
        session_id=context.session_id,
        turn_id=context.turn_id,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("profile_class", ("k2", "n1"))
async def test_actual_child_authority_insert_rolls_back_with_failed_evidence(
    lockout_case, profile_class
):
    case = lockout_case

    async def prepare():
        return await _accepted_child_production(case, profile_class)

    child_runtime = await lockout_support._canonical_await(case.factory, prepare())
    require_owner_observation(case.custody)
    output, output_context = _accepted_child_provider_output(child_runtime)
    require_owner_observation(case.custody)

    async def exercise():
        draft, context = await _accepted_child_mapped_draft(child_runtime, output, output_context)

        def poison(tx):
            tx.exec_driver_sql(
                "CREATE TRIGGER poison BEFORE INSERT ON memory_approval_request_evidence "
                "BEGIN SELECT RAISE(ABORT,'poison child evidence'); END"
            )

        await lockout_support._canonical_sql(case.factory, poison, commit=True)
        with pytest.raises(IntegrityError, match="poison child evidence"):
            await child_runtime.runtime.memory_proposals.stage(draft, context)
        async with owner_original(child_runtime.factory) as uow:
            for table in (
                "memory_proposals",
                "memory_proposal_child_authorities",
                "memory_approval_request_evidence",
            ):
                assert (
                    await uow.run_sync(
                        lambda tx, table=table: tx.exec_driver_sql(
                            f"SELECT COUNT(*) FROM {table}"
                        ).scalar_one()
                    )
                    == 0
                )
            await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
async def test_actual_child_decision_shape_retains_existing_passkey_floor(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_production(case)
        context = _context_for(production)
        draft = _action(production, "memory.approve")
        evidence = ChildMemoryDecisionEvidence(
            original_kind="preference",
            subject_authority_generation=1,
            guardian_id=production.actor,
            guardian_generation=1,
            child_consent_receipt_id=uuid4(),
            proposal_authority_commitment=_commitment(),
            result_memory_id=uuid4(),
            target_valid_until=None,
        )
        draft = MemoryActionDraft.model_validate(
            draft.model_dump(mode="python") | {"child_decision_evidence": evidence}
        )
        await _accepted_action_attach(production, draft, context)
        await production.runtime.action_proposals.stage(draft, context)
        value = _open(await _accepted_action_sealed(production, "action", draft.proposal_id))
        assert value.required_assurance is AssuranceLevel.PASSKEY_VERIFIED
        assert value.policy_digest == approval_rule_digest(
            ActionRegistry.default().get("memory.approve")
        )
        # This checks the existing typed-draft floor, not current guardian decision authority.

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
async def test_repository_rejects_subclassed_request_keys_before_lookup(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_production(case)

        class DerivedKey(ApprovalRequestKey):
            pass

        repository = ApprovalEvidenceRepository(commitments=_signer())
        async with owner_original(production.factory) as uow:
            with pytest.raises((TypeError, ValueError)):
                await repository.load_request_data_in_uow(uow, DerivedKey("action", uuid4(), 1))
            await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
async def test_intended_memory_scope_mismatch_rolls_back_action_source(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_production(case)
        context = _context_for(production)
        nested = _memory(production, context)
        nested = MemoryProposalDraft.model_validate(
            nested.model_dump(mode="python") | {"household_id": uuid4()}
        )
        draft = _action(production, "memory.propose", nested=nested)
        await _accepted_action_attach(production, draft, context)
        with pytest.raises(ValueError, match="memory intention scope mismatch"):
            await production.runtime.action_proposals.stage(draft, context)

        def assert_rolled_back(tx):
            assert tx.exec_driver_sql("SELECT COUNT(*) FROM action_proposals").scalar_one() == 0
            assert (
                tx.exec_driver_sql(
                    "SELECT COUNT(*) FROM action_approval_request_evidence"
                ).scalar_one()
                == 0
            )

        await lockout_support._canonical_sql(production.factory, assert_rolled_back)

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
@pytest.mark.parametrize("change", ("reference", "version", "generation"))
async def test_actual_action_retry_retains_original_link_and_actor_generation(lockout_case, change):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_production(case)
        context = _context_for(production)
        draft = _action(production, "memory.approve")
        receipt = await _accepted_action_attach(production, draft, context)
        await production.runtime.action_proposals.stage(draft, context)
        original = await _accepted_action_sealed(production, "action", draft.proposal_id)
        data = draft.model_dump(mode="python")
        if change == "reference":
            reference = uuid4()
            data.update(proposal_id_ref=reference, resource_id=reference)
        elif change == "version":
            data["expected_version"] = 2
        else:

            def advance_generation(tx):
                tx.exec_driver_sql(
                    "UPDATE subjects SET authority_generation=authority_generation+1 WHERE id=?",
                    (str(production.actor),),
                )

            await lockout_support._canonical_sql(
                production.factory, advance_generation, commit=True
            )
        changed = MemoryActionDraft.model_validate(data)
        production.runtime.action_provenance.attach_local(
            changed, context, source_receipt_id=receipt, origin="local"
        )
        with pytest.raises((PermissionError, ValueError, IntegrityError)):
            await production.runtime.action_proposals.stage(changed, context)
        assert await _accepted_action_sealed(production, "action", draft.proposal_id) == original

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
async def test_identical_repository_retry_and_conflicting_signed_value(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_production(case)
        context = _context_for(production)
        draft = _action(production, "budget")
        await _accepted_action_attach(production, draft, context)
        await production.runtime.action_proposals.stage(draft, context)
        original = await _accepted_action_sealed(production, "action", draft.proposal_id)
        value = _open(original)
        repo = ApprovalEvidenceRepository(commitments=_signer())
        async with owner_original(production.factory) as uow:
            await repo.put_request_in_uow(uow, value)
            with pytest.raises(ValueError, match="invalid approval request storage"):
                await repo.put_request_in_uow(uow, replace(value, sensitivity="high"))
            await uow.rollback()
        assert await _accepted_action_sealed(production, "action", draft.proposal_id) == original

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["action_evidence"], indirect=True)
async def test_actual_action_stage_persists_request_evidence(lockout_case):
    case = lockout_case

    async def exercise():
        harness = await _accepted_action_production(case)
        resource_id = uuid4()
        idempotency_key = uuid4()
        turn_id = uuid4()
        context = ProposalContext(
            household_id=harness.household,
            subject_id=harness.actor,
            actor_subject_id=harness.actor,
            session_id=harness.session,
            turn_id=turn_id,
        )
        draft = DiagnosticActionDraft(
            proposal_id=uuid4(),
            schema_version="1.0",
            action_name="reachy.gesture_test",
            resource_type="reachy",
            resource_id=resource_id,
            parameters_commitment=_commitment(),
            uncertainty_micros=0,
            expires_at=harness.clock.now() + timedelta(minutes=5),
            idempotency_key=idempotency_key,
            registered_asset_id="fixture-wave-v1",
        )
        await _accepted_action_attach(harness, draft, context)
        staged = await harness.runtime.action_proposals.stage(draft, context)
        async with owner_original(harness.factory) as uow:
            result = await uow.run_sync(
                lambda tx: tuple(
                    tx.exec_driver_sql(
                        "SELECT approval_evidence_format FROM action_proposals WHERE id=?",
                        (str(staged.proposal_id),),
                    ).one()
                )
            )
            assert result == (1,)
            count = await uow.run_sync(
                lambda tx: tx.exec_driver_sql(
                    "SELECT COUNT(*) FROM action_approval_request_evidence WHERE request_id=?",
                    (str(staged.proposal_id),),
                ).scalar_one()
            )
            assert count == 1
            await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_actual_memory_stage_persists_request_in_same_uow(lockout_case):
    case = lockout_case
    memory_clock = _Clock()
    repository = SqlMemoryRepository(case.factory, memory_clock)
    service = _proposal_service(case.factory, repository, memory_clock)

    profile_crypto = ProfileCrypto(case.keys.profile.root_key, key_id=case.keys.profile.key_id)
    sealed_labels = {
        subject_id: profile_crypto.seal_display_label(
            memory_support.HOUSEHOLD_ID,
            subject_id,
            1,
            "memory-test-subject-label",
        )
        for subject_id in (memory_support.SUBJECT_ID, memory_support.OTHER_SUBJECT_ID)
    }

    def seed(connection):
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (
                str(memory_support.HOUSEHOLD_ID),
                b"memory-test-household-label",
                "Asia/Singapore",
                utc_storage(memory_support.NOW),
            ),
        )
        for subject_id in (memory_support.SUBJECT_ID, memory_support.OTHER_SUBJECT_ID):
            connection.exec_driver_sql(
                "INSERT INTO subjects "
                "(id,household_id,guardian_id,guardian_generation,profile_class,"
                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
                "active,authority_generation,version,next_reenrollment_reminder_at,"
                "created_at,updated_at,revoked_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(subject_id),
                    str(memory_support.HOUSEHOLD_ID),
                    None,
                    0,
                    "adult",
                    sealed_labels[subject_id],
                    None,
                    b"[]",
                    1,
                    1,
                    1,
                    None,
                    utc_storage(memory_support.NOW),
                    utc_storage(memory_support.NOW),
                    None,
                ),
            )

    async def exercise():
        await lockout_support._canonical_sql(case.factory, seed, commit=True)
        async with owner_original(case.factory) as uow:
            draft = _draft()
            await service.stage_in_uow(uow, draft, _context())
            result = await uow.run_sync(
                lambda tx: tuple(
                    tx.exec_driver_sql(
                        "SELECT approval_evidence_format FROM memory_proposals WHERE proposal_id=?",
                        (str(draft.proposal_id),),
                    ).one()
                )
            )
            assert result == (1,)
            count = await uow.run_sync(
                lambda tx: tx.exec_driver_sql(
                    "SELECT COUNT(*) FROM memory_approval_request_evidence WHERE request_id=?",
                    (str(draft.proposal_id),),
                ).scalar_one()
            )
            assert count == 1
            await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
