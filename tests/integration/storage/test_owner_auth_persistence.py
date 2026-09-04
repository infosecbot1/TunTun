from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, cast
from uuid import UUID

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.owner_auth_repositories import (
    owner_auth_repository_facades,
)
from tuntun_core.services.auth.persistence import (
    AdminSessionRepositoryPort,
    EncryptedPreparedMutationDisplay,
    LanAdminSessionRepositoryPort,
    PreparedMutationRecord,
    PreparedMutationRepositoryPort,
)
from tuntun_core.services.storage_time import utc_storage

_NOW = datetime(2026, 9, 4, 12, 0, 0, 123456, tzinfo=UTC)
_LATER = _NOW + timedelta(minutes=5)
_NOW_TEXT = utc_storage(_NOW)
_LATER_TEXT = utc_storage(_LATER)


@dataclass(frozen=True, slots=True)
class _SeededOwnerAuthRows:
    household_id: UUID
    subject_id: UUID
    session_id: UUID
    admin_session_id: UUID
    idempotency_key: UUID
    proposal_id: UUID
    second_proposal_id: UUID
    grant_id: UUID
    second_grant_id: UUID
    claim_id: UUID
    receipt_id: UUID
    second_receipt_id: UUID
    principal: AdminSessionPrincipal


_LanAuthorityCase = Literal[
    "loopback_base",
    "expired_base",
    "future_base",
    "revoked_base",
    "disabled_origin",
    "stale_origin",
    "future_origin",
    "drifted_origin",
    "stale_owner_generation",
    "stale_profile_version",
]

_ClaimAuthorityCase = Literal["wrong_proposal", "wrong_grant", "wrong_provider"]
_InFlightClaimState = Literal["sent", "ambiguous"]
_ReceiptBindingCase = Literal[
    "wrong_action_name",
    "wrong_resource_scope",
    "wrong_idempotency_key",
    "denied_outcome",
]
_ExecutedReplayMismatchCase = Literal["grant", "receipt", "executed_at", "claim_receipt"]


def _uuid(value: int) -> UUID:
    return UUID(f"00000000-0000-0000-0000-{value:012d}")


def _commitment(seed: int = 0) -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id=f"owner-auth-test-{seed}",
        value_b64="A" * 43 + "=",
    )


def _display(seed: int = 1) -> EncryptedPreparedMutationDisplay:
    return EncryptedPreparedMutationDisplay(
        ciphertext=bytes([seed]) * 32,
        nonce=bytes([seed + 1]) * 24,
        wrapped_dek=bytes([seed + 2]) * 48,
        root_key_id=f"owner-auth-root-{seed}",
    )


def _assert_integrity_error(
    connection: sa.Connection,
    statement: str,
    values: tuple[object, ...],
) -> None:
    with pytest.raises(IntegrityError):
        connection.exec_driver_sql(statement, values)


def _prepared_mutations(uow: object) -> PreparedMutationRepositoryPort:
    return cast(PreparedMutationRepositoryPort, cast(Any, uow).prepared_mutations)


def _admin_sessions(uow: object) -> AdminSessionRepositoryPort:
    return cast(AdminSessionRepositoryPort, cast(Any, uow).admin_sessions)


def _lan_admin_sessions(uow: object) -> LanAdminSessionRepositoryPort:
    return cast(LanAdminSessionRepositoryPort, cast(Any, uow).lan_admin_sessions)


def _seed_owner_auth_rows(engine: sa.Engine) -> _SeededOwnerAuthRows:
    household_id = _uuid(1001)
    subject_id = _uuid(1002)
    device_id = _uuid(1003)
    session_id = _uuid(1004)
    admin_session_id = _uuid(1005)
    challenge_id = _uuid(1006)
    grant_id = _uuid(1007)
    second_challenge_id = _uuid(1014)
    second_grant_id = _uuid(1015)
    proposal_id = _uuid(1008)
    second_proposal_id = _uuid(1009)
    idempotency_key = _uuid(1010)
    claim_id = _uuid(1011)
    receipt_id = _uuid(1012)
    second_receipt_id = _uuid(1016)
    principal = AdminSessionPrincipal(
        admin_session_id=admin_session_id,
        household_id=household_id,
        subject_id=subject_id,
        owner_generation=1,
        profile_version=1,
        session_version=1,
        access_mode="loopback",
        authenticated_at=_NOW,
        idle_expires_at=_NOW + timedelta(minutes=15),
        absolute_expires_at=_NOW + timedelta(hours=8),
    )
    now_text = utc_storage(_NOW)
    expires_text = utc_storage(_LATER)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households (id,display_label_ciphertext,timezone,created_at) "
            "VALUES (?,?,?,?)",
            (str(household_id), b"owner-auth-household", "Asia/Singapore", now_text),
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
                "owner-auth-device-fingerprint",
                b"p" * 32,
                "owner-auth-signing",
                now_text,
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
                now_text,
                now_text,
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES (?,?,NULL,0,'owner',?,NULL,?,1,1,1,NULL,?,?,NULL)",
            (
                str(subject_id),
                str(household_id),
                b"owner-auth-subject",
                b"[]",
                now_text,
                now_text,
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(household_id), str(subject_id), now_text),
        )
        for current_challenge_id, current_grant_id in (
            (challenge_id, grant_id),
            (second_challenge_id, second_grant_id),
        ):
            connection.exec_driver_sql(
                "INSERT INTO authentication_challenges "
                "(id,household_id,subject_id,credential_id,binding_json,binding_hmac_key_id,"
                "binding_hmac,requested_assurance,factor,state,issued_at,expires_at,verified_at) "
                "VALUES (?,?,?,NULL,?,?,?,?,?,?,?,?,?)",
                (
                    str(current_challenge_id),
                    str(household_id),
                    str(subject_id),
                    b"{}",
                    "owner-auth-binding",
                    b"h" * 32,
                    "passkey_verified",
                    "passkey",
                    "verified",
                    now_text,
                    expires_text,
                    now_text,
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO authentication_grants "
                "(id,challenge_id,household_id,subject_id,binding_json,binding_hmac_key_id,"
                "binding_hmac,assurance,assurance_source,subject_authority_generation,"
                "issued_at,expires_at,consumed_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
                (
                    str(current_grant_id),
                    str(current_challenge_id),
                    str(household_id),
                    str(subject_id),
                    b"{}",
                    "owner-auth-binding",
                    b"h" * 32,
                    "passkey_verified",
                    "passkey",
                    1,
                    now_text,
                    expires_text,
                ),
            )
        connection.exec_driver_sql(
            "INSERT INTO admin_sessions "
            "(id,household_id,subject_id,auth_grant_id,owner_generation,profile_version,"
            "session_version,access_mode,authenticated_at,idle_expires_at,"
            "absolute_expires_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,NULL)",
            (
                str(admin_session_id),
                str(household_id),
                str(subject_id),
                str(grant_id),
                1,
                1,
                1,
                "loopback",
                now_text,
                utc_storage(principal.idle_expires_at),
                utc_storage(principal.absolute_expires_at),
            ),
        )
        for current_proposal_id in (proposal_id, second_proposal_id):
            proposal_idempotency_key = (
                idempotency_key if current_proposal_id == proposal_id else _uuid(1013)
            )
            resource_scope = (
                "credential:recovery"
                if current_proposal_id == proposal_id
                else "credential:recovery:alternate"
            )
            connection.exec_driver_sql(
                "INSERT INTO action_proposals "
                "(id,household_id,subject_id,subject_authority_generation,session_id,"
                "turn_id,origin,schema_version,action_name,resource_type,resource_id,"
                "resource_scope,draft_ciphertext,draft_nonce,wrapped_dek,root_key_id,"
                "parameter_commitment_key_id,parameter_commitment_hmac,"
                "draft_commitment_key_id,draft_commitment_hmac,provenance_receipt_id,"
                "provenance_commitment_key_id,provenance_commitment_hmac,"
                "uncertainty_micros,idempotency_key,policy_version,required_assurance,"
                "status,execution_receipt_id,created_at,expires_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(current_proposal_id),
                    str(household_id),
                    str(subject_id),
                    1,
                    str(session_id),
                    str(_uuid(1100 + current_proposal_id.int % 10)),
                    "admin",
                    "1.0",
                    "credential.recovery.rotate",
                    "credential",
                    None,
                    resource_scope,
                    b"d" * 32,
                    b"n" * 24,
                    b"w" * 48,
                    "owner-auth-action-root",
                    "owner-auth-parameter",
                    b"p" * 32,
                    "owner-auth-draft",
                    b"d" * 32,
                    str(_uuid(1200 + current_proposal_id.int % 10)),
                    "owner-auth-provenance",
                    b"v" * 32,
                    0,
                    str(proposal_idempotency_key),
                    "phase1-test",
                    "passkey_verified",
                    "pending",
                    None,
                    now_text,
                    expires_text,
                ),
            )
        connection.exec_driver_sql(
            "INSERT INTO action_execution_claims "
            "(id,proposal_id,grant_id,provider_name,state,receipt_id,claim_hmac_key_id,"
            "claim_hmac,created_at,sent_at,finished_at) "
            "VALUES (?,?,?,?,?,NULL,?,?,?,NULL,NULL)",
            (
                str(claim_id),
                str(proposal_id),
                str(grant_id),
                "credential-recovery",
                "pending",
                "owner-auth-claim",
                b"c" * 32,
                now_text,
            ),
        )
        for (
            current_receipt_id,
            current_proposal_id,
            current_scope,
            current_idempotency_key,
        ) in (
            (receipt_id, proposal_id, "credential:recovery", idempotency_key),
            (
                second_receipt_id,
                second_proposal_id,
                "credential:recovery:alternate",
                _uuid(1013),
            ),
        ):
            connection.exec_driver_sql(
                "INSERT INTO action_receipts "
                "(id,proposal_id,household_id,action_name,resource_scope,resource_id,"
                "idempotency_key,outcome,reason_code,receipt_hmac_key_id,receipt_hmac,"
                "occurred_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(current_receipt_id),
                    str(current_proposal_id),
                    str(household_id),
                    "credential.recovery.rotate",
                    current_scope,
                    None,
                    str(current_idempotency_key),
                    "executed",
                    "owner_auth_persistence_test",
                    "owner-auth-receipt",
                    b"r" * 32,
                    now_text,
                ),
            )
    return _SeededOwnerAuthRows(
        household_id=household_id,
        subject_id=subject_id,
        session_id=session_id,
        admin_session_id=admin_session_id,
        idempotency_key=idempotency_key,
        proposal_id=proposal_id,
        second_proposal_id=second_proposal_id,
        grant_id=grant_id,
        second_grant_id=second_grant_id,
        claim_id=claim_id,
        receipt_id=receipt_id,
        second_receipt_id=second_receipt_id,
        principal=principal,
    )


def _prepared(
    seed: _SeededOwnerAuthRows,
    *,
    mutation_id: UUID | None = None,
    state: Literal["open", "external_pending", "executed", "expired"] = "open",
    proposal_id: UUID | None = None,
    idempotency_key: UUID | None = None,
    created_at: datetime = _NOW,
    expires_at: datetime = _LATER,
) -> PreparedMutationRecord:
    return PreparedMutationRecord(
        id=_uuid(2001) if mutation_id is None else mutation_id,
        admin_session_id=seed.admin_session_id,
        proposal_id=seed.proposal_id if proposal_id is None else proposal_id,
        idempotency_key=seed.idempotency_key if idempotency_key is None else idempotency_key,
        owner_generation=1,
        profile_version=1,
        session_version=1,
        access_mode="loopback",
        lan_origin_generation=None,
        intent_commitment=_commitment(),
        encrypted_display=_display(),
        state=state,
        grant_id=None,
        claim_id=None,
        provider_name=None,
        receipt_id=None,
        created_at=created_at,
        expires_at=expires_at,
        executed_at=None,
    )


def _insert_admin_session(
    engine: sa.Engine,
    seed: _SeededOwnerAuthRows,
    admin_session_id: UUID,
    *,
    access_mode: Literal["loopback", "lan_https"] = "lan_https",
    owner_generation: int = 1,
    profile_version: int = 1,
    authenticated_at: datetime = _NOW,
    idle_expires_at: datetime | None = None,
    absolute_expires_at: datetime | None = None,
) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO admin_sessions "
            "(id,household_id,subject_id,auth_grant_id,owner_generation,profile_version,"
            "session_version,access_mode,authenticated_at,idle_expires_at,"
            "absolute_expires_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,NULL)",
            (
                str(admin_session_id),
                str(seed.household_id),
                str(seed.subject_id),
                str(seed.grant_id),
                owner_generation,
                profile_version,
                1,
                access_mode,
                utc_storage(authenticated_at),
                utc_storage(idle_expires_at or (_NOW + timedelta(minutes=15))),
                utc_storage(absolute_expires_at or (_NOW + timedelta(hours=8))),
            ),
        )


def _replace_lan_origin(
    engine: sa.Engine,
    *,
    generation: int = 1,
    state: Literal["pending_verification", "enabled", "disabled_drift"] = "enabled",
    committed_at: datetime = _NOW,
    last_verified_at: datetime | None = _NOW,
) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql("DELETE FROM lan_origin_commissioning")
        connection.exec_driver_sql(
            "INSERT INTO lan_origin_commissioning "
            "(singleton_id,generation,state,canonical_json,commissioning_sha256,committed_at,"
            "last_verified_at,last_failure_code) VALUES (?,?,?,?,?,?,?,?)",
            (
                1,
                generation,
                state,
                "{}",
                "a" * 64,
                utc_storage(committed_at),
                None if last_verified_at is None else utc_storage(last_verified_at),
                None if state == "enabled" else "origin_not_enabled",
            ),
        )


def _apply_lan_authority_case(
    engine: sa.Engine,
    seed: _SeededOwnerAuthRows,
    admin_session_id: UUID,
    case: _LanAuthorityCase,
) -> None:
    if case == "disabled_origin":
        _replace_lan_origin(
            engine,
            state="disabled_drift",
            last_verified_at=None,
        )
        return
    if case == "stale_origin":
        _replace_lan_origin(
            engine,
            last_verified_at=_NOW - timedelta(seconds=61),
        )
        return
    if case == "future_origin":
        _replace_lan_origin(
            engine,
            committed_at=_NOW + timedelta(seconds=1),
        )
        return
    if case == "drifted_origin":
        _replace_lan_origin(engine, generation=2)
        return
    statements: dict[_LanAuthorityCase, tuple[str, tuple[object, ...]]] = {
        "loopback_base": (
            "UPDATE admin_sessions SET access_mode='loopback' WHERE id=?",
            (str(admin_session_id),),
        ),
        "expired_base": (
            "UPDATE admin_sessions SET authenticated_at=?,idle_expires_at=? WHERE id=?",
            (
                utc_storage(_NOW - timedelta(minutes=10)),
                utc_storage(_NOW - timedelta(seconds=1)),
                str(admin_session_id),
            ),
        ),
        "future_base": (
            "UPDATE admin_sessions SET authenticated_at=? WHERE id=?",
            (utc_storage(_NOW + timedelta(seconds=1)), str(admin_session_id)),
        ),
        "revoked_base": (
            "UPDATE admin_sessions SET revoked_at=? WHERE id=?",
            (_NOW_TEXT, str(admin_session_id)),
        ),
        "stale_owner_generation": (
            "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
            (str(seed.household_id),),
        ),
        "stale_profile_version": (
            "UPDATE subjects SET version=2 WHERE id=?",
            (str(seed.subject_id),),
        ),
    }
    statement, values = statements[case]
    with engine.begin() as connection:
        connection.exec_driver_sql(statement, values)


def _apply_claim_authority_case(
    engine: sa.Engine,
    seed: _SeededOwnerAuthRows,
    case: _ClaimAuthorityCase,
) -> None:
    statements: dict[_ClaimAuthorityCase, tuple[str, tuple[object, ...]]] = {
        "wrong_proposal": (
            "UPDATE action_execution_claims SET proposal_id=? WHERE id=?",
            (str(seed.second_proposal_id), str(seed.claim_id)),
        ),
        "wrong_grant": (
            "UPDATE action_execution_claims SET grant_id=? WHERE id=?",
            (str(seed.second_grant_id), str(seed.claim_id)),
        ),
        "wrong_provider": (
            "UPDATE action_execution_claims SET provider_name=? WHERE id=?",
            ("wrong-provider", str(seed.claim_id)),
        ),
    }
    statement, values = statements[case]
    with engine.begin() as connection:
        connection.exec_driver_sql(statement, values)


def _mark_claim_in_flight(
    engine: sa.Engine,
    seed: _SeededOwnerAuthRows,
    state: _InFlightClaimState,
) -> None:
    values = (
        "sent",
        _NOW_TEXT,
        None,
        str(seed.claim_id),
    )
    if state == "ambiguous":
        values = (
            "ambiguous",
            _NOW_TEXT,
            _NOW_TEXT,
            str(seed.claim_id),
        )
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE action_execution_claims SET state=?,sent_at=?,finished_at=? WHERE id=?",
            values,
        )


def _apply_receipt_binding_case(
    engine: sa.Engine,
    seed: _SeededOwnerAuthRows,
    case: _ReceiptBindingCase,
) -> None:
    statements: dict[_ReceiptBindingCase, tuple[str, tuple[object, ...]]] = {
        "wrong_action_name": (
            "UPDATE action_receipts SET action_name=? WHERE id=?",
            ("credential.recovery.rebind", str(seed.receipt_id)),
        ),
        "wrong_resource_scope": (
            "UPDATE action_receipts SET resource_scope=? WHERE id=?",
            ("credential:recovery:alternate", str(seed.receipt_id)),
        ),
        "wrong_idempotency_key": (
            "UPDATE action_receipts SET idempotency_key=? WHERE id=?",
            (str(_uuid(1998)), str(seed.receipt_id)),
        ),
        "denied_outcome": (
            "UPDATE action_receipts SET outcome=? WHERE id=?",
            ("denied", str(seed.receipt_id)),
        ),
    }
    statement, values = statements[case]
    with engine.begin() as connection:
        connection.exec_driver_sql(statement, values)


def _mark_claim_succeeded(
    engine: sa.Engine,
    seed: _SeededOwnerAuthRows,
    receipt_id: UUID,
) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE action_execution_claims SET state='succeeded',receipt_id=?,"
            "sent_at=?,finished_at=? WHERE id=?",
            (
                str(receipt_id),
                _NOW_TEXT,
                _NOW_TEXT,
                str(seed.claim_id),
            ),
        )


def _prepared_state(engine: sa.Engine, prepared_mutation_id: UUID) -> tuple[object, ...]:
    with engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT state,grant_id,claim_id,provider_name,receipt_id,executed_at "
            "FROM prepared_mutations WHERE id=?",
            (str(prepared_mutation_id),),
        ).one()
    return tuple(row)


async def _execute_external_pending_prepared(
    factory: AsyncUnitOfWorkFactory,
    engine: sa.Engine,
    seed: _SeededOwnerAuthRows,
    record: PreparedMutationRecord,
    executed_at: datetime,
) -> None:
    async with factory() as uow:
        await _prepared_mutations(uow).insert_once_in_uow(record, now=_NOW)
        await uow.commit()

    async with factory() as uow:
        await _prepared_mutations(uow).mark_external_pending_in_uow(
            record.id,
            seed.grant_id,
            seed.claim_id,
            "credential-recovery",
            now=_NOW,
        )
        await uow.commit()

    _mark_claim_succeeded(engine, seed, seed.receipt_id)

    async with factory() as uow:
        await _prepared_mutations(uow).mark_executed_in_uow(
            record.id,
            seed.grant_id,
            seed.receipt_id,
            executed_at,
            now=executed_at,
        )
        await uow.commit()


def test_0008_owner_auth_schema_uses_actual_admin_session_key(
    migrated_database: Any,
) -> None:
    with migrated_database.engine.connect() as connection:
        inspector = sa.inspect(connection)
        tables = set(inspector.get_table_names())
        prepared_fks = {
            (
                tuple(item["constrained_columns"]),
                item["referred_table"],
                tuple(item["referred_columns"]),
            )
            for item in inspector.get_foreign_keys("prepared_mutations")
        }
        lan_session_fks = {
            (
                tuple(item["constrained_columns"]),
                item["referred_table"],
                tuple(item["referred_columns"]),
            )
            for item in inspector.get_foreign_keys("lan_admin_sessions")
        }
        admin_session_columns = {item["name"] for item in inspector.get_columns("admin_sessions")}
        admin_session_checks = {
            item["sqltext"] for item in inspector.get_check_constraints("admin_sessions")
        }
        prepared_checks = {
            item["sqltext"] for item in inspector.get_check_constraints("prepared_mutations")
        }
        prepared_unique_sets = {
            tuple(item["column_names"])
            for item in inspector.get_unique_constraints("prepared_mutations")
        }

    assert {
        "prepared_mutations",
        "lan_origin_commissioning",
        "lan_admin_sessions",
        "lan_origin_cleanup_jobs",
    } <= tables
    assert "admin_session_id" not in admin_session_columns
    assert "id" in admin_session_columns
    assert (("admin_session_id",), "admin_sessions", ("id",)) in prepared_fks
    assert (("admin_session_id",), "admin_sessions", ("id",)) in lan_session_fks
    assert "access_mode IN ('loopback','lan_https')" in admin_session_checks
    assert "access_mode IN ('loopback','lan_https')" in prepared_checks
    assert "typeof(intent_commitment_hmac)='blob' AND length(intent_commitment_hmac)=32" in (
        prepared_checks
    )
    assert ("admin_session_id", "idempotency_key") in prepared_unique_sets
    assert ("proposal_id",) in prepared_unique_sets


def test_0008_owner_auth_tables_fail_closed_on_false_shapes(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    prepared_sql = (
        "INSERT INTO prepared_mutations "
        "(id,admin_session_id,proposal_id,idempotency_key,owner_generation,"
        "profile_version,session_version,access_mode,lan_origin_generation,"
        "intent_commitment_key_id,intent_commitment_hmac,display_ciphertext,"
        "display_nonce,wrapped_dek,root_key_id,state,grant_id,claim_id,"
        "provider_name,receipt_id,created_at,expires_at,executed_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"
    )
    lan_origin_sql = (
        "INSERT INTO lan_origin_commissioning "
        "(singleton_id,generation,state,canonical_json,commissioning_sha256,committed_at,"
        "last_verified_at,last_failure_code) VALUES (?,?,?,?,?,?,?,?)"
    )
    lan_session_sql = (
        "INSERT INTO lan_admin_sessions "
        "(admin_session_id,origin_generation,created_at,revoked_at,revocation_reason) "
        "VALUES (?,?,?,?,?)"
    )
    cleanup_sql = (
        "INSERT INTO lan_origin_cleanup_jobs "
        "(origin_generation,reason_code,state,socket_closed,sessions_revoked,"
        "origin_disabled,socket_receipt_id,sessions_receipt_id,disable_receipt_id,"
        "lease_owner,lease_fence,leased_until,attempt_count,created_at,completed_at,last_error) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"
    )
    valid_prepared = (
        str(_uuid(3001)),
        str(seed.admin_session_id),
        str(seed.proposal_id),
        str(seed.idempotency_key),
        1,
        1,
        1,
        "loopback",
        None,
        "owner-auth-test",
        b"h" * 32,
        b"d" * 32,
        b"n" * 24,
        b"w" * 48,
        "owner-auth-root",
        "open",
        None,
        None,
        None,
        None,
        _NOW_TEXT,
        _LATER_TEXT,
        None,
    )
    valid_lan_session = (
        str(seed.admin_session_id),
        1,
        _NOW_TEXT,
        None,
        None,
    )
    valid_cleanup = (
        1,
        "drift",
        "pending",
        0,
        0,
        0,
        None,
        None,
        None,
        None,
        0,
        None,
        0,
        _NOW_TEXT,
        None,
        None,
    )
    with migrated_database.engine.begin() as connection:
        connection.exec_driver_sql(prepared_sql, valid_prepared)
        connection.exec_driver_sql(
            lan_origin_sql,
            (1, 1, "pending_verification", "{}", "a" * 64, _NOW_TEXT, None, None),
        )
        connection.exec_driver_sql(lan_session_sql, valid_lan_session)
        connection.exec_driver_sql(cleanup_sql, valid_cleanup)

        _assert_integrity_error(
            connection,
            prepared_sql,
            valid_prepared[:7]
            + ("loopback", 1)
            + valid_prepared[9:20]
            + ("2026-09-04T12:00:00.123Z",)
            + valid_prepared[21:],
        )
        _assert_integrity_error(
            connection,
            prepared_sql,
            valid_prepared[:10] + (b"short",) + valid_prepared[11:],
        )
        _assert_integrity_error(
            connection,
            prepared_sql,
            valid_prepared[:15]
            + ("external_pending", str(seed.grant_id), None, "provider", None)
            + valid_prepared[20:],
        )
        _assert_integrity_error(
            connection,
            prepared_sql,
            (str(_uuid(3002)),)
            + valid_prepared[1:3]
            + (str(seed.idempotency_key),)
            + valid_prepared[4:],
        )
        _assert_integrity_error(
            connection,
            prepared_sql,
            (
                str(_uuid(3003)),
                str(seed.admin_session_id),
                str(seed.second_proposal_id),
                str(_uuid(3099)),
                1,
                1,
                1,
                "loopback",
                None,
                "owner-auth-test",
                b"h" * 32,
                b"d" * 32,
                b"n" * 24,
                b"w" * 48,
                "owner-auth-root",
                "executed",
                str(seed.grant_id),
                None,
                None,
                str(seed.receipt_id),
                _NOW_TEXT,
                _LATER_TEXT,
                _LATER_TEXT,
            ),
        )
        _assert_integrity_error(
            connection,
            lan_origin_sql,
            (2, 1, "enabled", "{}", "b" * 64, _NOW_TEXT, None, None),
        )
        _assert_integrity_error(
            connection,
            lan_origin_sql,
            (2, 1, "enabled", "{}", "b" * 63, _NOW_TEXT, _NOW_TEXT, None),
        )
        _assert_integrity_error(
            connection,
            lan_session_sql,
            (str(seed.admin_session_id), 1, _NOW_TEXT, None, "drift"),
        )
        _assert_integrity_error(
            connection,
            cleanup_sql,
            (
                2,
                "drift",
                "completed",
                0,
                1,
                1,
                None,
                str(_uuid(3101)),
                str(_uuid(3102)),
                None,
                0,
                None,
                0,
                _NOW_TEXT,
                _LATER_TEXT,
                None,
            ),
        )
        _assert_integrity_error(
            connection,
            cleanup_sql,
            valid_cleanup[:3] + (2,) + valid_cleanup[4:],
        )
        _assert_integrity_error(
            connection,
            cleanup_sql,
            (
                3,
                "drift",
                "processing",
                0,
                0,
                0,
                None,
                None,
                None,
                str(_uuid(3103)),
                0,
                _LATER_TEXT,
                0,
                _NOW_TEXT,
                None,
                None,
            ),
        )


@pytest.mark.asyncio
async def test_prepared_mutation_repository_round_trips_and_rolls_back(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    record = _prepared(seed)
    try:
        with pytest.raises(RuntimeError, match="force_rollback"):
            async with factory() as uow:
                prepared_mutations = _prepared_mutations(uow)
                assert await prepared_mutations.insert_once_in_uow(record, now=_NOW) == record
                assert (
                    await prepared_mutations.lock_by_scope(
                        record.admin_session_id,
                        record.idempotency_key,
                        now=_NOW,
                    )
                    == record
                )
                raise RuntimeError("force_rollback")

        async with factory() as uow:
            with pytest.raises(KeyError):
                await _prepared_mutations(uow).lock_by_scope(
                    record.admin_session_id,
                    record.idempotency_key,
                    now=_NOW,
                )
            await uow.rollback()

        async with factory() as uow:
            assert await _prepared_mutations(uow).insert_once_in_uow(record, now=_NOW) == record
            await uow.commit()

        async with factory() as uow:
            assert (
                await _prepared_mutations(uow).lock_by_proposal(record.proposal_id, now=_NOW)
                == record
            )
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_enforces_scope_and_transitions(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    record = _prepared(seed)
    conflict = _prepared(seed, proposal_id=seed.second_proposal_id)
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=_NOW)
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_scope_conflict"):
                await _prepared_mutations(uow).insert_once_in_uow(conflict, now=_NOW)
            await uow.rollback()

        async with factory() as uow:
            pending = await _prepared_mutations(uow).mark_external_pending_in_uow(
                record.id,
                seed.grant_id,
                seed.claim_id,
                "credential-recovery",
                now=_NOW,
            )
            assert pending.state == "external_pending"
            assert pending.grant_id == seed.grant_id
            assert pending.claim_id == seed.claim_id
            await uow.commit()

        _mark_claim_succeeded(migrated_database.engine, seed, seed.receipt_id)

        async with factory() as uow:
            executed = await _prepared_mutations(uow).mark_executed_in_uow(
                record.id,
                seed.grant_id,
                seed.receipt_id,
                _NOW + timedelta(seconds=10),
                now=_NOW + timedelta(seconds=10),
            )
            assert executed.state == "executed"
            assert executed.receipt_id == seed.receipt_id
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_grant_mismatch"):
                await _prepared_mutations(uow).mark_executed_in_uow(
                    record.id,
                    _uuid(1999),
                    seed.receipt_id,
                    _NOW + timedelta(seconds=11),
                    now=_NOW + timedelta(seconds=11),
                )
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_reports_proposal_collision_explicitly(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    record = _prepared(seed)
    same_proposal_different_scope = _prepared(
        seed,
        mutation_id=_uuid(2002),
        idempotency_key=_uuid(1997),
    )
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=_NOW)
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_proposal_conflict"):
                await _prepared_mutations(uow).insert_once_in_uow(
                    same_proposal_different_scope,
                    now=_NOW,
                )
            await uow.rollback()

        assert _prepared_state(migrated_database.engine, record.id) == (
            "open",
            None,
            None,
            None,
            None,
            None,
        )
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_rejects_expired_exact_insert_replay(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    record = _prepared(seed, expires_at=_NOW + timedelta(seconds=1))
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=_NOW)
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_expired"):
                await _prepared_mutations(uow).insert_once_in_uow(
                    record,
                    now=_NOW + timedelta(seconds=2),
                )
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_lock_by_scope_rejects_expired_record(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    record = _prepared(seed, expires_at=_NOW + timedelta(seconds=1))
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=_NOW)
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_expired"):
                await _prepared_mutations(uow).lock_by_scope(
                    record.admin_session_id,
                    record.idempotency_key,
                    now=_NOW + timedelta(seconds=2),
                )
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_lock_by_proposal_rejects_expired_record(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    record = _prepared(seed, expires_at=_NOW + timedelta(seconds=1))
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=_NOW)
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_expired"):
                await _prepared_mutations(uow).lock_by_proposal(
                    record.proposal_id,
                    now=_NOW + timedelta(seconds=2),
                )
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_rejects_future_created_insert(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    created_at = _NOW + timedelta(seconds=1)
    record = _prepared(seed, created_at=created_at, expires_at=created_at + timedelta(minutes=5))
    try:
        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_not_yet_active"):
                await _prepared_mutations(uow).insert_once_in_uow(record, now=_NOW)
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_rejects_future_created_exact_insert_replay(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    created_at = _NOW + timedelta(seconds=1)
    record = _prepared(seed, created_at=created_at, expires_at=created_at + timedelta(minutes=5))
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=created_at)
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_not_yet_active"):
                await _prepared_mutations(uow).insert_once_in_uow(record, now=_NOW)
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_lock_by_scope_rejects_future_created_record(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    created_at = _NOW + timedelta(seconds=1)
    record = _prepared(seed, created_at=created_at, expires_at=created_at + timedelta(minutes=5))
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=created_at)
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_not_yet_active"):
                await _prepared_mutations(uow).lock_by_scope(
                    record.admin_session_id,
                    record.idempotency_key,
                    now=_NOW,
                )
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_lock_by_proposal_rejects_future_created_record(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    created_at = _NOW + timedelta(seconds=1)
    record = _prepared(seed, created_at=created_at, expires_at=created_at + timedelta(minutes=5))
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=created_at)
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_not_yet_active"):
                await _prepared_mutations(uow).lock_by_proposal(record.proposal_id, now=_NOW)
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_require_replay_rejects_future_created_record(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    created_at = _NOW + timedelta(seconds=1)
    record = _prepared(seed, created_at=created_at, expires_at=created_at + timedelta(minutes=5))
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=created_at)
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_not_yet_active"):
                await _prepared_mutations(uow).require_for_session(
                    record.id,
                    record.admin_session_id,
                    record.idempotency_key,
                    now=_NOW,
                )
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_external_pending_rejects_future_created_record(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    created_at = _NOW + timedelta(seconds=1)
    record = _prepared(seed, created_at=created_at, expires_at=created_at + timedelta(minutes=5))
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=created_at)
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_not_yet_active"):
                await _prepared_mutations(uow).mark_external_pending_in_uow(
                    record.id,
                    seed.grant_id,
                    seed.claim_id,
                    "credential-recovery",
                    now=_NOW,
                )
            await uow.rollback()

        assert _prepared_state(migrated_database.engine, record.id) == (
            "open",
            None,
            None,
            None,
            None,
            None,
        )
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_execute_rejects_future_created_record(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    created_at = _NOW + timedelta(seconds=1)
    record = _prepared(seed, created_at=created_at, expires_at=created_at + timedelta(minutes=5))
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=created_at)
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_not_yet_active"):
                await _prepared_mutations(uow).mark_executed_in_uow(
                    record.id,
                    seed.grant_id,
                    seed.receipt_id,
                    created_at,
                    now=_NOW,
                )
            await uow.rollback()

        assert _prepared_state(migrated_database.engine, record.id) == (
            "open",
            None,
            None,
            None,
            None,
            None,
        )
    finally:
        await factory.aclose()


@pytest.mark.parametrize(
    "case",
    ("wrong_proposal", "wrong_grant", "wrong_provider"),
)
@pytest.mark.asyncio
async def test_prepared_mutation_repository_rejects_unbound_external_claims(
    migrated_database: Any,
    case: _ClaimAuthorityCase,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    record = _prepared(seed)
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=_NOW)
            await uow.commit()

        _apply_claim_authority_case(migrated_database.engine, seed, case)

        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_claim_mismatch"):
                await _prepared_mutations(uow).mark_external_pending_in_uow(
                    record.id,
                    seed.grant_id,
                    seed.claim_id,
                    "credential-recovery",
                    now=_NOW,
                )
            await uow.rollback()

        assert _prepared_state(migrated_database.engine, record.id) == (
            "open",
            None,
            None,
            None,
            None,
            None,
        )
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_accepts_pending_external_claim_from_open(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    record = _prepared(seed)
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=_NOW)
            await uow.commit()

        async with factory() as uow:
            pending = await _prepared_mutations(uow).mark_external_pending_in_uow(
                record.id,
                seed.grant_id,
                seed.claim_id,
                "credential-recovery",
                now=_NOW,
            )
            assert pending.state == "external_pending"
            assert pending.claim_id == seed.claim_id
            await uow.commit()
    finally:
        await factory.aclose()


@pytest.mark.parametrize("state", ("sent", "ambiguous"))
@pytest.mark.asyncio
async def test_prepared_mutation_repository_rejects_in_flight_external_claims_from_open(
    migrated_database: Any,
    state: _InFlightClaimState,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    record = _prepared(seed)
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=_NOW)
            await uow.commit()

        _mark_claim_in_flight(migrated_database.engine, seed, state)

        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_claim_mismatch"):
                await _prepared_mutations(uow).mark_external_pending_in_uow(
                    record.id,
                    seed.grant_id,
                    seed.claim_id,
                    "credential-recovery",
                    now=_NOW,
                )
            await uow.rollback()

        assert _prepared_state(migrated_database.engine, record.id) == (
            "open",
            None,
            None,
            None,
            None,
            None,
        )
    finally:
        await factory.aclose()


@pytest.mark.parametrize("state", ("sent", "ambiguous"))
@pytest.mark.asyncio
async def test_prepared_mutation_repository_replays_external_pending_in_flight_claims(
    migrated_database: Any,
    state: _InFlightClaimState,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    record = _prepared(seed)
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=_NOW)
            await uow.commit()

        async with factory() as uow:
            await _prepared_mutations(uow).mark_external_pending_in_uow(
                record.id,
                seed.grant_id,
                seed.claim_id,
                "credential-recovery",
                now=_NOW,
            )
            await uow.commit()

        _mark_claim_in_flight(migrated_database.engine, seed, state)

        async with factory() as uow:
            replayed = await _prepared_mutations(uow).mark_external_pending_in_uow(
                record.id,
                seed.grant_id,
                seed.claim_id,
                "credential-recovery",
                now=_NOW + timedelta(seconds=1),
            )
            assert replayed.state == "external_pending"
            assert replayed.claim_id == seed.claim_id
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_rejects_expired_require_replay(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    record = _prepared(
        seed,
        created_at=_NOW - timedelta(minutes=10),
        expires_at=_NOW - timedelta(seconds=1),
    )
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=record.created_at)
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_expired"):
                await _prepared_mutations(uow).require_for_session(
                    record.id,
                    record.admin_session_id,
                    record.idempotency_key,
                    now=_NOW,
                )
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_rejects_expired_external_pending(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    record = _prepared(
        seed,
        created_at=_NOW - timedelta(minutes=10),
        expires_at=_NOW - timedelta(seconds=1),
    )
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=record.created_at)
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_expired"):
                await _prepared_mutations(uow).mark_external_pending_in_uow(
                    record.id,
                    seed.grant_id,
                    seed.claim_id,
                    "credential-recovery",
                    now=_NOW,
                )
            await uow.rollback()

        assert _prepared_state(migrated_database.engine, record.id) == (
            "open",
            None,
            None,
            None,
            None,
            None,
        )
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_rejects_expired_direct_execute(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    record = _prepared(
        seed,
        created_at=_NOW - timedelta(minutes=10),
        expires_at=_NOW - timedelta(seconds=1),
    )
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=record.created_at)
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_expired"):
                await _prepared_mutations(uow).mark_executed_in_uow(
                    record.id,
                    seed.grant_id,
                    seed.receipt_id,
                    _NOW,
                    now=_NOW,
                )
            await uow.rollback()

        assert _prepared_state(migrated_database.engine, record.id) == (
            "open",
            None,
            None,
            None,
            None,
            None,
        )
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_rejects_executed_at_after_now(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    record = _prepared(seed)
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=_NOW)
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_execution_in_future"):
                await _prepared_mutations(uow).mark_executed_in_uow(
                    record.id,
                    seed.grant_id,
                    seed.receipt_id,
                    _NOW + timedelta(seconds=1),
                    now=_NOW,
                )
            await uow.rollback()

        assert _prepared_state(migrated_database.engine, record.id) == (
            "open",
            None,
            None,
            None,
            None,
            None,
        )
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_rejects_executed_at_at_expiry(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    expires_at = _NOW + timedelta(seconds=5)
    record = _prepared(seed, expires_at=expires_at)
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=_NOW)
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(
                PermissionError,
                match="prepared_mutation_execution_at_or_after_expiry",
            ):
                await _prepared_mutations(uow).mark_executed_in_uow(
                    record.id,
                    seed.grant_id,
                    seed.receipt_id,
                    expires_at,
                    now=_NOW + timedelta(seconds=1),
                )
            await uow.rollback()

        assert _prepared_state(migrated_database.engine, record.id) == (
            "open",
            None,
            None,
            None,
            None,
            None,
        )
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_rejects_terminal_external_claim(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    record = _prepared(seed)
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=_NOW)
            await uow.commit()

        with migrated_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE action_execution_claims SET state='cancelled_subject_revoked',"
                "finished_at=? WHERE id=?",
                (_NOW_TEXT, str(seed.claim_id)),
            )

        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_claim_mismatch"):
                await _prepared_mutations(uow).mark_external_pending_in_uow(
                    record.id,
                    seed.grant_id,
                    seed.claim_id,
                    "credential-recovery",
                    now=_NOW,
                )
            await uow.rollback()

        assert _prepared_state(migrated_database.engine, record.id) == (
            "open",
            None,
            None,
            None,
            None,
            None,
        )
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_rejects_unbound_receipts_without_mutation(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    record = _prepared(seed)
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=_NOW)
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_receipt_mismatch"):
                await _prepared_mutations(uow).mark_executed_in_uow(
                    record.id,
                    seed.grant_id,
                    seed.second_receipt_id,
                    _NOW + timedelta(seconds=10),
                    now=_NOW + timedelta(seconds=10),
                )
            await uow.rollback()

        assert _prepared_state(migrated_database.engine, record.id) == (
            "open",
            None,
            None,
            None,
            None,
            None,
        )
    finally:
        await factory.aclose()


@pytest.mark.parametrize(
    "case",
    ("wrong_action_name", "wrong_resource_scope", "wrong_idempotency_key", "denied_outcome"),
)
@pytest.mark.asyncio
async def test_prepared_mutation_repository_rejects_receipt_projection_mismatch(
    migrated_database: Any,
    case: _ReceiptBindingCase,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    record = _prepared(seed)
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=_NOW)
            await uow.commit()

        _apply_receipt_binding_case(migrated_database.engine, seed, case)

        async with factory() as uow:
            with pytest.raises(PermissionError, match="prepared_mutation_receipt_mismatch"):
                await _prepared_mutations(uow).mark_executed_in_uow(
                    record.id,
                    seed.grant_id,
                    seed.receipt_id,
                    _NOW + timedelta(seconds=10),
                    now=_NOW + timedelta(seconds=10),
                )
            await uow.rollback()

        assert _prepared_state(migrated_database.engine, record.id) == (
            "open",
            None,
            None,
            None,
            None,
            None,
        )
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_requires_external_claim_receipt_binding(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    record = _prepared(seed)
    try:
        async with factory() as uow:
            await _prepared_mutations(uow).insert_once_in_uow(record, now=_NOW)
            await uow.commit()

        async with factory() as uow:
            await _prepared_mutations(uow).mark_external_pending_in_uow(
                record.id,
                seed.grant_id,
                seed.claim_id,
                "credential-recovery",
                now=_NOW,
            )
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(
                PermissionError,
                match="prepared_mutation_claim_receipt_mismatch",
            ):
                await _prepared_mutations(uow).mark_executed_in_uow(
                    record.id,
                    seed.grant_id,
                    seed.receipt_id,
                    _NOW + timedelta(seconds=10),
                    now=_NOW + timedelta(seconds=10),
                )
            await uow.rollback()

        assert _prepared_state(migrated_database.engine, record.id) == (
            "external_pending",
            str(seed.grant_id),
            str(seed.claim_id),
            "credential-recovery",
            None,
            None,
        )

        _mark_claim_succeeded(migrated_database.engine, seed, seed.second_receipt_id)
        async with factory() as uow:
            with pytest.raises(
                PermissionError,
                match="prepared_mutation_claim_receipt_mismatch",
            ):
                await _prepared_mutations(uow).mark_executed_in_uow(
                    record.id,
                    seed.grant_id,
                    seed.receipt_id,
                    _NOW + timedelta(seconds=11),
                    now=_NOW + timedelta(seconds=11),
                )
            await uow.rollback()

        _mark_claim_succeeded(migrated_database.engine, seed, seed.receipt_id)
        async with factory() as uow:
            executed = await _prepared_mutations(uow).mark_executed_in_uow(
                record.id,
                seed.grant_id,
                seed.receipt_id,
                _NOW + timedelta(seconds=12),
                now=_NOW + timedelta(seconds=12),
            )
            assert executed.state == "executed"
            assert executed.receipt_id == seed.receipt_id
            await uow.commit()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_prepared_mutation_repository_replays_executed_after_expiry_exactly(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    expires_at = _NOW + timedelta(seconds=2)
    executed_at = _NOW + timedelta(seconds=1)
    record = _prepared(seed, expires_at=expires_at)
    try:
        await _execute_external_pending_prepared(
            factory,
            migrated_database.engine,
            seed,
            record,
            executed_at,
        )

        async with factory() as uow:
            replayed = await _prepared_mutations(uow).mark_executed_in_uow(
                record.id,
                seed.grant_id,
                seed.receipt_id,
                executed_at,
                now=expires_at + timedelta(seconds=1),
            )
            assert replayed.state == "executed"
            assert replayed.claim_id == seed.claim_id
            assert replayed.receipt_id == seed.receipt_id
            assert replayed.executed_at == executed_at
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.parametrize(
    ("case", "expected"),
    (
        ("grant", "prepared_mutation_grant_mismatch"),
        ("receipt", "prepared_mutation_receipt_mismatch"),
        ("executed_at", "prepared_mutation_execution_mismatch"),
        ("claim_receipt", "prepared_mutation_claim_receipt_mismatch"),
    ),
)
@pytest.mark.asyncio
async def test_prepared_mutation_repository_rejects_executed_after_expiry_mismatches(
    migrated_database: Any,
    case: _ExecutedReplayMismatchCase,
    expected: str,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    expires_at = _NOW + timedelta(seconds=2)
    executed_at = _NOW + timedelta(seconds=1)
    record = _prepared(seed, expires_at=expires_at)
    replay_grant_id = seed.grant_id
    replay_receipt_id = seed.receipt_id
    replay_executed_at = executed_at
    try:
        await _execute_external_pending_prepared(
            factory,
            migrated_database.engine,
            seed,
            record,
            executed_at,
        )

        if case == "grant":
            replay_grant_id = seed.second_grant_id
        elif case == "receipt":
            replay_receipt_id = seed.second_receipt_id
        elif case == "executed_at":
            replay_executed_at = executed_at + timedelta(microseconds=1)
        elif case == "claim_receipt":
            _mark_claim_succeeded(migrated_database.engine, seed, seed.second_receipt_id)

        async with factory() as uow:
            with pytest.raises(PermissionError, match=expected):
                await _prepared_mutations(uow).mark_executed_in_uow(
                    record.id,
                    replay_grant_id,
                    replay_receipt_id,
                    replay_executed_at,
                    now=expires_at + timedelta(seconds=1),
                )
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_admin_session_repository_requires_current_owner_epochs(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    try:
        async with factory() as uow:
            assert (
                await _admin_sessions(uow).require_principal_in_uow(seed.principal, _NOW)
                == seed.principal
            )
            await uow.rollback()

        with migrated_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
                (str(seed.household_id),),
            )

        async with factory() as uow:
            with pytest.raises(PermissionError, match="current_owner_authority_required"):
                await _admin_sessions(uow).require_principal_in_uow(seed.principal, _NOW)
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_admin_session_repository_rejects_future_authenticated_base_session(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    future_session_id = _uuid(3998)
    future_authenticated_at = _NOW + timedelta(seconds=1)
    _insert_admin_session(
        migrated_database.engine,
        seed,
        future_session_id,
        access_mode="loopback",
        authenticated_at=future_authenticated_at,
        idle_expires_at=future_authenticated_at + timedelta(minutes=15),
        absolute_expires_at=future_authenticated_at + timedelta(hours=8),
    )
    future_principal = seed.principal.model_copy(
        update={
            "admin_session_id": future_session_id,
            "authenticated_at": future_authenticated_at,
            "idle_expires_at": future_authenticated_at + timedelta(minutes=15),
            "absolute_expires_at": future_authenticated_at + timedelta(hours=8),
        }
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    try:
        async with factory() as uow:
            with pytest.raises(PermissionError, match="current_owner_authority_required"):
                await _admin_sessions(uow).require_principal_in_uow(future_principal, _NOW)
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_admin_session_repository_rejects_lan_principal_without_overlay_bypass(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    lan_session_id = _uuid(3999)
    _insert_admin_session(migrated_database.engine, seed, lan_session_id)
    _replace_lan_origin(migrated_database.engine)
    lan_principal = seed.principal.model_copy(
        update={
            "admin_session_id": lan_session_id,
            "access_mode": "lan_https",
        }
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    try:
        async with factory() as uow:
            await _lan_admin_sessions(uow).create_in_uow(
                lan_session_id,
                origin_generation=1,
                created_at=_NOW,
            )
            await uow.commit()

        async with factory() as uow:
            assert (
                await _lan_admin_sessions(uow).require_current_in_uow(
                    lan_session_id,
                    origin_generation=1,
                    now=_NOW,
                )
            ).admin_session_id == lan_session_id
            with pytest.raises(PermissionError, match="lan_admin_session_repository_required"):
                await _admin_sessions(uow).require_principal_in_uow(lan_principal, _NOW)
            await uow.rollback()
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_lan_admin_session_repository_is_transactional_and_uses_base_id(
    migrated_database: Any,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    lan_session_id = _uuid(4001)
    _insert_admin_session(migrated_database.engine, seed, lan_session_id)
    _replace_lan_origin(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    try:
        with pytest.raises(RuntimeError, match="force_rollback"):
            async with factory() as uow:
                await _lan_admin_sessions(uow).create_in_uow(
                    lan_session_id,
                    origin_generation=1,
                    created_at=_NOW,
                )
                raise RuntimeError("force_rollback")

        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM lan_admin_sessions WHERE admin_session_id=?",
                    (str(lan_session_id),),
                ).scalar_one()
                == 0
            )

        async with factory() as uow:
            await _lan_admin_sessions(uow).create_in_uow(
                lan_session_id,
                origin_generation=1,
                created_at=_NOW,
            )
            await uow.commit()

        async with factory() as uow:
            current = await _lan_admin_sessions(uow).require_current_in_uow(
                lan_session_id,
                origin_generation=1,
                now=_NOW,
            )
            assert current.admin_session_id == lan_session_id
            assert current.origin_generation == 1
            await uow.rollback()

        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT origin_generation FROM lan_admin_sessions WHERE admin_session_id=?",
                    (str(lan_session_id),),
                ).scalar_one()
                == 1
            )
    finally:
        await factory.aclose()


@pytest.mark.parametrize(
    "case",
    (
        "loopback_base",
        "expired_base",
        "future_base",
        "revoked_base",
        "disabled_origin",
        "stale_origin",
        "future_origin",
        "drifted_origin",
        "stale_owner_generation",
        "stale_profile_version",
    ),
)
@pytest.mark.asyncio
async def test_lan_admin_session_repository_rejects_invalid_authority_on_create(
    migrated_database: Any,
    case: _LanAuthorityCase,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    lan_session_id = _uuid(4010)
    _insert_admin_session(migrated_database.engine, seed, lan_session_id)
    _replace_lan_origin(migrated_database.engine)
    _apply_lan_authority_case(
        migrated_database.engine,
        seed,
        lan_session_id,
        case,
    )
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    try:
        async with factory() as uow:
            with pytest.raises(PermissionError, match="lan_session_authority_required"):
                await _lan_admin_sessions(uow).create_in_uow(
                    lan_session_id,
                    origin_generation=1,
                    created_at=_NOW,
                )
            await uow.rollback()

        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM lan_admin_sessions WHERE admin_session_id=?",
                    (str(lan_session_id),),
                ).scalar_one()
                == 0
            )
    finally:
        await factory.aclose()


@pytest.mark.parametrize(
    "case",
    (
        "loopback_base",
        "expired_base",
        "future_base",
        "revoked_base",
        "disabled_origin",
        "stale_origin",
        "future_origin",
        "drifted_origin",
        "stale_owner_generation",
        "stale_profile_version",
    ),
)
@pytest.mark.asyncio
async def test_lan_admin_session_repository_rejects_invalid_authority_on_verify(
    migrated_database: Any,
    case: _LanAuthorityCase,
) -> None:
    seed = _seed_owner_auth_rows(migrated_database.engine)
    lan_session_id = _uuid(4020)
    _insert_admin_session(migrated_database.engine, seed, lan_session_id)
    _replace_lan_origin(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    try:
        async with factory() as uow:
            await _lan_admin_sessions(uow).create_in_uow(
                lan_session_id,
                origin_generation=1,
                created_at=_NOW,
            )
            await uow.commit()

        _apply_lan_authority_case(
            migrated_database.engine,
            seed,
            lan_session_id,
            case,
        )

        async with factory() as uow:
            with pytest.raises(PermissionError, match="lan_session_authority_required"):
                await _lan_admin_sessions(uow).require_current_in_uow(
                    lan_session_id,
                    origin_generation=1,
                    now=_NOW,
                )
            await uow.rollback()
    finally:
        await factory.aclose()
