"""Actual action acceptance must retain its original authenticated decision."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest
import pytest_asyncio
from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
from tuntun_core.services.actions.approval_evidence import (
    ApprovalClosureEvidence,
    ApprovalRequestKey,
    CommitmentValue,
    SealedApprovalEvidence,
)
from tuntun_core.services.actions.executor import PreparedExternalExecution
from tuntun_core.services.storage_time import parse_utc_storage

from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import require_owner_observation
from tests.integration.actions import test_external_execution as external
from tests.integration.actions.test_external_execution import (
    head_sqlcipher_engine as head_sqlcipher_engine,
)
from tests.integration.storage.test_owner_approval_evidence_producers import _signer
from tests.integration.storage.test_owner_approval_views import (
    _accepted_owner_memory_harness,
)
from tests.integration.storage.test_owner_memory_mutations import (
    _prepare,
    _verify,
)

pytest_plugins = ("tests.owner_lockout_support",)


@pytest_asyncio.fixture
async def action_history(head_sqlcipher_engine):
    engine = head_sqlcipher_engine
    household, subject, session = external._seed_owner_authority(engine)
    environment = external._build_environment(engine)
    try:
        proposal = await external._stage_reachy_gesture_test(
            environment,
            household_id=household,
            subject_id=subject,
            session_id=session,
        )
        yield SimpleNamespace(engine=engine, env=environment, proposal=proposal)
    finally:
        await environment.factory.aclose()


def _event_data(tx, proposal_id):
    return tuple(
        tuple(row)
        for row in tx.exec_driver_sql(
            "SELECT record_kind,payload,key_id,mac FROM action_approval_event_evidence "
            "WHERE request_id=? ORDER BY record_kind",
            (str(proposal_id),),
        ).fetchall()
    )


def _events(engine, proposal_id):
    with engine.connect() as connection:
        return _event_data(connection, proposal_id)


def _decision(rows):
    assert len(rows) == 1
    kind, payload, key_id, mac = rows[0]
    assert kind == "decision"
    return _signer().open_decision(
        SealedApprovalEvidence(payload, CommitmentValue("HMAC-SHA-256", key_id, mac))
    )


def _grant_consumed(engine, grant_id):
    with engine.connect() as connection:
        return connection.exec_driver_sql(
            "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant_id),)
        ).scalar_one()


async def _prepare_external(harness, grant_id, *, commit=True):
    async with harness.env.mutation_scope.open() as uow:
        prepared = await harness.env.coordinator.execute_in_uow(
            uow, harness.proposal.proposal_id, grant_id
        )
        assert type(prepared) is PreparedExternalExecution
        rows = await uow.run_sync(lambda tx: _event_data(tx, harness.proposal.proposal_id))
        if commit:
            await uow.commit()
        else:
            await uow.rollback()
    return prepared, rows


@pytest.mark.asyncio
async def test_issued_only_grant_does_not_approve(action_history):
    h = action_history
    grant = await external._confirmed_grant(h.env.authentication, h.proposal)
    assert _grant_consumed(h.engine, grant) is None
    assert _events(h.engine, h.proposal.proposal_id) == ()
    assert h.env.provider.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("bad", [False, True])
async def test_initial_retained_closure_denies_before_actual_grant_consume_and_dispatch(
    action_history, monkeypatch, bad
):
    h = action_history
    grant = await external._confirmed_grant(h.env.authentication, h.proposal)
    signer = _signer()
    repo = ApprovalEvidenceRepository(commitments=signer)
    async with h.env.factory() as uow:
        request = await repo.require_existing_request_in_uow(
            uow,
            key=ApprovalRequestKey("action", h.proposal.proposal_id, 1),
            household_id=h.proposal.validated.binding.household_id,
        )
        assert request is not None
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
        await uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "INSERT INTO action_approval_event_evidence "
                    "(request_id,request_version,record_kind,payload,key_id,mac) "
                    "VALUES (?,1,'closure',?,?,?)",
                    (
                        str(request.key.request_id),
                        closure.payload + (b" " if bad else b""),
                        closure.commitment.key_id,
                        closure.commitment.value_b64,
                    ),
                ).rowcount
            )
        )
        await uow.commit()
    retained = _events(h.engine, h.proposal.proposal_id)
    calls = []
    original_consume = type(h.env.authentication).consume_in_uow

    async def consume(self, *args, **kwargs):
        calls.append(args)
        return await original_consume(self, *args, **kwargs)

    monkeypatch.setattr(type(h.env.authentication), "consume_in_uow", consume)
    with pytest.raises((PermissionError, ValueError)):
        await h.env.coordinator.execute(h.proposal.proposal_id, grant)
    assert calls == [] and h.env.provider.calls == []
    assert _grant_consumed(h.engine, grant) is None
    assert _events(h.engine, h.proposal.proposal_id) == retained


@pytest.mark.asyncio
@pytest.mark.parametrize("damage", ["missing", "bad"])
async def test_real_cleanup_requires_original_history_and_preserves_provider_failure(
    action_history, monkeypatch, damage
):
    h = action_history
    grant = await external._confirmed_grant(h.env.authentication, h.proposal)
    prepared, _ = await _prepare_external(h, grant)
    primary = RuntimeError("synthetic provider failure after send")
    original_execute = h.env.provider.execute

    async def fail(proposal, auth):
        await original_execute(proposal, auth)
        retained = _events(h.engine, h.proposal.proposal_id)
        with h.engine.begin() as tx:
            tx.exec_driver_sql(
                "DELETE FROM action_approval_event_evidence WHERE request_id=?",
                (str(h.proposal.proposal_id),),
            )
            if damage == "bad":
                kind, payload, key_id, mac = retained[0]
                tx.exec_driver_sql(
                    "INSERT INTO action_approval_event_evidence "
                    "(request_id,request_version,record_kind,payload,key_id,mac) "
                    "VALUES (?,1,?,?,?,?)",
                    (str(h.proposal.proposal_id), kind, payload + b" ", key_id, mac),
                )
        raise primary

    monkeypatch.setattr(h.env.provider, "execute", fail)
    with pytest.raises(
        PermissionError, match="execution_ambiguous_requires_reconciliation"
    ) as caught:
        await h.env.coordinator.complete_post_commit(prepared.claim_id)
    assert caught.value.__cause__ is primary
    assert any("failed to persist ambiguous" in note for note in primary.__notes__)
    _, claim, receipt = await external._load_finished_state_allowing_missing_receipt(
        h.env.factory, h.env.proposals, h.proposal.proposal_id
    )
    assert claim.state == "sent" and receipt is None
    assert len(h.env.provider.calls) == 1
    remaining = _events(h.engine, h.proposal.proposal_id)
    if damage == "missing":
        assert remaining == ()
    else:
        assert remaining[0][1].endswith(b" ")


@pytest.mark.asyncio
async def test_external_acceptance_is_signed_before_any_dispatch_and_never_replaced(action_history):
    h = action_history
    original = await external._confirmed_grant(h.env.authentication, h.proposal)
    prepared, inside = await _prepare_external(h, original)
    retained = _events(h.engine, h.proposal.proposal_id)
    assert retained == inside
    decision = _decision(retained)
    assert decision.key.request_id == h.proposal.proposal_id
    assert decision.decision_action_id == h.proposal.proposal_id
    assert decision.cause == "accepted_action" and decision.decision == "approved"
    assert decision.grant_id == original
    assert decision.grant_consumed_at == parse_utc_storage(_grant_consumed(h.engine, original))
    assert decision.claim_id == prepared.claim_id
    assert decision.receipt_id is None and decision.enrollment_id is None
    staged, claim, receipt = await external._load_finished_state_allowing_missing_receipt(
        h.env.factory, h.env.proposals, h.proposal.proposal_id
    )
    assert staged.status == "pending" and claim.state == "pending" and receipt is None
    assert h.env.provider.calls == []

    resumed, _ = await _prepare_external(h, original)
    assert resumed.claim_id == prepared.claim_id and not resumed.claim_created
    assert _events(h.engine, h.proposal.proposal_id) == retained
    receipt = await h.env.coordinator.complete_post_commit(prepared.claim_id)
    assert receipt.proposal_id == h.proposal.proposal_id
    assert len(h.env.provider.calls) == 1
    assert _events(h.engine, h.proposal.proposal_id) == retained
    retry = await external._confirmed_grant(h.env.authentication, h.proposal)
    assert retry != original
    assert await h.env.coordinator.execute(h.proposal.proposal_id, retry) == receipt
    assert _grant_consumed(h.engine, retry) is not None
    assert _events(h.engine, h.proposal.proposal_id) == retained
    assert len(h.env.provider.calls) == 1


@pytest.mark.asyncio
async def test_external_initial_acceptance_rollback_leaves_no_decision_or_consumption(
    action_history,
):
    h = action_history
    grant = await external._confirmed_grant(h.env.authentication, h.proposal)
    _, inside = await _prepare_external(h, grant, commit=False)
    assert _decision(inside).grant_id == grant
    assert _events(h.engine, h.proposal.proposal_id) == ()
    assert _grant_consumed(h.engine, grant) is None
    async with h.env.factory() as uow:
        assert await uow.action_execution_claims.get_by_proposal(h.proposal.proposal_id) is None
        await uow.rollback()
    assert h.env.provider.calls == []


@pytest.mark.asyncio
async def test_cancel_after_real_acceptance_before_commit_rolls_back(action_history):
    h = action_history
    grant = await external._confirmed_grant(h.env.authentication, h.proposal)
    accepted = asyncio.Event()
    release = asyncio.Event()
    task = None
    waiter = None

    async def execute():
        async with h.env.mutation_scope.open() as uow:
            await h.env.coordinator.execute_in_uow(uow, h.proposal.proposal_id, grant)
            rows = await uow.run_sync(lambda tx: _event_data(tx, h.proposal.proposal_id))
            assert _decision(rows).grant_id == grant
            accepted.set()
            await release.wait()
            await uow.commit()

    try:
        task = asyncio.create_task(execute())
        waiter = asyncio.create_task(accepted.wait())
        done, _ = await asyncio.wait(
            {task, waiter}, timeout=10, return_when=asyncio.FIRST_COMPLETED
        )
        if task in done:
            await task
            pytest.fail("execution returned before cancellation barrier")
        assert waiter in done, "real acceptance did not reach the cancellation barrier"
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
    assert _events(h.engine, h.proposal.proposal_id) == ()
    assert _grant_consumed(h.engine, grant) is None
    async with h.env.factory() as uow:
        assert await uow.action_execution_claims.get_by_proposal(h.proposal.proposal_id) is None
        await uow.rollback()
    assert h.env.provider.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ["legacy", "missing", "bad"])
async def test_request_evidence_format_admission_is_not_silent_backfill(action_history, state):
    h = action_history
    grant = await external._confirmed_grant(h.env.authentication, h.proposal)
    async with h.env.factory() as uow:

        def alter(tx):
            tx.exec_driver_sql(
                "DELETE FROM action_approval_request_evidence WHERE request_id=?",
                (str(h.proposal.proposal_id),),
            )
            if state == "legacy":
                tx.exec_driver_sql(
                    "UPDATE action_proposals SET approval_evidence_format=0 WHERE id=?",
                    (str(h.proposal.proposal_id),),
                )
            elif state == "bad":
                tx.exec_driver_sql(
                    "INSERT INTO action_approval_request_evidence "
                    "(request_id,request_version,payload,key_id,mac) VALUES (?,1,?,?,?)",
                    (str(h.proposal.proposal_id), b"{}", "invalid-v1", "A" * 43 + "="),
                )

        await uow.run_sync(alter)
        await uow.commit()
    if state == "legacy":
        receipt = await h.env.coordinator.execute(h.proposal.proposal_id, grant)
        assert receipt.proposal_id == h.proposal.proposal_id
        assert _events(h.engine, h.proposal.proposal_id) == ()
        assert len(h.env.provider.calls) == 1
        retry = await external._confirmed_grant(h.env.authentication, h.proposal)
        assert retry != grant
        assert _grant_consumed(h.engine, retry) is None
        assert await h.env.coordinator.execute(h.proposal.proposal_id, retry) == receipt
        assert _grant_consumed(h.engine, retry) is not None
        assert len(h.env.provider.calls) == 1
        assert _events(h.engine, h.proposal.proposal_id) == ()
    else:
        with pytest.raises((ValueError, PermissionError)):
            await h.env.coordinator.execute(h.proposal.proposal_id, grant)
        assert _grant_consumed(h.engine, grant) is None
        assert h.env.provider.calls == []
        assert _events(h.engine, h.proposal.proposal_id) == ()


@pytest.mark.asyncio
@pytest.mark.parametrize("phase", ["pending", "succeeded"])
@pytest.mark.parametrize("damage", ["missing", "bad"])
async def test_format_one_replay_requires_original_decision(action_history, phase, damage):
    h = action_history
    grant = await external._confirmed_grant(h.env.authentication, h.proposal)
    prepared, rows = await _prepare_external(h, grant)
    assert _decision(rows).grant_id == grant
    if phase == "succeeded":
        await h.env.coordinator.complete_post_commit(prepared.claim_id)
    calls = len(h.env.provider.calls)
    async with h.env.factory() as uow:

        def corrupt(tx):
            tx.exec_driver_sql(
                "DELETE FROM action_approval_event_evidence WHERE request_id=?",
                (str(h.proposal.proposal_id),),
            )
            if damage == "bad":
                kind, payload, key_id, _ = rows[0]
                tx.exec_driver_sql(
                    "INSERT INTO action_approval_event_evidence "
                    "(request_id,request_version,record_kind,payload,key_id,mac) "
                    "VALUES (?,1,?,?,?,?)",
                    (str(h.proposal.proposal_id), kind, payload, key_id, "A" * 43 + "="),
                )

        await uow.run_sync(corrupt)
        await uow.commit()
    damaged = _events(h.engine, h.proposal.proposal_id)
    with pytest.raises((ValueError, PermissionError)):
        await h.env.coordinator.execute(h.proposal.proposal_id, grant)
    assert len(h.env.provider.calls) == calls
    assert _events(h.engine, h.proposal.proposal_id) == damaged


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_actual_local_memory_action_records_receipt_bound_acceptance(lockout_case):
    case = lockout_case

    async def exercise():
        h = await _accepted_owner_memory_harness(case)
        intent, idempotency, prepared = await _prepare(h)
        grant = await _verify(h, prepared, idempotency)
        receipt = await h.owner.mutations.execute(
            h.context, intent, idempotency, grant.step_up_grant_id
        )
        rows = await lockout_support._canonical_sql(
            case.factory,
            lambda tx: _event_data(tx, receipt.proposal_id),
        )
        decision = _decision(rows)
        assert decision.cause == "accepted_action" and decision.decision == "approved"
        assert decision.decision_action_id == receipt.proposal_id
        assert decision.receipt_id == receipt.receipt_id
        assert decision.claim_id is None and decision.enrollment_id is None
        assert decision.grant_id == grant.step_up_grant_id
        consumed_at = await lockout_support._canonical_sql(
            case.factory,
            lambda tx: tx.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?",
                (str(grant.step_up_grant_id),),
            ).scalar_one(),
        )
        assert decision.grant_consumed_at == parse_utc_storage(consumed_at)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
