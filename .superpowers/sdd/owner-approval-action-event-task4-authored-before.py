"""Authored closure-adapter witnesses; no runtime verification claimed yet.

These use actual request staging and event storage, not semantic action acceptance.
The later handler tests must separately prove atomic authority revocation.
"""

from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from tuntun_core.adapters.sqlcipher.approval_action_history import SqlActionApprovalClosureWriter
from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
from tuntun_core.services.actions.approval_evidence import (
    ApprovalDecisionEvidence,
    CommitmentValue,
    SealedApprovalEvidence,
)

from tests.integration.actions.test_external_execution import _seed_owner_authority
from tests.integration.data_lifecycle.test_export_delete import _insert_lifecycle_subject
from tests.integration.storage import test_owner_approval_evidence_producers as support
from tests.integration.storage.test_owner_approval_evidence_producers import (
    head_sqlcipher_engine as head_sqlcipher_engine,
)
from tests.integration.storage.test_owner_approval_evidence_producers import (
    production as production,
)

pytestmark = pytest.mark.asyncio


def _writer():
    commitments = support._signer()
    return SqlActionApprovalClosureWriter(
        evidence=ApprovalEvidenceRepository(commitments=commitments), commitments=commitments
    )


async def _stage(h, *, generation=None, actorless=False):
    if generation is not None:
        async with h.factory() as uow:
            changed = await uow.run_sync(
                lambda tx: (
                    tx.exec_driver_sql(
                        "UPDATE subjects SET authority_generation=? WHERE id=?",
                        (generation, str(h.actor)),
                    ).rowcount
                )
            )
            assert changed == 1
            await uow.commit()
    context = support._context_for(h, actorless=actorless)
    draft = support._action(h, "sensitive_change" if actorless else "budget")
    await support._attach(h, draft, context)
    staged = await h.runtime.action_proposals.stage(draft, context)
    sealed = await support._sealed(h, "action", draft.proposal_id)
    request = support._open(sealed)
    assert request.key.request_id == staged.proposal_id
    if generation is not None:
        assert request.actor_authority_generation == generation
    return staged, request, sealed


def _snapshot(tx):
    return (
        tuple(
            tuple(row)
            for row in tx.exec_driver_sql(
                "SELECT id,household_id,subject_id,subject_authority_generation,status,"
                "execution_receipt_id,approval_evidence_format,policy_version "
                "FROM action_proposals ORDER BY id"
            )
        ),
        tuple(
            tuple(row)
            for row in tx.exec_driver_sql(
                "SELECT request_id,request_version,payload,key_id,mac "
                "FROM action_approval_request_evidence ORDER BY request_id"
            )
        ),
        tuple(
            tuple(row)
            for row in tx.exec_driver_sql(
                "SELECT request_id,request_version,record_kind,payload,key_id,mac "
                "FROM action_approval_event_evidence ORDER BY request_id,record_kind"
            )
        ),
    )


def _stored(h):
    with h.engine.connect() as tx:
        return _snapshot(tx)


def _opened_events(rows):
    result = {}
    signer = support._signer()
    for request_id, version, kind, payload, key_id, mac in rows:
        envelope = SealedApprovalEvidence(payload, CommitmentValue("HMAC-SHA-256", key_id, mac))
        value = (
            signer.open_decision(envelope) if kind == "decision" else signer.open_closure(envelope)
        )
        assert value.key.request_id == UUID(request_id) and value.key.version == version
        result[(UUID(request_id), kind)] = value
    return result


async def _close(h, uow, *, threshold=7, at=None):
    closed_at = h.clock.now() + timedelta(seconds=2) if at is None else at
    await uow.run_sync(
        lambda tx: _writer().close_pending_actor_requests_in_tx(
            tx,
            household_id=h.household,
            actor_subject_id=h.actor,
            through_generation=threshold,
            closed_at=closed_at,
        )
    )


async def test_exact_scope_generation_and_status_selection_without_backfill(production):
    h = production
    older = await _stage(h, generation=6)
    equal = await _stage(h, generation=7)
    legacy = await _stage(h)
    expired = await _stage(h)
    executed = await _stage(h)
    newer = await _stage(h, generation=8)
    actorless = await _stage(h, actorless=True)
    other_actor = uuid4()
    with h.engine.begin() as tx:
        _insert_lifecycle_subject(
            tx, household_id=h.household, subject_id=other_actor, authority_generation=7
        )
    peer = SimpleNamespace(**(vars(h) | {"actor": other_actor}))
    peer_request = await _stage(peer)
    household, actor, session = _seed_owner_authority(h.engine)
    elsewhere = SimpleNamespace(
        **(vars(h) | {"household": household, "actor": actor, "session": session})
    )
    other_household = await _stage(elsewhere)
    excluded = (legacy, expired, executed, newer, actorless, peer_request, other_household)
    baseline = _stored(h)
    async with h.factory() as uow:
        try:

            def configure(tx):
                tx.exec_driver_sql(
                    "DELETE FROM action_approval_request_evidence WHERE request_id=?",
                    (str(legacy[0].proposal_id),),
                )
                tx.exec_driver_sql(
                    "UPDATE action_proposals SET approval_evidence_format=0 WHERE id=?",
                    (str(legacy[0].proposal_id),),
                )
                tx.exec_driver_sql(
                    "UPDATE action_proposals SET status='expired' WHERE id=?",
                    (str(expired[0].proposal_id),),
                )

            await uow.run_sync(configure)
            # Exact real receipt storage/transition; not a provider execution claim.
            receipt = h.runtime.action_receipts.executed(
                executed[0].validated, provider_name="test"
            )
            await uow.action_receipts.add_or_get_exact(receipt)
            await uow.action_proposals.mark_executed(executed[0].proposal_id, receipt.receipt_id)
            before = await uow.run_sync(_snapshot)
            await _close(h, uow)
            after = await uow.run_sync(_snapshot)
            assert after[:2] == before[:2]  # source/status and all request bytes unchanged
            events = _opened_events(after[2])
            assert set(events) == {(item[0].proposal_id, "closure") for item in (older, equal)}
            for item in (older, equal):
                closure = events[(item[0].proposal_id, "closure")]
                assert closure.cause == "subject_revoked" and closure.actor_subject_id is None
                assert closure.closed_at == h.clock.now() + timedelta(seconds=2)
                assert (
                    closure.request_commitment == support._signer().seal_request(item[1]).commitment
                )
            assert all((item[0].proposal_id, "closure") not in events for item in excluded)
            assert {row[0]: row[4] for row in after[0]}[str(equal[0].proposal_id)] == "pending"
            # Closure is historical metadata, never a current-generation admission bypass.
            with pytest.raises(PermissionError, match="current_subject_authority_required"):
                await h.runtime.action_proposals.require_pending_current_in_uow(
                    uow, equal[0].proposal_id, equal[0].validated.binding
                )
        finally:
            await uow.rollback()
    assert _stored(h) == baseline


@pytest.mark.parametrize("threshold", [2**63, 2**80])
async def test_threshold_above_sqlite_integer_max_preserves_positive_integer_domain(
    production, threshold
):
    h = production
    staged, request, _ = await _stage(h, generation=2**63 - 1)
    baseline = _stored(h)
    async with h.factory() as uow:
        try:
            await _close(h, uow, threshold=threshold)
            after = await uow.run_sync(_snapshot)
            assert after[:2] == baseline[:2]
            (closure,) = _opened_events(after[2]).values()
            assert closure.key == request.key
            assert closure.request_commitment == support._signer().seal_request(request).commitment
            assert closure.key.request_id == staged.proposal_id
        finally:
            await uow.rollback()
    assert _stored(h) == baseline


@pytest.mark.parametrize(
    "damage", ["missing", "bad_mac", "crosslink", "source_drift", "generation_drift"]
)
async def test_selected_format_one_integrity_failure_rolls_back_all_closures(production, damage):
    h = production
    good = await _stage(h)
    bad = await _stage(h)
    baseline = _stored(h)
    async with h.factory() as uow:
        try:

            def corrupt(tx):
                if damage == "generation_drift":
                    tx.exec_driver_sql(
                        "UPDATE action_proposals SET subject_authority_generation=6 WHERE id=?",
                        (str(bad[0].proposal_id),),
                    )
                    return
                if damage == "source_drift":
                    tx.exec_driver_sql(
                        "UPDATE action_proposals SET policy_version='different-policy' WHERE id=?",
                        (str(bad[0].proposal_id),),
                    )
                    return
                tx.exec_driver_sql(
                    "DELETE FROM action_approval_request_evidence WHERE request_id=?",
                    (str(bad[0].proposal_id),),
                )
                if damage == "missing":
                    return
                payload, key_id, mac = good[2] if damage == "crosslink" else bad[2]
                if damage == "bad_mac":
                    mac = ("A" if mac[0] != "A" else "B") + mac[1:]
                tx.exec_driver_sql(
                    "INSERT INTO action_approval_request_evidence "
                    "(request_id,request_version,payload,key_id,mac) VALUES (?,1,?,?,?)",
                    (str(bad[0].proposal_id), payload, key_id, mac),
                )

            await uow.run_sync(corrupt)
            damaged = await uow.run_sync(_snapshot)
            assert damaged != baseline
            with pytest.raises((TypeError, ValueError, PermissionError)):
                await _close(h, uow)
            # No assumption about unspecified SQL row order or number of partial inserts.
            assert (await uow.run_sync(_snapshot))[:2] == damaged[:2]
        finally:
            await uow.rollback()
    assert _stored(h) == baseline


async def test_elapsed_but_still_pending_request_is_not_silently_excluded(production):
    h = production
    staged, request, _ = await _stage(h)
    baseline = _stored(h)
    closed_at = request.expires_at + timedelta(seconds=1)
    async with h.factory() as uow:
        try:
            await _close(h, uow, at=closed_at)
            after = await uow.run_sync(_snapshot)
            assert after[:2] == baseline[:2]
            assert after[0][0][4] == "pending"
            closure = _opened_events(after[2])[(staged.proposal_id, "closure")]
            assert closure.closed_at == closed_at
        finally:
            await uow.rollback()
    assert _stored(h) == baseline


async def test_existing_first_decision_and_first_closure_are_byte_preserved(production):
    h = production
    staged, request, sealed = await _stage(h)
    commitments = support._signer()
    repository = ApprovalEvidenceRepository(commitments=commitments)
    # A real stored immutable event fixture, not a real-grant/provider acceptance witness.
    decision = ApprovalDecisionEvidence(
        key=request.key,
        household_id=request.household_id,
        request_commitment=commitments.seal_request(request).commitment,
        decision="approved",
        cause="accepted_action",
        actor_subject_id=request.actor_subject_id,
        reviewed_at=request.created_at + timedelta(seconds=1),
        grant_consumed_at=request.created_at + timedelta(seconds=1),
        grant_id=uuid4(),
        decision_action_id=staged.proposal_id,
        claim_id=uuid4(),
        receipt_id=None,
        enrollment_id=None,
    )
    async with h.factory() as uow:
        await repository.put_decision_in_uow(uow, decision)
        await uow.commit()
    baseline = _stored(h)
    async with h.factory() as uow:
        try:
            await _close(h, uow)
            first = await uow.run_sync(_snapshot)
            assert next(row for row in first[2] if row[2] == "decision") == baseline[2][0]
            opened = _opened_events(first[2])
            assert opened[(staged.proposal_id, "decision")] == decision
            await _close(h, uow, at=h.clock.now() + timedelta(seconds=4))
            assert await uow.run_sync(_snapshot) == first
            assert first[:2] == baseline[:2]
            assert first[0][0][4] == "pending"
            assert await repository.load_request_data_in_uow(uow, request.key) == sealed
        finally:
            await uow.rollback()
    assert _stored(h) == baseline
