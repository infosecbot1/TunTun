"""Runtime closure-adapter and production-composition witnesses.

These use actual request staging, event storage, and the production identity builder.
The passkey fixture separately proves atomic authority-revocation rollback.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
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
from tuntun_core.services.storage_time import utc_storage

from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import (
    owner_original,
    require_owner_observation,
)
from tests.integration.data_lifecycle.test_export_delete import _insert_lifecycle_subject
from tests.integration.storage import test_owner_approval_evidence_producers as support
from tests.integration.storage.test_owner_approval_evidence_producers import (
    head_sqlcipher_engine as head_sqlcipher_engine,
)
from tests.integration.storage.test_owner_approval_evidence_producers import (
    production as production,
)

pytestmark = pytest.mark.asyncio
pytest_plugins = ("tests.owner_lockout_support",)


class _NoSqlTx:
    def exec_driver_sql(self, *_args, **_kwargs):
        raise AssertionError("invalid input reached SQL")


def _writer():
    commitments = support._signer()
    return SqlActionApprovalClosureWriter(
        evidence=ApprovalEvidenceRepository(commitments=commitments), commitments=commitments
    )


@pytest.mark.parametrize(
    ("overrides", "error"),
    [
        ({"household_id": str(uuid4())}, TypeError),
        ({"actor_subject_id": str(uuid4())}, TypeError),
        ({"through_generation": True}, TypeError),
        ({"through_generation": 1.0}, TypeError),
        ({"through_generation": 0}, ValueError),
        ({"closed_at": "2026-09-22T00:00:00Z"}, TypeError),
        ({"closed_at": datetime(2026, 9, 22)}, ValueError),
        (
            {"closed_at": datetime(2026, 9, 22, tzinfo=timezone(timedelta(hours=1)))},
            ValueError,
        ),
    ],
)
async def test_invalid_selector_inputs_are_rejected_before_sql(overrides, error):
    values = {
        "household_id": uuid4(),
        "actor_subject_id": uuid4(),
        "through_generation": 1,
        "closed_at": datetime(2026, 9, 22, tzinfo=UTC),
    }
    values.update(overrides)
    with pytest.raises(error):
        _writer().close_pending_actor_requests_in_tx(_NoSqlTx(), **values)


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


async def _accepted_stage(h, *, generation=None, actorless=False):
    if generation is not None:
        async with owner_original(h.factory) as uow:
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
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "committed"
        assert outcome.exit_complete and uow.terminal_release_complete
    context = support._context_for(h, actorless=actorless)
    draft = support._action(h, "sensitive_change" if actorless else "budget")
    await support._accepted_action_attach(h, draft, context)
    staged = await h.runtime.action_proposals.stage(draft, context)
    sealed = await support._accepted_action_sealed(h, "action", draft.proposal_id)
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


async def _accepted_stored(h):
    async with owner_original(h.factory) as uow:
        try:
            snapshot = await uow.run_sync(_snapshot)
        finally:
            await uow.rollback()
    outcome = uow.transaction_outcome
    assert outcome is not None and outcome.state == "rolled_back"
    assert outcome.exit_complete and uow.terminal_release_complete
    return tuple(snapshot)


def _accepted_seed_foreign_owner_in_tx(connection):
    household_id = uuid4()
    subject_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    original_now = datetime(2026, 9, 4, 21, 30, tzinfo=UTC)
    connection.exec_driver_sql(
        "INSERT INTO households (id,display_label_ciphertext,timezone,created_at) VALUES (?,?,?,?)",
        (
            str(household_id),
            b"encrypted-household",
            "Asia/Singapore",
            utc_storage(original_now),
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
            utc_storage(original_now),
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
            utc_storage(original_now),
            utc_storage(original_now),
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
            utc_storage(original_now),
            utc_storage(original_now),
        ),
    )
    connection.exec_driver_sql(
        "INSERT INTO current_owner_authority "
        "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,?,?)",
        (
            str(household_id),
            str(subject_id),
            7,
            utc_storage(original_now),
        ),
    )
    return household_id, subject_id, session_id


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


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_exact_scope_generation_and_status_selection_without_backfill(lockout_case):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        h = production
        older = await _accepted_stage(h, generation=6)
        equal = await _accepted_stage(h, generation=7)
        legacy = await _accepted_stage(h)
        expired = await _accepted_stage(h)
        executed = await _accepted_stage(h)
        newer = await _accepted_stage(h, generation=8)
        actorless = await _accepted_stage(h, actorless=True)
        other_actor = uuid4()
        async with owner_original(h.factory) as uow:
            await uow.run_sync(
                lambda tx: _insert_lifecycle_subject(
                    tx,
                    household_id=h.household,
                    subject_id=other_actor,
                    authority_generation=7,
                )
            )
            await uow.commit()
        peer = SimpleNamespace(**(vars(h) | {"actor": other_actor}))
        peer_request = await _accepted_stage(peer)
        async with owner_original(h.factory) as uow:
            household, actor, session = await uow.run_sync(_accepted_seed_foreign_owner_in_tx)
            await uow.commit()
        elsewhere = SimpleNamespace(
            **(vars(h) | {"household": household, "actor": actor, "session": session})
        )
        other_household = await _accepted_stage(elsewhere)
        excluded = (legacy, expired, executed, newer, actorless, peer_request, other_household)
        baseline = await _accepted_stored(h)
        async with owner_original(h.factory) as uow:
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
                await uow.action_proposals.mark_executed(
                    executed[0].proposal_id, receipt.receipt_id
                )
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
                        closure.request_commitment
                        == support._signer().seal_request(item[1]).commitment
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
        assert await _accepted_stored(h) == baseline

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_production_identity_builder_injects_matching_action_closure_keys(lockout_case):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        h = production
        staged, request, _ = await _accepted_stage(h)
        credential_id = uuid4()

        def insert_credential(tx):
            tx.exec_driver_sql(
                "INSERT INTO auth_credentials "
                "(id,household_id,subject_id,factor,capability,verifier_key_id,verifier_scheme,"
                "verifier_salt,verifier_hmac,active,authority_generation,version,created_at,"
                "revoked_at,failed_attempts,throttle_until,last_failed_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,1,?,1,?,NULL,0,NULL,NULL)",
                (
                    str(credential_id),
                    str(h.household),
                    str(h.actor),
                    "passkey",
                    "owner_admin",
                    "closure-builder-auth-v1",
                    "hmac-sha256",
                    b"",
                    b"v" * 32,
                    request.actor_authority_generation,
                    utc_storage(h.clock.now()),
                ),
            )

        async with owner_original(h.factory) as uow:
            await uow.run_sync(insert_credential)
            await uow.commit()
        baseline_evidence = await _accepted_stored(h)
        async with owner_original(h.factory) as uow:
            try:
                baseline_auth = await uow.run_sync(
                    lambda tx: tuple(
                        tx.exec_driver_sql(
                            "SELECT active,revoked_at FROM auth_credentials WHERE id=?",
                            (str(credential_id),),
                        ).one()
                    )
                )
            finally:
                await uow.rollback()
        handler = h.identity.transactional_subject_revocation_handlers["action_authorities"]

        async with owner_original(h.factory) as uow:
            try:
                await handler.revoke_in_uow(
                    uow,
                    household_id=h.household,
                    subject_id=h.actor,
                    through_generation=request.actor_authority_generation,
                    reason="owner_replaced",
                    now=h.clock.now(),
                )
                after_evidence = await uow.run_sync(_snapshot)
                auth_after = await uow.run_sync(
                    lambda tx: tuple(
                        tx.exec_driver_sql(
                            "SELECT active,revoked_at FROM auth_credentials WHERE id=?",
                            (str(credential_id),),
                        ).one()
                    )
                )
                closure = _opened_events(after_evidence[2])[(staged.proposal_id, "closure")]
                assert closure.key == request.key
                assert (
                    closure.request_commitment == support._signer().seal_request(request).commitment
                )
                assert closure.closed_at == h.clock.now()
                assert auth_after == (0, utc_storage(h.clock.now()))
            finally:
                await uow.rollback()

        assert await _accepted_stored(h) == baseline_evidence
        async with owner_original(h.factory) as uow:
            try:
                assert (
                    await uow.run_sync(
                        lambda tx: tuple(
                            tx.exec_driver_sql(
                                "SELECT active,revoked_at FROM auth_credentials WHERE id=?",
                                (str(credential_id),),
                            ).one()
                        )
                    )
                    == baseline_auth
                )
            finally:
                await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("threshold", [2**63, 2**80])
async def test_threshold_above_sqlite_integer_max_preserves_positive_integer_domain(
    lockout_case, threshold
):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        h = production
        staged, request, _ = await _accepted_stage(h, generation=2**63 - 1)
        baseline = await _accepted_stored(h)
        async with owner_original(h.factory) as uow:
            try:
                await _close(h, uow, threshold=threshold)
                after = await uow.run_sync(_snapshot)
                assert after[:2] == baseline[:2]
                (closure,) = _opened_events(after[2]).values()
                assert closure.key == request.key
                assert (
                    closure.request_commitment == support._signer().seal_request(request).commitment
                )
                assert closure.key.request_id == staged.proposal_id
            finally:
                await uow.rollback()
        assert await _accepted_stored(h) == baseline

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize(
    "damage", ["missing", "bad_mac", "crosslink", "source_drift", "generation_drift"]
)
async def test_selected_format_one_integrity_failure_rolls_back_all_closures(lockout_case, damage):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        h = production
        good = await _accepted_stage(h)
        bad = await _accepted_stage(h)
        baseline = await _accepted_stored(h)
        async with owner_original(h.factory) as uow:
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
                            "UPDATE action_proposals SET policy_version='different-policy' "
                            "WHERE id=?",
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
        assert await _accepted_stored(h) == baseline

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_elapsed_but_still_pending_request_is_not_silently_excluded(lockout_case):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        h = production
        staged, request, _ = await _accepted_stage(h)
        baseline = await _accepted_stored(h)
        closed_at = request.expires_at + timedelta(seconds=1)
        async with owner_original(h.factory) as uow:
            try:
                await _close(h, uow, at=closed_at)
                after = await uow.run_sync(_snapshot)
                assert after[:2] == baseline[:2]
                assert after[0][0][4] == "pending"
                closure = _opened_events(after[2])[(staged.proposal_id, "closure")]
                assert closure.closed_at == closed_at
            finally:
                await uow.rollback()
        assert await _accepted_stored(h) == baseline

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_existing_first_decision_and_first_closure_are_byte_preserved(lockout_case):
    case = lockout_case

    async def exercise():
        production = await support._accepted_action_memory_production(case)
        h = production
        staged, request, sealed = await _accepted_stage(h)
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
        async with owner_original(h.factory) as uow:
            await repository.put_decision_in_uow(uow, decision)
            await uow.commit()
        baseline = await _accepted_stored(h)
        async with owner_original(h.factory) as uow:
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
        assert await _accepted_stored(h) == baseline

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
