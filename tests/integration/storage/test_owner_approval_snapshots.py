"""Unexecuted Task5 preparation; selector tests, not event-writer proof.

The fixture below is the frozen real production request-staging fixture. Its
factory is closed in its own finally block. Do not replace the pure selection
step with unsigned envelope parsing or an always-success authenticator.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError
from tuntun_contracts.actions import DiagnosticActionDraft, IdentityActionDraft
from tuntun_core.adapters.sqlcipher.owner_approval_history import (
    ApprovalHistoryVerificationKeys,
    approval_history_snapshot_from_data,
    approval_history_support_selection,
    verify_approval_history,
)
from tuntun_core.adapters.sqlcipher.owner_approval_snapshots import (
    load_approval_evidence_data,
    load_approval_support_data,
)
from tuntun_core.services.actions.approval_evidence import (
    ApprovalDecisionEvidence,
    CommitmentValue,
)
from tuntun_core.services.storage_time import utc_storage

from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import (
    owner_original,
    require_owner_observation,
)
from tests.identity_support import task1_test_identity_keys
from tests.integration.storage.test_owner_approval_evidence_producers import (
    _accepted_action_attach,
    _accepted_action_memory_production,
    _accepted_action_sealed,
    _action,
    _attach,
    _context_for,
    _memory,
    _open,
    _sealed,
    _signer,
)
from tests.integration.storage.test_owner_approval_evidence_producers import (
    head_sqlcipher_engine as head_sqlcipher_engine,
)
from tests.integration.storage.test_owner_approval_evidence_producers import (
    production as production,
)

pytestmark = pytest.mark.asyncio
pytest_plugins = ("tests.owner_lockout_support",)


def _keys():
    return ApprovalHistoryVerificationKeys(
        request_decision_material=task1_test_identity_keys().action_parameters
    )


async def _stage_action(runtime, kind="sensitive_change"):
    context = _context_for(runtime)
    draft = _action(runtime, kind)
    await _attach(runtime, draft, context)
    await runtime.runtime.action_proposals.stage(draft, context)
    return draft


async def _stage_memory(runtime):
    context = _context_for(runtime)
    draft = _memory(runtime, context)
    await runtime.runtime.memory_proposals.stage(draft, context)
    return draft


async def _read(runtime, *, observed_at=None, verify=True):
    """Authenticate between workers, reuse one UoW, rollback even on failure."""
    observed_at = runtime.clock.now() if observed_at is None else observed_at
    async with runtime.factory() as uow:
        try:
            first = await uow.run_sync(
                lambda tx: load_approval_evidence_data(tx, runtime.household, observed_at)
            )
            initial = approval_history_snapshot_from_data(first)
            selection = approval_history_support_selection(initial, keys=_keys())
            supports = await uow.run_sync(lambda tx: load_approval_support_data(tx, selection))
            combined = (first[0], first[1], first[2] + supports)
            snapshot = approval_history_snapshot_from_data(combined)
            verified = verify_approval_history(snapshot, keys=_keys()) if verify else snapshot
            return first, selection, supports, verified
        finally:
            await uow.rollback()


async def _accepted_snapshot_stage_action(runtime, kind="sensitive_change"):
    context = _context_for(runtime)
    draft = _action(runtime, kind)
    await _accepted_action_attach(runtime, draft, context)
    await runtime.runtime.action_proposals.stage(draft, context)
    return draft


async def _accepted_snapshot_read(runtime, *, observed_at=None, verify=True):
    """Authenticate between workers, reuse one UoW, rollback even on failure."""
    observed_at = runtime.clock.now() if observed_at is None else observed_at
    async with owner_original(runtime.factory) as uow:
        try:
            first = await uow.run_sync(
                lambda tx: load_approval_evidence_data(tx, runtime.household, observed_at)
            )
            initial = approval_history_snapshot_from_data(first)
            selection = approval_history_support_selection(initial, keys=_keys())
            supports = await uow.run_sync(lambda tx: load_approval_support_data(tx, selection))
            combined = (first[0], first[1], first[2] + supports)
            snapshot = approval_history_snapshot_from_data(combined)
            verified = verify_approval_history(snapshot, keys=_keys()) if verify else snapshot
        finally:
            await uow.rollback()

    outcome = uow.transaction_outcome
    assert outcome is not None and outcome.state == "rolled_back"
    assert outcome.exit_complete and uow.terminal_release_complete
    return first, selection, supports, verified


async def _accepted_snapshot_seed_other_household(production) -> tuple[UUID, UUID, UUID]:
    household_id = uuid4()
    subject_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    initial_time = production.initial_time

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

    await lockout_support._canonical_sql(production.factory, seed, commit=True)
    return household_id, subject_id, session_id


def _rows(data, table):
    return [dict(fields) for name, fields in data[2] if name == table]


def _insert(connection, table, values):
    """Only this module's fixed table/column identifiers; every value is bound."""
    connection.exec_driver_sql(
        f"INSERT INTO {table} ({','.join(values)}) VALUES ({','.join('?' for _ in values)})",
        tuple(values.values()),
    )


def _grant(connection, runtime, *, grant_id=None, household=None, actor=None):
    """Schema-valid support ONLY, not a substitute for consumed-context auth.

    The selector never authenticates this fixture's opaque binding bytes. The
    signed decision is the historical authority; these rows are crosschecks.
    """
    household = runtime.household if household is None else household
    actor = runtime.actor if actor is None else actor
    grant_id = uuid4() if grant_id is None else grant_id
    challenge = uuid4()
    now = utc_storage(runtime.clock.now())
    later = utc_storage(runtime.clock.now() + timedelta(minutes=5))
    common = dict(
        household_id=str(household),
        subject_id=str(actor),
        binding_json=b"synthetic-support-only",
        binding_hmac_key_id="fixture-key-v1",
        binding_hmac=b"g" * 32,
        issued_at=now,
        expires_at=later,
    )
    _insert(
        connection,
        "authentication_challenges",
        dict(
            id=str(challenge),
            credential_id=None,
            **common,
            requested_assurance="confirmed",
            factor="confirmation",
            state="verified",
            verified_at=now,
        ),
    )
    _insert(
        connection,
        "authentication_grants",
        dict(
            id=str(grant_id),
            challenge_id=str(challenge),
            **common,
            assurance="confirmed",
            assurance_source="explicit_confirmation",
            subject_authority_generation=7,
            consumed_at=now,
        ),
    )
    return grant_id


def _receipt(connection, request, *, receipt_id=None, household=None):
    receipt_id = uuid4() if receipt_id is None else receipt_id
    _insert(
        connection,
        "action_receipts",
        dict(
            id=str(receipt_id),
            proposal_id=str(request.key.request_id),
            household_id=str(request.household_id if household is None else household),
            action_name=request.action,
            resource_scope=request.resource_scope,
            resource_id=None if request.resource_id is None else str(request.resource_id),
            idempotency_key=str(request.idempotency_key),
            outcome="executed",
            reason_code="synthetic.support",
            receipt_hmac_key_id="fixture-key-v1",
            receipt_hmac=b"r" * 32,
            occurred_at=utc_storage(request.created_at),
        ),
    )
    return receipt_id


def _claim(connection, request, grant_id, *, claim_id=None, receipt_id=None):
    claim_id = uuid4() if claim_id is None else claim_id
    now = utc_storage(request.created_at)
    _insert(
        connection,
        "action_execution_claims",
        dict(
            id=str(claim_id),
            proposal_id=str(request.key.request_id),
            grant_id=str(grant_id),
            provider_name="reachy",
            state="pending" if receipt_id is None else "succeeded",
            receipt_id=None if receipt_id is None else str(receipt_id),
            claim_hmac_key_id="fixture-key-v1",
            claim_hmac=b"c" * 32,
            created_at=now,
            sent_at=None if receipt_id is None else now,
            finished_at=None if receipt_id is None else now,
        ),
    )
    return claim_id


def _decision(connection, request, sealed, *, grant, claim=None, receipt=None, enrollment=None):
    signed = _signer().seal_decision(
        ApprovalDecisionEvidence(
            key=request.key,
            household_id=request.household_id,
            request_commitment=CommitmentValue("HMAC-SHA-256", sealed[1], sealed[2]),
            decision="approved",
            cause="accepted_action",
            actor_subject_id=request.actor_subject_id,
            reviewed_at=request.created_at,
            grant_consumed_at=request.created_at,
            grant_id=grant,
            decision_action_id=request.key.request_id,
            claim_id=claim,
            receipt_id=receipt,
            enrollment_id=enrollment,
        )
    )
    _insert(
        connection,
        "action_approval_event_evidence",
        dict(
            request_id=str(request.key.request_id),
            request_version=1,
            record_kind="decision",
            payload=signed.payload,
            key_id=signed.commitment.key_id,
            mac=signed.commitment.value_b64,
        ),
    )
    if receipt is not None:
        connection.exec_driver_sql(
            "UPDATE action_proposals SET status='executed',execution_receipt_id=? WHERE id=?",
            (str(receipt), str(request.key.request_id)),
        )


async def _external(runtime):
    context = _context_for(runtime)
    base = _action(runtime, "sensitive_change")
    draft = DiagnosticActionDraft(
        proposal_id=base.proposal_id,
        schema_version="1.0",
        action_name="reachy.gesture_test",
        resource_type="reachy",
        resource_id=uuid4(),
        parameters_commitment=base.parameters_commitment,
        uncertainty_micros=0,
        expires_at=base.expires_at,
        idempotency_key=base.idempotency_key,
        registered_asset_id="fixture-wave-v1",
    )
    await _attach(runtime, draft, context)
    await runtime.runtime.action_proposals.stage(draft, context)
    sealed = await _sealed(runtime, "action", draft.proposal_id)
    return _open(sealed), sealed


def _consent(connection, runtime):
    identifier = uuid4()
    _insert(
        connection,
        "consent_receipts",
        dict(
            id=str(identifier),
            household_id=str(runtime.household),
            subject_id=str(runtime.actor),
            actor_id=str(runtime.actor),
            guardian_id=None,
            guardian_generation=None,
            purpose="face",
            granted=1,
            policy_version="fixture-v1",
            disclosure_version="fixture-v1",
            commitment_key_id="fixture-key-v1",
            receipt_hmac=b"s" * 32,
            created_at=utc_storage(runtime.clock.now()),
            expires_at=None,
        ),
    )
    return identifier


def _enrollment(connection, runtime, consent, grant, *, identifier=None, actor=None):
    identifier = uuid4() if identifier is None else identifier
    _insert(
        connection,
        "enrollment_sessions",
        dict(
            id=str(identifier),
            subject_id=str(runtime.actor if actor is None else actor),
            modality="face",
            state="requested",
            auth_receipt_id=str(grant),
            consent_receipt_id=str(consent),
            reenrollment_days=90,
            created_at=utc_storage(runtime.clock.now()),
            expires_at=utc_storage(runtime.clock.now() + timedelta(minutes=5)),
            closed_at=None,
        ),
    )
    return identifier


def _prepared(connection, runtime, request, grant, claim):
    session, prepared = uuid4(), uuid4()
    now = utc_storage(request.created_at)
    later = utc_storage(request.expires_at)
    _insert(
        connection,
        "admin_sessions",
        dict(
            id=str(session),
            household_id=str(runtime.household),
            subject_id=str(runtime.actor),
            auth_grant_id=None,
            owner_generation=7,
            profile_version=1,
            session_version=1,
            access_mode="loopback",
            authenticated_at=now,
            idle_expires_at=later,
            absolute_expires_at=later,
            revoked_at=None,
        ),
    )
    _insert(
        connection,
        "prepared_mutations",
        dict(
            id=str(prepared),
            admin_session_id=str(session),
            proposal_id=str(request.key.request_id),
            idempotency_key=str(request.idempotency_key),
            owner_generation=7,
            profile_version=1,
            session_version=1,
            access_mode="loopback",
            lan_origin_generation=None,
            intent_commitment_key_id="fixture-key-v1",
            intent_commitment_hmac=b"i" * 32,
            display_ciphertext=b"synthetic-private-display",
            display_nonce=b"n" * 24,
            wrapped_dek=b"w" * 48,
            root_key_id="fixture-key-v1",
            state="external_pending",
            grant_id=str(grant),
            claim_id=str(claim),
            provider_name="reachy",
            receipt_id=None,
            created_at=now,
            expires_at=later,
            executed_at=None,
        ),
    )
    return prepared


async def _enroll_action(runtime):
    with runtime.engine.begin() as connection:
        consent = _consent(connection, runtime)
    base = _action(runtime, "identity_enrollment")
    draft = IdentityActionDraft(
        proposal_id=base.proposal_id,
        schema_version="1.0",
        action_name="identity.enroll",
        resource_type="identity",
        resource_id=runtime.actor,
        subject_id=runtime.actor,
        modality="face",
        expected_profile_version=1,
        expected_consent_receipt_id=consent,
        reenrollment_days=90,
        parameters_commitment=base.parameters_commitment,
        uncertainty_micros=0,
        expires_at=base.expires_at,
        idempotency_key=base.idempotency_key,
    )
    context = _context_for(runtime)
    await _attach(runtime, draft, context)
    await runtime.runtime.action_proposals.stage(draft, context)
    sealed = await _sealed(runtime, "action", draft.proposal_id)
    return _open(sealed), sealed, consent


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_empty_household_two_stage_snapshot_is_exact_and_rollback_only(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        observed_at = production.clock.now()
        first, selection, supports, verified = await _accepted_snapshot_read(
            production, observed_at=observed_at
        )
        assert first == (production.household, observed_at, ())
        assert selection == (production.household, observed_at, 0, (), (), (), (), (), ())
        assert supports == ()
        assert verified.requests == ()
        assert verified.decisions == ()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_called_action_and_memory_stage_transfer_exact_typed_scalars(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = await _accepted_snapshot_stage_action(production)
        memory = await _stage_memory(production)
        observed_at = production.clock.now()
        first, selection, supports, verified = await _accepted_snapshot_read(
            production, observed_at=observed_at
        )
        assert first[:2] == (production.household, observed_at)
        assert {name for name, _ in first[2]} == {"action", "memory", "request_evidence"}
        assert len(_rows(first, "request_evidence")) == 2
        (action_row,) = _rows(first, "action")
        (memory_row,) = _rows(first, "memory")
        assert action_row["request_id"] == action.proposal_id
        assert memory_row["request_id"] == memory.proposal_id
        assert type(action_row["request_id"]) is UUID
        assert type(memory_row["version"]) is int
        assert type(action_row["created_at"]) is datetime
        assert action_row["created_at"].utcoffset() == timedelta(0)
        assert type(action_row["parameter_commitment_hmac"]) is bytes
        assert memory_row["expected_memory_version"] is None
        assert selection[:3] == (production.household, observed_at, 2)
        assert selection[3] == (action.proposal_id,)
        assert supports == ()
        assert {request.key.request_id for request in verified.requests} == {
            action.proposal_id,
            memory.proposal_id,
        }

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("kind", ["budget", "provider", "identity_enrollment"])
async def test_stage_one_does_not_filter_supported_action_kinds(lockout_case, kind):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = await _accepted_snapshot_stage_action(production, kind)
        first, _, _, verified = await _accepted_snapshot_read(production)
        assert _rows(first, "action")[0]["request_id"] == action.proposal_id
        assert len(verified.requests) == 1

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_elapsed_request_and_inactive_actor_are_not_silently_dropped(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = await _accepted_snapshot_stage_action(production)
        # Coherent positive control before retained-state change.
        await _accepted_snapshot_read(production)

        def mutate(connection):
            connection.exec_driver_sql(
                "UPDATE subjects SET active=0 WHERE id=?", (str(production.actor),)
            )
            connection.exec_driver_sql(
                "UPDATE action_proposals SET status='expired' WHERE id=?",
                (str(action.proposal_id),),
            )

        await lockout_support._canonical_sql(production.factory, mutate, commit=True)
        first, _, _, verified = await _accepted_snapshot_read(
            production, observed_at=action.expires_at + timedelta(seconds=1)
        )
        assert _rows(first, "action")[0]["status"] == "expired"
        assert len(verified.requests) == 1

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("corruption", ["missing", "legacy", "cross_link"])
async def test_reachable_evidence_corruption_denies_whole_snapshot(lockout_case, corruption):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        first_action = await _accepted_snapshot_stage_action(production)
        second_action = await _accepted_snapshot_stage_action(production)
        await _accepted_snapshot_read(production)

        def mutate(connection):
            if corruption == "legacy":
                connection.exec_driver_sql(
                    "UPDATE action_proposals SET approval_evidence_format=0 WHERE id=?",
                    (str(first_action.proposal_id),),
                )
            else:
                # DELETE is legal; immutable-evidence UPDATE triggers remain enabled.
                connection.exec_driver_sql(
                    "DELETE FROM action_approval_request_evidence WHERE request_id=?",
                    (str(first_action.proposal_id),),
                )
                if corruption == "cross_link":
                    connection.exec_driver_sql(
                        "INSERT INTO action_approval_request_evidence "
                        "(request_id,request_version,payload,key_id,mac) "
                        "SELECT ?,request_version,payload,key_id,mac "
                        "FROM action_approval_request_evidence WHERE request_id=?",
                        (str(first_action.proposal_id), str(second_action.proposal_id)),
                    )

        await lockout_support._canonical_sql(production.factory, mutate, commit=True)
        with pytest.raises(ValueError):
            await _accepted_snapshot_read(production)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_noncanonical_source_uuid_is_not_coerced(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = await _accepted_snapshot_stage_action(production)
        await _accepted_snapshot_read(production)

        def mutate(connection):
            connection.exec_driver_sql(
                "UPDATE action_proposals SET turn_id=? WHERE id=?",
                ("AAAAAAAA-AAAA-4AAA-8AAA-AAAAAAAAAAAA", str(action.proposal_id)),
            )

        await lockout_support._canonical_sql(production.factory, mutate, commit=True)
        with pytest.raises(ValueError):
            await _accepted_snapshot_read(production)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_other_household_candidates_are_not_included(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        own = await _accepted_snapshot_stage_action(production)
        household, actor, session = await _accepted_snapshot_seed_other_household(production)
        other = SimpleNamespace(**vars(production))
        other.household, other.actor, other.session = household, actor, session
        foreign = await _accepted_snapshot_stage_action(other)
        first, _, _, verified = await _accepted_snapshot_read(production)
        assert {row["request_id"] for row in _rows(first, "action")} == {own.proposal_id}
        assert foreign.proposal_id not in {request.key.request_id for request in verified.requests}

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("count", [4096, 4097])
async def test_stage_one_candidate_limit_probes_overflow_without_prefix_success(
    lockout_case, count
):
    """Bulk source-only fixture: legacy rows must never authenticate successfully.

    Copy opaque fixture ciphertext without decrypting/re-signing a private body.
    This tests stage-one capacity, NOT full format-1 history or producer behavior.
    """
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = await _accepted_snapshot_stage_action(production)
        await _accepted_snapshot_read(production)

        def seed_capacity(connection):
            source = (
                connection.exec_driver_sql(
                    "SELECT * FROM action_proposals WHERE id=?", (str(action.proposal_id),)
                )
                .mappings()
                .one()
            )
            # Migration0015 computes this column from session_id/admin_session_id.
            columns = tuple(name for name in source if name != "conversation_session_id")
            # Identifiers come exclusively from the actual fixed source schema.
            insert = (
                "INSERT INTO action_proposals ("
                + ",".join(columns)
                + ") VALUES ("
                + ",".join("?" for _ in columns)
                + ")"
            )
            clones = []
            for _ in range(count - 1):
                row = dict(source)
                row.update(
                    id=str(uuid4()),
                    idempotency_key=str(uuid4()),
                    turn_id=str(uuid4()),
                    approval_evidence_format=0,
                )
                clones.append(tuple(row[column] for column in columns))
            connection.exec_driver_sql(insert, clones)

        await lockout_support._canonical_sql(production.factory, seed_capacity, commit=True)
        async with owner_original(production.factory) as uow:
            try:
                if count == 4097:
                    with pytest.raises(ValueError):
                        await uow.run_sync(
                            lambda tx: load_approval_evidence_data(
                                tx, production.household, production.clock.now()
                            )
                        )
                else:
                    first = await uow.run_sync(
                        lambda tx: load_approval_evidence_data(
                            tx, production.household, production.clock.now()
                        )
                    )
                    assert len(_rows(first, "action")) == 4096
                    snapshot = approval_history_snapshot_from_data(first)
                    with pytest.raises(ValueError):
                        approval_history_support_selection(snapshot, keys=_keys())
            finally:
                await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_129_authenticated_ids_use_bounded_parameterized_support_batches(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        # Real staging supplies coherent authenticated metadata for this smaller
        # batching witness; capacity tests above use bounded bulk scalar fixtures.
        ids = {(await _accepted_snapshot_stage_action(production)).proposal_id for _ in range(129)}
        statements = []

        def observe(connection, cursor, statement, parameters, context, executemany):
            del connection, cursor, context, executemany
            statements.append((statement, parameters))

        async with owner_original(production.factory) as uow:
            try:
                first = await uow.run_sync(
                    lambda tx: load_approval_evidence_data(
                        tx, production.household, production.clock.now()
                    )
                )
                selection = approval_history_support_selection(
                    approval_history_snapshot_from_data(first), keys=_keys()
                )
                assert set(selection[3]) == ids
                event.listen(case.custody["engine"], "before_cursor_execute", observe)
                try:
                    supports = await uow.run_sync(
                        lambda tx: load_approval_support_data(tx, selection)
                    )
                finally:
                    event.remove(case.custody["engine"], "before_cursor_execute", observe)
                assert supports == ()
                selects = [
                    (sql, args)
                    for sql, args in statements
                    if sql.lstrip().lower().startswith("select ")
                ]
                assert 2 <= len(selects) < 129  # Detect per-proposal N+1.
                identifiers = {str(value) for value in ids}
                for sql, parameters in selects:
                    assert not any(identifier in sql for identifier in identifiers)
                    values = parameters.values() if isinstance(parameters, dict) else parameters
                    assert sum(str(value) in identifiers for value in values) <= 128
            finally:
                await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


def _source_request_bytes(connection, proposal_id):
    # Fixture restoration oracle only, never called by a production selector.
    return tuple(
        tuple(tuple(row) for row in connection.exec_driver_sql(sql, (str(proposal_id),)).fetchall())
        for sql in (
            "SELECT * FROM action_proposals WHERE id=?",
            "SELECT * FROM action_approval_request_evidence WHERE request_id=?",
        )
    )


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_outer_version_two_is_rejected_by_real_schema_not_simulated(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = await _accepted_snapshot_stage_action(production)
        await _accepted_snapshot_read(production)
        before = await lockout_support._canonical_sql(
            production.factory,
            lambda tx: _source_request_bytes(tx, action.proposal_id),
        )
        async with owner_original(production.factory) as uow:
            try:

                def violate(tx):
                    row = tx.exec_driver_sql(
                        "SELECT payload,key_id,mac FROM action_approval_request_evidence "
                        "WHERE request_id=?",
                        (str(action.proposal_id),),
                    ).one()
                    tx.exec_driver_sql(
                        "DELETE FROM action_approval_request_evidence WHERE request_id=?",
                        (str(action.proposal_id),),
                    )
                    tx.exec_driver_sql(
                        "INSERT INTO action_approval_request_evidence "
                        "(request_id,request_version,payload,key_id,mac) VALUES (?,2,?,?,?)",
                        (str(action.proposal_id), row[0], row[1], row[2]),
                    )

                with pytest.raises(IntegrityError):
                    await uow.run_sync(violate)
            finally:
                await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete
        after = await lockout_support._canonical_sql(
            production.factory,
            lambda tx: _source_request_bytes(tx, action.proposal_id),
        )
        assert after == before
        await _accepted_snapshot_read(production)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_sql_observer_positive_controls_then_body_free_read(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = await _accepted_snapshot_stage_action(production)
        statements = []
        before = await lockout_support._canonical_sql(
            production.factory,
            lambda tx: _source_request_bytes(tx, action.proposal_id),
        )

        def observe(connection, cursor, statement, parameters, context, executemany):
            del connection, cursor, context, executemany
            statements.append((statement.lower(), parameters))

        event.listen(case.custody["engine"], "before_cursor_execute", observe)
        try:
            async with owner_original(production.factory) as uow:
                try:

                    def controls(tx):
                        tx.exec_driver_sql(
                            "SELECT draft_ciphertext FROM action_proposals WHERE id=?",
                            (str(action.proposal_id),),
                        ).fetchall()
                        tx.exec_driver_sql(
                            "UPDATE action_proposals SET status='expired' WHERE id=?",
                            (str(action.proposal_id),),
                        )
                        assert (
                            tx.exec_driver_sql(
                                "SELECT status FROM action_proposals WHERE id=?",
                                (str(action.proposal_id),),
                            ).scalar_one()
                            == "expired"
                        )

                    await uow.run_sync(controls)
                finally:
                    await uow.rollback()
            outcome = uow.transaction_outcome
            assert outcome is not None and outcome.state == "rolled_back"
            assert outcome.exit_complete and uow.terminal_release_complete
            assert any("draft_ciphertext" in sql for sql, _ in statements)
            assert any(sql.lstrip().startswith("update ") for sql, _ in statements)
            after = await lockout_support._canonical_sql(
                production.factory,
                lambda tx: _source_request_bytes(tx, action.proposal_id),
            )
            assert after == before
            statements.clear()
            await _accepted_snapshot_read(production)
            reads = [sql for sql, _ in statements if sql.lstrip().startswith("select ")]
            assert reads
            for sql, _ in statements:
                assert not sql.lstrip().startswith(("insert ", "update ", "delete ", "replace "))
                assert str(action.proposal_id) not in sql
                assert "select *" not in sql
                for forbidden in (
                    "draft_ciphertext",
                    "draft_nonce",
                    "wrapped_dek",
                    "content_json",
                    "display_ciphertext",
                    "template_ciphertext",
                ):
                    assert forbidden not in sql
        finally:
            event.remove(case.custody["engine"], "before_cursor_execute", observe)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


async def _accepted_snapshot_external(runtime):
    context = _context_for(runtime)
    base = _action(runtime, "sensitive_change")
    draft = DiagnosticActionDraft(
        proposal_id=base.proposal_id,
        schema_version="1.0",
        action_name="reachy.gesture_test",
        resource_type="reachy",
        resource_id=uuid4(),
        parameters_commitment=base.parameters_commitment,
        uncertainty_micros=0,
        expires_at=base.expires_at,
        idempotency_key=base.idempotency_key,
        registered_asset_id="fixture-wave-v1",
    )
    await _accepted_action_attach(runtime, draft, context)
    await runtime.runtime.action_proposals.stage(draft, context)
    sealed = await _accepted_action_sealed(runtime, "action", draft.proposal_id)
    return _open(sealed), sealed


async def _accepted_snapshot_enroll_action(runtime):
    consent = await lockout_support._canonical_sql(
        runtime.factory, lambda connection: _consent(connection, runtime), commit=True
    )
    base = _action(runtime, "identity_enrollment")
    draft = IdentityActionDraft(
        proposal_id=base.proposal_id,
        schema_version="1.0",
        action_name="identity.enroll",
        resource_type="identity",
        resource_id=runtime.actor,
        subject_id=runtime.actor,
        modality="face",
        expected_profile_version=1,
        expected_consent_receipt_id=consent,
        reenrollment_days=90,
        parameters_commitment=base.parameters_commitment,
        uncertainty_micros=0,
        expires_at=base.expires_at,
        idempotency_key=base.idempotency_key,
    )
    context = _context_for(runtime)
    await _accepted_action_attach(runtime, draft, context)
    await runtime.runtime.action_proposals.stage(draft, context)
    sealed = await _accepted_action_sealed(runtime, "action", draft.proposal_id)
    return _open(sealed), sealed, consent


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_original_external_claim_and_later_receipt_are_both_reached(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        request, sealed = await _accepted_snapshot_external(production)

        def seed_history(connection):
            grant = _grant(connection, production)
            claim = _claim(connection, request, grant)
            _decision(connection, request, sealed, grant=grant, claim=claim)
            return grant, claim

        grant, claim = await lockout_support._canonical_sql(
            production.factory, seed_history, commit=True
        )
        _, selection, supports, verified = await _accepted_snapshot_read(production)
        assert selection[4] == (grant,)
        assert selection[5] == (claim,)
        assert {name for name, _ in supports} == {"grant", "claim"}
        assert verified.decisions[0].decision == "approved"

        def update_history(connection):
            receipt = _receipt(connection, request)
            now = utc_storage(request.created_at)
            connection.exec_driver_sql(
                "UPDATE action_execution_claims SET state='succeeded',receipt_id=?,"
                "sent_at=?,finished_at=? WHERE id=?",
                (str(receipt), now, now, str(claim)),
            )
            connection.exec_driver_sql(
                "UPDATE action_proposals SET status='executed',execution_receipt_id=? WHERE id=?",
                (str(receipt), str(request.key.request_id)),
            )
            return receipt

        receipt = await lockout_support._canonical_sql(
            production.factory, update_history, commit=True
        )
        _, _, supports, verified = await _accepted_snapshot_read(production)
        assert {dict(row)["id"] for name, row in supports if name == "receipt"} == {receipt}
        assert len([1 for name, _ in supports if name == "claim"]) == 1
        assert verified.decisions[0].decision == "approved"

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("corruption", ["grant_household", "grant_subject", "claim_proposal"])
async def test_reached_contradiction_is_selected_before_final_denial(lockout_case, corruption):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        request, sealed = await _accepted_snapshot_external(production)
        other_request, _ = await _accepted_snapshot_external(production)
        foreign_household, foreign_actor, _ = await _accepted_snapshot_seed_other_household(
            production
        )

        def seed_history(connection):
            grant = _grant(connection, production)
            claim = _claim(connection, request, grant)
            _decision(connection, request, sealed, grant=grant, claim=claim)
            return grant, claim

        grant, claim = await lockout_support._canonical_sql(
            production.factory, seed_history, commit=True
        )
        await _accepted_snapshot_read(production)

        def update_history(connection):
            if corruption == "claim_proposal":
                connection.exec_driver_sql(
                    "UPDATE action_execution_claims SET proposal_id=? WHERE id=?",
                    (str(other_request.key.request_id), str(claim)),
                )
            else:
                column = "household_id" if corruption == "grant_household" else "subject_id"
                value = foreign_household if corruption == "grant_household" else foreign_actor
                connection.exec_driver_sql(
                    f"UPDATE authentication_grants SET {column}=? WHERE id=?",
                    (str(value), str(grant)),
                )

        await lockout_support._canonical_sql(production.factory, update_history, commit=True)
        _, _, supports, snapshot = await _accepted_snapshot_read(production, verify=False)
        assert any(name == "grant" and dict(row)["id"] == grant for name, row in supports)
        assert any(name == "claim" and dict(row)["claim_id"] == claim for name, row in supports)
        with pytest.raises(ValueError):
            verify_approval_history(snapshot, keys=_keys())

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_absent_independently_retained_claim_and_grant_are_not_reconstructed(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        request, sealed = await _accepted_snapshot_external(production)

        def seed_history(connection):
            grant = _grant(connection, production)
            claim = _claim(connection, request, grant)
            _decision(connection, request, sealed, grant=grant, claim=claim)
            return grant, claim

        grant, claim = await lockout_support._canonical_sql(
            production.factory, seed_history, commit=True
        )
        await _accepted_snapshot_read(production)

        def update_history(connection):
            connection.exec_driver_sql(
                "DELETE FROM action_execution_claims WHERE id=?", (str(claim),)
            )
            connection.exec_driver_sql(
                "DELETE FROM authentication_grants WHERE id=?", (str(grant),)
            )

        await lockout_support._canonical_sql(production.factory, update_history, commit=True)
        _, selection, supports, verified = await _accepted_snapshot_read(production)
        assert selection[4:6] == ((grant,), (claim,))
        assert supports == ()
        assert verified.decisions[0].decision == "approved"

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_prepared_references_expand_union_instead_of_filtering_bad_association(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        request, sealed = await _accepted_snapshot_external(production)
        other, _ = await _accepted_snapshot_external(production)

        def seed_history(connection):
            grant = _grant(connection, production)
            claim = _claim(connection, request, grant)
            _decision(connection, request, sealed, grant=grant, claim=claim)
            prepared = _prepared(connection, production, request, grant, claim)
            return grant, claim, prepared

        grant, claim, prepared = await lockout_support._canonical_sql(
            production.factory, seed_history, commit=True
        )
        await _accepted_snapshot_read(production)

        def update_history(connection):
            other_grant = _grant(connection, production)
            other_claim = _claim(connection, other, other_grant)
            connection.exec_driver_sql(
                "UPDATE prepared_mutations SET claim_id=?,grant_id=? WHERE id=?",
                (str(other_claim), str(other_grant), str(prepared)),
            )
            return other_grant, other_claim

        other_grant, other_claim = await lockout_support._canonical_sql(
            production.factory, update_history, commit=True
        )
        _, _, supports, snapshot = await _accepted_snapshot_read(production, verify=False)
        assert {dict(row)["id"] for name, row in supports if name == "grant"} == {
            grant,
            other_grant,
        }
        assert {dict(row)["claim_id"] for name, row in supports if name == "claim"} == {
            claim,
            other_claim,
        }
        assert any(name == "prepared" and dict(row)["id"] == prepared for name, row in supports)
        with pytest.raises(ValueError):
            verify_approval_history(snapshot, keys=_keys())

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_source_timestamp_storage_cannot_hide_invalid_calendar_time(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = await _accepted_snapshot_stage_action(production)
        await _accepted_snapshot_read(production)
        # The SQL GLOB admits the shape; strict canonical datetime parsing must reject
        # the impossible month. Keep created < expires lexically for source CHECKs.

        def mutate(connection):
            connection.exec_driver_sql(
                "UPDATE action_proposals SET created_at=? WHERE id=?",
                ("1900-99-01T00:00:00.000000Z", str(action.proposal_id)),
            )

        await lockout_support._canonical_sql(production.factory, mutate, commit=True)
        with pytest.raises(ValueError):
            await _accepted_snapshot_read(production)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("corruption", ["detached_grant", "duplicate_grant_match", "wrong_subject"])
async def test_enrollment_result_and_all_original_grant_matches_are_retained(
    lockout_case, corruption
):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        request, sealed, consent = await _accepted_snapshot_enroll_action(production)
        foreign_household, foreign_actor, _ = await _accepted_snapshot_seed_other_household(
            production
        )

        def seed_history(connection):
            grant = _grant(connection, production)
            result = _enrollment(connection, production, consent, grant)
            receipt = _receipt(connection, request)
            _decision(connection, request, sealed, grant=grant, receipt=receipt, enrollment=result)
            return grant, result

        grant, result = await lockout_support._canonical_sql(
            production.factory, seed_history, commit=True
        )
        _, selection, supports, _ = await _accepted_snapshot_read(production)
        assert selection[7:] == ((result,), (grant,))
        assert {dict(row)["id"] for name, row in supports if name == "enrollment"} == {result}

        def update_history(connection):
            extra = None
            if corruption == "detached_grant":
                different_grant = _grant(connection, production)
                connection.exec_driver_sql(
                    "UPDATE enrollment_sessions SET auth_receipt_id=? WHERE id=?",
                    (str(different_grant), str(result)),
                )
            elif corruption == "duplicate_grant_match":
                extra = _enrollment(connection, production, consent, grant)
            else:
                connection.exec_driver_sql(
                    "UPDATE enrollment_sessions SET subject_id=? WHERE id=?",
                    (str(foreign_actor), str(result)),
                )
            return extra

        extra = await lockout_support._canonical_sql(
            production.factory, update_history, commit=True
        )
        _, _, supports, snapshot = await _accepted_snapshot_read(production, verify=False)
        rows = [dict(row) for name, row in supports if name == "enrollment"]
        assert result in {row["id"] for row in rows}
        if extra is not None:
            assert extra in {row["id"] for row in rows}
        if corruption == "wrong_subject":
            assert rows[0]["household_id"] == foreign_household
        with pytest.raises(ValueError):
            verify_approval_history(snapshot, keys=_keys())

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_cancel_targets_exact_enrollment_not_same_subject_inventory(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = await _accepted_snapshot_stage_action(production, "identity_enrollment")
        sealed = await _accepted_action_sealed(production, "action", action.proposal_id)
        request = _open(sealed)

        def seed_history(connection):
            consent = _consent(connection, production)
            original_grant = _grant(connection, production)
            cancellation_grant = _grant(connection, production)
            target = _enrollment(
                connection, production, consent, original_grant, identifier=request.resource_id
            )
            unrelated = _enrollment(connection, production, consent, original_grant)
            receipt = _receipt(connection, request)
            _decision(connection, request, sealed, grant=cancellation_grant, receipt=receipt)
            return original_grant, target, unrelated

        original_grant, target, unrelated = await lockout_support._canonical_sql(
            production.factory, seed_history, commit=True
        )
        _, selection, supports, verified = await _accepted_snapshot_read(production)
        assert selection[7:] == ((target,), ())
        rows = [dict(row) for name, row in supports if name == "enrollment"]
        assert {row["id"] for row in rows} == {target}
        assert unrelated not in {row["id"] for row in rows}
        assert rows[0]["auth_receipt_id"] == original_grant
        assert verified.decisions[0].decision == "approved"

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


def _clone_signed_action(connection, source, request):
    """Bounded metadata fixture, not a call to an event producer or executor.

    Opaque encrypted bytes are copied solely to satisfy source storage columns;
    this module never claims these clones can reload/decrypt/execute as actions.
    Signed metadata and every scalar read by the selector are coherent.
    """
    identifier, turn, idempotency = uuid4(), uuid4(), uuid4()
    cloned = replace(
        request,
        key=replace(request.key, request_id=identifier),
        turn_id=turn,
        idempotency_key=idempotency,
    )
    row = dict(source)
    row.pop("conversation_session_id")  # Actual generated column, never writable.
    row.update(id=str(identifier), turn_id=str(turn), idempotency_key=str(idempotency))
    _insert(connection, "action_proposals", row)
    sealed = _signer().seal_request(cloned)
    data = (sealed.payload, sealed.commitment.key_id, sealed.commitment.value_b64)
    _insert(
        connection,
        "action_approval_request_evidence",
        dict(
            request_id=str(identifier),
            request_version=1,
            payload=data[0],
            key_id=data[1],
            mac=data[2],
        ),
    )
    return cloned, data


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("extra_receipt", [False, True])
async def test_cumulative_support_capacity_counts_unique_rows_and_probes_unseen_overflow(
    lockout_case, extra_receipt
):
    """1023*4 + one memory envelope + three action envelopes = 4096.

    Each accepted action contributes request+event+grant+claim. Claims are reached
    BOTH by candidate proposal and signed claim ID; grants are reached BOTH from
    claims and signed events. No duplicate fetch may consume budget, and one later
    receipt must still be detected after the exact unique capacity is reached.
    """
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        original, original_sealed = await _accepted_snapshot_external(production)
        await _stage_memory(production)

        def seed_capacity(connection):
            source = dict(
                connection.exec_driver_sql(
                    "SELECT * FROM action_proposals WHERE id=?", (str(original.key.request_id),)
                )
                .mappings()
                .one()
            )
            requests = [(original, original_sealed)]
            requests.extend(_clone_signed_action(connection, source, original) for _ in range(1022))
            for request, sealed in requests:
                grant = _grant(connection, production)
                claim = _claim(connection, request, grant)
                _decision(connection, request, sealed, grant=grant, claim=claim)
            for _ in range(3):
                _clone_signed_action(connection, source, original)
            # Irrelevant inventory does not spend the authenticated association budget.
            consent = _consent(connection, production)
            for _ in range(3):
                unrelated_grant = _grant(connection, production)
                _enrollment(connection, production, consent, unrelated_grant)

        await lockout_support._canonical_sql(production.factory, seed_capacity, commit=True)
        first, _, supports, verified = await _accepted_snapshot_read(production)
        envelope_count = sum(name in {"request_evidence", "event_evidence"} for name, _ in first[2])
        assert envelope_count == 2050
        assert len(supports) == 2046
        assert envelope_count + len(supports) == 4096
        assert (
            len(
                {
                    (name, dict(fields)["claim_id" if name == "claim" else "id"])
                    for name, fields in supports
                }
            )
            == 2046
        )
        assert len(verified.requests) == 1027
        assert len(verified.decisions) == 1023
        if extra_receipt:

            def add_receipt(connection):
                receipt = _receipt(connection, original)
                now = utc_storage(original.created_at)
                connection.exec_driver_sql(
                    "UPDATE action_execution_claims SET state='succeeded',receipt_id=?,"
                    "sent_at=?,finished_at=? WHERE proposal_id=?",
                    (str(receipt), now, now, str(original.key.request_id)),
                )
                connection.exec_driver_sql(
                    "UPDATE action_proposals SET status='executed',"
                    "execution_receipt_id=? WHERE id=?",
                    (str(receipt), str(original.key.request_id)),
                )

            await lockout_support._canonical_sql(production.factory, add_receipt, commit=True)
            with pytest.raises(ValueError):
                await _accepted_snapshot_read(production)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_duplicate_enrollment_page_cannot_hide_unseen_support_at_capacity(lockout_case):
    """Selector capacity ONLY: these 128 shared-grant results are not valid history.

    Authenticate real signed stage1 metadata rather than inventing selection/count.
    Exact result IDs reach 128 rows first. The create-grant route then encounters
    a full duplicate page before a deterministic later 129th row. Even with zero
    remaining unique capacity, it must continue and reject that unseen row.
    """
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        original, original_sealed, consent = await _accepted_snapshot_enroll_action(production)
        results = tuple(UUID(int=index) for index in range(1, 129))

        def seed_capacity(connection):
            source = dict(
                connection.exec_driver_sql(
                    "SELECT * FROM action_proposals WHERE id=?", (str(original.key.request_id),)
                )
                .mappings()
                .one()
            )
            requests = [(original, original_sealed)]
            requests.extend(_clone_signed_action(connection, source, original) for _ in range(127))
            grant = _grant(connection, production)
            for (request, sealed), result in zip(requests, results, strict=True):
                _enrollment(connection, production, consent, grant, identifier=result)
                receipt = _receipt(connection, request)
                _decision(
                    connection, request, sealed, grant=grant, receipt=receipt, enrollment=result
                )
            # 3839 envelopes + 128 receipts + 1 grant + 128 enrollments = 4096.
            # Original source was captured pending, so these remain request-only.
            for _ in range(3583):
                _clone_signed_action(connection, source, original)
            return grant

        grant = await lockout_support._canonical_sql(production.factory, seed_capacity, commit=True)

        async def select_support():
            async with owner_original(production.factory) as uow:
                try:
                    first = await uow.run_sync(
                        lambda tx: load_approval_evidence_data(
                            tx, production.household, production.clock.now()
                        )
                    )
                    selection = approval_history_support_selection(
                        approval_history_snapshot_from_data(first), keys=_keys()
                    )
                    assert selection[2] == 3839
                    assert len(selection[3]) == 3711
                    assert selection[7:] == (results, (grant,))
                    # Do not call the full verifier: duplicate create-grant sessions
                    # intentionally test reachable SQL cardinality, not valid history.
                    selected = await uow.run_sync(
                        lambda tx: load_approval_support_data(tx, selection)
                    )
                finally:
                    await uow.rollback()
            outcome = uow.transaction_outcome
            assert outcome is not None and outcome.state == "rolled_back"
            assert outcome.exit_complete and uow.terminal_release_complete
            return selected

        support = await select_support()
        assert len(support) == 257
        assert {dict(fields)["id"] for name, fields in support if name == "enrollment"} == set(
            results
        )

        def add_unseen_enrollment(connection):
            _enrollment(connection, production, consent, grant, identifier=UUID(int=129))

        await lockout_support._canonical_sql(production.factory, add_unseen_enrollment, commit=True)
        with pytest.raises(ValueError, match="owner_approval_snapshot_support_overflow"):
            await select_support()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)


@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_selected_enrollment_cannot_have_dangling_subject_under_enabled_foreign_keys(
    lockout_case,
):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        action = await _accepted_snapshot_stage_action(production, "identity_enrollment")

        def seed_enrollment(connection):
            consent = _consent(connection, production)
            grant = _grant(connection, production)
            enrollment = _enrollment(
                connection, production, consent, grant, identifier=action.resource_id
            )
            return enrollment

        enrollment = await lockout_support._canonical_sql(
            production.factory, seed_enrollment, commit=True
        )
        await _accepted_snapshot_read(production)
        with pytest.raises(IntegrityError):
            async with owner_original(production.factory) as uow:
                try:

                    def violate(tx):
                        tx.exec_driver_sql(
                            "UPDATE enrollment_sessions SET subject_id=? WHERE id=?",
                            (str(uuid4()), str(enrollment)),
                        )

                    await uow.run_sync(violate)
                finally:
                    await uow.rollback()
        outcome = uow.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and uow.terminal_release_complete
        await _accepted_snapshot_read(production)

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
