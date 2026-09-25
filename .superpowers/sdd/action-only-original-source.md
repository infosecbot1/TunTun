# Action-only migration original source

Original SHA-256: `9701aef76134ddc6027bb84e364dfcde0a35d7eae7f12126214b40b66f70054f`.

```python
from __future__ import annotations

import asyncio
import json
import threading
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy.exc import IntegrityError
from tuntun_contracts.actions import (
    ChildMemoryDecisionEvidence,
    IdentityActionDraft,
    MemoryActionDraft,
    ProviderActionDraft,
    TimerCreateActionDraft,
)
from tuntun_contracts.memory import MemoryProposalDraft, ProposalContext
from tuntun_contracts.policy import AssuranceLevel, RiskTier
from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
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

from tests.identity_support import (
    build_test_task1_accounting_factory,
    task1_test_identity_keys,
)
from tests.integration.actions.test_external_execution import (
    _NOW,
    _build_environment,
    _commitment,
    _seed_owner_authority,
    _stage_reachy_gesture_test,
)
from tests.integration.actions.test_external_execution import (
    _Clock as _ActionClock,
)
from tests.integration.actions.test_external_execution import (
    head_sqlcipher_engine as head_sqlcipher_engine,
)
from tests.integration.memory.test_child_memory_proposal_authority import (
    _actual_mapped_draft,
    _actual_provider_output,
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
    _repository,
    _uow_factory,
)
from tests.integration.memory.test_sql_memory import memory_database as memory_database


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
@pytest.mark.parametrize(
    "kind", ("memory.approve", "identity_enrollment", "budget", "provider", "sensitive_change")
)
async def test_real_production_five_kinds_capture_selected_rule_and_scope(
    production, kind, monkeypatch
):
    target = uuid4()
    context = _context_for(production, actorless=kind == "sensitive_change")
    draft = _action(production, kind, target=target)
    selected = ActionRegistry.default().get(draft.action_name)
    calls = []
    original = ActionRegistry.get

    def counted(self, name):
        calls.append(name)
        return original(self, name)

    await _attach(production, draft, context)
    monkeypatch.setattr(ActionRegistry, "get", counted)
    staged = await production.runtime.action_proposals.stage(draft, context)
    assert calls == [draft.action_name]
    value = _open(await _sealed(production, "action", draft.proposal_id))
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


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ("create", "replace", "delete"))
async def test_real_underlying_memory_records_exact_facts_and_full_draft(production, operation):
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
    sealed = await _sealed(production, "memory", draft.proposal_id)
    value = _open(sealed)
    metadata = json.loads(sealed[0])["payload"]
    assert not {"content", "reason", "audience", "draft", "source_receipt_ids"} & metadata.keys()
    assert value.key == ApprovalRequestKey("memory", draft.proposal_id, 1)
    assert value.action == f"memory.{operation}" and value.actor_subject_id == production.actor
    assert (
        value.resource_id == draft.target_memory_id and value.target_subject_id == production.actor
    )
    assert value.required_assurance is None and value.policy_digest is None
    assert value.risk == value.storage_impact == "unavailable"
    assert value.sensitivity == "moderate" and value.direct_target_count == 1
    assert value.memory_target_version == draft.expected_version
    assert value.memory_source_sensitivity == draft.sensitivity.value
    assert value.memory_draft_commitment == _signer().commit_memory_draft(draft)


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ("create", "replace", "delete"))
async def test_retained_memory_metadata_drift_is_rejected(production, operation):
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
    async with production.factory() as uow:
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


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "action", ("memory.approve", "memory.edit_approve", "memory.reject", "memory.expire")
)
async def test_actual_reference_actions_capture_exact_original_key(production, action):
    context = _context_for(production)
    draft = _action(production, action)
    await _attach(production, draft, context)
    await production.runtime.action_proposals.stage(draft, context)
    value = _open(await _sealed(production, "action", draft.proposal_id))
    assert value.memory_request == ApprovalRequestKey("memory", draft.proposal_id_ref, 1)
    assert value.memory_link_kind == "reference" and value.memory_draft_commitment is None


@pytest.mark.asyncio
async def test_intended_stage_and_independent_underlying_writer_agree(production):
    context = _context_for(production)
    nested = _memory(production, context)
    action = _action(production, "memory.propose", nested=nested)
    await _attach(production, action, context)
    await production.runtime.action_proposals.stage(action, context)
    intention = _open(await _sealed(production, "action", action.proposal_id))
    assert intention.memory_link_kind == "intended_stage"
    assert intention.memory_request == ApprovalRequestKey("memory", nested.proposal_id, 1)
    with production.engine.connect() as tx:
        assert tx.exec_driver_sql("SELECT COUNT(*) FROM memory_proposals").scalar_one() == 0
    await production.runtime.memory_proposals.stage(nested, context)
    underlying = _open(await _sealed(production, "memory", nested.proposal_id))
    assert intention.memory_draft_commitment == underlying.memory_draft_commitment
    for update in (
        {"reason": "different"},
        {"expires_at": nested.expires_at + timedelta(seconds=1)},
        {"session_id": uuid4()},
        {"subject_id": uuid4()},
    ):
        changed = MemoryProposalDraft.model_validate(nested.model_dump(mode="python") | update)
        assert _signer().commit_memory_draft(changed) != underlying.memory_draft_commitment


@pytest.mark.asyncio
async def test_production_composition_shares_exact_signer_repository_and_factory(production):
    action = production.runtime.action_proposals
    memory = production.runtime.memory_proposals
    assert type(action._approval_evidence) is ApprovalEvidenceRepository
    assert action._approval_evidence is memory._approval_evidence
    assert action._approval_commitments is memory._approval_commitments
    assert action._approval_evidence._commitments is action._approval_commitments
    assert action._uow_factory is memory._uow_factory is production.factory
    assert (
        action._approval_commitments._commitments is production.runtime.action_parameter_commitments
    )
    context = _context_for(production)
    assert (
        action._approval_commitments.commit_memory_draft(_memory(production, context)).key_id
        == task1_test_identity_keys().action_parameters.key_id
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("namespace", ("action", "memory"))
async def test_retry_preserves_signed_bytes_and_original_time(production, namespace, monkeypatch):
    context = _context_for(production)
    draft = _action(production, "budget") if namespace == "action" else _memory(production, context)
    service = (
        production.runtime.action_proposals
        if namespace == "action"
        else production.runtime.memory_proposals
    )
    if namespace == "action":
        await _attach(production, draft, context)
    await service.stage(draft, context)
    original_bytes = await _sealed(production, namespace, draft.proposal_id)
    production.clock._now += timedelta(seconds=1)
    if namespace == "action":
        original_get = ActionRegistry.get

        def changed_risk(self, name):
            rule = original_get(self, name)
            return replace(rule, risk=RiskTier.LOW) if rule is not None else None

        monkeypatch.setattr(ActionRegistry, "get", changed_risk)
    await service.stage(draft, context)
    assert await _sealed(production, namespace, draft.proposal_id) == original_bytes
    assert _open(original_bytes).created_at == _NOW


@pytest.mark.asyncio
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize(
    "state", ("legacy", "zero_with_evidence", "one_without_evidence", "bad_mac", "source_mismatch")
)
async def test_retry_marker_integrity_and_legacy_no_backfill(production, namespace, state):
    context = _context_for(production)
    draft = _action(production, "budget") if namespace == "action" else _memory(production, context)
    service = (
        production.runtime.action_proposals
        if namespace == "action"
        else production.runtime.memory_proposals
    )
    if namespace == "action":
        await _attach(production, draft, context)
    await service.stage(draft, context)
    table = f"{namespace}_approval_request_evidence"
    with production.engine.begin() as tx:
        if state in {"legacy", "one_without_evidence"}:
            tx.exec_driver_sql(f"DELETE FROM {table}")
        if state in {"legacy", "zero_with_evidence"}:
            tx.exec_driver_sql(f"UPDATE {namespace}_proposals SET approval_evidence_format=0")
        if state == "bad_mac":
            tx.exec_driver_sql(f"DROP TRIGGER {table}_no_update")
            tx.exec_driver_sql(f"UPDATE {table} SET mac=?", ("A" * 43 + "=",))
        if state == "source_mismatch":
            tx.exec_driver_sql(
                f"UPDATE {namespace}_proposals SET created_at=?", ("2026-09-04T11:59:59.000000Z",)
            )
    if state == "legacy":
        await service.stage(draft, context)
        with production.engine.connect() as tx:
            assert tx.exec_driver_sql(f"SELECT COUNT(*) FROM {table}").scalar_one() == 0
            assert (
                tx.exec_driver_sql(
                    f"SELECT approval_evidence_format FROM {namespace}_proposals"
                ).scalar_one()
                == 0
            )
    else:
        with pytest.raises((ValueError, PermissionError)):
            await service.stage(draft, context)


@pytest.mark.asyncio
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("failure", ("evidence_insert", "marker_update", "caller_rollback"))
async def test_actual_staging_failure_rolls_back_entire_request(production, namespace, failure):
    context = _context_for(production)
    draft = _action(production, "budget") if namespace == "action" else _memory(production, context)
    service = (
        production.runtime.action_proposals
        if namespace == "action"
        else production.runtime.memory_proposals
    )
    if namespace == "action":
        await _attach(production, draft, context)
    with production.engine.begin() as tx:
        audit_before = tx.exec_driver_sql("SELECT COUNT(*) FROM audit_receipts").scalar_one()
        if failure != "caller_rollback":
            table = (
                f"{namespace}_approval_request_evidence"
                if failure == "evidence_insert"
                else f"{namespace}_proposals"
            )
            operation = (
                "INSERT" if failure == "evidence_insert" else "UPDATE OF approval_evidence_format"
            )
            tx.exec_driver_sql(
                f"CREATE TRIGGER poison BEFORE {operation} ON {table} "
                "BEGIN SELECT RAISE(ABORT,'poison evidence'); END"
            )
    if failure == "caller_rollback":
        async with production.factory() as uow:
            await service.stage_in_uow(uow, draft, context)
            await uow.rollback()
    else:
        with pytest.raises(IntegrityError, match="poison evidence"):
            await service.stage(draft, context)
    with production.engine.connect() as tx:
        for table in (f"{namespace}_proposals", f"{namespace}_approval_request_evidence"):
            assert tx.exec_driver_sql(f"SELECT COUNT(*) FROM {table}").scalar_one() == 0
        assert (
            tx.exec_driver_sql("SELECT COUNT(*) FROM audit_receipts").scalar_one() == audit_before
        )


@pytest.mark.asyncio
async def test_expired_memory_return_inserts_neither_source_nor_evidence(production):
    context = _context_for(production)
    draft = _memory(production, context)
    production.clock._now = draft.expires_at
    result = await production.runtime.memory_proposals.stage(draft, context)
    assert result.status == "expired"
    with production.engine.connect() as tx:
        for table in ("memory_proposals", "memory_approval_request_evidence"):
            assert tx.exec_driver_sql(f"SELECT COUNT(*) FROM {table}").scalar_one() == 0


@pytest.mark.asyncio
async def test_actual_action_staging_preserves_sql_authority_generation_above_jcs_count_range(
    production,
):
    generation = 2**53
    with production.engine.begin() as tx:
        tx.exec_driver_sql(
            "UPDATE subjects SET authority_generation=? WHERE id=?",
            (generation, str(production.actor)),
        )
    context = _context_for(production)
    draft = _action(production, "budget")
    await _attach(production, draft, context)
    staged = await production.runtime.action_proposals.stage(draft, context)
    assert staged.subject_authority_generation == generation
    sealed = await _sealed(production, "action", draft.proposal_id)
    evidence = _open(sealed)
    assert evidence.actor_authority_generation == generation
    assert json.loads(sealed[0])["payload"]["actor_authority_generation"] == str(generation)
    await production.runtime.action_proposals.stage(draft, context)
    assert await _sealed(production, "action", draft.proposal_id) == sealed


@pytest.mark.asyncio
@pytest.mark.parametrize("namespace", ("action", "memory"))
async def test_cancellation_after_actual_evidence_write_rolls_back_request(
    production, namespace, monkeypatch
):
    context = _context_for(production)
    draft = _action(production, "budget") if namespace == "action" else _memory(production, context)
    service = (
        production.runtime.action_proposals
        if namespace == "action"
        else production.runtime.memory_proposals
    )
    if namespace == "action":
        await _attach(production, draft, context)
    entered = asyncio.Event()
    release = threading.Event()
    loop = asyncio.get_running_loop()
    original = ApprovalEvidenceRepository.put_request_in_tx

    def pause_after_write(self, tx, value):
        original(self, tx, value)
        loop.call_soon_threadsafe(entered.set)
        if not release.wait(5):
            raise TimeoutError("evidence cancellation gate timed out")

    monkeypatch.setattr(ApprovalEvidenceRepository, "put_request_in_tx", pause_after_write)
    task = None
    try:
        task = asyncio.create_task(service.stage(draft, context))
        await asyncio.wait_for(entered.wait(), 5)
        task.cancel()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
    finally:
        release.set()
        if task is not None:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)
    async with production.factory() as uow:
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


@pytest.mark.asyncio
async def test_async_existing_request_authenticates_after_primitive_worker_transfer(
    production, monkeypatch
):
    context = _context_for(production)
    draft = _action(production, "budget")
    await _attach(production, draft, context)
    await production.runtime.action_proposals.stage(draft, context)
    calls = []
    original = ApprovalEvidenceCommitments.open_request

    def observed(self, value):
        calls.append(threading.get_ident())
        return original(self, value)

    monkeypatch.setattr(ApprovalEvidenceCommitments, "open_request", observed)
    async with production.factory() as uow:
        runs = []
        run_sync = uow.run_sync

        async def transfer(operation):
            data = await run_sync(operation)
            assert type(data) is tuple and type(data[0]) is dict
            assert all(type(value) in (str, int, bytes, type(None)) for value in data[0].values())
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


@pytest.mark.asyncio
async def test_actual_child_authority_insert_rolls_back_with_failed_evidence(child_runtime):
    output, output_context = await _actual_provider_output(child_runtime)
    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
    with child_runtime.engine.begin() as tx:
        tx.exec_driver_sql(
            "CREATE TRIGGER poison BEFORE INSERT ON memory_approval_request_evidence "
            "BEGIN SELECT RAISE(ABORT,'poison child evidence'); END"
        )
    with pytest.raises(IntegrityError, match="poison child evidence"):
        await child_runtime.runtime.memory_proposals.stage(draft, context)
    async with child_runtime.factory() as uow:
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


@pytest.mark.asyncio
async def test_actual_child_decision_shape_retains_existing_passkey_floor(production):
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
    await _attach(production, draft, context)
    await production.runtime.action_proposals.stage(draft, context)
    value = _open(await _sealed(production, "action", draft.proposal_id))
    assert value.required_assurance is AssuranceLevel.PASSKEY_VERIFIED
    assert value.policy_digest == approval_rule_digest(
        ActionRegistry.default().get("memory.approve")
    )
    # This checks the existing typed-draft floor, not current guardian decision authority.


@pytest.mark.asyncio
async def test_repository_rejects_subclassed_request_keys_before_lookup(production):
    class DerivedKey(ApprovalRequestKey):
        pass

    repository = ApprovalEvidenceRepository(commitments=_signer())
    async with production.factory() as uow:
        with pytest.raises((TypeError, ValueError)):
            await repository.load_request_data_in_uow(uow, DerivedKey("action", uuid4(), 1))
        await uow.rollback()


@pytest.mark.asyncio
async def test_intended_memory_scope_mismatch_rolls_back_action_source(production):
    context = _context_for(production)
    nested = _memory(production, context)
    nested = MemoryProposalDraft.model_validate(
        nested.model_dump(mode="python") | {"household_id": uuid4()}
    )
    draft = _action(production, "memory.propose", nested=nested)
    await _attach(production, draft, context)
    with pytest.raises(ValueError, match="memory intention scope mismatch"):
        await production.runtime.action_proposals.stage(draft, context)
    with production.engine.connect() as tx:
        assert tx.exec_driver_sql("SELECT COUNT(*) FROM action_proposals").scalar_one() == 0
        assert (
            tx.exec_driver_sql("SELECT COUNT(*) FROM action_approval_request_evidence").scalar_one()
            == 0
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ("reference", "version", "generation"))
async def test_actual_action_retry_retains_original_link_and_actor_generation(production, change):
    context = _context_for(production)
    draft = _action(production, "memory.approve")
    receipt = await _attach(production, draft, context)
    await production.runtime.action_proposals.stage(draft, context)
    original = await _sealed(production, "action", draft.proposal_id)
    data = draft.model_dump(mode="python")
    if change == "reference":
        reference = uuid4()
        data.update(proposal_id_ref=reference, resource_id=reference)
    elif change == "version":
        data["expected_version"] = 2
    else:
        with production.engine.begin() as tx:
            tx.exec_driver_sql(
                "UPDATE subjects SET authority_generation=authority_generation+1 WHERE id=?",
                (str(production.actor),),
            )
    changed = MemoryActionDraft.model_validate(data)
    production.runtime.action_provenance.attach_local(
        changed, context, source_receipt_id=receipt, origin="local"
    )
    with pytest.raises((PermissionError, ValueError, IntegrityError)):
        await production.runtime.action_proposals.stage(changed, context)
    assert await _sealed(production, "action", draft.proposal_id) == original


@pytest.mark.asyncio
async def test_identical_repository_retry_and_conflicting_signed_value(production):
    context = _context_for(production)
    draft = _action(production, "budget")
    await _attach(production, draft, context)
    await production.runtime.action_proposals.stage(draft, context)
    original = await _sealed(production, "action", draft.proposal_id)
    value = _open(original)
    repo = ApprovalEvidenceRepository(commitments=_signer())
    async with production.factory() as uow:
        await repo.put_request_in_uow(uow, value)
        with pytest.raises(ValueError, match="invalid approval request storage"):
            await repo.put_request_in_uow(uow, replace(value, sensitivity="high"))
        await uow.rollback()
    assert await _sealed(production, "action", draft.proposal_id) == original


@pytest.mark.asyncio
async def test_actual_action_stage_persists_request_evidence(head_sqlcipher_engine):
    engine = head_sqlcipher_engine
    household, subject, session = _seed_owner_authority(engine)
    environment = _build_environment(engine)
    try:
        staged = await _stage_reachy_gesture_test(
            environment, household_id=household, subject_id=subject, session_id=session
        )
        async with environment.factory() as uow:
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
    finally:
        await environment.factory.aclose()


@pytest.mark.asyncio
async def test_actual_memory_stage_persists_request_in_same_uow(memory_database):
    factory = _uow_factory(memory_database)
    service = _proposal_service(factory, _repository(memory_database), _Clock())
    try:
        async with factory() as uow:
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
    finally:
        await factory.aclose()
```

