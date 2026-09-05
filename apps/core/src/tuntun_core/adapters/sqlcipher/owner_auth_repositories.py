from __future__ import annotations

import base64
import binascii
from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import datetime, timedelta
from typing import Literal, cast
from uuid import UUID

from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.services.auth.persistence import (
    EncryptedPreparedMutationDisplay,
    LanAdminSessionRecord,
    PreparedMutationRecord,
)
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import (
    AsyncUnitOfWorkProtocol,
    UnitOfWorkProtocol,
)

_HMAC_BYTES = 32
_DISPLAY_NONCE_BYTES = 24
_WRAPPED_DEK_BYTES = 48
_MAX_DISPLAY_CIPHERTEXT_BYTES = 16_384
_LAN_ADMISSION_FRESHNESS_SECONDS = 60


class _FacadeFactory:
    def __init__(self, factory: Callable[[AsyncUnitOfWorkProtocol], object]) -> None:
        self._factory = factory

    def bind(self, uow: object) -> object:
        return self._factory(cast(AsyncUnitOfWorkProtocol, uow))


def owner_auth_repository_facades() -> Mapping[str, _FacadeFactory]:
    return {
        "admin_sessions": _FacadeFactory(SqlAdminSessionRepository),
        "prepared_mutations": _FacadeFactory(SqlPreparedMutationRepository),
        "lan_admin_sessions": _FacadeFactory(SqlLanAdminSessionRepository),
    }


def _row_dict(row: object | None) -> dict[str, object] | None:
    if row is None:
        return None
    mapping = getattr(row, "_mapping", None)
    if mapping is None:
        raise ValueError("owner auth row is invalid")
    return dict(cast(Mapping[str, object], mapping))


def _row_text(row: Mapping[str, object], key: str, *, maximum: int = 256) -> str:
    value = row.get(key)
    if type(value) is not str or not 1 <= len(value) <= maximum:
        raise ValueError("owner auth row text is invalid")
    return value


def _optional_text(row: Mapping[str, object], key: str, *, maximum: int = 256) -> str | None:
    if row.get(key) is None:
        return None
    return _row_text(row, key, maximum=maximum)


def _row_uuid(row: Mapping[str, object], key: str) -> UUID:
    value = _row_text(row, key, maximum=36)
    if len(value) != 36:
        raise ValueError("owner auth row UUID is invalid")
    try:
        parsed = UUID(value)
    except ValueError:
        raise ValueError("owner auth row UUID is invalid") from None
    if str(parsed) != value:
        raise ValueError("owner auth row UUID is invalid")
    return parsed


def _optional_uuid(row: Mapping[str, object], key: str) -> UUID | None:
    return None if row.get(key) is None else _row_uuid(row, key)


def _row_int(row: Mapping[str, object], key: str) -> int:
    value = row.get(key)
    if type(value) is not int:
        raise ValueError("owner auth row integer is invalid")
    return value


def _optional_int(row: Mapping[str, object], key: str) -> int | None:
    return None if row.get(key) is None else _row_int(row, key)


def _blob(
    row: Mapping[str, object],
    key: str,
    *,
    minimum: int,
    maximum: int,
) -> bytes:
    value = row.get(key)
    if isinstance(value, bytes):
        result = value
    elif isinstance(value, bytearray):
        result = bytes(value)
    elif isinstance(value, memoryview):
        result = value.tobytes()
    else:
        raise ValueError("owner auth row blob is invalid")
    if not minimum <= len(result) <= maximum:
        raise ValueError("owner auth row blob is invalid")
    return result


def _commitment(row: Mapping[str, object], prefix: str) -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id=_row_text(row, f"{prefix}_key_id", maximum=128),
        value_b64=base64.b64encode(
            _blob(row, f"{prefix}_hmac", minimum=_HMAC_BYTES, maximum=_HMAC_BYTES)
        ).decode("ascii"),
    )


def _digest(commitment: Commitment) -> bytes:
    if type(commitment) is not Commitment or commitment.algorithm != "HMAC-SHA-256":
        raise TypeError("owner auth commitment must be HMAC-SHA-256")
    try:
        value = base64.b64decode(commitment.value_b64, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError("owner auth commitment is invalid") from None
    if len(value) != _HMAC_BYTES:
        raise ValueError("owner auth commitment is invalid")
    return value


def _literal(value: object, allowed: frozenset[str], reason: str) -> str:
    if type(value) is not str or value not in allowed:
        raise ValueError(reason)
    return value


def _time(row: Mapping[str, object], key: str) -> datetime:
    return parse_utc_storage(_row_text(row, key, maximum=27))


def _optional_time(row: Mapping[str, object], key: str) -> datetime | None:
    return None if row.get(key) is None else _time(row, key)


def _prepared_from_row(row: Mapping[str, object]) -> PreparedMutationRecord:
    state = cast(
        Literal["open", "external_pending", "executed", "expired"],
        _literal(
            row.get("state"),
            frozenset({"open", "external_pending", "executed", "expired"}),
            "prepared mutation row state is invalid",
        ),
    )
    access_mode = cast(
        Literal["loopback", "lan_https"],
        _literal(
            row.get("access_mode"),
            frozenset({"loopback", "lan_https"}),
            "prepared mutation row access mode is invalid",
        ),
    )
    return PreparedMutationRecord(
        id=_row_uuid(row, "id"),
        admin_session_id=_row_uuid(row, "admin_session_id"),
        proposal_id=_row_uuid(row, "proposal_id"),
        idempotency_key=_row_uuid(row, "idempotency_key"),
        owner_generation=_row_int(row, "owner_generation"),
        profile_version=_row_int(row, "profile_version"),
        session_version=_row_int(row, "session_version"),
        access_mode=access_mode,
        lan_origin_generation=_optional_int(row, "lan_origin_generation"),
        intent_commitment=_commitment(row, "intent_commitment"),
        encrypted_display=EncryptedPreparedMutationDisplay(
            ciphertext=_blob(
                row,
                "display_ciphertext",
                minimum=1,
                maximum=_MAX_DISPLAY_CIPHERTEXT_BYTES,
            ),
            nonce=_blob(
                row,
                "display_nonce",
                minimum=_DISPLAY_NONCE_BYTES,
                maximum=_DISPLAY_NONCE_BYTES,
            ),
            wrapped_dek=_blob(
                row,
                "wrapped_dek",
                minimum=_WRAPPED_DEK_BYTES,
                maximum=_WRAPPED_DEK_BYTES,
            ),
            root_key_id=_row_text(row, "root_key_id", maximum=128),
        ),
        state=state,
        grant_id=_optional_uuid(row, "grant_id"),
        claim_id=_optional_uuid(row, "claim_id"),
        provider_name=_optional_text(row, "provider_name", maximum=128),
        receipt_id=_optional_uuid(row, "receipt_id"),
        created_at=_time(row, "created_at"),
        expires_at=_time(row, "expires_at"),
        executed_at=_optional_time(row, "executed_at"),
    )


def _admin_principal_from_row(row: Mapping[str, object]) -> AdminSessionPrincipal:
    access_mode = cast(
        Literal["loopback", "lan_https"],
        _literal(
            row.get("access_mode"),
            frozenset({"loopback", "lan_https"}),
            "admin session row access mode is invalid",
        ),
    )
    return AdminSessionPrincipal(
        admin_session_id=_row_uuid(row, "id"),
        household_id=_row_uuid(row, "household_id"),
        subject_id=_row_uuid(row, "subject_id"),
        owner_generation=_row_int(row, "owner_generation"),
        profile_version=_row_int(row, "profile_version"),
        session_version=_row_int(row, "session_version"),
        access_mode=access_mode,
        authenticated_at=_time(row, "authenticated_at"),
        idle_expires_at=_time(row, "idle_expires_at"),
        absolute_expires_at=_time(row, "absolute_expires_at"),
    )


def _lan_session_from_row(row: Mapping[str, object]) -> LanAdminSessionRecord:
    reason = _optional_text(row, "revocation_reason", maximum=64)
    return LanAdminSessionRecord(
        admin_session_id=_row_uuid(row, "admin_session_id"),
        origin_generation=_row_int(row, "origin_generation"),
        created_at=_time(row, "created_at"),
        revoked_at=_optional_time(row, "revoked_at"),
        revocation_reason=reason,
    )


def _insert_prepared(
    tx: UnitOfWorkProtocol,
    record: PreparedMutationRecord,
) -> int:
    display = record.encrypted_display
    return int(
        tx.exec_driver_sql(
            "INSERT OR IGNORE INTO prepared_mutations "
            "(id,admin_session_id,proposal_id,idempotency_key,owner_generation,"
            "profile_version,session_version,access_mode,lan_origin_generation,"
            "intent_commitment_key_id,intent_commitment_hmac,display_ciphertext,"
            "display_nonce,wrapped_dek,root_key_id,state,grant_id,claim_id,"
            "provider_name,receipt_id,created_at,expires_at,executed_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(record.id),
                str(record.admin_session_id),
                str(record.proposal_id),
                str(record.idempotency_key),
                record.owner_generation,
                record.profile_version,
                record.session_version,
                record.access_mode,
                record.lan_origin_generation,
                record.intent_commitment.key_id,
                _digest(record.intent_commitment),
                display.ciphertext,
                display.nonce,
                display.wrapped_dek,
                display.root_key_id,
                record.state,
                None if record.grant_id is None else str(record.grant_id),
                None if record.claim_id is None else str(record.claim_id),
                record.provider_name,
                None if record.receipt_id is None else str(record.receipt_id),
                utc_storage(record.created_at),
                utc_storage(record.expires_at),
                None if record.executed_at is None else utc_storage(record.executed_at),
            ),
        ).rowcount
    )


def _claim_matches_prepared(
    tx: UnitOfWorkProtocol,
    *,
    claim_id: UUID,
    proposal_id: UUID,
    grant_id: UUID,
    provider_name: str,
    receipt_id: UUID | None,
    allow_in_flight: bool,
) -> bool:
    row = _row_dict(
        tx.exec_driver_sql(
            "SELECT proposal_id,grant_id,provider_name,state,receipt_id "
            "FROM action_execution_claims WHERE id=?",
            (str(claim_id),),
        ).fetchone()
    )
    if row is None:
        return False
    try:
        stored_receipt_id = _optional_uuid(row, "receipt_id")
        stored_state = _literal(
            row.get("state"),
            frozenset(
                {
                    "pending",
                    "sent",
                    "succeeded",
                    "ambiguous",
                    "cancelled_subject_revoked",
                    "settled_subject_revoked",
                }
            ),
            "action execution claim row state is invalid",
        )
        unreceipted_states = (
            frozenset({"pending", "sent", "ambiguous"})
            if allow_in_flight
            else frozenset({"pending"})
        )
        return (
            _row_uuid(row, "proposal_id") == proposal_id
            and _row_uuid(row, "grant_id") == grant_id
            and _row_text(row, "provider_name", maximum=128) == provider_name
            and (
                (
                    receipt_id is None
                    and stored_state in unreceipted_states
                    and stored_receipt_id is None
                )
                or (
                    receipt_id is not None
                    and stored_state == "succeeded"
                    and stored_receipt_id == receipt_id
                )
            )
        )
    except (TypeError, ValueError):
        return False


def _receipt_matches_prepared(
    tx: UnitOfWorkProtocol,
    *,
    receipt_id: UUID,
    proposal_id: UUID,
) -> bool:
    row = _row_dict(
        tx.exec_driver_sql(
            "SELECT r.proposal_id AS receipt_proposal_id,"
            "r.household_id AS receipt_household_id,"
            "r.action_name AS receipt_action_name,"
            "r.resource_scope AS receipt_resource_scope,"
            "r.resource_id AS receipt_resource_id,"
            "r.idempotency_key AS receipt_idempotency_key,"
            "r.outcome AS receipt_outcome,"
            "p.id AS proposal_id,"
            "p.household_id AS proposal_household_id,"
            "p.action_name AS proposal_action_name,"
            "p.resource_scope AS proposal_resource_scope,"
            "p.resource_id AS proposal_resource_id,"
            "p.idempotency_key AS proposal_idempotency_key "
            "FROM action_receipts AS r "
            "JOIN action_proposals AS p ON p.id=r.proposal_id "
            "WHERE r.id=? AND p.id=?",
            (str(receipt_id), str(proposal_id)),
        ).fetchone()
    )
    if row is None:
        return False
    try:
        receipt_scope = (
            _row_uuid(row, "receipt_proposal_id"),
            _row_uuid(row, "receipt_household_id"),
            _row_text(row, "receipt_action_name", maximum=128),
            _row_text(row, "receipt_resource_scope", maximum=256),
            _optional_uuid(row, "receipt_resource_id"),
            _row_uuid(row, "receipt_idempotency_key"),
        )
        proposal_scope = (
            _row_uuid(row, "proposal_id"),
            _row_uuid(row, "proposal_household_id"),
            _row_text(row, "proposal_action_name", maximum=128),
            _row_text(row, "proposal_resource_scope", maximum=256),
            _optional_uuid(row, "proposal_resource_id"),
            _row_uuid(row, "proposal_idempotency_key"),
        )
        return (
            proposal_scope[0] == proposal_id
            and receipt_scope == proposal_scope
            and _literal(
                row.get("receipt_outcome"),
                frozenset({"executed", "duplicate"}),
                "action receipt row outcome is invalid",
            )
            in {"executed", "duplicate"}
        )
    except (TypeError, ValueError):
        return False


def _fresh_after(now: datetime) -> str:
    return utc_storage(now - timedelta(seconds=_LAN_ADMISSION_FRESHNESS_SECONDS))


def _require_datetime(value: object, label: str) -> datetime:
    if type(value) is not datetime:
        raise TypeError(f"{label} must be an exact datetime")
    return value


def _require_prepared_started(record: PreparedMutationRecord, now: datetime) -> None:
    if now < record.created_at:
        raise PermissionError("prepared_mutation_not_yet_active")


def _require_prepared_active(record: PreparedMutationRecord, now: datetime) -> None:
    _require_prepared_started(record, now)
    if record.expires_at <= now:
        raise PermissionError("prepared_mutation_expired")


def _require_execution_order(
    record: PreparedMutationRecord,
    *,
    executed_at: datetime,
    now: datetime,
) -> None:
    if executed_at < record.created_at:
        raise PermissionError("prepared_mutation_execution_before_creation")
    if executed_at >= record.expires_at:
        raise PermissionError("prepared_mutation_execution_at_or_after_expiry")
    if executed_at > now:
        raise PermissionError("prepared_mutation_execution_in_future")


def _insert_lan_session_if_current(
    tx: UnitOfWorkProtocol,
    *,
    admin_session_id: UUID,
    origin_generation: int,
    created_at: datetime,
) -> int:
    created_at_text = utc_storage(created_at)
    return int(
        tx.exec_driver_sql(
            "INSERT INTO lan_admin_sessions "
            "(admin_session_id,origin_generation,created_at,revoked_at,revocation_reason) "
            "SELECT s.id,?,?,NULL,NULL FROM admin_sessions AS s "
            "JOIN current_owner_authority AS owner "
            "ON owner.household_id=s.household_id "
            "AND owner.subject_id=s.subject_id "
            "AND owner.owner_generation=s.owner_generation "
            "JOIN subjects AS subject "
            "ON subject.id=s.subject_id AND subject.household_id=s.household_id "
            "AND subject.profile_class='owner' AND subject.active=1 "
            "AND subject.revoked_at IS NULL AND subject.version=s.profile_version "
            "JOIN lan_origin_commissioning AS origin "
            "ON origin.singleton_id=1 AND origin.generation=? "
            "AND origin.state='enabled' AND origin.last_verified_at IS NOT NULL "
            "AND origin.committed_at<=? AND origin.last_verified_at>? "
            "AND origin.last_verified_at<=? "
            "WHERE s.id=? AND s.access_mode='lan_https' AND s.revoked_at IS NULL "
            "AND s.authenticated_at<=? AND s.idle_expires_at>? "
            "AND s.absolute_expires_at>?",
            (
                origin_generation,
                created_at_text,
                origin_generation,
                created_at_text,
                _fresh_after(created_at),
                created_at_text,
                str(admin_session_id),
                created_at_text,
                created_at_text,
                created_at_text,
            ),
        ).rowcount
    )


class SqlPreparedMutationRepository:
    def __init__(self, uow: AsyncUnitOfWorkProtocol) -> None:
        self._uow = uow

    async def insert_once_in_uow(
        self,
        record: PreparedMutationRecord,
        *,
        now: datetime,
    ) -> PreparedMutationRecord:
        if type(record) is not PreparedMutationRecord:
            raise TypeError("prepared mutation record must be exact")
        now = _require_datetime(now, "prepared mutation observation time")
        _require_prepared_active(record, now)
        changed = await self._uow.run_sync(lambda tx: _insert_prepared(tx, record))
        if changed == 1:
            return record
        if changed != 0:
            raise RuntimeError("prepared_mutation_insert_lost_ownership")
        try:
            existing = await self._lock_by_scope_raw(
                record.admin_session_id,
                record.idempotency_key,
            )
        except KeyError:
            try:
                await self._lock_by_proposal_raw(record.proposal_id)
            except KeyError:
                raise PermissionError("prepared_mutation_scope_conflict") from None
            raise PermissionError("prepared_mutation_proposal_conflict") from None
        if existing != record:
            raise PermissionError("prepared_mutation_scope_conflict")
        _require_prepared_active(existing, now)
        return existing

    async def lock_by_scope(
        self,
        admin_session_id: UUID,
        idempotency_key: UUID,
        *,
        now: datetime,
    ) -> PreparedMutationRecord:
        now = _require_datetime(now, "prepared mutation observation time")
        record = await self._lock_by_scope_raw(admin_session_id, idempotency_key)
        _require_prepared_active(record, now)
        return record

    async def lock_for_execution_by_scope(
        self,
        admin_session_id: UUID,
        idempotency_key: UUID,
        *,
        now: datetime,
    ) -> PreparedMutationRecord:
        now = _require_datetime(now, "prepared mutation observation time")
        record = await self._lock_by_scope_raw(admin_session_id, idempotency_key)
        _require_prepared_started(record, now)
        if record.state in {"external_pending", "executed"}:
            return record
        if record.state != "open":
            raise PermissionError("prepared_mutation_not_open")
        _require_prepared_active(record, now)
        return record

    async def _lock_by_scope_raw(
        self,
        admin_session_id: UUID,
        idempotency_key: UUID,
    ) -> PreparedMutationRecord:
        _require_uuid(admin_session_id, "admin session id")
        _require_uuid(idempotency_key, "idempotency key")
        row = await self._uow.run_sync(
            lambda tx: _row_dict(
                tx.exec_driver_sql(
                    "SELECT * FROM prepared_mutations "
                    "WHERE admin_session_id=? AND idempotency_key=?",
                    (str(admin_session_id), str(idempotency_key)),
                ).fetchone()
            )
        )
        if row is None:
            raise KeyError((admin_session_id, idempotency_key))
        return _prepared_from_row(row)

    async def lock_by_proposal(
        self,
        proposal_id: UUID,
        *,
        now: datetime,
    ) -> PreparedMutationRecord:
        now = _require_datetime(now, "prepared mutation observation time")
        record = await self._lock_by_proposal_raw(proposal_id)
        _require_prepared_active(record, now)
        return record

    async def _lock_by_proposal_raw(self, proposal_id: UUID) -> PreparedMutationRecord:
        _require_uuid(proposal_id, "proposal id")
        row = await self._uow.run_sync(
            lambda tx: _row_dict(
                tx.exec_driver_sql(
                    "SELECT * FROM prepared_mutations WHERE proposal_id=?",
                    (str(proposal_id),),
                ).fetchone()
            )
        )
        if row is None:
            raise KeyError(proposal_id)
        return _prepared_from_row(row)

    async def require_for_session(
        self,
        prepared_mutation_id: UUID,
        admin_session_id: UUID,
        idempotency_key: UUID,
        *,
        now: datetime,
    ) -> PreparedMutationRecord:
        _require_uuid(prepared_mutation_id, "prepared mutation id")
        now = _require_datetime(now, "prepared mutation observation time")
        record = await self._lock_by_scope_raw(admin_session_id, idempotency_key)
        if record.id != prepared_mutation_id:
            raise PermissionError("prepared_mutation_scope_conflict")
        _require_prepared_active(record, now)
        return record

    async def mark_external_pending_in_uow(
        self,
        prepared_mutation_id: UUID,
        grant_id: UUID,
        claim_id: UUID,
        provider_name: str,
        *,
        now: datetime,
    ) -> PreparedMutationRecord:
        _require_uuid(prepared_mutation_id, "prepared mutation id")
        _require_uuid(grant_id, "grant id")
        _require_uuid(claim_id, "claim id")
        now = _require_datetime(now, "prepared mutation observation time")
        if type(provider_name) is not str or not 1 <= len(provider_name) <= 128:
            raise TypeError("provider name must be bounded text")
        current = await self._lock(prepared_mutation_id)
        _require_prepared_active(current, now)
        if current.state == "external_pending":
            expected = replace(
                current,
                grant_id=grant_id,
                claim_id=claim_id,
                provider_name=provider_name,
            )
            if current != expected:
                raise PermissionError("prepared_mutation_external_mismatch")
            if not await self._claim_matches_current(
                current,
                receipt_id=None,
                allow_in_flight=True,
            ):
                raise PermissionError("prepared_mutation_claim_mismatch")
            return current
        if current.state != "open":
            raise PermissionError("prepared_mutation_not_open")
        if not await self._claim_matches_current(
            replace(
                current,
                grant_id=grant_id,
                claim_id=claim_id,
                provider_name=provider_name,
            ),
            receipt_id=None,
            allow_in_flight=False,
        ):
            raise PermissionError("prepared_mutation_claim_mismatch")
        changed = await self._uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE prepared_mutations SET state='external_pending',grant_id=?,"
                    "claim_id=?,provider_name=? WHERE id=? AND state='open' "
                    "AND grant_id IS NULL AND claim_id IS NULL AND provider_name IS NULL "
                    "AND receipt_id IS NULL AND executed_at IS NULL",
                    (
                        str(grant_id),
                        str(claim_id),
                        provider_name,
                        str(prepared_mutation_id),
                    ),
                ).rowcount
            )
        )
        if changed != 1:
            raise RuntimeError("prepared_mutation_concurrent_transition")
        return await self._lock(prepared_mutation_id)

    async def mark_executed_in_uow(
        self,
        prepared_mutation_id: UUID,
        grant_id: UUID,
        receipt_id: UUID,
        executed_at: datetime,
        *,
        now: datetime,
    ) -> PreparedMutationRecord:
        _require_uuid(prepared_mutation_id, "prepared mutation id")
        _require_uuid(grant_id, "grant id")
        _require_uuid(receipt_id, "receipt id")
        executed_at = _require_datetime(executed_at, "executed timestamp")
        now = _require_datetime(now, "prepared mutation observation time")
        current = await self._lock(prepared_mutation_id)
        if current.state == "executed":
            _require_prepared_started(current, now)
            if current.grant_id != grant_id:
                raise PermissionError("prepared_mutation_grant_mismatch")
            if current.receipt_id != receipt_id:
                raise PermissionError("prepared_mutation_receipt_mismatch")
            if current.executed_at != executed_at:
                raise PermissionError("prepared_mutation_execution_mismatch")
            _require_execution_order(current, executed_at=executed_at, now=now)
            await self._require_receipt_bound(current, grant_id, receipt_id)
            return current
        if current.state == "external_pending":
            _require_prepared_started(current, now)
        else:
            _require_prepared_active(current, now)
        _require_execution_order(current, executed_at=executed_at, now=now)
        if current.state not in {"open", "external_pending"}:
            raise PermissionError("prepared_mutation_not_open")
        if current.grant_id not in {None, grant_id}:
            raise PermissionError("prepared_mutation_grant_mismatch")
        await self._require_receipt_bound(current, grant_id, receipt_id)
        changed = await self._uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE prepared_mutations SET state='executed',grant_id=?,receipt_id=?,"
                    "executed_at=? WHERE id=? AND state IN ('open','external_pending') "
                    "AND (grant_id IS NULL OR grant_id=?) AND receipt_id IS NULL "
                    "AND executed_at IS NULL",
                    (
                        str(grant_id),
                        str(receipt_id),
                        utc_storage(executed_at),
                        str(prepared_mutation_id),
                        str(grant_id),
                    ),
                ).rowcount
            )
        )
        if changed != 1:
            raise RuntimeError("prepared_mutation_concurrent_transition")
        return await self._lock(prepared_mutation_id)

    async def _lock(self, prepared_mutation_id: UUID) -> PreparedMutationRecord:
        row = await self._uow.run_sync(
            lambda tx: _row_dict(
                tx.exec_driver_sql(
                    "SELECT * FROM prepared_mutations WHERE id=?",
                    (str(prepared_mutation_id),),
                ).fetchone()
            )
        )
        if row is None:
            raise KeyError(prepared_mutation_id)
        return _prepared_from_row(row)

    async def _claim_matches_current(
        self,
        record: PreparedMutationRecord,
        *,
        receipt_id: UUID | None,
        allow_in_flight: bool = False,
    ) -> bool:
        grant_id = record.grant_id
        claim_id = record.claim_id
        provider_name = record.provider_name
        if grant_id is None or claim_id is None or provider_name is None:
            return False
        return await self._uow.run_sync(
            lambda tx: _claim_matches_prepared(
                tx,
                claim_id=claim_id,
                proposal_id=record.proposal_id,
                grant_id=grant_id,
                provider_name=provider_name,
                receipt_id=receipt_id,
                allow_in_flight=allow_in_flight,
            )
        )

    async def _require_receipt_bound(
        self,
        current: PreparedMutationRecord,
        grant_id: UUID,
        receipt_id: UUID,
    ) -> None:
        if not await self._uow.run_sync(
            lambda tx: _receipt_matches_prepared(
                tx,
                receipt_id=receipt_id,
                proposal_id=current.proposal_id,
            )
        ):
            raise PermissionError("prepared_mutation_receipt_mismatch")
        if current.claim_id is None:
            return
        if current.grant_id != grant_id or current.provider_name is None:
            raise PermissionError("prepared_mutation_grant_mismatch")
        if not await self._claim_matches_current(current, receipt_id=receipt_id):
            raise PermissionError("prepared_mutation_claim_receipt_mismatch")


class SqlAdminSessionRepository:
    def __init__(self, uow: AsyncUnitOfWorkProtocol) -> None:
        self._uow = uow

    async def require_principal_in_uow(
        self,
        principal: AdminSessionPrincipal,
        now: datetime,
    ) -> AdminSessionPrincipal:
        if type(principal) is not AdminSessionPrincipal:
            raise TypeError("admin session principal must be exact")
        now = _require_datetime(now, "admin session observation")
        if principal.access_mode == "lan_https":
            raise PermissionError("lan_admin_session_repository_required")
        now_text = utc_storage(now)
        row = await self._uow.run_sync(
            lambda tx: _row_dict(
                tx.exec_driver_sql(
                    "SELECT s.* FROM admin_sessions AS s "
                    "JOIN current_owner_authority AS owner "
                    "ON owner.household_id=s.household_id "
                    "AND owner.subject_id=s.subject_id "
                    "AND owner.owner_generation=s.owner_generation "
                    "JOIN subjects AS subject "
                    "ON subject.id=s.subject_id AND subject.household_id=s.household_id "
                    "AND subject.profile_class='owner' AND subject.active=1 "
                    "AND subject.revoked_at IS NULL AND subject.version=s.profile_version "
                    "WHERE s.id=? AND s.access_mode='loopback' AND s.revoked_at IS NULL "
                    "AND s.authenticated_at<=? AND s.idle_expires_at>? "
                    "AND s.absolute_expires_at>?",
                    (
                        str(principal.admin_session_id),
                        now_text,
                        now_text,
                        now_text,
                    ),
                ).fetchone()
            )
        )
        if row is None:
            raise PermissionError("current_owner_authority_required")
        stored = _admin_principal_from_row(row)
        if stored != principal:
            raise PermissionError("admin_session_principal_mismatch")
        return stored

    async def insert_in_uow(
        self,
        principal: AdminSessionPrincipal,
        auth_grant_id: UUID | None,
    ) -> None:
        if type(principal) is not AdminSessionPrincipal:
            raise TypeError("admin session principal must be exact")
        if auth_grant_id is not None:
            _require_uuid(auth_grant_id, "auth grant id")
        changed = await self._uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "INSERT INTO admin_sessions "
                    "(id,household_id,subject_id,auth_grant_id,owner_generation,"
                    "profile_version,session_version,access_mode,authenticated_at,"
                    "idle_expires_at,absolute_expires_at,revoked_at) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,NULL)",
                    (
                        str(principal.admin_session_id),
                        str(principal.household_id),
                        str(principal.subject_id),
                        None if auth_grant_id is None else str(auth_grant_id),
                        principal.owner_generation,
                        principal.profile_version,
                        principal.session_version,
                        principal.access_mode,
                        utc_storage(principal.authenticated_at),
                        utc_storage(principal.idle_expires_at),
                        utc_storage(principal.absolute_expires_at),
                    ),
                ).rowcount
            )
        )
        if changed != 1:
            raise RuntimeError("admin_session_insert_lost_ownership")

    async def revoke_in_uow(
        self,
        admin_session_id: UUID,
        revoked_at: datetime,
    ) -> None:
        _require_uuid(admin_session_id, "admin session id")
        revoked_at = _require_datetime(revoked_at, "admin session revocation time")
        await self._uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE admin_sessions SET revoked_at=? WHERE id=? AND revoked_at IS NULL",
                    (utc_storage(revoked_at), str(admin_session_id)),
                ).rowcount
            )
        )


class SqlLanAdminSessionRepository:
    def __init__(self, uow: AsyncUnitOfWorkProtocol) -> None:
        self._uow = uow

    async def create_in_uow(
        self,
        admin_session_id: UUID,
        *,
        origin_generation: int,
        created_at: datetime,
    ) -> LanAdminSessionRecord:
        _require_uuid(admin_session_id, "admin session id")
        if type(origin_generation) is not int or origin_generation < 1:
            raise TypeError("origin generation must be a positive integer")
        created_at = _require_datetime(created_at, "LAN session creation time")
        changed = await self._uow.run_sync(
            lambda tx: _insert_lan_session_if_current(
                tx,
                admin_session_id=admin_session_id,
                origin_generation=origin_generation,
                created_at=created_at,
            )
        )
        if changed == 0:
            raise PermissionError("lan_session_authority_required")
        if changed != 1:
            raise RuntimeError("lan_admin_session_insert_lost_ownership")
        return LanAdminSessionRecord(
            admin_session_id=admin_session_id,
            origin_generation=origin_generation,
            created_at=created_at,
            revoked_at=None,
            revocation_reason=None,
        )

    async def require_current_in_uow(
        self,
        admin_session_id: UUID,
        *,
        origin_generation: int,
        now: datetime,
    ) -> LanAdminSessionRecord:
        _require_uuid(admin_session_id, "admin session id")
        if type(origin_generation) is not int or origin_generation < 1:
            raise TypeError("origin generation must be a positive integer")
        now = _require_datetime(now, "LAN session observation")
        now_text = utc_storage(now)
        row = await self._uow.run_sync(
            lambda tx: _row_dict(
                tx.exec_driver_sql(
                    "SELECT l.* FROM lan_admin_sessions AS l "
                    "JOIN admin_sessions AS s ON s.id=l.admin_session_id "
                    "JOIN current_owner_authority AS owner "
                    "ON owner.household_id=s.household_id "
                    "AND owner.subject_id=s.subject_id "
                    "AND owner.owner_generation=s.owner_generation "
                    "JOIN subjects AS subject "
                    "ON subject.id=s.subject_id AND subject.household_id=s.household_id "
                    "AND subject.profile_class='owner' AND subject.active=1 "
                    "AND subject.revoked_at IS NULL AND subject.version=s.profile_version "
                    "JOIN lan_origin_commissioning AS origin "
                    "ON origin.singleton_id=1 AND origin.generation=l.origin_generation "
                    "AND origin.state='enabled' AND origin.last_verified_at IS NOT NULL "
                    "AND origin.committed_at<=? AND origin.last_verified_at>? "
                    "AND origin.last_verified_at<=? "
                    "WHERE l.admin_session_id=? AND l.origin_generation=? "
                    "AND l.revoked_at IS NULL AND s.access_mode='lan_https' "
                    "AND s.revoked_at IS NULL AND s.authenticated_at<=? "
                    "AND s.idle_expires_at>? AND s.absolute_expires_at>?",
                    (
                        now_text,
                        _fresh_after(now),
                        now_text,
                        str(admin_session_id),
                        origin_generation,
                        now_text,
                        now_text,
                        now_text,
                    ),
                ).fetchone()
            )
        )
        if row is None:
            raise PermissionError("lan_session_authority_required")
        return _lan_session_from_row(row)

    async def revoke_generation_in_uow(
        self,
        origin_generation: int,
        *,
        revoked_at: datetime,
        reason: str,
    ) -> int:
        if type(origin_generation) is not int or origin_generation < 1:
            raise TypeError("origin generation must be a positive integer")
        revoked_at = _require_datetime(revoked_at, "LAN session revocation time")
        if type(reason) is not str or not 1 <= len(reason) <= 64:
            raise TypeError("LAN session revocation reason must be bounded text")
        changed = await self._uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE lan_admin_sessions SET revoked_at=?,revocation_reason=? "
                    "WHERE origin_generation=? AND revoked_at IS NULL",
                    (utc_storage(revoked_at), reason, origin_generation),
                ).rowcount
            )
        )
        return int(changed)


def _require_uuid(value: object, label: str) -> None:
    if type(value) is not UUID:
        raise TypeError(f"{label} must be an exact UUID")
