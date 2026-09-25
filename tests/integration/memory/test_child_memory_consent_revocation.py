from __future__ import annotations

# ruff: noqa: F811
import asyncio
import sys
from dataclasses import replace
from datetime import timedelta
from typing import cast
from uuid import UUID, uuid4

import pytest
from sqlalchemy import event
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.domain.profile import ConsentPurpose, GrantConsent, RevokeConsent
from tuntun_core.services.actions.approval_closures import ApprovalClosureHistory
from tuntun_core.services.actions.approval_evidence import (
    ApprovalClosureEvidence,
    ApprovalEvidenceCommitments,
    ApprovalRequestEvidence,
    ApprovalRequestKey,
    CommitmentValue,
    SealedApprovalEvidence,
)
from tuntun_core.services.actions.parameter_binding import consent_parameters
from tuntun_core.services.identity.consent import ConsentDenied
from tuntun_core.services.identity.revocation_handlers import ChildMemoryConsentRevocationHandler
from tuntun_core.services.identity.runtime import PrivateCommitmentService
from tuntun_core.services.storage_time import utc_storage

from tests.identity_support import task1_test_identity_keys
from tests.integration.memory.test_child_memory_decisions import _prepare
from tests.integration.memory.test_child_memory_proposal_authority import (
    _actual_provider_output,
    _Harness,
    child_runtime,  # noqa: F401
)


def _approval_signer() -> ApprovalEvidenceCommitments:
    return ApprovalEvidenceCommitments(
        PrivateCommitmentService(task1_test_identity_keys().action_parameters)
    )


def _approval_closures() -> ApprovalClosureHistory:
    signer = _approval_signer()
    return ApprovalClosureHistory(
        evidence=ApprovalEvidenceRepository(commitments=signer),
        commitments=signer,
    )


def _approval_request(
    harness: _Harness,
    namespace: str,
    request_id: UUID,
) -> ApprovalRequestEvidence:
    with harness.engine.connect() as connection:
        payload, key_id, mac = connection.exec_driver_sql(
            f"SELECT payload,key_id,mac FROM {namespace}_approval_request_evidence "
            "WHERE request_id=? AND request_version=1",
            (str(request_id),),
        ).one()
    request = _approval_signer().open_request(
        SealedApprovalEvidence(
            payload,
            CommitmentValue("HMAC-SHA-256", key_id, mac),
        )
    )
    assert request.key == ApprovalRequestKey(namespace, request_id, 1)
    return request


def _approval_event_rows(harness: _Harness, namespace: str, request_id: UUID):
    with harness.engine.connect() as connection:
        return tuple(
            tuple(row)
            for row in connection.exec_driver_sql(
                f"SELECT request_id,request_version,record_kind,payload,key_id,mac "
                f"FROM {namespace}_approval_event_evidence WHERE request_id=? "
                "ORDER BY record_kind",
                (str(request_id),),
            )
        )


def _open_closure(namespace: str, request_id: UUID, row) -> ApprovalClosureEvidence:
    raw_id, version, kind, payload, key_id, mac = row
    assert (raw_id, version, kind) == (str(request_id), 1, "closure")
    closure = _approval_signer().open_closure(
        SealedApprovalEvidence(
            payload,
            CommitmentValue("HMAC-SHA-256", key_id, mac),
        )
    )
    assert closure.key == ApprovalRequestKey(namespace, request_id, 1)
    return closure


_CONSENT_ROLLBACK_TABLES = (
    "consent_receipts",
    "subjects",
    "action_proposals",
    "prepared_mutations",
    "memory_proposals",
    "action_approval_request_evidence",
    "action_approval_event_evidence",
    "memory_approval_request_evidence",
    "memory_approval_event_evidence",
    "audit_receipts",
    "audit_segments",
)


def _consent_rollback_snapshot(harness: _Harness):
    with harness.engine.connect() as connection:
        return {
            table: tuple(
                sorted(
                    (tuple(row) for row in connection.exec_driver_sql(f"SELECT * FROM {table}")),
                    key=repr,
                )
            )
            for table in _CONSENT_ROLLBACK_TABLES
        }


def _insert_household_and_adult(harness: _Harness, *, household_id, subject_id) -> None:
    with harness.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (
                str(household_id),
                b"isolated-household",
                "Asia/Singapore",
                utc_storage(harness.clock.now()),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES(?,?,NULL,0,'adult',?,NULL,?,1,1,1,NULL,?,?,NULL)",
            (
                str(subject_id),
                str(household_id),
                b"isolated-adult-label-000000000",
                b"[]",
                utc_storage(harness.clock.now()),
                utc_storage(harness.clock.now()),
            ),
        )


def _insert_admin_session(connection, harness: _Harness, *, household_id, subject_id, session_id):
    now = harness.clock.now()
    connection.exec_driver_sql(
        "INSERT INTO admin_sessions "
        "(id,household_id,subject_id,auth_grant_id,owner_generation,profile_version,"
        "session_version,access_mode,authenticated_at,idle_expires_at,"
        "absolute_expires_at,revoked_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,NULL)",
        (
            str(session_id),
            str(household_id),
            str(subject_id),
            None,
            1,
            1,
            1,
            "loopback",
            utc_storage(now),
            utc_storage(now + timedelta(hours=1)),
            utc_storage(now + timedelta(hours=2)),
        ),
    )


def _insert_consumed_grant(connection, harness: _Harness, *, household_id, subject_id):
    challenge_id, grant_id = uuid4(), uuid4()
    now = harness.clock.now()
    connection.exec_driver_sql(
        "INSERT INTO authentication_challenges "
        "(id,household_id,subject_id,credential_id,binding_json,binding_hmac_key_id,"
        "binding_hmac,requested_assurance,factor,state,issued_at,expires_at,verified_at) "
        "VALUES(?,?,?,NULL,?,?,?,?,?,?,?,?,?)",
        (
            str(challenge_id),
            str(household_id),
            str(subject_id),
            b"{}",
            "child-revoke-binding-v1",
            b"b" * 32,
            "passkey_verified",
            "passkey",
            "verified",
            utc_storage(now),
            utc_storage(now + timedelta(hours=1)),
            utc_storage(now),
        ),
    )
    connection.exec_driver_sql(
        "INSERT INTO authentication_grants "
        "(id,challenge_id,household_id,subject_id,binding_json,binding_hmac_key_id,"
        "binding_hmac,assurance,assurance_source,subject_authority_generation,"
        "issued_at,expires_at,consumed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            str(grant_id),
            str(challenge_id),
            str(household_id),
            str(subject_id),
            b"{}",
            "child-revoke-binding-v1",
            b"b" * 32,
            "passkey_verified",
            "passkey",
            1,
            utc_storage(now),
            utc_storage(now + timedelta(hours=1)),
            utc_storage(now),
        ),
    )
    return grant_id


def _seed_action_prepared(
    harness: _Harness,
    *,
    memory_proposal_id,
    action_name: str = "memory.approve",
    resource_type: str = "memory",
    resource_id=None,
    household_id=None,
    guardian_id=None,
    action_status: str = "pending",
    prepared_state: str | None = "open",
    prepared_relation: str = "exact",
):
    household_id = household_id or harness.household_id
    guardian_id = guardian_id or harness.guardian_id
    resource_id = resource_id or memory_proposal_id
    action_id, idempotency_key, admin_session_id = uuid4(), uuid4(), uuid4()
    receipt_id = uuid4() if action_status == "executed" else None
    now = harness.clock.now()
    with harness.engine.begin() as connection:
        _insert_admin_session(
            connection,
            harness,
            household_id=household_id,
            subject_id=guardian_id,
            session_id=admin_session_id,
        )
        connection.exec_driver_sql(
            "INSERT INTO action_proposals "
            "(id,household_id,subject_id,subject_authority_generation,session_id,turn_id,"
            "origin,schema_version,action_name,resource_type,resource_id,resource_scope,"
            "draft_ciphertext,draft_nonce,wrapped_dek,root_key_id,"
            "parameter_commitment_key_id,parameter_commitment_hmac,draft_commitment_key_id,"
            "draft_commitment_hmac,provenance_receipt_id,provenance_commitment_key_id,"
            "provenance_commitment_hmac,uncertainty_micros,idempotency_key,policy_version,"
            "required_assurance,status,execution_receipt_id,created_at,expires_at,"
            "admin_session_id) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(action_id),
                str(household_id),
                str(guardian_id),
                1,
                str(admin_session_id),
                str(uuid4()),
                "admin",
                "1.0",
                action_name,
                resource_type,
                str(resource_id),
                f"{resource_type}:{resource_id}:{action_id}",
                f"draft-{action_id}".encode(),
                b"n" * 24,
                b"w" * 48,
                "child-revoke-action-root-v1",
                "child-revoke-parameter-v1",
                b"p" * 32,
                "child-revoke-draft-v1",
                b"d" * 32,
                str(uuid4()),
                "child-revoke-provenance-v1",
                b"v" * 32,
                0,
                str(idempotency_key),
                "phase1-v1",
                "passkey_verified",
                action_status,
                None if receipt_id is None else str(receipt_id),
                utc_storage(now),
                utc_storage(now + timedelta(hours=1)),
                str(admin_session_id),
            ),
        )
        grant_id = None
        claim_id = None
        provider_name = None
        executed_at = None
        if prepared_state in {"external_pending", "executed"}:
            grant_id = _insert_consumed_grant(
                connection,
                harness,
                household_id=household_id,
                subject_id=guardian_id,
            )
        if prepared_state == "external_pending":
            claim_id, provider_name = uuid4(), "synthetic-memory-decision"
            connection.exec_driver_sql(
                "INSERT INTO action_execution_claims "
                "(id,proposal_id,grant_id,provider_name,state,receipt_id,claim_hmac_key_id,"
                "claim_hmac,created_at,sent_at,finished_at) "
                "VALUES(?,?,?,?, 'pending',NULL,?,?,?,NULL,NULL)",
                (
                    str(claim_id),
                    str(action_id),
                    str(grant_id),
                    provider_name,
                    "child-revoke-claim-v1",
                    b"c" * 32,
                    utc_storage(now),
                ),
            )
        if action_status == "executed":
            connection.exec_driver_sql(
                "INSERT INTO action_receipts "
                "(id,proposal_id,household_id,action_name,resource_scope,resource_id,"
                "idempotency_key,outcome,reason_code,receipt_hmac_key_id,receipt_hmac,"
                "occurred_at) SELECT ?,id,household_id,action_name,resource_scope,"
                "resource_id,idempotency_key,'executed','synthetic-fixture',?,?,? "
                "FROM action_proposals WHERE id=?",
                (
                    str(receipt_id),
                    "child-revoke-receipt-v1",
                    b"r" * 32,
                    utc_storage(now),
                    str(action_id),
                ),
            )
            executed_at = now
        prepared_id = None
        if prepared_state is not None:
            prepared_id = uuid4()
            prepared_session_id = admin_session_id
            prepared_idempotency_key = idempotency_key
            if prepared_relation == "session":
                prepared_session_id = uuid4()
                _insert_admin_session(
                    connection,
                    harness,
                    household_id=household_id,
                    subject_id=guardian_id,
                    session_id=prepared_session_id,
                )
            elif prepared_relation == "idempotency":
                prepared_idempotency_key = uuid4()
            connection.exec_driver_sql(
                "INSERT INTO prepared_mutations "
                "(id,admin_session_id,proposal_id,idempotency_key,owner_generation,"
                "profile_version,session_version,access_mode,lan_origin_generation,"
                "intent_commitment_key_id,intent_commitment_hmac,display_ciphertext,"
                "display_nonce,wrapped_dek,root_key_id,state,grant_id,claim_id,provider_name,"
                "receipt_id,created_at,expires_at,executed_at) "
                "VALUES(?,?,?,?,1,1,1,'loopback',NULL,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(prepared_id),
                    str(prepared_session_id),
                    str(action_id),
                    str(prepared_idempotency_key),
                    "child-revoke-intent-v1",
                    b"i" * 32,
                    f"display-{action_id}".encode(),
                    b"m" * 24,
                    b"e" * 48,
                    "child-revoke-display-root-v1",
                    prepared_state,
                    None if grant_id is None else str(grant_id),
                    None if claim_id is None else str(claim_id),
                    provider_name,
                    None if receipt_id is None else str(receipt_id),
                    utc_storage(now),
                    utc_storage(now + timedelta(hours=1)),
                    None if executed_at is None else utc_storage(executed_at),
                ),
            )
    return action_id, prepared_id


def _action_prepared_rows(harness: _Harness):
    with harness.engine.connect() as connection:
        actions = {
            row[0]: tuple(row[1:])
            for row in connection.exec_driver_sql(
                "SELECT id,status,draft_ciphertext,draft_nonce,wrapped_dek,expires_at "
                "FROM action_proposals ORDER BY id"
            )
        }
        prepared = {
            row[0]: tuple(row[1:])
            for row in connection.exec_driver_sql(
                "SELECT id,state,display_ciphertext,display_nonce,wrapped_dek,expires_at "
                "FROM prepared_mutations ORDER BY id"
            )
        }
    return actions, prepared


def _insert_mapping(connection, table: str, values: dict[str, object]) -> None:
    columns = tuple(values)
    connection.exec_driver_sql(
        f"INSERT INTO {table} ({','.join(columns)}) "  # noqa: S608 - fixed test table names
        f"VALUES({','.join('?' for _ in columns)})",
        tuple(values[column] for column in columns),
    )


def _clone_child_subject(harness: _Harness, subject_id) -> None:
    with harness.engine.connect() as connection:
        source = dict(
            connection.exec_driver_sql(
                "SELECT * FROM subjects WHERE id=?",
                (str(harness.child_id),),
            )
            .one()
            ._mapping
        )
    source.update(
        id=str(subject_id),
        current_consent_receipt_ids=b"[]",
        encrypted_display_label=b"isolated-child-label-00000000",
    )
    with harness.engine.begin() as connection:
        _insert_mapping(connection, "subjects", source)


def _clone_consent_receipt(harness: _Harness, receipt_id) -> None:
    with harness.engine.connect() as connection:
        source = dict(
            connection.exec_driver_sql(
                "SELECT * FROM consent_receipts WHERE id=?",
                (str(harness.current_consent_id),),
            )
            .one()
            ._mapping
        )
    source.update(
        id=str(receipt_id),
        created_at=utc_storage(harness.clock.now() - timedelta(minutes=1)),
    )
    with harness.engine.begin() as connection:
        _insert_mapping(connection, "consent_receipts", source)


def _clone_memory_proposal(
    harness: _Harness,
    source_proposal_id,
    *,
    household_id=None,
    subject_id=None,
    guardian_id=None,
    receipt_id=None,
    status: str = "pending",
    include_authority: bool = True,
):
    proposal_id = uuid4()
    with harness.engine.connect() as connection:
        proposal = dict(
            connection.exec_driver_sql(
                "SELECT * FROM memory_proposals WHERE proposal_id=?",
                (str(source_proposal_id),),
            )
            .one()
            ._mapping
        )
        authority = dict(
            connection.exec_driver_sql(
                "SELECT * FROM memory_proposal_child_authorities WHERE proposal_id=?",
                (str(source_proposal_id),),
            )
            .one()
            ._mapping
        )
    proposal.update(
        proposal_id=str(proposal_id),
        household_id=str(household_id or harness.household_id),
        subject_id=str(subject_id or harness.child_id),
        actor_subject_id=str(subject_id or harness.child_id),
        session_id=str(uuid4()),
        turn_id=str(uuid4()),
        idempotency_key=str(uuid4()),
        status=status,
        decided_at=None if status == "pending" else utc_storage(harness.clock.now()),
        decided_by_subject_id=(
            None if status == "pending" else str(guardian_id or harness.guardian_id)
        ),
        decision_grant_id=None,
    )
    authority.update(
        proposal_id=str(proposal_id),
        household_id=str(household_id or harness.household_id),
        subject_id=str(subject_id or harness.child_id),
        guardian_id=str(guardian_id or harness.guardian_id),
        child_consent_receipt_id=str(receipt_id or harness.current_consent_id),
    )
    with harness.engine.begin() as connection:
        _insert_mapping(connection, "memory_proposals", proposal)
        if include_authority:
            _insert_mapping(connection, "memory_proposal_child_authorities", authority)
    return proposal_id


def _memory_rows(harness: _Harness):
    with harness.engine.connect() as connection:
        proposals = {
            row[0]: tuple(row[1:])
            for row in connection.exec_driver_sql(
                "SELECT proposal_id,status,decided_at,decided_by_subject_id,decision_grant_id,"
                "operation,household_id,subject_id,session_id,turn_id,actor_subject_id,"
                "idempotency_key,target_memory_id,expected_memory_version,kind,audience,"
                "sensitivity,content_json,confidence_micros,reason,claim_commitment_json,"
                "source_receipt_ids_json,expires_at,created_at FROM memory_proposals "
                "ORDER BY proposal_id"
            )
        }
        authorities = {
            row[0]: tuple(row[1:])
            for row in connection.exec_driver_sql(
                "SELECT proposal_id,* FROM memory_proposal_child_authorities ORDER BY proposal_id"
            )
        }
        records = tuple(
            tuple(row) for row in connection.exec_driver_sql("SELECT * FROM memory_records")
        )
    return proposals, authorities, records


@pytest.mark.asyncio
async def test_revoke_expires_only_exact_pending_memory_decision_actions_and_open_preparations(
    child_runtime: _Harness,
) -> None:
    output, context = await _actual_provider_output(child_runtime)
    staged = await child_runtime.runtime.proposal_stager.stage(output, context)
    (memory_proposal_id,) = staged.memory_proposal_ids
    other_household_id, other_guardian_id = uuid4(), uuid4()
    _insert_household_and_adult(
        child_runtime,
        household_id=other_household_id,
        subject_id=other_guardian_id,
    )

    exact = {
        _seed_action_prepared(
            child_runtime,
            memory_proposal_id=memory_proposal_id,
            action_name=action_name,
        )
        for action_name in (
            "memory.approve",
            "memory.edit_approve",
            "memory.reject",
        )
    }
    wrong = {
        _seed_action_prepared(
            child_runtime,
            memory_proposal_id=memory_proposal_id,
            action_name="timer.create",
        ),
        _seed_action_prepared(
            child_runtime,
            memory_proposal_id=memory_proposal_id,
            resource_type="timer",
        ),
        _seed_action_prepared(
            child_runtime,
            memory_proposal_id=memory_proposal_id,
            resource_id=uuid4(),
        ),
        _seed_action_prepared(
            child_runtime,
            memory_proposal_id=memory_proposal_id,
            household_id=other_household_id,
            guardian_id=other_guardian_id,
        ),
        _seed_action_prepared(
            child_runtime,
            memory_proposal_id=memory_proposal_id,
            guardian_id=other_guardian_id,
        ),
    }
    relationship_protected = {
        _seed_action_prepared(
            child_runtime,
            memory_proposal_id=memory_proposal_id,
            action_name="memory.approve",
            prepared_relation="session",
        ),
        _seed_action_prepared(
            child_runtime,
            memory_proposal_id=memory_proposal_id,
            action_name="memory.reject",
            prepared_relation="idempotency",
        ),
    }
    external_pending = _seed_action_prepared(
        child_runtime,
        memory_proposal_id=memory_proposal_id,
        action_name="memory.edit_approve",
        prepared_state="external_pending",
    )
    executed = _seed_action_prepared(
        child_runtime,
        memory_proposal_id=memory_proposal_id,
        action_name="memory.approve",
        action_status="executed",
        prepared_state="executed",
    )
    terminal_action = _seed_action_prepared(
        child_runtime,
        memory_proposal_id=memory_proposal_id,
        action_name="memory.reject",
        action_status="expired",
    )
    terminal_prepared = _seed_action_prepared(
        child_runtime,
        memory_proposal_id=memory_proposal_id,
        action_name="memory.approve",
        prepared_state="expired",
    )
    before_actions, before_prepared = _action_prepared_rows(child_runtime)
    child_runtime.clock.current += timedelta(minutes=1)

    revoked = await _revoke_child_memory_consent(child_runtime)

    after_actions, after_prepared = _action_prepared_rows(child_runtime)
    for action_id, prepared_id in exact:
        assert after_actions[str(action_id)][0] == "expired"
        assert after_prepared[str(prepared_id)][0] == "expired"
    for action_id, prepared_id in wrong:
        assert after_actions[str(action_id)] == before_actions[str(action_id)]
        assert after_prepared[str(prepared_id)] == before_prepared[str(prepared_id)]
    for action_id, prepared_id in relationship_protected:
        assert after_actions[str(action_id)][0] == "expired"
        assert after_prepared[str(prepared_id)] == before_prepared[str(prepared_id)]
    for action_id, prepared_id in (external_pending, executed, terminal_action):
        assert after_actions[str(action_id)] == before_actions[str(action_id)]
        assert after_prepared[str(prepared_id)] == before_prepared[str(prepared_id)]
    terminal_action_id, terminal_prepared_id = terminal_prepared
    assert after_actions[str(terminal_action_id)][0] == "expired"
    assert after_prepared[str(terminal_prepared_id)] == before_prepared[str(terminal_prepared_id)]
    for row_id, before in before_actions.items():
        assert after_actions[row_id][1:] == before[1:]
    for row_id, before in before_prepared.items():
        assert after_prepared[row_id][1:] == before[1:]
    for action_id, _prepared_id in (
        exact
        | wrong
        | relationship_protected
        | {external_pending, executed, terminal_action, terminal_prepared}
    ):
        assert _approval_event_rows(child_runtime, "action", action_id) == ()
    (memory_row,) = _approval_event_rows(child_runtime, "memory", memory_proposal_id)
    memory_closure = _open_closure("memory", memory_proposal_id, memory_row)
    assert memory_closure.cause == "consent_revoked"
    assert memory_closure.actor_subject_id == revoked.actor_id
    assert memory_closure.closed_at == revoked.created_at


@pytest.mark.asyncio
async def test_revoke_selects_exact_old_receipt_household_child_and_guardian_only(
    child_runtime: _Harness,
) -> None:
    output, context = await _actual_provider_output(child_runtime)
    staged = await child_runtime.runtime.proposal_stager.stage(output, context)
    (target_id,) = staged.memory_proposal_ids
    other_child_id = uuid4()
    _clone_child_subject(child_runtime, other_child_id)
    other_household_id, other_guardian_id = uuid4(), uuid4()
    _insert_household_and_adult(
        child_runtime,
        household_id=other_household_id,
        subject_id=other_guardian_id,
    )
    other_receipt_id = uuid4()
    _clone_consent_receipt(child_runtime, other_receipt_id)
    isolated_ids = {
        _clone_memory_proposal(
            child_runtime,
            target_id,
            subject_id=other_child_id,
        ),
        _clone_memory_proposal(
            child_runtime,
            target_id,
            household_id=other_household_id,
        ),
        _clone_memory_proposal(
            child_runtime,
            target_id,
            guardian_id=other_guardian_id,
        ),
        _clone_memory_proposal(
            child_runtime,
            target_id,
            receipt_id=other_receipt_id,
        ),
        _clone_memory_proposal(
            child_runtime,
            target_id,
            status="approved",
        ),
        _clone_memory_proposal(
            child_runtime,
            target_id,
            status="expired",
        ),
        _clone_memory_proposal(
            child_runtime,
            target_id,
            subject_id=child_runtime.guardian_id,
            include_authority=False,
        ),
    }
    before_proposals, before_authorities, before_records = _memory_rows(child_runtime)
    child_runtime.clock.current += timedelta(minutes=1)

    revoked = await _revoke_child_memory_consent(child_runtime)

    after_proposals, after_authorities, after_records = _memory_rows(child_runtime)
    target_key = str(target_id)
    assert after_proposals[target_key][0] == "expired"
    assert after_proposals[target_key][2] == str(child_runtime.guardian_id)
    assert after_proposals[target_key][3] is None
    assert after_proposals[target_key][4:] == before_proposals[target_key][4:]
    for proposal_id in isolated_ids:
        assert after_proposals[str(proposal_id)] == before_proposals[str(proposal_id)]
    assert after_authorities == before_authorities
    assert after_records == before_records
    captured_receipt_ids = {row[8] for row in after_authorities.values()}
    assert str(child_runtime.current_consent_id) in captured_receipt_ids
    assert str(other_receipt_id) in captured_receipt_ids
    assert str(revoked.id) not in captured_receipt_ids


async def _revoke_child_memory_consent(harness: _Harness):
    keys = task1_test_identity_keys()
    command_without_binding = RevokeConsent(
        subject_id=harness.child_id,
        actor_id=harness.guardian_id,
        purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
        expected_latest_receipt_id=harness.current_consent_id,
        guardian_generation=1,
        policy_version="phase1-v1",
        disclosure_version="phase1-disclosure-v1",
        action_binding=ActionBinding(
            household_id=harness.household_id,
            proposal_id=uuid4(),
            turn_id=harness.turn_id,
            idempotency_key=uuid4(),
            action_name="consent.revoke",
            resource_type="consent",
            resource_id=harness.child_id,
            parameter_commitment=commit_private(
                keys.action_parameters.root_key,
                keys.action_parameters.key_id,
                "action.parameters",
                canonical_mapping_bytes({}),
            ),
            policy_version="phase1-v1",
            session_id=harness.session_id,
            subject_id=harness.guardian_id,
        ),
    )
    binding = command_without_binding.action_binding.model_copy(
        update={
            "parameter_commitment": commit_private(
                keys.action_parameters.root_key,
                keys.action_parameters.key_id,
                "action.parameters",
                canonical_mapping_bytes(consent_parameters(command_without_binding)),
            )
        }
    )
    command = command_without_binding.model_copy(update={"action_binding": binding})
    # Credential-boundary fixture only. The real service verifies the binding,
    # receipt currentness and signatures; this does not prove memory approval.
    auth = AuthContext(
        grant_id=uuid4(),
        subject_id=harness.guardian_id,
        binding=binding,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
        assurance_source="passkey",
        consumed_at=harness.clock.now(),
    )
    return await harness.consents.revoke(command, auth)


async def _grant_child_memory_consent(harness: _Harness, expected_receipt_id):
    keys = task1_test_identity_keys()
    unbound = GrantConsent(
        subject_id=harness.child_id,
        actor_id=harness.guardian_id,
        purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
        expected_latest_receipt_id=expected_receipt_id,
        guardian_generation=1,
        action_binding=ActionBinding(
            household_id=harness.household_id,
            proposal_id=uuid4(),
            turn_id=harness.turn_id,
            idempotency_key=uuid4(),
            action_name="consent.grant",
            resource_type="consent",
            resource_id=harness.child_id,
            parameter_commitment=commit_private(
                keys.action_parameters.root_key,
                keys.action_parameters.key_id,
                "action.parameters",
                canonical_mapping_bytes({}),
            ),
            policy_version="phase1-v1",
            session_id=harness.session_id,
            subject_id=harness.guardian_id,
        ),
    )
    binding = unbound.action_binding.model_copy(
        update={
            "parameter_commitment": commit_private(
                keys.action_parameters.root_key,
                keys.action_parameters.key_id,
                "action.parameters",
                canonical_mapping_bytes(consent_parameters(unbound)),
            )
        }
    )
    command = unbound.model_copy(update={"action_binding": binding})
    auth = AuthContext(
        grant_id=uuid4(),
        subject_id=harness.guardian_id,
        binding=binding,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
        assurance_source="passkey",
        consumed_at=harness.clock.now(),
    )
    return await harness.consents.grant(command, auth)


@pytest.mark.asyncio
async def test_real_child_consent_revoke_expires_proposal_captured_by_exact_old_receipt(
    child_runtime: _Harness,
) -> None:
    output, context = await _actual_provider_output(child_runtime)
    result = await child_runtime.runtime.proposal_stager.stage(output, context)
    (proposal_id,) = result.memory_proposal_ids
    child_runtime.clock.current += timedelta(minutes=1)

    revoked = await _revoke_child_memory_consent(child_runtime)

    assert revoked.id != child_runtime.current_consent_id
    assert revoked.granted is False
    with child_runtime.engine.connect() as connection:
        proposal = connection.exec_driver_sql(
            "SELECT status,decided_by_subject_id,decision_grant_id "
            "FROM memory_proposals WHERE proposal_id=?",
            (str(proposal_id),),
        ).one()
        authority_receipt_id = connection.exec_driver_sql(
            "SELECT child_consent_receipt_id FROM memory_proposal_child_authorities "
            "WHERE proposal_id=?",
            (str(proposal_id),),
        ).scalar_one()
        memory_count = connection.exec_driver_sql(
            "SELECT count(*) FROM memory_records"
        ).scalar_one()
    assert tuple(proposal) == ("expired", str(child_runtime.guardian_id), None)
    assert authority_receipt_id == str(child_runtime.current_consent_id)
    assert memory_count == 0
    request = _approval_request(child_runtime, "memory", proposal_id)
    (row,) = _approval_event_rows(child_runtime, "memory", proposal_id)
    closure = _open_closure("memory", proposal_id, row)
    assert closure.household_id == child_runtime.household_id
    assert closure.request_commitment == _approval_signer().seal_request(request).commitment
    assert closure.cause == "consent_revoked"
    assert closure.actor_subject_id == revoked.actor_id == child_runtime.guardian_id
    assert closure.closed_at == revoked.created_at


@pytest.mark.asyncio
async def test_real_child_consent_revoke_closes_pending_action_and_underlying_memory(
    child_runtime: _Harness,
) -> None:
    staged_action, _grant_id, _result_id, memory = await _prepare(child_runtime)
    action_request = _approval_request(child_runtime, "action", staged_action.proposal_id)
    memory_request = _approval_request(child_runtime, "memory", memory.proposal_id)
    assert action_request.key.request_id != memory_request.key.request_id
    child_runtime.clock.current += timedelta(minutes=1)

    revoked = await _revoke_child_memory_consent(child_runtime)

    (action_row,) = _approval_event_rows(
        child_runtime,
        "action",
        staged_action.proposal_id,
    )
    (memory_row,) = _approval_event_rows(child_runtime, "memory", memory.proposal_id)
    action_closure = _open_closure("action", staged_action.proposal_id, action_row)
    memory_closure = _open_closure("memory", memory.proposal_id, memory_row)
    assert (
        action_closure.request_commitment
        == _approval_signer().seal_request(action_request).commitment
    )
    assert (
        memory_closure.request_commitment
        == _approval_signer().seal_request(memory_request).commitment
    )
    assert action_closure.request_commitment != memory_closure.request_commitment
    for closure in (action_closure, memory_closure):
        assert closure.cause == "consent_revoked"
        assert closure.actor_subject_id == revoked.actor_id == child_runtime.guardian_id
        assert closure.closed_at == revoked.created_at
    with child_runtime.engine.connect() as connection:
        action_status = connection.exec_driver_sql(
            "SELECT status FROM action_proposals WHERE id=?",
            (str(staged_action.proposal_id),),
        ).scalar_one()
        memory_status = connection.exec_driver_sql(
            "SELECT status FROM memory_proposals WHERE proposal_id=?",
            (str(memory.proposal_id),),
        ).scalar_one()
    assert (action_status, memory_status) == ("expired", "expired")


@pytest.mark.asyncio
async def test_consent_revoke_preserves_first_closure_bytes_and_rejects_earlier_replay(
    child_runtime: _Harness,
) -> None:
    output, context = await _actual_provider_output(child_runtime)
    result = await child_runtime.runtime.proposal_stager.stage(output, context)
    (proposal_id,) = result.memory_proposal_ids
    request = _approval_request(child_runtime, "memory", proposal_id)
    signer = _approval_signer()
    first = ApprovalClosureEvidence(
        key=request.key,
        household_id=request.household_id,
        request_commitment=signer.seal_request(request).commitment,
        cause="profile_deleted",
        actor_subject_id=child_runtime.guardian_id,
        closed_at=child_runtime.clock.now(),
    )
    repository = ApprovalEvidenceRepository(commitments=signer)
    async with child_runtime.factory() as uow:
        await repository.put_closure_in_uow(uow, first)
        await uow.commit()
    first_rows = _approval_event_rows(child_runtime, "memory", proposal_id)
    child_runtime.clock.current += timedelta(minutes=1)

    await _revoke_child_memory_consent(child_runtime)

    assert _approval_event_rows(child_runtime, "memory", proposal_id) == first_rows
    (row,) = first_rows
    assert _open_closure("memory", proposal_id, row) == first
    with child_runtime.engine.connect() as connection:
        assert (
            connection.exec_driver_sql(
                "SELECT status FROM memory_proposals WHERE proposal_id=?",
                (str(proposal_id),),
            ).scalar_one()
            == "expired"
        )
    async with child_runtime.factory() as uow:
        with pytest.raises(ValueError, match="^invalid approval request storage$"):
            await repository.put_closure_in_uow(
                uow,
                replace(first, closed_at=first.closed_at - timedelta(seconds=1)),
            )
        await uow.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize("decision", ("approve", "reject"))
async def test_consent_revoke_excludes_terminal_memory_and_retains_real_decisions(
    child_runtime: _Harness,
    decision: str,
) -> None:
    staged_action, grant_id, _result_id, memory = await _prepare(
        child_runtime,
        decision=decision,
    )
    await child_runtime.runtime.action_mutations.execute(staged_action.proposal_id, grant_id)
    action_before = _approval_event_rows(child_runtime, "action", staged_action.proposal_id)
    memory_before = _approval_event_rows(child_runtime, "memory", memory.proposal_id)
    assert len(action_before) == len(memory_before) == 1
    child_runtime.clock.current += timedelta(minutes=1)

    await _revoke_child_memory_consent(child_runtime)

    assert _approval_event_rows(child_runtime, "action", staged_action.proposal_id) == action_before
    assert _approval_event_rows(child_runtime, "memory", memory.proposal_id) == memory_before
    with child_runtime.engine.connect() as connection:
        statuses = (
            connection.exec_driver_sql(
                "SELECT status FROM action_proposals WHERE id=?",
                (str(staged_action.proposal_id),),
            ).scalar_one(),
            connection.exec_driver_sql(
                "SELECT status FROM memory_proposals WHERE proposal_id=?",
                (str(memory.proposal_id),),
            ).scalar_one(),
        )
    assert statuses == ("executed", "approved" if decision == "approve" else "rejected")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "invalid_input",
    ("purpose", "granted", "new_receipt", "not_uuid", "wrong_actor"),
)
async def test_child_memory_handler_rejects_invalid_input_before_any_mutation(
    child_runtime: _Harness,
    invalid_input: str,
) -> None:
    output, context = await _actual_provider_output(child_runtime)
    await child_runtime.runtime.proposal_stager.stage(output, context)
    current = await child_runtime.consents.require_current(
        child_runtime.child_id,
        ConsentPurpose.CHILD_DURABLE_MEMORY,
        child_runtime.clock.now(),
    )
    receipt = current.model_copy(
        update={
            "id": uuid4(),
            "granted": False,
            "created_at": child_runtime.clock.now() + timedelta(minutes=1),
            "expires_at": child_runtime.clock.now() + timedelta(minutes=1),
        }
    )
    auth = AuthContext(
        grant_id=uuid4(),
        subject_id=child_runtime.guardian_id,
        binding=ActionBinding(
            household_id=child_runtime.household_id,
            proposal_id=uuid4(),
            turn_id=child_runtime.turn_id,
            idempotency_key=uuid4(),
            action_name="consent.revoke",
            resource_type="consent",
            resource_id=child_runtime.child_id,
            parameter_commitment=commit_private(
                task1_test_identity_keys().action_parameters.root_key,
                task1_test_identity_keys().action_parameters.key_id,
                "action.parameters",
                canonical_mapping_bytes({}),
            ),
            policy_version="phase1-v1",
            session_id=child_runtime.session_id,
            subject_id=child_runtime.guardian_id,
        ),
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
        assurance_source="passkey",
        consumed_at=child_runtime.clock.now(),
    )
    replaced_receipt_id = child_runtime.current_consent_id
    if invalid_input == "purpose":
        receipt = receipt.model_copy(update={"purpose": ConsentPurpose.CLOUD_TTS})
    elif invalid_input == "granted":
        receipt = receipt.model_copy(update={"granted": True})
    elif invalid_input == "new_receipt":
        replaced_receipt_id = receipt.id
    elif invalid_input == "not_uuid":
        replaced_receipt_id = cast(object, str(replaced_receipt_id))  # type: ignore[assignment]
    else:
        auth = auth.model_copy(update={"subject_id": uuid4()})
    with child_runtime.engine.connect() as connection:
        before = tuple(connection.exec_driver_sql("SELECT * FROM memory_proposals").one())

    async with child_runtime.factory() as uow:
        with pytest.raises(
            RuntimeError,
            match="^child_memory_consent_revocation_input_mismatch$",
        ):
            await ChildMemoryConsentRevocationHandler(closures=_approval_closures()).apply_in_uow(
                uow,
                receipt,
                auth,
                child_runtime.clock.now(),
                replaced_receipt_id=replaced_receipt_id,  # type: ignore[arg-type]
            )
        await uow.rollback()

    with child_runtime.engine.connect() as connection:
        after = tuple(connection.exec_driver_sql("SELECT * FROM memory_proposals").one())
    assert after == before


@pytest.mark.asyncio
async def test_selected_damaged_memory_request_rolls_back_consent_and_all_captured_work(
    child_runtime: _Harness,
) -> None:
    staged_action, _grant_id, _result_id, memory = await _prepare(child_runtime)
    with child_runtime.engine.begin() as connection:
        payload, key_id, _mac = connection.exec_driver_sql(
            "SELECT payload,key_id,mac FROM memory_approval_request_evidence "
            "WHERE request_id=? AND request_version=1",
            (str(memory.proposal_id),),
        ).one()
        connection.exec_driver_sql(
            "DELETE FROM memory_approval_request_evidence WHERE request_id=? AND request_version=1",
            (str(memory.proposal_id),),
        )
        connection.exec_driver_sql(
            "INSERT INTO memory_approval_request_evidence "
            "(request_id,request_version,payload,key_id,mac) VALUES (?,1,?,?,?)",
            (str(memory.proposal_id), payload, key_id, "A" * 43 + "="),
        )
    baseline = _consent_rollback_snapshot(child_runtime)
    witnessed_statuses: list[tuple[str, str]] = []

    def witness_memory_update(
        connection,
        _cursor,
        statement,
        _parameters,
        _context,
        _executemany,
    ) -> None:
        if not statement.startswith("UPDATE memory_proposals SET status='expired'"):
            return
        memory_status = connection.exec_driver_sql(
            "SELECT status FROM memory_proposals WHERE proposal_id=?",
            (str(memory.proposal_id),),
        ).scalar_one()
        action_status = connection.exec_driver_sql(
            "SELECT status FROM action_proposals WHERE id=?",
            (str(staged_action.proposal_id),),
        ).scalar_one()
        witnessed_statuses.append((action_status, memory_status))

    event.listen(child_runtime.engine, "after_cursor_execute", witness_memory_update)
    child_runtime.clock.current += timedelta(minutes=1)
    try:
        with pytest.raises(ValueError, match="^invalid approval evidence$"):
            await _revoke_child_memory_consent(child_runtime)
    finally:
        event.remove(child_runtime.engine, "after_cursor_execute", witness_memory_update)

    assert witnessed_statuses == [("expired", "expired")]
    assert _consent_rollback_snapshot(child_runtime) == baseline


@pytest.mark.asyncio
async def test_consent_revoke_cancellation_after_closure_callback_commits_nothing(
    child_runtime: _Harness,
    monkeypatch,
) -> None:
    staged_action, _grant_id, _result_id, memory = await _prepare(child_runtime)
    baseline = _consent_rollback_snapshot(child_runtime)
    callback_returned = asyncio.Event()
    release = asyncio.Event()
    observed: list[tuple[str, str, int, int]] = []
    original_run_sync = AsyncUnitOfWork.run_sync

    async def pause_after_closure_callback(self, operation):
        result = await original_run_sync(self, operation)
        if operation.__name__ == "expire_captured_work":
            observed.append(
                await original_run_sync(
                    self,
                    lambda tx: (
                        tx.exec_driver_sql(
                            "SELECT status FROM action_proposals WHERE id=?",
                            (str(staged_action.proposal_id),),
                        ).scalar_one(),
                        tx.exec_driver_sql(
                            "SELECT status FROM memory_proposals WHERE proposal_id=?",
                            (str(memory.proposal_id),),
                        ).scalar_one(),
                        tx.exec_driver_sql(
                            "SELECT count(*) FROM action_approval_event_evidence "
                            "WHERE request_id=? AND record_kind='closure'",
                            (str(staged_action.proposal_id),),
                        ).scalar_one(),
                        tx.exec_driver_sql(
                            "SELECT count(*) FROM memory_approval_event_evidence "
                            "WHERE request_id=? AND record_kind='closure'",
                            (str(memory.proposal_id),),
                        ).scalar_one(),
                    ),
                )
            )
            callback_returned.set()
            await release.wait()
        return result

    monkeypatch.setattr(AsyncUnitOfWork, "run_sync", pause_after_closure_callback)
    task: asyncio.Task[object] | None = None
    waiter: asyncio.Task[bool] | None = None
    try:
        task = asyncio.create_task(_revoke_child_memory_consent(child_runtime))
        waiter = asyncio.create_task(callback_returned.wait())
        done, _pending = await asyncio.wait(
            {task, waiter},
            timeout=5,
            return_when=asyncio.FIRST_COMPLETED,
        )
        if not done:
            pytest.fail("consent closure callback gate timed out")
        if task in done:
            result = task.result()
            pytest.fail(f"consent revoke completed before closure gate: {result!r}")
        assert waiter in done and waiter.result() is True
        assert observed == [("expired", "expired", 1, 1)]
        task.cancel()
    finally:
        primary_error = sys.exception()
        cleanup_errors: list[BaseException] = []
        release.set()
        for owned in (waiter, task):
            if owned is not None and not owned.done():
                owned.cancel()
        for owned in (waiter, task):
            if owned is not None:
                try:
                    await owned
                except asyncio.CancelledError:
                    pass
                except BaseException as cleanup_error:
                    if cleanup_error is not primary_error:
                        cleanup_errors.append(cleanup_error)
        if cleanup_errors:
            if primary_error is not None:
                for cleanup_error in cleanup_errors:
                    primary_error.add_note(
                        "additional consent cancellation cleanup failure: "
                        f"{type(cleanup_error).__name__}: {cleanup_error}"
                    )
            else:
                cleanup_error = cleanup_errors[0]
                for additional_error in cleanup_errors[1:]:
                    cleanup_error.add_note(
                        "additional consent cancellation cleanup failure: "
                        f"{type(additional_error).__name__}: {additional_error}"
                    )
                raise cleanup_error

    assert task is not None
    if not task.cancelled():
        result = task.result()
        pytest.fail(f"consent revoke escaped cancellation: {result!r}")
    assert task.cancelled()
    assert _consent_rollback_snapshot(child_runtime) == baseline


@pytest.mark.asyncio
async def test_revoke_audit_failure_rolls_back_receipt_and_memory_cancellation(
    child_runtime: _Harness,
) -> None:
    output, context = await _actual_provider_output(child_runtime)
    staged = await child_runtime.runtime.proposal_stager.stage(output, context)
    (memory_proposal_id,) = staged.memory_proposal_ids
    action_id, prepared_id = _seed_action_prepared(
        child_runtime,
        memory_proposal_id=memory_proposal_id,
        action_name="memory.approve",
    )
    before = _consent_rollback_snapshot(child_runtime)

    def fail_audit(_conn, _cursor, statement, _parameters, _context, _executemany):
        if statement.startswith("INSERT INTO audit_receipts"):
            raise RuntimeError("injected_consent_audit_failure")

    event.listen(child_runtime.engine, "before_cursor_execute", fail_audit)
    child_runtime.clock.current += timedelta(minutes=1)
    try:
        with pytest.raises(RuntimeError, match="^injected_consent_audit_failure$"):
            await _revoke_child_memory_consent(child_runtime)
    finally:
        event.remove(child_runtime.engine, "before_cursor_execute", fail_audit)

    current = await child_runtime.consents.require_current(
        child_runtime.child_id,
        ConsentPurpose.CHILD_DURABLE_MEMORY,
        child_runtime.clock.now(),
    )
    assert current.id == child_runtime.current_consent_id
    with child_runtime.engine.connect() as connection:
        statuses = tuple(
            row[0]
            for row in connection.exec_driver_sql(
                "SELECT status FROM memory_proposals ORDER BY proposal_id"
            )
        )
        action_status = connection.exec_driver_sql(
            "SELECT status FROM action_proposals WHERE id=?",
            (str(action_id),),
        ).scalar_one()
        prepared_state = connection.exec_driver_sql(
            "SELECT state FROM prepared_mutations WHERE id=?",
            (str(prepared_id),),
        ).scalar_one()
    assert statuses == ("pending",)
    assert (action_status, prepared_state) == ("pending", "open")
    assert _consent_rollback_snapshot(child_runtime) == before


@pytest.mark.asyncio
async def test_later_real_consent_grant_does_not_reactivate_cancelled_proposal(
    child_runtime: _Harness,
) -> None:
    output, context = await _actual_provider_output(child_runtime)
    await child_runtime.runtime.proposal_stager.stage(output, context)
    child_runtime.clock.current += timedelta(minutes=1)
    revoked = await _revoke_child_memory_consent(child_runtime)
    with pytest.raises(ConsentDenied, match="^current_consent_required$"):
        await child_runtime.consents.require_current(
            child_runtime.child_id,
            ConsentPurpose.CHILD_DURABLE_MEMORY,
            child_runtime.clock.now(),
        )

    child_runtime.clock.current += timedelta(minutes=1)
    granted = await _grant_child_memory_consent(child_runtime, revoked.id)
    assert granted.id not in {child_runtime.current_consent_id, revoked.id}
    assert (
        await child_runtime.consents.require_current(
            child_runtime.child_id,
            ConsentPurpose.CHILD_DURABLE_MEMORY,
            child_runtime.clock.now(),
        )
    ).id == granted.id
    with child_runtime.engine.connect() as connection:
        status = connection.exec_driver_sql("SELECT status FROM memory_proposals").scalar_one()
    assert status == "expired"
