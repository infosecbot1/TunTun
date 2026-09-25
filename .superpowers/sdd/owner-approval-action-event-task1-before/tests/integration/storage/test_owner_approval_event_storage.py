"""Real transactional event storage, not actual mutation-authority/history proof.

Authored before source release; execution waits for the root's stable SQL lane.
"""

from __future__ import annotations

import asyncio
import json
import threading
from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError
from tuntun_contracts.actions import IdentityActionDraft
from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
from tuntun_core.services.actions.approval_evidence import (
    ApprovalClosureEvidence,
    ApprovalDecisionEvidence,
    ApprovalRequestKey,
    CommitmentValue,
    SealedApprovalEvidence,
)
from tuntun_core.services.identity.runtime import PrivateCommitmentService

from tests.identity_support import task1_test_identity_keys
from tests.integration.storage import test_owner_approval_evidence_producers as support
from tests.integration.storage.test_owner_approval_evidence_producers import (
    head_sqlcipher_engine as head_sqlcipher_engine,
)
from tests.integration.storage.test_owner_approval_evidence_producers import (
    production as production,
)

INVALID = (TypeError, ValueError, PermissionError)


async def _stage(harness, namespace="action", *, enrollment=False):
    context = support._context_for(harness)
    if namespace == "memory":
        draft = support._memory(harness, context)
        await harness.runtime.memory_proposals.stage(draft, context)
    else:
        draft = support._action(harness, "identity_enrollment" if enrollment else "budget")
        if enrollment:
            draft = IdentityActionDraft.model_validate(
                draft.model_dump(mode="python")
                | {
                    "action_name": "identity.enroll",
                    "resource_id": harness.actor,
                    "subject_id": harness.actor,
                    "enrollment_id": None,
                    "modality": "face",
                    "expected_profile_version": 1,
                    "expected_consent_receipt_id": uuid4(),
                    "reenrollment_days": 30,
                }
            )
        await support._attach(harness, draft, context)
        await harness.runtime.action_proposals.stage(draft, context)
    raw = await support._sealed(harness, namespace, draft.proposal_id)
    sealed = SealedApprovalEvidence(raw[0], CommitmentValue("HMAC-SHA-256", raw[1], raw[2]))
    return support._signer().open_request(sealed), sealed


def _decision(request, sealed, *, external=False, direct=False):
    memory = request.key.namespace == "memory"
    return ApprovalDecisionEvidence(
        key=request.key,
        household_id=request.household_id,
        request_commitment=sealed.commitment,
        decision="approved",
        cause="direct_memory_decision"
        if direct
        else "memory_decision"
        if memory
        else "accepted_action",
        actor_subject_id=request.actor_subject_id,
        reviewed_at=request.created_at + timedelta(seconds=1),
        grant_consumed_at=request.created_at + timedelta(seconds=1),
        grant_id=uuid4(),
        decision_action_id=None if direct else uuid4() if memory else request.key.request_id,
        claim_id=uuid4() if external else None,
        receipt_id=None if memory or external else uuid4(),
        enrollment_id=uuid4() if request.action == "identity.enroll" else None,
    )


def _closure(request, sealed, *, cause="subject_revoked", at=None):
    return ApprovalClosureEvidence(
        key=request.key,
        household_id=request.household_id,
        request_commitment=sealed.commitment,
        cause=cause,
        actor_subject_id=None,
        closed_at=request.created_at + timedelta(seconds=2) if at is None else at,
    )


def _repo():
    return ApprovalEvidenceRepository(commitments=support._signer())


def _rows(tx, key):
    return tuple(
        tuple(row)
        for row in tx.exec_driver_sql(
            f"SELECT record_kind,payload,key_id,mac FROM {key.namespace}_approval_event_evidence "
            "WHERE request_id=? AND request_version=? ORDER BY record_kind",
            (str(key.request_id), key.version),
        ).fetchall()
    )


async def _stored(harness, key):
    async with harness.factory() as uow:
        try:
            return await uow.run_sync(lambda tx: _rows(tx, key))
        finally:
            await uow.rollback()


def _open_row(row):
    kind, payload, key_id, mac = row
    sealed = SealedApprovalEvidence(payload, CommitmentValue("HMAC-SHA-256", key_id, mac))
    return getattr(support._signer(), f"open_{kind}")(sealed)


async def _put(harness, value, *, kind="decision", commit=True):
    async with harness.factory() as uow:
        try:
            result = await getattr(_repo(), f"put_{kind}_in_uow")(uow, value)
            assert result is None
            if commit:
                await uow.commit()
        finally:
            if not commit:
                await uow.rollback()


def _insert_raw(tx, key, kind, sealed):
    tx.exec_driver_sql(
        f"INSERT INTO {key.namespace}_approval_event_evidence "
        "(request_id,request_version,record_kind,payload,key_id,mac) VALUES (?,?,?,?,?,?)",
        (
            str(key.request_id),
            key.version,
            kind,
            sealed.payload,
            sealed.commitment.key_id,
            sealed.commitment.value_b64,
        ),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ("local", "external", "memory", "direct", "enrollment"))
async def test_actual_staged_request_event_roundtrip_and_exact_retry(production, mode):
    request, sealed = await _stage(
        production,
        "memory" if mode in {"memory", "direct"} else "action",
        enrollment=mode == "enrollment",
    )
    value = _decision(request, sealed, external=mode == "external", direct=mode == "direct")
    await _put(production, value)
    first = await _stored(production, request.key)
    assert len(first) == 1 and _open_row(first[0]) == value
    await _put(production, value)
    assert await _stored(production, request.key) == first
    # These are storage-only events over a genuinely staged pending source.
    # No nonexistent grant/claim/receipt is presented as production authority.


@pytest.mark.asyncio
@pytest.mark.parametrize("direct", (False, True))
async def test_memory_rejection_roundtrips_without_invented_execution_support(production, direct):
    request, sealed = await _stage(production, "memory")
    value = replace(_decision(request, sealed, direct=direct), decision="rejected")
    await _put(production, value)
    assert _open_row((await _stored(production, request.key))[0]) == value


@pytest.mark.asyncio
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("cause", ("subject_revoked", "consent_revoked", "profile_deleted"))
async def test_closure_roundtrip_and_later_invalidation_preserves_first_bytes(
    production, namespace, cause
):
    request, sealed = await _stage(production, namespace)
    first = _closure(request, sealed, cause=cause)
    await _put(production, first, kind="closure")
    rows = await _stored(production, request.key)
    assert _open_row(rows[0]) == first
    await _put(production, first, kind="closure")
    other_cause = "profile_deleted" if cause != "profile_deleted" else "consent_revoked"
    await _put(
        production, replace(first, cause=other_cause, actor_subject_id=uuid4()), kind="closure"
    )
    assert await _stored(production, request.key) == rows
    await _put(
        production,
        replace(
            first,
            cause="profile_deleted",
            actor_subject_id=uuid4(),
            closed_at=first.closed_at + timedelta(seconds=1),
        ),
        kind="closure",
    )
    assert await _stored(production, request.key) == rows


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change", ("grant", "time", "consumed_time", "actor", "outcome", "reference")
)
async def test_conflicting_first_decision_cannot_rewrite_bytes(production, change):
    request, sealed = await _stage(production, "memory")
    original = _decision(request, sealed)
    await _put(production, original)
    before = await _stored(production, request.key)
    updates = {
        "grant": {"grant_id": uuid4()},
        "time": {"reviewed_at": original.reviewed_at + timedelta(seconds=1)},
        "consumed_time": {
            "grant_consumed_at": original.grant_consumed_at - timedelta(microseconds=1)
        },
        "actor": {"actor_subject_id": uuid4()},
        "outcome": {"decision": "rejected"},
        "reference": {"decision_action_id": uuid4()},
    }[change]
    with pytest.raises(INVALID):
        await _put(production, replace(original, **updates))
    assert await _stored(production, request.key) == before


@pytest.mark.asyncio
@pytest.mark.parametrize("namespace", ("action", "memory"))
async def test_decision_survives_closure_but_new_decision_after_closure_is_denied(
    production, namespace
):
    request, sealed = await _stage(production, namespace)
    decision = _decision(request, sealed)
    closure = _closure(request, sealed)
    await _put(production, decision)
    await _put(production, closure, kind="closure")
    before = await _stored(production, request.key)
    assert {_open_row(row) for row in before} == {decision, closure}
    await _put(production, decision)
    for invalid in (
        replace(closure, closed_at=decision.reviewed_at - timedelta(microseconds=1)),
        replace(closure, closed_at=closure.closed_at - timedelta(microseconds=1)),
        replace(closure, request_commitment=replace(sealed.commitment, value_b64="A" * 43 + "=")),
    ):
        with pytest.raises(INVALID):
            await _put(production, invalid, kind="closure")
        assert await _stored(production, request.key) == before
    other, other_sealed = await _stage(production, namespace)
    await _put(production, _closure(other, other_sealed), kind="closure")
    before_other = await _stored(production, other.key)
    with pytest.raises(INVALID):
        await _put(production, _decision(other, other_sealed))
    assert await _stored(production, other.key) == before_other


@pytest.mark.asyncio
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("boundary", ("before", "created", "last", "expires", "after"))
async def test_decision_request_time_boundaries(production, namespace, boundary):
    request, sealed = await _stage(production, namespace)
    stamp = {
        "before": request.created_at - timedelta(microseconds=1),
        "created": request.created_at,
        "last": request.expires_at - timedelta(microseconds=1),
        "expires": request.expires_at,
        "after": request.expires_at + timedelta(microseconds=1),
    }[boundary]
    value = replace(_decision(request, sealed), reviewed_at=stamp, grant_consumed_at=stamp)
    if boundary in {"created", "last"}:
        await _put(production, value)
        assert _open_row((await _stored(production, request.key))[0]) == value
    else:
        with pytest.raises(INVALID):
            await _put(production, value)
        assert await _stored(production, request.key) == ()


@pytest.mark.asyncio
async def test_direct_original_grant_can_precede_request_and_closure_can_follow_expiry(production):
    request, sealed = await _stage(production, "memory")
    value = replace(
        _decision(request, sealed, direct=True),
        grant_consumed_at=request.created_at - timedelta(days=1),
    )
    await _put(production, value)
    late = _closure(request, sealed, at=request.expires_at + timedelta(days=1))
    await _put(production, late, kind="closure")
    assert {_open_row(row) for row in await _stored(production, request.key)} == {value, late}


@pytest.mark.asyncio
@pytest.mark.parametrize("offset", (-1, 0, 1))
async def test_closure_creation_boundary(production, offset):
    request, sealed = await _stage(production)
    value = _closure(request, sealed, at=request.created_at + timedelta(microseconds=offset))
    if offset < 0:
        with pytest.raises(INVALID):
            await _put(production, value, kind="closure")
        assert await _stored(production, request.key) == ()
    else:
        await _put(production, value, kind="closure")
        assert _open_row((await _stored(production, request.key))[0]) == value


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ("household", "key", "version", "commitment", "forged_time"))
async def test_incoming_event_revalidates_exact_owner_and_frozen_fields(production, change):
    request, sealed = await _stage(production)
    value = _decision(request, sealed)
    if change == "household":
        value = replace(value, household_id=uuid4())
    elif change == "key":
        other_id = uuid4()
        value = replace(
            value, key=replace(value.key, request_id=other_id), decision_action_id=other_id
        )
    elif change == "version":
        object.__setattr__(value.key, "version", 2)
    elif change == "commitment":
        value = replace(
            value, request_commitment=replace(sealed.commitment, value_b64="A" * 43 + "=")
        )
    else:
        object.__setattr__(value, "reviewed_at", "not-a-time")
    with pytest.raises(INVALID):
        await _put(production, value)
    # Use original UUID directly: deliberately forged nested key is no longer valid.
    async with production.factory() as uow:
        try:
            count = await uow.run_sync(
                lambda tx: tx.exec_driver_sql(
                    "SELECT count(*) FROM action_approval_event_evidence"
                ).scalar_one()
            )
            assert count == 0
        finally:
            await uow.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mode", ("missing_enrollment", "external_enrollment", "spurious_enrollment", "direct_actor")
)
async def test_request_aware_enrollment_and_direct_target_rules(production, mode):
    request, sealed = await _stage(
        production,
        "memory" if mode == "direct_actor" else "action",
        enrollment=mode in {"missing_enrollment", "external_enrollment"},
    )
    value = _decision(
        request, sealed, external=mode == "external_enrollment", direct=mode == "direct_actor"
    )
    if mode == "missing_enrollment":
        value = replace(value, enrollment_id=None)
    elif mode == "spurious_enrollment":
        value = replace(value, enrollment_id=uuid4())
    elif mode == "direct_actor":
        value = replace(value, actor_subject_id=uuid4())
    with pytest.raises(INVALID):
        await _put(production, value)
    assert await _stored(production, request.key) == ()


@pytest.mark.asyncio
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("damage", ("marker0", "missing_request", "bad_request", "source_drift"))
async def test_events_require_actual_format1_source_and_authenticated_request(
    production, namespace, damage
):
    request, sealed = await _stage(production, namespace)
    async with production.factory() as uow:
        try:

            def corrupt(tx):
                identity = "id" if namespace == "action" else "proposal_id"
                if damage in {"marker0", "missing_request", "bad_request"}:
                    tx.exec_driver_sql(
                        f"DELETE FROM {namespace}_approval_request_evidence WHERE request_id=?",
                        (str(request.key.request_id),),
                    )
                if damage == "marker0":
                    tx.exec_driver_sql(
                        f"UPDATE {namespace}_proposals SET approval_evidence_format=0 "
                        f"WHERE {identity}=?",
                        (str(request.key.request_id),),
                    )
                elif damage == "bad_request":
                    tx.exec_driver_sql(
                        f"INSERT INTO {namespace}_approval_request_evidence "
                        "(request_id,request_version,payload,key_id,mac) VALUES (?,?,?,?,?)",
                        (
                            str(request.key.request_id),
                            1,
                            sealed.payload + b" ",
                            sealed.commitment.key_id,
                            sealed.commitment.value_b64,
                        ),
                    )
                elif damage == "source_drift":
                    column, value = (
                        ("policy_version", "other-policy")
                        if namespace == "action"
                        else ("sensitivity", "household")
                    )
                    tx.exec_driver_sql(
                        f"UPDATE {namespace}_proposals SET {column}=? WHERE {identity}=?",
                        (value, str(request.key.request_id)),
                    )

            await uow.run_sync(corrupt)
            with pytest.raises(INVALID):
                await _repo().put_decision_in_uow(uow, _decision(request, sealed))
            assert await uow.run_sync(lambda tx: _rows(tx, request.key)) == ()
        finally:
            await uow.rollback()
    # Corruption was rollback-only; request bytes and the live immutability trigger survive.
    assert await support._sealed(production, namespace, request.key.request_id) == (
        sealed.payload,
        sealed.commitment.key_id,
        sealed.commitment.value_b64,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("retry", (False, True))
async def test_second_real_request_envelope_cannot_be_cross_linked_under_first_source(
    production, namespace, retry
):
    first, first_sealed = await _stage(production, namespace)
    second, second_sealed = await _stage(production, namespace)
    first_decision = _decision(first, first_sealed)
    await _put(production, first_decision)
    await _put(production, _decision(second, second_sealed))
    original_events = (
        await _stored(production, first.key),
        await _stored(production, second.key),
    )
    source_identity = "id" if namespace == "action" else "proposal_id"
    ids = (str(first.key.request_id), str(second.key.request_id))

    def sources(tx):
        return tuple(
            tuple(row)
            for row in tx.exec_driver_sql(
                f"SELECT * FROM {namespace}_proposals WHERE {source_identity} IN (?,?) "
                f"ORDER BY {source_identity}",
                ids,
            ).fetchall()
        )

    async with production.factory() as uow:
        try:
            original_sources = await uow.run_sync(sources)

            def cross_link(tx):
                tx.exec_driver_sql(
                    f"DELETE FROM {namespace}_approval_request_evidence WHERE request_id=?",
                    (ids[0],),
                )
                # Legal outer source FK, but payload/MAC genuinely belong to the second request.
                tx.exec_driver_sql(
                    f"INSERT INTO {namespace}_approval_request_evidence "
                    "(request_id,request_version,payload,key_id,mac) VALUES (?,?,?,?,?)",
                    (
                        ids[0],
                        1,
                        second_sealed.payload,
                        second_sealed.commitment.key_id,
                        second_sealed.commitment.value_b64,
                    ),
                )
                if retry:
                    _insert_raw(
                        tx, first.key, "decision", support._signer().seal_decision(first_decision)
                    )

            await uow.run_sync(cross_link)
            before = await uow.run_sync(lambda tx: _rows(tx, first.key))
            with pytest.raises(INVALID):
                await _repo().put_decision_in_uow(uow, first_decision)
            assert await uow.run_sync(lambda tx: _rows(tx, first.key)) == before
            assert await uow.run_sync(sources) == original_sources
        finally:
            await uow.rollback()
    for request, sealed, events in zip(
        (first, second), (first_sealed, second_sealed), original_events, strict=True
    ):
        assert await support._sealed(production, namespace, request.key.request_id) == (
            sealed.payload,
            sealed.commitment.key_id,
            sealed.commitment.value_b64,
        )
        assert await _stored(production, request.key) == events
    async with production.factory() as uow:
        try:
            assert await uow.run_sync(sources) == original_sources
        finally:
            await uow.rollback()


def _damaged(sealed, damage, kind):
    if damage == "mac":
        return replace(sealed, commitment=replace(sealed.commitment, value_b64="A" * 43 + "="))
    if damage == "key":
        return replace(sealed, commitment=replace(sealed.commitment, key_id="unknown-key-v1"))
    if damage == "purpose":
        purpose = "closure" if kind == "decision" else "decision"
        mac = PrivateCommitmentService(task1_test_identity_keys().action_parameters).commit_private(
            f"owner.approval.{purpose}.evidence.v1", sealed.payload
        )
        return replace(sealed, commitment=CommitmentValue(mac.algorithm, mac.key_id, mac.value_b64))
    payload = json.dumps(json.loads(sealed.payload), indent=2).encode()
    mac = PrivateCommitmentService(task1_test_identity_keys().action_parameters).commit_private(
        f"owner.approval.{kind}.evidence.v1", payload
    )
    return SealedApprovalEvidence(
        payload, CommitmentValue(mac.algorithm, mac.key_id, mac.value_b64)
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("slot", ("decision", "closure"))
@pytest.mark.parametrize(
    "damage",
    (
        "mac",
        "key",
        "purpose",
        "noncanonical",
        "outer_kind",
        "inner_owner",
        "inner_key",
        "request_commitment",
        "time",
    ),
)
async def test_corrupt_present_slot_blocks_other_slot_and_same_slot_retry(
    production, namespace, slot, damage
):
    request, sealed = await _stage(production, namespace)
    decision, closure = _decision(request, sealed), _closure(request, sealed)
    value = decision if slot == "decision" else closure
    if damage == "inner_owner":
        value = replace(value, household_id=uuid4())
    elif damage == "inner_key":
        altered_key = replace(value.key, request_id=uuid4())
        updates = {"key": altered_key}
        if slot == "decision" and namespace == "action":
            updates["decision_action_id"] = altered_key.request_id
        value = replace(value, **updates)
    elif damage == "request_commitment":
        value = replace(
            value, request_commitment=replace(sealed.commitment, value_b64="A" * 43 + "=")
        )
    elif damage == "time":
        stamp = request.created_at - timedelta(microseconds=1)
        value = replace(
            value,
            **(
                {"reviewed_at": stamp, "grant_consumed_at": stamp}
                if slot == "decision"
                else {"closed_at": stamp}
            ),
        )
    signed = getattr(support._signer(), f"seal_{slot}")(value)
    outer = "closure" if slot == "decision" else "decision"
    if damage != "outer_kind":
        outer = slot
    if damage in {"mac", "key", "purpose", "noncanonical"}:
        signed = _damaged(signed, damage, slot)
    async with production.factory() as uow:
        try:
            await uow.run_sync(lambda tx: _insert_raw(tx, request.key, outer, signed))
            before = await uow.run_sync(lambda tx: _rows(tx, request.key))
            for method, candidate in (("decision", decision), ("closure", closure)):
                with pytest.raises(INVALID):
                    await getattr(_repo(), f"put_{method}_in_uow")(uow, candidate)
                assert await uow.run_sync(lambda tx: _rows(tx, request.key)) == before
        finally:
            await uow.rollback()
    assert await _stored(production, request.key) == ()


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ("decision", "closure"))
async def test_async_storage_uses_one_real_run_sync_and_returns_none(production, monkeypatch, kind):
    request, sealed = await _stage(production)
    value = _decision(request, sealed) if kind == "decision" else _closure(request, sealed)
    async with production.factory() as uow:
        original = uow.run_sync
        results = []

        async def observed(callback):
            result = await original(callback)
            results.append(result)
            return result

        monkeypatch.setattr(uow, "run_sync", observed)
        try:
            assert await getattr(_repo(), f"put_{kind}_in_uow")(uow, value) is None
            assert results == [None]
        finally:
            await uow.rollback()
    assert await _stored(production, request.key) == ()


@pytest.mark.asyncio
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("kind", ("decision", "closure"))
async def test_post_insert_failure_rolls_back_event_and_preserves_unrelated_request(
    production, namespace, kind
):
    request, sealed = await _stage(production, namespace)
    other, other_sealed = await _stage(production, namespace)
    unrelated = _closure(other, other_sealed)
    await _put(production, unrelated, kind="closure")
    preserved = await _stored(production, other.key)
    value = _decision(request, sealed) if kind == "decision" else _closure(request, sealed)
    async with production.factory() as uow:
        try:

            def fail(tx):
                assert getattr(_repo(), f"put_{kind}_in_tx")(tx, value) is None
                assert len(_rows(tx, request.key)) == 1
                raise RuntimeError("deliberate post-insert failure")

            with pytest.raises(RuntimeError, match="deliberate post-insert failure"):
                await uow.run_sync(fail)
        finally:
            await uow.rollback()
    assert await _stored(production, request.key) == ()
    assert await _stored(production, other.key) == preserved


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ("decision", "closure"))
async def test_actual_async_cancellation_drains_worker_and_rolls_back(
    production, monkeypatch, kind
):
    request, sealed = await _stage(production)
    value = _decision(request, sealed) if kind == "decision" else _closure(request, sealed)
    other, other_sealed = await _stage(production)
    await _put(production, _closure(other, other_sealed), kind="closure")
    unrelated = await _stored(production, other.key)
    entered = asyncio.Event()
    release = threading.Event()
    loop = asyncio.get_running_loop()
    method = f"put_{kind}_in_tx"
    original = getattr(ApprovalEvidenceRepository, method)

    def pause(self, tx, candidate):
        original(self, tx, candidate)
        loop.call_soon_threadsafe(entered.set)
        if not release.wait(10):
            raise TimeoutError("event worker release missing")

    monkeypatch.setattr(ApprovalEvidenceRepository, method, pause)

    async def operation():
        async with production.factory() as uow:
            try:
                await getattr(_repo(), f"put_{kind}_in_uow")(uow, value)
            finally:
                await uow.rollback()

    task = None
    try:
        task = asyncio.create_task(operation())
        await asyncio.wait_for(entered.wait(), 10)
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
    assert await _stored(production, request.key) == ()
    assert await _stored(production, other.key) == unrelated


@pytest.mark.asyncio
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("commit", (False, True))
async def test_source_request_and_event_share_exact_caller_transaction(
    production, namespace, commit
):
    context = support._context_for(production)
    draft = (
        support._action(production, "budget")
        if namespace == "action"
        else support._memory(production, context)
    )
    if namespace == "action":
        await support._attach(production, draft, context)
    service = (
        production.runtime.action_proposals
        if namespace == "action"
        else production.runtime.memory_proposals
    )
    async with production.factory() as uow:
        try:
            await service.stage_in_uow(uow, draft, context)
            key = ApprovalRequestKey(namespace, draft.proposal_id, 1)
            raw = await _repo().load_request_data_in_uow(uow, key)
            assert raw is not None
            sealed = SealedApprovalEvidence(raw[0], CommitmentValue("HMAC-SHA-256", raw[1], raw[2]))
            request = support._signer().open_request(sealed)
            await _repo().put_decision_in_uow(uow, _decision(request, sealed))
            assert len(await uow.run_sync(lambda tx: _rows(tx, key))) == 1
            if commit:
                await uow.commit()
        finally:
            if not commit:
                await uow.rollback()
    async with production.factory() as uow:
        try:
            for table, identity in (
                (f"{namespace}_proposals", "id" if namespace == "action" else "proposal_id"),
                (f"{namespace}_approval_request_evidence", "request_id"),
                (f"{namespace}_approval_event_evidence", "request_id"),
            ):
                count = await uow.run_sync(
                    lambda tx, table=table, identity=identity: tx.exec_driver_sql(
                        f"SELECT count(*) FROM {table} WHERE {identity}=?",
                        (str(draft.proposal_id),),
                    ).scalar_one()
                )
                assert count == int(commit)
        finally:
            await uow.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize("column,value", (("request_version", 2), ("record_kind", "unknown")))
async def test_schema_rejects_unsupported_outer_slots_without_disabling_constraints(
    production, column, value
):
    request, sealed = await _stage(production)
    signed = support._signer().seal_decision(_decision(request, sealed))
    values = [
        str(request.key.request_id),
        1,
        "decision",
        signed.payload,
        signed.commitment.key_id,
        signed.commitment.value_b64,
    ]
    values[1 if column == "request_version" else 2] = value
    async with production.factory() as uow:
        try:
            with pytest.raises(IntegrityError):
                await uow.run_sync(
                    lambda tx: (
                        tx.exec_driver_sql(
                            "INSERT INTO action_approval_event_evidence "
                            "(request_id,request_version,record_kind,payload,key_id,mac) "
                            "VALUES (?,?,?,?,?,?)",
                            tuple(values),
                        ).rowcount
                    )
                )
            assert await uow.run_sync(lambda tx: _rows(tx, request.key)) == ()
        finally:
            await uow.rollback()


@pytest.mark.asyncio
async def test_real_event_immutability_trigger_is_preserved(production):
    request, sealed = await _stage(production)
    await _put(production, _decision(request, sealed))
    before = await _stored(production, request.key)
    async with production.factory() as uow:
        try:
            with pytest.raises(IntegrityError, match="approval evidence immutable"):
                await uow.run_sync(
                    lambda tx: (
                        tx.exec_driver_sql(
                            "UPDATE action_approval_event_evidence SET mac=mac WHERE request_id=?",
                            (str(request.key.request_id),),
                        ).rowcount
                    )
                )
        finally:
            await uow.rollback()
    assert await _stored(production, request.key) == before
