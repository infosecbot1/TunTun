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

from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import (
    owner_original,
    require_owner_observation,
)
from tests.identity_support import task1_test_identity_keys
from tests.integration.storage import test_owner_approval_evidence_producers as support
from tests.integration.storage.test_owner_approval_evidence_producers import (
    head_sqlcipher_engine as head_sqlcipher_engine,
)
from tests.integration.storage.test_owner_approval_evidence_producers import (
    production as production,
)

INVALID = (TypeError, ValueError, PermissionError)

pytest_plugins = ("tests.owner_lockout_support",)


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


async def _accepted_event_stage(harness, namespace="action", *, enrollment=False):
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
        await support._accepted_action_attach(harness, draft, context)
        await harness.runtime.action_proposals.stage(draft, context)
    raw = await support._accepted_action_sealed(harness, namespace, draft.proposal_id)
    sealed = SealedApprovalEvidence(raw[0], CommitmentValue("HMAC-SHA-256", raw[1], raw[2]))
    return support._signer().open_request(sealed), sealed


async def _accepted_event_stored(harness, key):
    async with owner_original(harness.factory) as uow:
        try:
            rows = await uow.run_sync(lambda tx: _rows(tx, key))
        finally:
            await uow.rollback()
    outcome = uow.transaction_outcome
    assert outcome is not None and outcome.state == "rolled_back"
    assert outcome.exit_complete and uow.terminal_release_complete
    return rows


async def _accepted_event_put(harness, value, *, kind="decision", commit=True):
    async with owner_original(harness.factory) as uow:
        try:
            result = await getattr(_repo(), f"put_{kind}_in_uow")(uow, value)
            assert result is None
            if commit:
                await uow.commit()
        finally:
            if not commit:
                await uow.rollback()
    outcome = uow.transaction_outcome
    assert outcome is not None
    assert outcome.state == ("committed" if commit else "rolled_back")
    assert outcome.exit_complete and uow.terminal_release_complete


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
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("mode", ("local", "external", "memory", "direct", "enrollment"))
async def test_actual_staged_request_event_roundtrip_and_exact_retry(lockout_case, mode):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(
            production,
            "memory" if mode in {"memory", "direct"} else "action",
            enrollment=mode == "enrollment",
        )
        value = _decision(request, sealed, external=mode == "external", direct=mode == "direct")
        await _accepted_event_put(production, value)
        first = await _accepted_event_stored(production, request.key)
        assert len(first) == 1 and _open_row(first[0]) == value
        await _accepted_event_put(production, value)
        assert await _accepted_event_stored(production, request.key) == first
        # These are storage-only events over a genuinely staged pending source.
        # No nonexistent grant/claim/receipt is presented as production authority.

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("direct", (False, True))
async def test_memory_rejection_roundtrips_without_invented_execution_support(lockout_case, direct):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, "memory")
        value = replace(_decision(request, sealed, direct=direct), decision="rejected")
        await _accepted_event_put(production, value)
        assert _open_row((await _accepted_event_stored(production, request.key))[0]) == value

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("cause", ("subject_revoked", "consent_revoked", "profile_deleted"))
async def test_closure_roundtrip_and_later_invalidation_preserves_first_bytes(
    lockout_case, namespace, cause
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, namespace)
        first = _closure(request, sealed, cause=cause)
        await _accepted_event_put(production, first, kind="closure")
        rows = await _accepted_event_stored(production, request.key)
        assert _open_row(rows[0]) == first
        await _accepted_event_put(production, first, kind="closure")
        other_cause = "profile_deleted" if cause != "profile_deleted" else "consent_revoked"
        await _accepted_event_put(
            production, replace(first, cause=other_cause, actor_subject_id=uuid4()), kind="closure"
        )
        assert await _accepted_event_stored(production, request.key) == rows
        await _accepted_event_put(
            production,
            replace(
                first,
                cause="profile_deleted",
                actor_subject_id=uuid4(),
                closed_at=first.closed_at + timedelta(seconds=1),
            ),
            kind="closure",
        )
        assert await _accepted_event_stored(production, request.key) == rows

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize(
    "change", ("grant", "time", "consumed_time", "actor", "outcome", "reference")
)
async def test_conflicting_first_decision_cannot_rewrite_bytes(lockout_case, change):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, "memory")
        original = _decision(request, sealed)
        await _accepted_event_put(production, original)
        before = await _accepted_event_stored(production, request.key)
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
            await _accepted_event_put(production, replace(original, **updates))
        assert await _accepted_event_stored(production, request.key) == before

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
async def test_decision_survives_closure_but_new_decision_after_closure_is_denied(
    lockout_case, namespace
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, namespace)
        decision = _decision(request, sealed)
        closure = _closure(request, sealed)
        await _accepted_event_put(production, decision)
        await _accepted_event_put(production, closure, kind="closure")
        before = await _accepted_event_stored(production, request.key)
        assert {_open_row(row) for row in before} == {decision, closure}
        await _accepted_event_put(production, decision)
        for invalid in (
            replace(closure, closed_at=decision.reviewed_at - timedelta(microseconds=1)),
            replace(closure, closed_at=closure.closed_at - timedelta(microseconds=1)),
            replace(
                closure, request_commitment=replace(sealed.commitment, value_b64="A" * 43 + "=")
            ),
        ):
            with pytest.raises(INVALID):
                await _accepted_event_put(production, invalid, kind="closure")
            assert await _accepted_event_stored(production, request.key) == before
        other, other_sealed = await _accepted_event_stage(production, namespace)
        await _accepted_event_put(production, _closure(other, other_sealed), kind="closure")
        before_other = await _accepted_event_stored(production, other.key)
        with pytest.raises(INVALID):
            await _accepted_event_put(production, _decision(other, other_sealed))
        assert await _accepted_event_stored(production, other.key) == before_other

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("boundary", ("before", "created", "last", "expires", "after"))
async def test_decision_request_time_boundaries(lockout_case, namespace, boundary):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, namespace)
        stamp = {
            "before": request.created_at - timedelta(microseconds=1),
            "created": request.created_at,
            "last": request.expires_at - timedelta(microseconds=1),
            "expires": request.expires_at,
            "after": request.expires_at + timedelta(microseconds=1),
        }[boundary]
        value = replace(_decision(request, sealed), reviewed_at=stamp, grant_consumed_at=stamp)
        if boundary in {"created", "last"}:
            await _accepted_event_put(production, value)
            assert _open_row((await _accepted_event_stored(production, request.key))[0]) == value
        else:
            with pytest.raises(INVALID):
                await _accepted_event_put(production, value)
            assert await _accepted_event_stored(production, request.key) == ()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_direct_original_grant_can_precede_request_and_closure_can_follow_expiry(
    lockout_case,
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, "memory")
        value = replace(
            _decision(request, sealed, direct=True),
            grant_consumed_at=request.created_at - timedelta(days=1),
        )
        await _accepted_event_put(production, value)
        late = _closure(request, sealed, at=request.expires_at + timedelta(days=1))
        await _accepted_event_put(production, late, kind="closure")
        assert {
            _open_row(row) for row in await _accepted_event_stored(production, request.key)
        } == {value, late}

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("offset", (-1, 0, 1))
async def test_closure_creation_boundary(lockout_case, offset):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production)
        value = _closure(request, sealed, at=request.created_at + timedelta(microseconds=offset))
        if offset < 0:
            with pytest.raises(INVALID):
                await _accepted_event_put(production, value, kind="closure")
            assert await _accepted_event_stored(production, request.key) == ()
        else:
            await _accepted_event_put(production, value, kind="closure")
            assert _open_row((await _accepted_event_stored(production, request.key))[0]) == value

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("change", ("household", "key", "version", "commitment", "forged_time"))
async def test_incoming_event_revalidates_exact_owner_and_frozen_fields(lockout_case, change):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production)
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
            await _accepted_event_put(production, value)
        # Use original UUID directly: deliberately forged nested key is no longer valid.
        async with owner_original(production.factory) as uow:
            try:
                count = await uow.run_sync(
                    lambda tx: tx.exec_driver_sql(
                        "SELECT count(*) FROM action_approval_event_evidence"
                    ).scalar_one()
                )
                assert count == 0
            finally:
                await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize(
    "mode", ("missing_enrollment", "external_enrollment", "spurious_enrollment", "direct_actor")
)
async def test_request_aware_enrollment_and_direct_target_rules(lockout_case, mode):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(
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
            await _accepted_event_put(production, value)
        assert await _accepted_event_stored(production, request.key) == ()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("damage", ("marker0", "missing_request", "bad_request", "source_drift"))
async def test_events_require_actual_format1_source_and_authenticated_request(
    lockout_case, namespace, damage
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, namespace)
        async with owner_original(production.factory) as uow:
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
        assert await support._accepted_action_sealed(
            production, namespace, request.key.request_id
        ) == (
            sealed.payload,
            sealed.commitment.key_id,
            sealed.commitment.value_b64,
        )

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("retry", (False, True))
async def test_second_real_request_envelope_cannot_be_cross_linked_under_first_source(
    lockout_case, namespace, retry
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        first, first_sealed = await _accepted_event_stage(production, namespace)
        second, second_sealed = await _accepted_event_stage(production, namespace)
        first_decision = _decision(first, first_sealed)
        await _accepted_event_put(production, first_decision)
        await _accepted_event_put(production, _decision(second, second_sealed))
        original_events = (
            await _accepted_event_stored(production, first.key),
            await _accepted_event_stored(production, second.key),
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

        async with owner_original(production.factory) as uow:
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
                            tx,
                            first.key,
                            "decision",
                            support._signer().seal_decision(first_decision),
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
            assert await support._accepted_action_sealed(
                production, namespace, request.key.request_id
            ) == (
                sealed.payload,
                sealed.commitment.key_id,
                sealed.commitment.value_b64,
            )
            assert await _accepted_event_stored(production, request.key) == events
        async with owner_original(production.factory) as uow:
            try:
                assert await uow.run_sync(sources) == original_sources
            finally:
                await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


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
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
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
    lockout_case, namespace, slot, damage
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, namespace)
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
        async with owner_original(production.factory) as uow:
            try:
                await uow.run_sync(lambda tx: _insert_raw(tx, request.key, outer, signed))
                before = await uow.run_sync(lambda tx: _rows(tx, request.key))
                for method, candidate in (("decision", decision), ("closure", closure)):
                    with pytest.raises(INVALID):
                        await getattr(_repo(), f"put_{method}_in_uow")(uow, candidate)
                    assert await uow.run_sync(lambda tx: _rows(tx, request.key)) == before
            finally:
                await uow.rollback()
        assert await _accepted_event_stored(production, request.key) == ()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("kind", ("decision", "closure"))
async def test_async_storage_uses_one_real_run_sync_and_returns_none(
    lockout_case, monkeypatch, kind
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production)
        value = _decision(request, sealed) if kind == "decision" else _closure(request, sealed)
        async with owner_original(production.factory) as uow:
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
        assert await _accepted_event_stored(production, request.key) == ()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("kind", ("decision", "closure"))
async def test_post_insert_failure_rolls_back_event_and_preserves_unrelated_request(
    lockout_case, namespace, kind
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, namespace)
        other, other_sealed = await _accepted_event_stage(production, namespace)
        unrelated = _closure(other, other_sealed)
        await _accepted_event_put(production, unrelated, kind="closure")
        preserved = await _accepted_event_stored(production, other.key)
        value = _decision(request, sealed) if kind == "decision" else _closure(request, sealed)
        async with owner_original(production.factory) as uow:
            try:

                def fail(tx):
                    assert getattr(_repo(), f"put_{kind}_in_tx")(tx, value) is None
                    assert len(_rows(tx, request.key)) == 1
                    raise RuntimeError("deliberate post-insert failure")

                with pytest.raises(RuntimeError, match="deliberate post-insert failure"):
                    await uow.run_sync(fail)
            finally:
                await uow.rollback()
        assert await _accepted_event_stored(production, request.key) == ()
        assert await _accepted_event_stored(production, other.key) == preserved

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("kind", ("decision", "closure"))
async def test_actual_async_cancellation_drains_worker_and_rolls_back(
    lockout_case, monkeypatch, kind
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production)
        value = _decision(request, sealed) if kind == "decision" else _closure(request, sealed)
        other, other_sealed = await _accepted_event_stage(production)
        await _accepted_event_put(production, _closure(other, other_sealed), kind="closure")
        unrelated = await _accepted_event_stored(production, other.key)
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
            async with owner_original(production.factory) as uow:
                try:
                    await getattr(_repo(), f"put_{kind}_in_uow")(uow, value)
                finally:
                    await uow.rollback()

        task = None
        primary = None

        def retain(error, phase):
            nonlocal primary
            case.custody["diagnostics"].append(error)
            if primary is None:
                primary = error
            elif error is not primary:
                lockout_support._cleanup_note(
                    primary,
                    f"event_cancellation_{phase}_secondary:{type(error).__name__}",
                )

        try:
            task = lockout_support._tracked_worker(production.factory, operation())
            await asyncio.wait_for(entered.wait(), 10)
            task.cancel()
            release.set()
        except BaseException as error:
            retain(error, "controller")
        finally:
            release.set()
            if task is not None:
                settlement_error = None
                try:
                    await lockout_support._settle_worker(production.factory, task, release, primary)
                except BaseException as error:
                    settlement_error = error

                # Completed operation failure precedes simultaneous settlement
                # failure when no earlier controller failure exists.
                if task.done() and not task.cancelled():
                    operation_error = task.exception()
                    if operation_error is not None:
                        retain(operation_error, "operation")
                if settlement_error is not None:
                    retain(settlement_error, "settlement")

                if primary is None:
                    try:
                        assert task.done()
                        with pytest.raises(asyncio.CancelledError):
                            await task
                    except BaseException as error:
                        retain(error, "assertion")

                if task.done():
                    try:
                        await asyncio.gather(task, return_exceptions=True)
                    except BaseException as error:
                        retain(error, "gather")

        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)
        assert await _accepted_event_stored(production, request.key) == ()
        assert await _accepted_event_stored(production, other.key) == unrelated

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("commit", (False, True))
async def test_source_request_and_event_share_exact_caller_transaction(
    lockout_case, namespace, commit
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        context = support._context_for(production)
        draft = (
            support._action(production, "budget")
            if namespace == "action"
            else support._memory(production, context)
        )
        if namespace == "action":
            await support._accepted_action_attach(production, draft, context)
        service = (
            production.runtime.action_proposals
            if namespace == "action"
            else production.runtime.memory_proposals
        )
        async with owner_original(production.factory) as uow:
            try:
                await service.stage_in_uow(uow, draft, context)
                key = ApprovalRequestKey(namespace, draft.proposal_id, 1)
                raw = await _repo().load_request_data_in_uow(uow, key)
                assert raw is not None
                sealed = SealedApprovalEvidence(
                    raw[0], CommitmentValue("HMAC-SHA-256", raw[1], raw[2])
                )
                request = support._signer().open_request(sealed)
                await _repo().put_decision_in_uow(uow, _decision(request, sealed))
                assert len(await uow.run_sync(lambda tx: _rows(tx, key))) == 1
                if commit:
                    await uow.commit()
            finally:
                if not commit:
                    await uow.rollback()
        async with owner_original(production.factory) as uow:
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

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("column,value", (("request_version", 2), ("record_kind", "unknown")))
async def test_schema_rejects_unsupported_outer_slots_without_disabling_constraints(
    lockout_case, column, value
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production)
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
        async with owner_original(production.factory) as uow:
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

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_real_event_immutability_trigger_is_preserved(lockout_case):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production)
        await _accepted_event_put(production, _decision(request, sealed))
        before = await _accepted_event_stored(production, request.key)
        async with owner_original(production.factory) as uow:
            try:
                with pytest.raises(IntegrityError, match="approval evidence immutable"):
                    await uow.run_sync(
                        lambda tx: (
                            tx.exec_driver_sql(
                                "UPDATE action_approval_event_evidence SET mac=mac "
                                "WHERE request_id=?",
                                (str(request.key.request_id),),
                            ).rowcount
                        )
                    )
            finally:
                await uow.rollback()
        assert await _accepted_event_stored(production, request.key) == before

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


# Task1 original-pair reads: these tests await a callable/source release.
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize("synchronous", (False, True))
async def test_original_pair_read_returns_authenticated_original_without_writes(
    lockout_case, namespace, synchronous
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, namespace)
        decision = _decision(request, sealed)
        await _accepted_event_put(production, decision)
        await _accepted_event_put(production, _closure(request, sealed), kind="closure")
        before = await _accepted_event_stored(production, request.key)
        async with owner_original(production.factory) as uow:
            try:
                repo = _repo()
                if synchronous:
                    # Returning the pair through run_sync would violate its real facade.
                    equal = await uow.run_sync(
                        lambda tx: (
                            repo.require_existing_decision_in_tx(
                                tx, key=request.key, household_id=request.household_id
                            )
                            == (request, decision)
                        )
                    )
                    assert equal is True
                else:
                    assert await repo.require_existing_decision_in_uow(
                        uow, key=request.key, household_id=request.household_id
                    ) == (request, decision)
                assert await uow.run_sync(lambda tx: _rows(tx, request.key)) == before
            finally:
                await uow.rollback()
        assert await _accepted_event_stored(production, request.key) == before

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_original_pair_async_uses_one_primitive_worker_and_opens_outside_worker(
    lockout_case, monkeypatch
):
    from sqlalchemy import event

    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production)
        decision = _decision(request, sealed)
        await _accepted_event_put(production, decision)
        await _accepted_event_put(production, _closure(request, sealed), kind="closure")
        repo = _repo()
        signer_type = type(support._signer())
        caller = threading.get_ident()
        opens = []
        statements = []

        def trace(connection, cursor, statement, parameters, context, executemany):
            statements.append(statement)

        for kind in ("request", "decision", "closure"):
            original = getattr(signer_type, f"open_{kind}")

            def observed(self, sealed_value, *, _original=original, _kind=kind):
                opens.append((_kind, threading.get_ident()))
                return _original(self, sealed_value)

            monkeypatch.setattr(signer_type, f"open_{kind}", observed)
        async with owner_original(production.factory) as uow:
            original_run_sync = uow.run_sync
            calls = []

            async def watched(callback):
                calls.append(callback)
                return await original_run_sync(callback)

            monkeypatch.setattr(uow, "run_sync", watched)
            event.listen(case.custody["engine"], "before_cursor_execute", trace)
            try:
                assert await repo.require_existing_decision_in_uow(
                    uow, key=request.key, household_id=request.household_id
                ) == (request, decision)
                assert len(calls) == 1
                assert {kind for kind, _ in opens} == {"request", "decision", "closure"}
                assert all(thread == caller for _, thread in opens)
                assert statements
                assert all(sql.lstrip().upper().startswith("SELECT") for sql in statements)
            finally:
                event.remove(case.custody["engine"], "before_cursor_execute", trace)
                await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


def _pair_source_scalars(tx, key):
    namespace = key.namespace
    identity, scalar = (
        ("id", "policy_version") if namespace == "action" else ("proposal_id", "sensitivity")
    )
    row = tx.exec_driver_sql(
        f"SELECT approval_evidence_format,{scalar} FROM {namespace}_proposals WHERE {identity}=?",
        (str(key.request_id),),
    ).one()
    return tuple(row)


async def _stored_pair_source_scalars(harness, key):
    async with harness.factory() as uow:
        try:
            return await uow.run_sync(lambda tx: _pair_source_scalars(tx, key))
        finally:
            await uow.rollback()


async def _accepted_stored_pair_source_scalars(harness, key):
    async with owner_original(harness.factory) as uow:
        try:
            scalars = await uow.run_sync(lambda tx: _pair_source_scalars(tx, key))
        finally:
            await uow.rollback()
    outcome = uow.transaction_outcome
    assert outcome is not None and outcome.state == "rolled_back"
    assert outcome.exit_complete and uow.terminal_release_complete
    return tuple(scalars)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize(
    "reader", ("require_existing_decision_in_uow", "require_initial_request_in_uow")
)
async def test_original_pair_canonical_legacy_none_and_rollback(lockout_case, namespace, reader):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, _ = await _accepted_event_stage(production, namespace)
        original = await support._accepted_action_sealed(
            production, namespace, request.key.request_id
        )
        source_before = await _accepted_stored_pair_source_scalars(production, request.key)
        assert source_before[0] == 1
        async with owner_original(production.factory) as uow:
            try:

                def legacy(tx):
                    tx.exec_driver_sql(
                        f"DELETE FROM {namespace}_approval_request_evidence WHERE request_id=?",
                        (str(request.key.request_id),),
                    )
                    identity = "id" if namespace == "action" else "proposal_id"
                    tx.exec_driver_sql(
                        f"UPDATE {namespace}_proposals SET approval_evidence_format=0 "
                        f"WHERE {identity}=?",
                        (str(request.key.request_id),),
                    )

                await uow.run_sync(legacy)
                assert await uow.run_sync(lambda tx: _pair_source_scalars(tx, request.key)) == (
                    0,
                    source_before[1],
                )
                assert (
                    await getattr(_repo(), reader)(
                        uow, key=request.key, household_id=request.household_id
                    )
                    is None
                )
            finally:
                await uow.rollback()
        assert (
            await support._accepted_action_sealed(production, namespace, request.key.request_id)
            == original
        )
        assert await _accepted_stored_pair_source_scalars(production, request.key) == source_before

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
async def test_initial_request_clean_format1_requires_no_event_and_never_writes(
    lockout_case, namespace, monkeypatch
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, _ = await _accepted_event_stage(production, namespace)
        request_before = await support._accepted_action_sealed(
            production, namespace, request.key.request_id
        )
        source_before = await _accepted_stored_pair_source_scalars(production, request.key)
        caller = threading.get_ident()
        opens = []
        signer_type = type(support._signer())
        original_open = signer_type.open_request

        def observed_open(self, value):
            opens.append(threading.get_ident())
            return original_open(self, value)

        monkeypatch.setattr(signer_type, "open_request", observed_open)
        async with owner_original(production.factory) as uow:
            calls = []
            original_run_sync = uow.run_sync

            async def watched(callback):
                calls.append(callback)
                return await original_run_sync(callback)

            monkeypatch.setattr(uow, "run_sync", watched)
            try:
                assert (
                    await _repo().require_initial_request_in_uow(
                        uow, key=request.key, household_id=request.household_id
                    )
                    == request
                )
                assert len(calls) == 1
                assert opens == [caller]
                assert await uow.run_sync(lambda tx: _rows(tx, request.key)) == ()
            finally:
                await uow.rollback()
        assert (
            await support._accepted_action_sealed(production, namespace, request.key.request_id)
            == request_before
        )
        assert await _accepted_stored_pair_source_scalars(production, request.key) == source_before

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize(
    "damage",
    (
        "prior_decision",
        "closure_only",
        "bad_decision",
        "bad_closure",
        "crosslink",
        "marker_mismatch",
        "missing_request",
    ),
)
async def test_initial_request_rejects_any_event_and_preserves_original_state(
    lockout_case, namespace, damage
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, namespace)
        request_before = await support._accepted_action_sealed(
            production, namespace, request.key.request_id
        )
        source_before = await _accepted_stored_pair_source_scalars(production, request.key)
        async with owner_original(production.factory) as uow:
            try:

                def install(tx):
                    if damage == "missing_request":
                        tx.exec_driver_sql(
                            f"DELETE FROM {namespace}_approval_request_evidence WHERE request_id=?",
                            (str(request.key.request_id),),
                        )
                        return
                    if damage == "marker_mismatch":
                        identity = "id" if namespace == "action" else "proposal_id"
                        tx.exec_driver_sql(
                            f"UPDATE {namespace}_proposals SET approval_evidence_format=0 "
                            f"WHERE {identity}=?",
                            (str(request.key.request_id),),
                        )
                        return
                    closure = damage in {"closure_only", "bad_closure"}
                    kind = "closure" if closure else "decision"
                    value = _closure(request, sealed) if closure else _decision(request, sealed)
                    if damage == "crosslink":
                        value = replace(
                            value,
                            request_commitment=support._signer()
                            .seal_request(replace(request, turn_id=uuid4()))
                            .commitment,
                        )
                    event = getattr(support._signer(), f"seal_{kind}")(value)
                    if damage in {"bad_decision", "bad_closure"}:
                        event = replace(event, payload=event.payload + b" ")
                    _insert_raw(tx, request.key, kind, event)

                await uow.run_sync(install)
                events = await uow.run_sync(lambda tx: _rows(tx, request.key))
                source = await uow.run_sync(lambda tx: _pair_source_scalars(tx, request.key))
                with pytest.raises(INVALID):
                    await _repo().require_initial_request_in_uow(
                        uow, key=request.key, household_id=request.household_id
                    )
                assert await uow.run_sync(lambda tx: _rows(tx, request.key)) == events
                assert (
                    await uow.run_sync(lambda tx: _pair_source_scalars(tx, request.key)) == source
                )
                if damage in {"prior_decision", "closure_only"}:
                    # Staging's generic request read deliberately remains event-tolerant.
                    assert (
                        await _repo().require_existing_request_in_uow(
                            uow, key=request.key, household_id=request.household_id
                        )
                        == request
                    )
            finally:
                await uow.rollback()
        assert await _accepted_event_stored(production, request.key) == ()
        assert (
            await support._accepted_action_sealed(production, namespace, request.key.request_id)
            == request_before
        )
        assert await _accepted_stored_pair_source_scalars(production, request.key) == source_before

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_initial_event_state_allows_executed_parent_before_first_decision(lockout_case):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, _ = await _accepted_event_stage(production)
        async with owner_original(production.factory) as uow:
            try:
                await uow.run_sync(
                    lambda tx: (
                        tx.exec_driver_sql(
                            "UPDATE action_proposals SET status='executed',"
                            "execution_receipt_id=? WHERE id=?",
                            (str(uuid4()), str(request.key.request_id)),
                        ).rowcount
                    )
                )
                assert (
                    await _repo().require_initial_request_in_uow(
                        uow, key=request.key, household_id=request.household_id
                    )
                    == request
                )
            finally:
                await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("namespace", ("action", "memory"))
@pytest.mark.parametrize(
    "damage",
    (
        "missing_decision",
        "closure_only",
        "bad_decision",
        "bad_closure",
        "crosslink",
        "source_drift",
        "marker0_with_evidence",
        "missing_request",
    ),
)
async def test_original_pair_fails_closed_and_preserves_rollback_bytes(
    lockout_case, namespace, damage
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        request, sealed = await _accepted_event_stage(production, namespace)
        decision = _decision(request, sealed)
        await _accepted_event_put(production, decision)
        before = await _accepted_event_stored(production, request.key)
        request_before = await support._accepted_action_sealed(
            production, namespace, request.key.request_id
        )
        source_before = await _accepted_stored_pair_source_scalars(production, request.key)
        async with owner_original(production.factory) as uow:
            try:

                def corrupt(tx):
                    identity = "id" if namespace == "action" else "proposal_id"
                    if damage in {
                        "missing_decision",
                        "closure_only",
                        "bad_decision",
                        "crosslink",
                    }:
                        tx.exec_driver_sql(
                            f"DELETE FROM {namespace}_approval_event_evidence WHERE request_id=?",
                            (str(request.key.request_id),),
                        )
                    if damage in {"closure_only", "bad_closure"}:
                        closure = support._signer().seal_closure(_closure(request, sealed))
                        if damage == "bad_closure":
                            closure = replace(closure, payload=closure.payload + b" ")
                        _insert_raw(tx, request.key, "closure", closure)
                    elif damage in {"bad_decision", "crosslink"}:
                        value = decision
                        if damage == "crosslink":
                            other = replace(request, turn_id=uuid4())
                            value = replace(
                                decision,
                                request_commitment=support._signer().seal_request(other).commitment,
                            )
                        signed = support._signer().seal_decision(value)
                        if damage == "bad_decision":
                            signed = replace(signed, payload=signed.payload + b" ")
                        _insert_raw(tx, request.key, "decision", signed)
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
                    elif damage == "marker0_with_evidence":
                        tx.exec_driver_sql(
                            f"UPDATE {namespace}_proposals SET approval_evidence_format=0 "
                            f"WHERE {identity}=?",
                            (str(request.key.request_id),),
                        )
                    elif damage == "missing_request":
                        tx.exec_driver_sql(
                            f"DELETE FROM {namespace}_approval_request_evidence WHERE request_id=?",
                            (str(request.key.request_id),),
                        )

                await uow.run_sync(corrupt)
                damaged = await uow.run_sync(lambda tx: _rows(tx, request.key))
                damaged_source = await uow.run_sync(
                    lambda tx: _pair_source_scalars(tx, request.key)
                )
                if damage in {"source_drift", "marker0_with_evidence"}:
                    assert damaged_source != source_before
                else:
                    assert damaged_source == source_before
                with pytest.raises(INVALID):
                    await _repo().require_existing_decision_in_uow(
                        uow, key=request.key, household_id=request.household_id
                    )
                assert await uow.run_sync(lambda tx: _rows(tx, request.key)) == damaged
                assert (
                    await uow.run_sync(lambda tx: _pair_source_scalars(tx, request.key))
                    == damaged_source
                )
            finally:
                await uow.rollback()
        assert await _accepted_event_stored(production, request.key) == before
        assert (
            await support._accepted_action_sealed(production, namespace, request.key.request_id)
            == request_before
        )
        assert await _accepted_stored_pair_source_scalars(production, request.key) == source_before

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
