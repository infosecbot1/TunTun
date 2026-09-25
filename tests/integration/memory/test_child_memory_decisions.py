from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.actions import ChildMemoryDecisionEvidence, MemoryActionDraft
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.memory import DecideMemoryProposal, ProposalContext
from tuntun_contracts.policy import AssuranceLevel, AuthenticationRequest
from tuntun_core.services.actions.approval_evidence import (
    ApprovalClosureEvidence,
    ApprovalDecisionEvidence,
    ApprovalEvidenceCommitments,
    ApprovalRequestEvidence,
    ApprovalRequestKey,
    CommitmentValue,
    SealedApprovalEvidence,
)
from tuntun_core.services.actions.parameter_binding import child_memory_decision_parameters
from tuntun_core.services.identity.runtime import PrivateCommitmentService
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage

from tests.identity_support import task1_test_identity_keys
from tests.integration.memory.test_child_memory_proposal_authority import (
    _actual_mapped_draft,
    _actual_provider_output,
    _alter_draft,
    _Harness,
    _replace_consent_through_real_service,
    child_runtime,
)

__all__ = ["child_runtime"]


def _memory_event_rows(harness, proposal_id):
    with harness.engine.connect() as tx:
        return tuple(
            tuple(row)
            for row in tx.exec_driver_sql(
                "SELECT request_id,request_version,record_kind,payload,key_id,mac "
                "FROM memory_approval_event_evidence WHERE request_id=? ORDER BY record_kind",
                (str(proposal_id),),
            )
        )


def _open_memory_decision(row) -> ApprovalDecisionEvidence:
    request_id, version, kind, payload, key_id, mac = row
    assert kind == "decision"
    signer = ApprovalEvidenceCommitments(
        PrivateCommitmentService(task1_test_identity_keys().action_parameters)
    )
    value = signer.open_decision(
        SealedApprovalEvidence(payload, CommitmentValue("HMAC-SHA-256", key_id, mac))
    )
    assert value.key == ApprovalRequestKey("memory", UUID(request_id), version)
    return value


def _action_event_rows(harness, proposal_id):
    with harness.engine.connect() as tx:
        return tuple(
            tuple(row)
            for row in tx.exec_driver_sql(
                "SELECT request_id,request_version,record_kind,payload,key_id,mac "
                "FROM action_approval_event_evidence WHERE request_id=? ORDER BY record_kind",
                (str(proposal_id),),
            )
        )


def _open_action_decision(row) -> ApprovalDecisionEvidence:
    request_id, version, kind, payload, key_id, mac = row
    assert kind == "decision"
    signer = ApprovalEvidenceCommitments(
        PrivateCommitmentService(task1_test_identity_keys().action_parameters)
    )
    value = signer.open_decision(
        SealedApprovalEvidence(payload, CommitmentValue("HMAC-SHA-256", key_id, mac))
    )
    assert value.key == ApprovalRequestKey("action", UUID(request_id), version)
    return value


def _memory_request(harness, proposal_id) -> ApprovalRequestEvidence:
    with harness.engine.connect() as tx:
        payload, key_id, mac = tx.exec_driver_sql(
            "SELECT payload,key_id,mac FROM memory_approval_request_evidence WHERE request_id=?",
            (str(proposal_id),),
        ).one()
    signer = ApprovalEvidenceCommitments(
        PrivateCommitmentService(task1_test_identity_keys().action_parameters)
    )
    return signer.open_request(
        SealedApprovalEvidence(payload, CommitmentValue("HMAC-SHA-256", key_id, mac))
    )


_ROLLBACK_TABLES = (
    "memory_proposals",
    "memory_records",
    "memory_proposal_child_authorities",
    "memory_record_child_authorities",
    "action_proposals",
    "action_receipts",
    "authentication_grants",
    "action_approval_request_evidence",
    "action_approval_event_evidence",
    "memory_approval_request_evidence",
    "memory_approval_event_evidence",
    "audit_receipts",
    "audit_segments",
)


def _rollback_snapshot(harness):
    with harness.engine.connect() as tx:
        return {
            table: tuple(
                sorted(
                    (tuple(row) for row in tx.exec_driver_sql(f"SELECT * FROM {table}")),
                    key=repr,
                )
            )
            for table in _ROLLBACK_TABLES
        }


@pytest.mark.asyncio
async def test_lower_writer_rejects_bare_approved_child_memory(child_runtime):
    from tuntun_core.adapters.sqlcipher.memory_repository import _insert_memory_record

    from tests.integration.memory.test_child_memory_proposal_authority import _approved_memory

    async with child_runtime.factory() as uow:
        with pytest.raises(PermissionError, match="action-backed"):
            await uow.run_sync(
                lambda tx: _insert_memory_record(
                    tx,
                    _approved_memory(child_runtime),
                    now_text=utc_storage(child_runtime.clock.now()),
                )
            )
        await uow.rollback()


@pytest.mark.asyncio
async def test_production_staged_child_claim_has_real_memory_decision_provider(
    child_runtime: _Harness,
) -> None:
    output, context = await _actual_provider_output(child_runtime)
    staged = await child_runtime.runtime.proposal_stager.stage(output, context)
    assert len(staged.memory_proposal_ids) == 1
    registration = child_runtime.runtime.action_provider_registry.get("memory.approve")
    assert registration.effect_kind == "database_local"
    assert registration.provider_name == "memory"


async def _issue_grant(harness, staged, actor_id):
    authentication = harness.runtime.action_mutations._authentication
    challenge = await authentication.start(
        AuthenticationRequest(
            subject_id=actor_id,
            binding=staged.validated.binding,
            requested_assurance=AssuranceLevel.CONFIRMED,
        )
    )
    grant_id = uuid4()
    with harness.engine.begin() as db:
        db.exec_driver_sql(
            "UPDATE authentication_challenges SET state='verified',verified_at=? WHERE id=?",
            (utc_storage(harness.clock.now()), str(challenge.challenge_id)),
        )
        db.exec_driver_sql(
            "INSERT INTO authentication_grants (id,challenge_id,household_id,subject_id,"
            "binding_json,binding_hmac_key_id,binding_hmac,assurance,assurance_source,"
            "subject_authority_generation,issued_at,expires_at,consumed_at) "
            "SELECT ?,id,household_id,subject_id,binding_json,binding_hmac_key_id,"
            "binding_hmac,'passkey_verified','passkey',1,issued_at,expires_at,NULL "
            "FROM authentication_challenges WHERE id=?",
            (str(grant_id), str(challenge.challenge_id)),
        )
    return grant_id


async def _prepare(
    harness,
    *,
    edited=None,
    decision="approve",
    proposal=None,
    context=None,
    actor_id=None,
    without_evidence=False,
):
    actor_id = actor_id or harness.guardian_id
    if proposal is None:
        output, output_context = await _actual_provider_output(harness)
        proposal, context = await _actual_mapped_draft(harness, output, output_context)
        await harness.runtime.proposal_stager.stage(output, output_context)
    else:
        await harness.runtime.memory_proposals.stage(proposal, context)
    with harness.engine.connect() as db:
        captured = db.exec_driver_sql(
            "SELECT commitment_json FROM memory_proposal_child_authorities WHERE proposal_id=?",
            (str(proposal.proposal_id),),
        ).scalar_one()
    from tuntun_contracts.base import Commitment

    result_id = None if decision == "reject" else proposal.target_memory_id or uuid4()
    deadline = None
    if proposal.target_memory_id:
        from tuntun_core.services.storage_time import parse_utc_storage

        with harness.engine.connect() as db:
            deadline = db.exec_driver_sql(
                "SELECT valid_until FROM memory_records WHERE memory_id=?",
                (str(proposal.target_memory_id),),
            ).scalar_one()
        deadline = None if deadline is None else parse_utc_storage(deadline)
    draft = MemoryActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        resource_type="memory",
        resource_id=proposal.proposal_id,
        parameters_commitment=proposal.claim_commitment,
        uncertainty_micros=0,
        expires_at=harness.clock.now() + timedelta(seconds=120),
        idempotency_key=uuid4(),
        action_name="memory.reject"
        if decision == "reject"
        else "memory.edit_approve"
        if edited
        else "memory.approve",
        subject_id=harness.child_id,
        proposal_id_ref=proposal.proposal_id,
        expected_version=1,
        decision=decision,
        edited_content=edited,
        child_decision_evidence=ChildMemoryDecisionEvidence(
            original_kind=proposal.content.kind,
            subject_authority_generation=1,
            guardian_id=harness.guardian_id,
            guardian_generation=1,
            child_consent_receipt_id=harness.current_consent_id,
            proposal_authority_commitment=Commitment.model_validate_json(captured),
            result_memory_id=result_id,
            target_valid_until=deadline,
        ),
    )
    params = child_memory_decision_parameters(
        draft=draft,
        memory_proposal=proposal,
        final_content=None if decision == "reject" else edited or proposal.content,
    )
    commitment = harness.runtime.action_parameter_commitments.commit_private(
        "action.parameters", canonical_mapping_bytes(params)
    )
    draft = MemoryActionDraft.model_validate(
        {**draft.model_dump(mode="python"), "parameters_commitment": commitment}, strict=True
    )
    if without_evidence:
        draft = draft.model_copy(update={"child_decision_evidence": None})
    action_context = ProposalContext(
        household_id=harness.household_id,
        subject_id=actor_id,
        actor_subject_id=actor_id,
        session_id=harness.session_id,
        turn_id=uuid4(),
    )
    with harness.engine.begin() as db:
        device_id = uuid4()
        db.exec_driver_sql(
            "INSERT INTO devices (id,household_id,kind,certificate_fingerprint,signing_public_key,"
            "signing_key_id,last_sequence,paired_at,revoked_at) VALUES(?,?,?,?,?,?,0,?,NULL)",
            (
                str(device_id),
                str(harness.household_id),
                "reachy-mini",
                str(device_id),
                b"p" * 32,
                "test-signing-v1",
                utc_storage(harness.clock.now()),
            ),
        )
        db.exec_driver_sql(
            "INSERT OR IGNORE INTO sessions (id,household_id,device_id,state,speaker_subject_id,"
            "opened_at,last_activity_at,closed_at) VALUES(?,?,?,?,?,?,?,NULL)",
            (
                str(harness.session_id),
                str(harness.household_id),
                str(device_id),
                "active",
                str(harness.guardian_id),
                utc_storage(harness.clock.now()),
                utc_storage(harness.clock.now()),
            ),
        )
    async with harness.factory() as uow:
        source = await harness.runtime.local_action_sources.issue_in_uow(
            uow, action_context, origin="local"
        )
        await uow.commit()
    harness.runtime.action_provenance.attach_local(
        draft, action_context, source_receipt_id=source, origin="local"
    )
    staged = await harness.runtime.action_proposals.stage(draft, action_context)
    # Credential-boundary seeded grant only; this is not WebAuthn ceremony proof.
    # Consumption, HMAC, binding, stored-context verification and coordinator are real.
    grant_id = await _issue_grant(harness, staged, actor_id)
    return staged, grant_id, result_id, proposal


@pytest.mark.asyncio
async def test_real_coordinator_consumes_guardian_grant_and_writes_exact_record(child_runtime):
    staged, grant_id, result_id, proposal = await _prepare(child_runtime)
    receipt = await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant_id)
    assert receipt.outcome == "executed"
    assert staged.validated.required_assurance == "passkey_verified"
    with child_runtime.engine.connect() as db:
        assert (
            db.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant_id),)
            ).scalar_one()
            is not None
        )
        assert (
            db.exec_driver_sql(
                "SELECT status FROM memory_proposals WHERE proposal_id=?",
                (str(proposal.proposal_id),),
            ).scalar_one()
            == "approved"
        )
        assert db.exec_driver_sql("SELECT memory_id FROM memory_records").scalar_one() == str(
            result_id
        )
        assert db.exec_driver_sql(
            "SELECT action_proposal_id FROM memory_record_child_authorities"
        ).scalar_one() == str(staged.proposal_id)


@pytest.mark.asyncio
async def test_child_review_writes_underlying_signed_memory_decision(child_runtime):
    staged, grant, _, proposal = await _prepare(child_runtime)

    await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)

    rows = _memory_event_rows(child_runtime, proposal.proposal_id)
    assert len(rows) == 1
    event = _open_memory_decision(rows[0])
    assert event.key == ApprovalRequestKey("memory", proposal.proposal_id, 1)
    assert event.cause == "memory_decision" and event.decision == "approved"
    assert event.actor_subject_id == child_runtime.guardian_id != proposal.subject_id
    assert event.decision_action_id == staged.proposal_id != proposal.proposal_id
    assert event.grant_id == grant
    assert event.claim_id is event.receipt_id is event.enrollment_id is None


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ("create", "replace"))
@pytest.mark.parametrize("decision", ("approve", "edit", "reject"))
async def test_real_child_decision_retains_both_signed_events_and_exact_result(
    child_runtime, operation, decision
):
    output, output_context = await _actual_provider_output(child_runtime)
    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
    target_id = None
    if operation == "replace":
        initial, initial_grant, target_id, _ = await _prepare(
            child_runtime, proposal=draft, context=context
        )
        await child_runtime.runtime.action_mutations.execute(initial.proposal_id, initial_grant)
        draft = _alter_draft(
            draft,
            proposal_id=uuid4(),
            idempotency_key=uuid4(),
            operation="replace",
            target_memory_id=target_id,
            expected_version=1,
        )
    edited = None
    if decision == "edit":
        edited = _contents(child_runtime)["preference"].model_copy(update={"value": "edited"})
    staged, grant, result_id, proposal = await _prepare(
        child_runtime,
        proposal=draft,
        context=context,
        edited=edited,
        decision="reject" if decision == "reject" else "approve",
    )

    await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)

    [memory_row] = _memory_event_rows(child_runtime, proposal.proposal_id)
    [action_row] = _action_event_rows(child_runtime, staged.proposal_id)
    memory_event = _open_memory_decision(memory_row)
    action_event = _open_action_decision(action_row)
    assert memory_event.key == ApprovalRequestKey("memory", proposal.proposal_id, 1)
    assert action_event.key == ApprovalRequestKey("action", staged.proposal_id, 1)
    assert memory_event.request_commitment != action_event.request_commitment
    assert memory_event.decision == ("rejected" if decision == "reject" else "approved")
    assert memory_event.cause == "memory_decision"
    assert action_event.cause == "accepted_action" and action_event.decision == "approved"
    assert memory_event.actor_subject_id == action_event.actor_subject_id
    assert memory_event.actor_subject_id == child_runtime.guardian_id != proposal.subject_id
    assert memory_event.grant_id == action_event.grant_id == grant
    assert memory_event.grant_consumed_at == action_event.grant_consumed_at
    assert action_event.reviewed_at == action_event.grant_consumed_at
    assert memory_event.decision_action_id == staged.proposal_id != proposal.proposal_id
    assert action_event.decision_action_id == staged.proposal_id
    assert memory_event.claim_id is memory_event.receipt_id is memory_event.enrollment_id is None
    assert action_event.claim_id is None and action_event.receipt_id is not None
    with child_runtime.engine.connect() as db:
        status, decided_at, actor_id, decision_grant = db.exec_driver_sql(
            "SELECT status,decided_at,decided_by_subject_id,decision_grant_id "
            "FROM memory_proposals WHERE proposal_id=?",
            (str(proposal.proposal_id),),
        ).one()
        assert status == ("rejected" if decision == "reject" else "approved")
        assert actor_id == str(child_runtime.guardian_id) and decision_grant == str(grant)
        assert memory_event.reviewed_at == parse_utc_storage(decided_at)
        result_count = db.exec_driver_sql(
            "SELECT count(*) FROM memory_records WHERE approved_proposal_id=?",
            (str(proposal.proposal_id),),
        ).scalar_one()
        authority_count = db.exec_driver_sql(
            "SELECT count(*) FROM memory_record_child_authorities WHERE proposal_id=?",
            (str(proposal.proposal_id),),
        ).scalar_one()
        if decision == "reject":
            assert result_count == authority_count == 0
        else:
            assert result_count == authority_count == 1
            memory_id, version = db.exec_driver_sql(
                "SELECT memory_id,version FROM memory_records WHERE approved_proposal_id=?",
                (str(proposal.proposal_id),),
            ).one()
            assert memory_id == str(result_id)
            assert version == (2 if operation == "replace" else 1)
            authority = db.exec_driver_sql(
                "SELECT action_proposal_id,approval_grant_id,decision_kind "
                "FROM memory_record_child_authorities WHERE proposal_id=?",
                (str(proposal.proposal_id),),
            ).one()
            assert authority == (
                str(staged.proposal_id),
                str(grant),
                "edit_approve" if decision == "edit" else "approve",
            )


@pytest.mark.asyncio
async def test_memory_review_retains_original_grant_time_before_transition(
    child_runtime, monkeypatch
):
    from tuntun_core.services.auth.local import LocalAuthenticationService

    staged, grant, _, proposal = await _prepare(child_runtime)
    captured = []
    original_consume = LocalAuthenticationService.consume_in_uow

    async def consume_then_advance(self, *args, **kwargs):
        exact = await original_consume(self, *args, **kwargs)
        captured.append(exact)
        child_runtime.clock.current += timedelta(seconds=1)
        return exact

    monkeypatch.setattr(LocalAuthenticationService, "consume_in_uow", consume_then_advance)

    await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)

    assert len(captured) == 1
    memory_event = _open_memory_decision(_memory_event_rows(child_runtime, proposal.proposal_id)[0])
    action_event = _open_action_decision(_action_event_rows(child_runtime, staged.proposal_id)[0])
    with child_runtime.engine.connect() as db:
        decided_at = parse_utc_storage(
            db.exec_driver_sql(
                "SELECT decided_at FROM memory_proposals WHERE proposal_id=?",
                (str(proposal.proposal_id),),
            ).scalar_one()
        )
    exact = captured[0]
    assert action_event.reviewed_at == action_event.grant_consumed_at == exact.consumed_at
    assert memory_event.grant_consumed_at == exact.consumed_at
    assert memory_event.grant_id == exact.grant_id == grant
    assert memory_event.actor_subject_id == exact.subject_id == child_runtime.guardian_id
    assert memory_event.grant_consumed_at < memory_event.reviewed_at == decided_at


@pytest.mark.asyncio
async def test_canonical_legacy_memory_request_executes_without_backfill(child_runtime):
    staged, grant, result_id, proposal = await _prepare(child_runtime)
    with child_runtime.engine.begin() as db:
        db.exec_driver_sql(
            "DELETE FROM memory_approval_request_evidence WHERE request_id=?",
            (str(proposal.proposal_id),),
        )
        db.exec_driver_sql(
            "UPDATE memory_proposals SET approval_evidence_format=0 WHERE proposal_id=?",
            (str(proposal.proposal_id),),
        )

    receipt = await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)

    assert receipt.outcome == "executed"
    assert _memory_event_rows(child_runtime, proposal.proposal_id) == ()
    assert len(_action_event_rows(child_runtime, staged.proposal_id)) == 1
    with child_runtime.engine.connect() as db:
        assert (
            db.exec_driver_sql(
                "SELECT status FROM memory_proposals WHERE proposal_id=?",
                (str(proposal.proposal_id),),
            ).scalar_one()
            == "approved"
        )
        assert (
            db.exec_driver_sql(
                "SELECT version FROM memory_records WHERE memory_id=?", (str(result_id),)
            ).scalar_one()
            == 1
        )
        assert (
            db.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
            ).scalar_one()
            is not None
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("damage", ("missing", "bad_mac", "crosslinked", "source_drift", "closure"))
async def test_selected_memory_evidence_damage_denies_and_rolls_back_actual_mutation(
    child_runtime, damage
):
    staged, grant, _, proposal = await _prepare(child_runtime)
    signer = ApprovalEvidenceCommitments(
        PrivateCommitmentService(task1_test_identity_keys().action_parameters)
    )
    if damage == "crosslinked":
        output, output_context = await _actual_provider_output(child_runtime)
        other, other_context = await _actual_mapped_draft(child_runtime, output, output_context)
        other = _alter_draft(other, proposal_id=uuid4(), idempotency_key=uuid4())
        await child_runtime.runtime.memory_proposals.stage(other, other_context)
    with child_runtime.engine.begin() as db:
        if damage == "missing":
            db.exec_driver_sql(
                "DELETE FROM memory_approval_request_evidence WHERE request_id=?",
                (str(proposal.proposal_id),),
            )
        elif damage == "bad_mac":
            payload, key_id, _ = db.exec_driver_sql(
                "SELECT payload,key_id,mac FROM memory_approval_request_evidence "
                "WHERE request_id=?",
                (str(proposal.proposal_id),),
            ).one()
            db.exec_driver_sql(
                "DELETE FROM memory_approval_request_evidence WHERE request_id=?",
                (str(proposal.proposal_id),),
            )
            db.exec_driver_sql(
                "INSERT INTO memory_approval_request_evidence "
                "(request_id,request_version,payload,key_id,mac) VALUES (?,1,?,?,?)",
                (str(proposal.proposal_id), payload, key_id, "A" * 43 + "="),
            )
        elif damage == "crosslinked":
            payload, key_id, mac = db.exec_driver_sql(
                "SELECT payload,key_id,mac FROM memory_approval_request_evidence "
                "WHERE request_id=?",
                (str(other.proposal_id),),
            ).one()
            db.exec_driver_sql(
                "DELETE FROM memory_approval_request_evidence WHERE request_id=?",
                (str(proposal.proposal_id),),
            )
            db.exec_driver_sql(
                "INSERT INTO memory_approval_request_evidence "
                "(request_id,request_version,payload,key_id,mac) VALUES (?,1,?,?,?)",
                (str(proposal.proposal_id), payload, key_id, mac),
            )
        elif damage == "source_drift":
            request = _memory_request(child_runtime, proposal.proposal_id)
            changed = replace(request, session_id=uuid4())
            sealed = signer.seal_request(changed)
            db.exec_driver_sql(
                "DELETE FROM memory_approval_request_evidence WHERE request_id=?",
                (str(proposal.proposal_id),),
            )
            db.exec_driver_sql(
                "INSERT INTO memory_approval_request_evidence "
                "(request_id,request_version,payload,key_id,mac) VALUES (?,1,?,?,?)",
                (
                    str(proposal.proposal_id),
                    sealed.payload,
                    sealed.commitment.key_id,
                    sealed.commitment.value_b64,
                ),
            )
        else:
            request = _memory_request(child_runtime, proposal.proposal_id)
            closure = signer.seal_closure(
                ApprovalClosureEvidence(
                    key=request.key,
                    household_id=request.household_id,
                    request_commitment=signer.seal_request(request).commitment,
                    cause="subject_revoked",
                    actor_subject_id=None,
                    closed_at=request.created_at,
                )
            )
            db.exec_driver_sql(
                "INSERT INTO memory_approval_event_evidence "
                "(request_id,request_version,record_kind,payload,key_id,mac) "
                "VALUES (?,1,'closure',?,?,?)",
                (
                    str(proposal.proposal_id),
                    closure.payload,
                    closure.commitment.key_id,
                    closure.commitment.value_b64,
                ),
            )
    before = _rollback_snapshot(child_runtime)

    with pytest.raises((PermissionError, ValueError)):
        await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)

    assert _rollback_snapshot(child_runtime) == before
    with child_runtime.engine.connect() as db:
        assert (
            db.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
            ).scalar_one()
            is None
        )
        assert (
            db.exec_driver_sql(
                "SELECT status FROM memory_proposals WHERE proposal_id=?",
                (str(proposal.proposal_id),),
            ).scalar_one()
            == "pending"
        )
        assert (
            db.exec_driver_sql(
                "SELECT status FROM action_proposals WHERE id=?", (str(staged.proposal_id),)
            ).scalar_one()
            == "pending"
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("decision", ("approve", "reject"))
async def test_memory_event_insert_failure_observes_real_writes_then_rolls_back(
    child_runtime, decision
):
    from sqlalchemy import event

    staged, grant, _, proposal = await _prepare(child_runtime, decision=decision)
    before = _rollback_snapshot(child_runtime)
    failure = RuntimeError("memory event insert fault")
    observations = []

    def inject(connection, cursor, statement, parameters, context, executemany):
        sql = statement.lower().strip()
        if not sql.startswith("insert into memory_approval_event_evidence"):
            return
        status = connection.exec_driver_sql(
            "SELECT status FROM memory_proposals WHERE proposal_id=?",
            (str(proposal.proposal_id),),
        ).scalar_one()
        consumed = connection.exec_driver_sql(
            "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
        ).scalar_one()
        records = connection.exec_driver_sql(
            "SELECT count(*) FROM memory_records WHERE approved_proposal_id=?",
            (str(proposal.proposal_id),),
        ).scalar_one()
        authorities = connection.exec_driver_sql(
            "SELECT count(*) FROM memory_record_child_authorities WHERE proposal_id=?",
            (str(proposal.proposal_id),),
        ).scalar_one()
        expected_status = "rejected" if decision == "reject" else "approved"
        expected_rows = 0 if decision == "reject" else 1
        assert status == expected_status
        assert consumed is not None
        assert records == authorities == expected_rows
        observations.append((status, consumed, records, authorities))
        raise failure

    event.listen(child_runtime.engine, "before_cursor_execute", inject)
    try:
        with pytest.raises(RuntimeError) as caught:
            await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
        assert caught.value is failure
    finally:
        event.remove(child_runtime.engine, "before_cursor_execute", inject)

    assert len(observations) == 1
    assert _rollback_snapshot(child_runtime) == before


@pytest.mark.asyncio
async def test_task_cancellation_after_real_memory_event_rolls_back_every_write(
    child_runtime, monkeypatch
):
    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork

    staged, grant, _, proposal = await _prepare(child_runtime)
    before = _rollback_snapshot(child_runtime)
    reached = asyncio.Event()
    release = asyncio.Event()
    original_run_sync = AsyncUnitOfWork.run_sync
    task = None
    waiter = None

    async def gated_run_sync(self, operation):
        result = await original_run_sync(self, operation)
        if getattr(operation, "__name__", "") == "persist":
            observed = await original_run_sync(
                self,
                lambda tx: (
                    tx.exec_driver_sql(
                        "SELECT count(*) FROM memory_approval_event_evidence WHERE request_id=?",
                        (str(proposal.proposal_id),),
                    ).scalar_one(),
                    tx.exec_driver_sql(
                        "SELECT status FROM memory_proposals WHERE proposal_id=?",
                        (str(proposal.proposal_id),),
                    ).scalar_one(),
                    tx.exec_driver_sql(
                        "SELECT count(*) FROM memory_records WHERE approved_proposal_id=?",
                        (str(proposal.proposal_id),),
                    ).scalar_one(),
                    tx.exec_driver_sql(
                        "SELECT count(*) FROM memory_record_child_authorities WHERE proposal_id=?",
                        (str(proposal.proposal_id),),
                    ).scalar_one(),
                    tx.exec_driver_sql(
                        "SELECT consumed_at FROM authentication_grants WHERE id=?",
                        (str(grant),),
                    ).scalar_one(),
                ),
            )
            assert observed[:4] == (1, "approved", 1, 1)
            assert observed[4] is not None
            reached.set()
            await release.wait()
        return result

    monkeypatch.setattr(AsyncUnitOfWork, "run_sync", gated_run_sync)
    try:
        task = asyncio.create_task(
            child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
        )
        waiter = asyncio.create_task(reached.wait())
        done, _ = await asyncio.wait(
            {task, waiter}, timeout=10, return_when=asyncio.FIRST_COMPLETED
        )
        if task in done:
            await task
            pytest.fail("execution returned before memory-event cancellation barrier")
        assert waiter in done, "real memory event did not reach cancellation barrier"
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    finally:
        release.set()
        if task is not None:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        if waiter is not None:
            if not waiter.done():
                waiter.cancel()
            await asyncio.gather(waiter, return_exceptions=True)

    assert _rollback_snapshot(child_runtime) == before


@pytest.mark.asyncio
async def test_coordinator_and_storage_replay_preserve_first_memory_decision(
    child_runtime, monkeypatch
):
    from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
    from tuntun_core.adapters.sqlcipher.child_memory_decisions import SqlChildMemoryDecisionService
    from tuntun_core.services.memory.approval_history import ActionBackedMemoryApprovalHistory

    staged, grant, _, proposal = await _prepare(child_runtime)
    calls = []
    original_decide = SqlChildMemoryDecisionService.decide_in_uow

    async def observe_decide(self, *args, **kwargs):
        calls.append(True)
        return await original_decide(self, *args, **kwargs)

    monkeypatch.setattr(SqlChildMemoryDecisionService, "decide_in_uow", observe_decide)
    first_receipt = await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
    memory_rows = _memory_event_rows(child_runtime, proposal.proposal_id)
    action_rows = _action_event_rows(child_runtime, staged.proposal_id)
    value = _open_memory_decision(memory_rows[0])

    retry_grant = await _issue_grant(child_runtime, staged, child_runtime.guardian_id)
    retry_receipt = await child_runtime.runtime.action_mutations.execute(
        staged.proposal_id, retry_grant
    )

    assert retry_grant != grant and retry_receipt == first_receipt
    assert calls == [True]
    assert _memory_event_rows(child_runtime, proposal.proposal_id) == memory_rows
    assert _action_event_rows(child_runtime, staged.proposal_id) == action_rows
    with child_runtime.engine.connect() as db:
        assert (
            db.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(retry_grant),)
            ).scalar_one()
            is not None
        )

    async with child_runtime.factory() as uow:
        authentication = child_runtime.runtime.action_mutations._authentication
        exact_auth = await authentication.require_consumed_context_in_uow(
            uow,
            grant,
            staged.validated.binding,
        )
        with pytest.raises(PermissionError, match="action_proposal_not_pending"):
            await child_runtime.runtime.memory_proposals.decide_in_uow(
                uow,
                DecideMemoryProposal(
                    proposal_id=proposal.proposal_id,
                    decision="approve",
                    edited_content=None,
                    expected_version=1,
                    decision_parameter_commitment=staged.validated.binding.parameter_commitment,
                ),
                exact_auth,
                action=staged.validated,
            )
        await uow.rollback()

    signer = ApprovalEvidenceCommitments(
        PrivateCommitmentService(task1_test_identity_keys().action_parameters)
    )
    writer = ActionBackedMemoryApprovalHistory(
        evidence=ApprovalEvidenceRepository(commitments=signer), commitments=signer
    )
    repository_writes = []
    original_put_decision = ApprovalEvidenceRepository.put_decision_in_tx

    def observe_real_repository_write(self, tx, incoming):
        repository_writes.append(incoming)
        return original_put_decision(self, tx, incoming)

    monkeypatch.setattr(
        ApprovalEvidenceRepository,
        "put_decision_in_tx",
        observe_real_repository_write,
    )

    async def write(**changes):
        facts = dict(
            key=value.key,
            household_id=value.household_id,
            decision=value.decision,
            actor_subject_id=value.actor_subject_id,
            reviewed_at=value.reviewed_at,
            grant_consumed_at=value.grant_consumed_at,
            grant_id=value.grant_id,
            decision_action_id=value.decision_action_id,
        )
        facts.update(changes)
        async with child_runtime.factory() as uow:
            await uow.run_sync(
                lambda tx: writer.record_action_backed_memory_decision_in_tx(tx, **facts)
            )
            await uow.commit()

    await write()
    assert repository_writes[-1] == value
    assert _memory_event_rows(child_runtime, proposal.proposal_id) == memory_rows
    for changes in (
        {"grant_id": uuid4()},
        {"reviewed_at": value.reviewed_at + timedelta(microseconds=1)},
        {"grant_consumed_at": value.grant_consumed_at - timedelta(microseconds=1)},
        {"decision": "rejected"},
    ):
        writes_before = len(repository_writes)
        with pytest.raises((PermissionError, ValueError)):
            await write(**changes)
        assert len(repository_writes) == writes_before + 1
        assert all(
            getattr(repository_writes[-1], field) == changed for field, changed in changes.items()
        )
        assert _memory_event_rows(child_runtime, proposal.proposal_id) == memory_rows


@pytest.mark.asyncio
@pytest.mark.parametrize("substitution", ("content", "result", "binding", "parameters"))
async def test_constructed_lower_proof_cannot_substitute_under_real_consumed_grant(
    child_runtime,
    substitution,
):
    from tuntun_contracts.memory import ApprovedMemory
    from tuntun_core.adapters.sqlcipher.memory_repository import (
        _ChildMemoryWriteProof,
        _insert_memory_record,
    )

    staged, grant, result_id, original = await _prepare(child_runtime)
    memory = ApprovedMemory(
        memory_id=result_id,
        household_id=original.household_id,
        subject_id=original.subject_id,
        content=original.content,
        audience=original.audience,
        sensitivity=original.sensitivity,
        approved_proposal_id=original.proposal_id,
        source_receipt_ids=original.source_receipt_ids,
        valid_until=None,
    )
    action = staged.validated
    if substitution == "content":
        memory = memory.model_copy(update={"content": _contents(child_runtime)["preference"]})
    elif substitution == "result":
        memory = memory.model_copy(update={"memory_id": uuid4()})
    async with child_runtime.factory() as uow:
        auth = await child_runtime.runtime.action_mutations._authentication.consume_in_uow(
            uow, grant, action.binding
        )
        if substitution == "binding":
            changed = action.binding.model_copy(update={"turn_id": uuid4()})
            action = action.model_copy(update={"binding": changed})
            auth = auth.model_copy(update={"binding": changed})
        elif substitution == "parameters":
            commitment = child_runtime.runtime.action_parameter_commitments.commit_private(
                "action.parameters", b"substituted parameters"
            )
            changed = action.binding.model_copy(update={"parameter_commitment": commitment})
            changed_draft = action.draft.model_copy(update={"parameters_commitment": commitment})
            action = action.model_copy(update={"binding": changed, "draft": changed_draft})
            auth = auth.model_copy(update={"binding": changed})

        def attempted_write(tx):
            proof = _ChildMemoryWriteProof(
                tx,
                memory,
                action,
                auth,
                child_runtime.runtime.memory_proposals._decision_parameter_verifier,
            )
            return _insert_memory_record(
                tx, memory, now_text=utc_storage(child_runtime.clock.now()), child_write_proof=proof
            )

        with pytest.raises(PermissionError):
            await uow.run_sync(attempted_write)
        await uow.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "substitution", ("target", "create_as_replace", "replace_as_create", "version", "bool_version")
)
async def test_lower_helper_binds_actual_operation_target_and_version(child_runtime, substitution):
    from tuntun_contracts.memory import ApprovedMemory
    from tuntun_core.adapters.sqlcipher.memory_repository import (
        _ChildMemoryWriteProof,
        _insert_memory_record,
        _replace_memory_record,
    )

    from tests.integration.memory.test_child_memory_proposal_authority import (
        _approved_memory,
        _insert_legacy_child_memory_fixture_sql,
    )

    target = _approved_memory(child_runtime)
    other = _approved_memory(child_runtime)
    _insert_legacy_child_memory_fixture_sql(child_runtime, target)
    _insert_legacy_child_memory_fixture_sql(child_runtime, other)
    output, output_context = await _actual_provider_output(child_runtime)
    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
    if substitution != "create_as_replace":
        draft = _alter_draft(
            draft, operation="replace", target_memory_id=target.memory_id, expected_version=1
        )
    staged, grant, result_id, original = await _prepare(
        child_runtime, proposal=draft, context=context
    )
    if substitution == "create_as_replace":
        # A conflicting existing row must not turn an approved create into replace.
        target = _approved_memory(child_runtime, memory_id=result_id)
        _insert_legacy_child_memory_fixture_sql(child_runtime, target)
    memory = ApprovedMemory(
        memory_id=result_id,
        household_id=original.household_id,
        subject_id=original.subject_id,
        content=original.content,
        audience=original.audience,
        sensitivity=original.sensitivity,
        approved_proposal_id=original.proposal_id,
        source_receipt_ids=original.source_receipt_ids,
        valid_until=None,
    )
    actual_target = other.memory_id if substitution == "target" else target.memory_id
    actual_version = (
        True if substitution == "bool_version" else 2 if substitution == "version" else 1
    )
    with child_runtime.engine.connect() as db:
        before = tuple(db.exec_driver_sql("SELECT * FROM memory_records ORDER BY memory_id"))
    async with child_runtime.factory() as uow:
        auth = await child_runtime.runtime.action_mutations._authentication.consume_in_uow(
            uow, grant, staged.validated.binding
        )

        def attempt(tx):
            proof = _ChildMemoryWriteProof(
                tx,
                memory,
                staged.validated,
                auth,
                child_runtime.runtime.memory_proposals._decision_parameter_verifier,
            )
            if substitution == "replace_as_create":
                return _insert_memory_record(
                    tx,
                    memory,
                    now_text=utc_storage(child_runtime.clock.now()),
                    child_write_proof=proof,
                )
            return _replace_memory_record(
                tx,
                actual_target,
                actual_version,
                memory,
                now_text=utc_storage(child_runtime.clock.now()),
                preserve_valid_until=True,
                child_write_proof=proof,
            )

        with pytest.raises(PermissionError):
            await uow.run_sync(attempt)
        await uow.rollback()
    with child_runtime.engine.connect() as db:
        assert (
            tuple(db.exec_driver_sql("SELECT * FROM memory_records ORDER BY memory_id")) == before
        )
        assert (
            db.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
            ).scalar_one()
            is None
        )


def _contents(harness):
    from tuntun_contracts.memory import (
        EpisodicContent,
        PolicyContent,
        PreferenceContent,
        ProceduralContent,
        RelationalContent,
        SemanticContent,
    )

    return {
        "episodic": EpisodicContent(
            kind="episodic",
            event_summary="event",
            occurred_at=harness.clock.now(),
            participant_ids=(harness.child_id,),
        ),
        "semantic": SemanticContent(
            kind="semantic", subject="child", predicate="enjoys", object="drawing"
        ),
        "preference": PreferenceContent(
            category="voice", key="detail", value="short", strength_micros=900000
        ),
        "procedural": ProceduralContent(kind="procedural", name="bedtime", steps=("read",)),
        "relational": RelationalContent(
            kind="relational",
            subject_id=harness.child_id,
            relation="guardian",
            object_subject_id=harness.guardian_id,
        ),
        "policy": PolicyContent(kind="policy", key="volume", value=3),
    }


def _make_current_owner(harness):
    with harness.engine.begin() as db:
        db.exec_driver_sql(
            "UPDATE subjects SET profile_class='owner' WHERE id=?", (str(harness.guardian_id),)
        )
        db.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES(?,?,1,?)",
            (str(harness.household_id), str(harness.guardian_id), utc_storage(harness.clock.now())),
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "kind", ("episodic", "semantic", "preference", "procedural", "relational", "policy")
)
async def test_all_six_kinds_create_replace_with_immutable_history_and_final_claim(
    child_runtime, kind
):
    from tuntun_core.adapters.sqlcipher.child_memory_decisions import child_memory_record_authority
    from tuntun_core.services.memory.child_authority import (
        AuthenticatedChildMemoryRecordAuthority,
        MemoryChildAuthorityCommitments,
    )

    if kind in {"procedural", "relational", "policy"}:
        _make_current_owner(child_runtime)
    output, output_context = await _actual_provider_output(child_runtime)
    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
    content = _contents(child_runtime)[kind]
    draft = _alter_draft(draft, content=content)
    staged, grant, result_id, proposal = await _prepare(
        child_runtime, proposal=draft, context=context
    )
    await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
    with child_runtime.engine.connect() as db:
        original = tuple(db.exec_driver_sql("SELECT * FROM memory_record_child_authorities").one())
        deadline = db.exec_driver_sql("SELECT valid_until FROM memory_records").scalar_one()
    if kind == "episodic":
        assert deadline == utc_storage(child_runtime.clock.now() + timedelta(days=180))
    else:
        assert deadline is None
    replaced = _alter_draft(
        draft,
        proposal_id=uuid4(),
        idempotency_key=uuid4(),
        operation="replace",
        target_memory_id=result_id,
        expected_version=1,
    )
    staged2, grant2, _, _ = await _prepare(child_runtime, proposal=replaced, context=context)
    await child_runtime.runtime.action_mutations.execute(staged2.proposal_id, grant2)
    with child_runtime.engine.connect() as db:
        assert (
            tuple(
                db.exec_driver_sql(
                    "SELECT * FROM memory_record_child_authorities WHERE memory_version=1"
                ).one()
            )
            == original
        )
        assert (
            db.exec_driver_sql("SELECT count(*) FROM memory_record_child_authorities").scalar_one()
            == 2
        )
        assert db.exec_driver_sql("SELECT version,valid_until FROM memory_records").one() == (
            2,
            deadline,
        )
        assert (
            db.exec_driver_sql(
                "PRAGMA foreign_key_check(memory_record_child_authorities)"
            ).fetchall()
            == []
        )
    async with child_runtime.factory() as uow:
        signed_json = await uow.run_sync(
            lambda tx: child_memory_record_authority(tx, result_id, 2).model_dump_json()
        )
        await uow.rollback()
    commitments = MemoryChildAuthorityCommitments(
        child_runtime.runtime.action_parameter_commitments
    )
    signed = AuthenticatedChildMemoryRecordAuthority.model_validate_json(signed_json, strict=True)
    unsigned = commitments.require_record(signed)
    commitments.require_final_claim(content, unsigned)
    with pytest.raises(PermissionError):
        commitments.require_final_claim(
            _contents(child_runtime)["preference"].model_copy(update={"value": "forged"}), unsigned
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("decision", ("edit", "reject"))
@pytest.mark.parametrize("kind", ("preference", "policy"))
async def test_edit_and_reject_exact_results(child_runtime, decision, kind):
    import json

    output, output_context = await _actual_provider_output(child_runtime)
    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
    if kind == "policy":
        _make_current_owner(child_runtime)
        draft = _alter_draft(draft, content=_contents(child_runtime)[kind])
    edit = _contents(child_runtime)[kind] if decision == "edit" else None
    if kind == "policy" and edit is not None:
        edit = edit.model_copy(update={"value": 4})
    staged, grant, _, proposal = await _prepare(
        child_runtime,
        edited=edit,
        decision="reject" if decision == "reject" else "approve",
        proposal=draft,
        context=context,
    )
    await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
    with child_runtime.engine.connect() as db:
        if decision == "reject":
            assert db.exec_driver_sql("SELECT count(*) FROM memory_records").scalar_one() == 0
            assert (
                db.exec_driver_sql(
                    "SELECT count(*) FROM memory_record_child_authorities"
                ).scalar_one()
                == 0
            )
            assert (
                db.exec_driver_sql("SELECT status FROM memory_proposals").scalar_one() == "rejected"
            )
        else:
            assert (
                db.exec_driver_sql(
                    "SELECT decision_kind FROM memory_record_child_authorities"
                ).scalar_one()
                == "edit_approve"
            )
            assert json.loads(
                db.exec_driver_sql("SELECT content_json FROM memory_records").scalar_one()
            ) == edit.model_dump(mode="json")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "failure",
    (
        "pin",
        "recovery",
        "generation",
        "guardian_generation",
        "receipt",
        "expired",
        "proposal_hmac",
        "proposal_kind",
        "content",
        "floor_downgrade",
        "current_adult",
        "wrong_grant_subject",
    ),
)
async def test_changed_authority_denies_and_rolls_back_consumption(
    child_runtime, failure, monkeypatch
):
    from sqlalchemy import event
    from tuntun_core.adapters.sqlcipher.child_memory_decisions import SqlChildMemoryDecisionService

    staged, grant, _, _ = await _prepare(child_runtime)
    if failure == "receipt":
        child_runtime.clock.current += timedelta(seconds=1)
        await _replace_consent_through_real_service(child_runtime, child_runtime.guardian_id, 1)
    with child_runtime.engine.begin() as db:
        if failure in {"pin", "recovery"}:
            db.exec_driver_sql(
                "UPDATE authentication_grants SET assurance=?,assurance_source=? WHERE id=?",
                (f"{failure}_verified", failure, str(grant)),
            )
        elif failure == "generation":
            db.exec_driver_sql(
                "UPDATE subjects SET authority_generation=2 WHERE id=?",
                (str(child_runtime.child_id),),
            )
        elif failure == "guardian_generation":
            db.exec_driver_sql(
                "UPDATE subjects SET guardian_generation=2 WHERE id=?",
                (str(child_runtime.child_id),),
            )
        elif failure == "expired":
            child_runtime.clock.current += timedelta(minutes=16)
        elif failure == "proposal_hmac":
            db.exec_driver_sql(
                "UPDATE memory_proposal_child_authorities SET "
                "commitment_json=replace(commitment_json,'HMAC-SHA-256','sha256')"
            )
        elif failure == "content":
            db.exec_driver_sql(
                "UPDATE memory_proposals SET content_json=replace(content_json,'brief','forged')"
            )
        elif failure == "proposal_kind":
            db.exec_driver_sql("UPDATE memory_proposals SET kind='semantic'")
        elif failure == "floor_downgrade":
            db.exec_driver_sql("UPDATE action_proposals SET required_assurance='pin_verified'")
        elif failure == "current_adult":
            db.exec_driver_sql(
                "UPDATE subjects SET profile_class='adult',guardian_id=NULL,"
                "guardian_generation=0 WHERE id=?",
                (str(child_runtime.child_id),),
            )
        elif failure == "wrong_grant_subject":
            db.exec_driver_sql(
                "UPDATE authentication_grants SET subject_id=? WHERE id=?",
                (str(child_runtime.child_id), str(grant)),
            )
    writer_calls = []
    consumed = []
    pending_body_selects = []
    original_decide = SqlChildMemoryDecisionService.decide_in_uow

    async def observe_writer(self, *args, **kwargs):
        writer_calls.append(True)
        return await original_decide(self, *args, **kwargs)

    def observe(connection, cursor, statement, parameters, context, executemany):
        sql = statement.lower().strip()
        if sql.startswith("update authentication_grants set consumed_at"):
            consumed.append(sql)
        if sql.startswith("select") and "from memory_proposals" in sql and "content_json" in sql:
            pending_body_selects.append(sql)

    monkeypatch.setattr(SqlChildMemoryDecisionService, "decide_in_uow", observe_writer)
    event.listen(child_runtime.engine, "after_cursor_execute", observe)
    try:
        with pytest.raises((PermissionError, ValueError)):
            await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
    finally:
        event.remove(child_runtime.engine, "after_cursor_execute", observe)
    with child_runtime.engine.connect() as db:
        assert (
            db.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
            ).scalar_one()
            is None
        )
        assert db.exec_driver_sql("SELECT status FROM action_proposals").scalar_one() == "pending"
        assert db.exec_driver_sql("SELECT status FROM memory_proposals").scalar_one() == "pending"
        assert db.exec_driver_sql("SELECT count(*) FROM memory_records").scalar_one() == 0
        assert (
            db.exec_driver_sql("SELECT count(*) FROM memory_record_child_authorities").scalar_one()
            == 0
        )
        assert db.exec_driver_sql("SELECT count(*) FROM action_receipts").scalar_one() == 0
    if failure in {"generation", "guardian_generation", "current_adult"}:
        assert writer_calls and consumed
    if failure in {"generation", "guardian_generation", "receipt", "current_adult"}:
        assert pending_body_selects == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("kind", "decision", "stored_kind"),
    (
        ("procedural", "approve", None),
        ("procedural", "edit", None),
        ("relational", "approve", None),
        ("relational", "edit", None),
        ("policy", "approve", None),
        ("policy", "edit", None),
        ("policy", "reject", None),
        ("policy", "approve", "preference"),
        ("policy", "edit", "preference"),
        ("policy", "reject", "preference"),
    ),
)
@pytest.mark.parametrize("guardian_class", ("adult", "owner"))
async def test_owner_only_content_requires_actual_current_owner(
    child_runtime, kind, decision, stored_kind, guardian_class, monkeypatch
):
    from sqlalchemy import event
    from tuntun_core.adapters.sqlcipher.child_memory_decisions import SqlChildMemoryDecisionService

    output, output_context = await _actual_provider_output(child_runtime)
    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
    draft = _alter_draft(draft, content=_contents(child_runtime)[kind])
    staged, grant, _, _ = await _prepare(
        child_runtime,
        proposal=draft,
        context=context,
        edited=(_contents(child_runtime)["preference"] if stored_kind else draft.content)
        if decision == "edit"
        else None,
        decision="reject" if decision == "reject" else "approve",
    )
    with child_runtime.engine.begin() as db:
        db.exec_driver_sql(
            "UPDATE subjects SET profile_class=? WHERE id=?",
            (guardian_class, str(child_runtime.guardian_id)),
        )
        if stored_kind is not None:
            db.exec_driver_sql("UPDATE memory_proposals SET kind=?", (stored_kind,))
        before_audits = tuple(db.exec_driver_sql("SELECT * FROM audit_receipts ORDER BY id"))
    writer_calls, consumed, pending_body_selects = [], [], []
    original_decide = SqlChildMemoryDecisionService.decide_in_uow

    async def observe_writer(self, *args, **kwargs):
        writer_calls.append(True)
        return await original_decide(self, *args, **kwargs)

    def observe(connection, cursor, statement, parameters, context, executemany):
        sql = statement.lower().strip()
        if sql.startswith("update authentication_grants set consumed_at"):
            consumed.append(sql)
        if sql.startswith("select") and "from memory_proposals" in sql and "content_json" in sql:
            pending_body_selects.append(sql)

    monkeypatch.setattr(SqlChildMemoryDecisionService, "decide_in_uow", observe_writer)
    event.listen(child_runtime.engine, "after_cursor_execute", observe)
    denial = None
    try:
        try:
            await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
        except PermissionError as error:
            denial = error
    finally:
        event.remove(child_runtime.engine, "after_cursor_execute", observe)
    assert writer_calls and consumed
    assert pending_body_selects == []
    expected_denial = (
        "child memory proposal kind changed" if stored_kind else "current_owner_guardian_required"
    )
    assert denial is not None and str(denial) == expected_denial
    with child_runtime.engine.connect() as db:
        assert (
            db.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
            ).scalar_one()
            is None
        )
        assert db.exec_driver_sql("SELECT status FROM action_proposals").scalar_one() == "pending"
        assert db.exec_driver_sql("SELECT status FROM memory_proposals").scalar_one() == "pending"
        for table in ("memory_records", "memory_record_child_authorities", "action_receipts"):
            assert db.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar_one() == 0
        assert (
            tuple(db.exec_driver_sql("SELECT * FROM audit_receipts ORDER BY id")) == before_audits
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("substitution", ("missing", "invalid", "different"))
async def test_constructed_original_kind_evidence_denies_before_body(child_runtime, substitution):
    from contextlib import nullcontext

    from sqlalchemy import event
    from tuntun_contracts.memory import DecideMemoryProposal

    _make_current_owner(child_runtime)
    output, output_context = await _actual_provider_output(child_runtime)
    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
    draft = _alter_draft(draft, content=_contents(child_runtime)["policy"])
    staged, grant, _, _ = await _prepare(child_runtime, proposal=draft, context=context)
    with child_runtime.engine.begin() as db:
        db.exec_driver_sql("UPDATE memory_proposals SET kind='preference'")
        before_audits = tuple(db.exec_driver_sql("SELECT * FROM audit_receipts ORDER BY id"))
    original = staged.validated
    evidence = original.draft.child_decision_evidence
    fields = {name: getattr(evidence, name) for name in type(evidence).model_fields}
    if substitution == "missing":
        fields.pop("original_kind", None)
    else:
        fields["original_kind"] = "working" if substitution == "invalid" else "preference"
    changed = original.model_copy(
        update={
            "draft": original.draft.model_copy(
                update={
                    "child_decision_evidence": ChildMemoryDecisionEvidence.model_construct(**fields)
                }
            )
        }
    )
    pending_body_selects, consumed = [], []

    def observe(connection, cursor, statement, parameters, context, executemany):
        sql = statement.lower().strip()
        if sql.startswith("update authentication_grants set consumed_at"):
            consumed.append(sql)
        if sql.startswith("select") and "from memory_proposals" in sql and "content_json" in sql:
            pending_body_selects.append(sql)

    event.listen(child_runtime.engine, "after_cursor_execute", observe)
    try:
        async with child_runtime.factory() as uow:
            auth = await child_runtime.runtime.action_mutations._authentication.consume_in_uow(
                uow, grant, original.binding
            )
            with (
                pytest.warns(UserWarning, match="Pydantic serializer warnings")
                if substitution in {"missing", "invalid"}
                else nullcontext(),
                pytest.raises((PermissionError, ValueError)),
            ):
                await child_runtime.runtime.memory_proposals.decide_in_uow(
                    uow,
                    DecideMemoryProposal(
                        proposal_id=draft.proposal_id,
                        decision="approve",
                        edited_content=None,
                        expected_version=1,
                        decision_parameter_commitment=original.binding.parameter_commitment,
                    ),
                    auth,
                    action=changed,
                )
            await uow.rollback()
    finally:
        event.remove(child_runtime.engine, "after_cursor_execute", observe)
    assert consumed
    assert pending_body_selects == []
    with child_runtime.engine.connect() as db:
        assert (
            db.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
            ).scalar_one()
            is None
        )
        assert db.exec_driver_sql("SELECT status FROM action_proposals").scalar_one() == "pending"
        assert db.exec_driver_sql("SELECT status FROM memory_proposals").scalar_one() == "pending"
        for table in ("memory_records", "memory_record_child_authorities", "action_receipts"):
            assert db.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar_one() == 0
        assert (
            tuple(db.exec_driver_sql("SELECT * FROM audit_receipts ORDER BY id")) == before_audits
        )


@pytest.mark.asyncio
async def test_fault_after_observed_consumption_rolls_back_every_write(child_runtime):
    from sqlalchemy import event

    staged, grant, _, _ = await _prepare(child_runtime)
    observations = []

    def inject(connection, cursor, statement, parameters, context, executemany):
        sql = statement.lower()
        if sql.startswith("update authentication_grants set consumed_at"):
            observations.append("consumed")
        if sql.startswith("insert into memory_record_child_authorities"):
            assert observations == ["consumed"]
            assert (
                connection.exec_driver_sql(
                    "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
                ).scalar_one()
                is not None
            )
            observations.append("record")
        if sql.startswith("insert into memory_approval_event_evidence"):
            assert observations == ["consumed", "record"]
            observations.append("memory_event")
        if sql.startswith("insert into audit") and observations == [
            "consumed",
            "record",
            "memory_event",
        ]:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM memory_approval_event_evidence"
                ).scalar_one()
                == 1
            )
            raise RuntimeError("post-consumption audit fault")

    event.listen(child_runtime.engine, "before_cursor_execute", inject)
    try:
        with pytest.raises(RuntimeError, match="post-consumption audit fault"):
            await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
    finally:
        event.remove(child_runtime.engine, "before_cursor_execute", inject)
    assert observations == ["consumed", "record", "memory_event"]
    with child_runtime.engine.connect() as db:
        assert (
            db.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
            ).scalar_one()
            is None
        )
        assert db.exec_driver_sql("SELECT status FROM memory_proposals").scalar_one() == "pending"
        assert db.exec_driver_sql("SELECT status FROM action_proposals").scalar_one() == "pending"
        for table in (
            "memory_records",
            "memory_record_child_authorities",
            "memory_approval_event_evidence",
            "action_receipts",
        ):
            assert db.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar_one() == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("deadline_offset", (None, -1, 60))
async def test_replacement_preserves_exact_null_past_or_finite_deadline_without_old_body_read(
    child_runtime,
    deadline_offset,
):
    from sqlalchemy import event

    from tests.integration.memory.test_child_memory_proposal_authority import (
        _approved_memory,
        _insert_legacy_child_memory_fixture_sql,
    )

    memory = _approved_memory(child_runtime)
    _insert_legacy_child_memory_fixture_sql(child_runtime, memory)
    deadline = (
        None
        if deadline_offset is None
        else child_runtime.clock.now() + timedelta(days=deadline_offset)
    )
    with child_runtime.engine.begin() as db:
        db.exec_driver_sql(
            "UPDATE memory_records SET valid_until=?",
            (None if deadline is None else utc_storage(deadline),),
        )
    output, output_context = await _actual_provider_output(child_runtime)
    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
    draft = _alter_draft(
        draft, operation="replace", target_memory_id=memory.memory_id, expected_version=1
    )
    staged, grant, _, _ = await _prepare(child_runtime, proposal=draft, context=context)
    selects = []

    def observe(connection, cursor, statement, parameters, context, executemany):
        sql = statement.lower()
        if sql.startswith("select") and "from memory_records" in sql:
            assert "content_json" not in sql
            selects.append(sql)

    event.listen(child_runtime.engine, "before_cursor_execute", observe)
    try:
        await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
    finally:
        event.remove(child_runtime.engine, "before_cursor_execute", observe)
    assert selects
    with child_runtime.engine.connect() as db:
        expected = None if deadline is None else utc_storage(deadline)
        assert db.exec_driver_sql("SELECT valid_until FROM memory_records").scalar_one() == expected
        assert (
            db.exec_driver_sql(
                "SELECT valid_until FROM memory_record_child_authorities"
            ).scalar_one()
            == expected
        )


@pytest.mark.asyncio
async def test_explicit_household_all_uses_the_exact_approval_grant(child_runtime):
    from tuntun_contracts.memory import MemoryAudience

    output, output_context = await _actual_provider_output(child_runtime)
    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
    draft = _alter_draft(draft, audience=MemoryAudience.HOUSEHOLD_ALL)
    staged, grant, _, _ = await _prepare(child_runtime, proposal=draft, context=context)
    await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
    with child_runtime.engine.connect() as db:
        assert db.exec_driver_sql(
            "SELECT approval_grant_id,child_safe_audience_approval_grant_id "
            "FROM memory_record_child_authorities"
        ).one() == (str(grant), str(grant))


@pytest.mark.asyncio
@pytest.mark.parametrize("race", ("version", "deadline", "target_subject", "target_deleted"))
async def test_replacement_races_roll_back_the_real_grant(child_runtime, race):
    from tests.integration.memory.test_child_memory_proposal_authority import (
        _approved_memory,
        _insert_legacy_child_memory_fixture_sql,
    )

    memory = _approved_memory(child_runtime)
    _insert_legacy_child_memory_fixture_sql(child_runtime, memory)
    output, output_context = await _actual_provider_output(child_runtime)
    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
    draft = _alter_draft(
        draft, operation="replace", target_memory_id=memory.memory_id, expected_version=1
    )
    staged, grant, _, _ = await _prepare(child_runtime, proposal=draft, context=context)
    with child_runtime.engine.begin() as db:
        if race == "version":
            db.exec_driver_sql("UPDATE memory_records SET version=2")
        elif race == "deadline":
            db.exec_driver_sql(
                "UPDATE memory_records SET valid_until=?", (utc_storage(child_runtime.clock.now()),)
            )
        elif race == "target_subject":
            db.exec_driver_sql(
                "UPDATE memory_records SET subject_id=?", (str(child_runtime.guardian_id),)
            )
        else:
            db.exec_driver_sql(
                "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
                "deleted_proposal_id=?",
                (
                    utc_storage(child_runtime.clock.now()),
                    str(child_runtime.guardian_id),
                    str(draft.proposal_id),
                ),
            )
        before = tuple(db.exec_driver_sql("SELECT * FROM memory_records").one())
    with pytest.raises(PermissionError):
        await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
    with child_runtime.engine.connect() as db:
        assert tuple(db.exec_driver_sql("SELECT * FROM memory_records").one()) == before
        assert (
            db.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
            ).scalar_one()
            is None
        )
        assert (
            db.exec_driver_sql("SELECT count(*) FROM memory_record_child_authorities").scalar_one()
            == 0
        )


@pytest.mark.asyncio
async def test_child_action_persistence_retry_and_row_only_downgrade(child_runtime):
    staged, _, _, _ = await _prepare(child_runtime)
    binding = staged.validated.binding
    context = ProposalContext(
        household_id=binding.household_id,
        subject_id=binding.subject_id,
        actor_subject_id=binding.subject_id,
        session_id=binding.session_id,
        turn_id=binding.turn_id,
    )
    child_runtime.runtime.action_provenance.attach_local(
        staged.validated.draft,
        context,
        source_receipt_id=staged.provenance_receipt_id,
        origin="local",
    )
    assert (
        await child_runtime.runtime.action_proposals.stage(staged.validated.draft, context)
        == staged
    )
    async with child_runtime.factory() as uow:
        reloaded = await child_runtime.runtime.action_proposals.reload_validated_in_uow(
            uow, staged.proposal_id
        )
        await uow.rollback()
    assert reloaded == staged
    assert reloaded.validated.required_assurance == "passkey_verified"
    with child_runtime.engine.begin() as db:
        db.exec_driver_sql("UPDATE action_proposals SET required_assurance='pin_verified'")
    async with child_runtime.factory() as uow:
        with pytest.raises(PermissionError, match="action_proposal_projection_mismatch"):
            await child_runtime.runtime.action_proposals.reload_validated_in_uow(
                uow, staged.proposal_id
            )
        await uow.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ("missing_evidence", "child_actor", "other_adult"))
async def test_actual_child_requires_evidence_and_its_current_guardian(child_runtime, case):
    actor_id = child_runtime.guardian_id
    if case == "child_actor":
        with pytest.raises(PermissionError, match="adult_local_auth_subject_required"):
            await _prepare(child_runtime, actor_id=child_runtime.child_id)
        with child_runtime.engine.connect() as db:
            assert (
                db.exec_driver_sql("SELECT count(*) FROM authentication_grants").scalar_one() == 0
            )
        return
    elif case == "other_adult":
        actor_id = uuid4()
        with child_runtime.engine.begin() as db:
            db.exec_driver_sql(
                "INSERT INTO subjects SELECT ?,household_id,guardian_id,guardian_generation,"
                "profile_class,encrypted_display_label,encrypted_persona_traits,"
                "current_consent_receipt_ids,active,authority_generation,version,"
                "next_reenrollment_reminder_at,created_at,updated_at,revoked_at "
                "FROM subjects WHERE id=?",
                (str(actor_id), str(child_runtime.guardian_id)),
            )
    staged, grant, _, _ = await _prepare(
        child_runtime, actor_id=actor_id, without_evidence=case == "missing_evidence"
    )
    with pytest.raises(PermissionError):
        await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
    with child_runtime.engine.connect() as db:
        assert (
            db.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
            ).scalar_one()
            is None
        )
        assert db.exec_driver_sql("SELECT count(*) FROM memory_records").scalar_one() == 0


@pytest.mark.asyncio
async def test_create_result_collision_rolls_back_consumption(child_runtime):
    from sqlalchemy.exc import IntegrityError

    from tests.integration.memory.test_child_memory_proposal_authority import (
        _approved_memory,
        _insert_legacy_child_memory_fixture_sql,
    )

    staged, grant, result_id, _ = await _prepare(child_runtime)
    _insert_legacy_child_memory_fixture_sql(
        child_runtime, _approved_memory(child_runtime, memory_id=result_id)
    )
    with pytest.raises(IntegrityError):
        await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
    with child_runtime.engine.connect() as db:
        assert (
            db.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
            ).scalar_one()
            is None
        )
        assert db.exec_driver_sql("SELECT count(*) FROM memory_records").scalar_one() == 1
        assert (
            db.exec_driver_sql("SELECT count(*) FROM memory_record_child_authorities").scalar_one()
            == 0
        )
