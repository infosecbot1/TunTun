from __future__ import annotations

import base64
import binascii
import json
from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import datetime, timedelta
from typing import Literal, cast
from uuid import UUID

from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.adapters.sqlcipher.installation_ownership import close_ownership_in_tx
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import (
    OwnerLockoutFactorVerifier,
    SqlOwnerLockoutRepository,
    initialize_owner_recovery_epoch_in_tx,
)
from tuntun_core.services.auth.owner_lockout_challenge import OwnerLockoutChallengeVerifier
from tuntun_core.services.auth.owner_lockout_ports import OwnerLockoutUnitOfWork
from tuntun_core.services.auth.owner_lockout_records import OwnerLockoutRecordAuthenticator
from tuntun_core.services.auth.persistence import (
    EncryptedPreparedMutationDisplay,
    LanAdminSessionRecord,
    PasskeyTransport,
    PreparedMutationRecord,
    WebAuthnChallengePurpose,
    WebAuthnChallengeRecord,
    WebAuthnCredentialRecord,
    retirement_time_from_row,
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
_PREPARED_EXPIRY_FAILURE = "prepared_expiry_reconciliation_failed"
_TOMBSTONED_DEK = bytes(_WRAPPED_DEK_BYTES)


class _FacadeFactory:
    def __init__(self, factory: Callable[[AsyncUnitOfWorkProtocol], object]) -> None:
        self._factory = factory

    def bind(self, uow: object) -> object:
        return self._factory(cast(AsyncUnitOfWorkProtocol, uow))


def owner_auth_repository_facades(
    *,
    owner_lockout_authenticator: OwnerLockoutRecordAuthenticator | None = None,
    owner_lockout_challenges: OwnerLockoutChallengeVerifier | None = None,
    owner_lockout_factors: OwnerLockoutFactorVerifier | None = None,
) -> Mapping[str, _FacadeFactory]:
    facades = {
        "admin_sessions": _FacadeFactory(SqlAdminSessionRepository),
        "prepared_mutations": _FacadeFactory(SqlPreparedMutationRepository),
        "lan_admin_sessions": _FacadeFactory(SqlLanAdminSessionRepository),
        "webauthn_challenges": _FacadeFactory(SqlWebAuthnChallengeRepository),
        "webauthn_credentials": _FacadeFactory(SqlWebAuthnCredentialRepository),
    }
    supplied = (owner_lockout_authenticator, owner_lockout_challenges, owner_lockout_factors)
    if any(value is not None for value in supplied) and any(value is None for value in supplied):
        raise TypeError("owner_lockout_integrity_dependencies_must_be_supplied_together")
    if owner_lockout_authenticator is not None:
        if type(owner_lockout_authenticator) is not OwnerLockoutRecordAuthenticator:
            raise TypeError("owner_lockout_authenticator_required")
        if type(owner_lockout_challenges) is not OwnerLockoutChallengeVerifier:
            raise TypeError("owner_lockout_challenge_verifier_required")
        if type(owner_lockout_factors) is not OwnerLockoutFactorVerifier:
            raise TypeError("owner_lockout_factor_verifier_required")
        facades["owner_lockout"] = _FacadeFactory(
            lambda uow: SqlOwnerLockoutRepository(
                cast(OwnerLockoutUnitOfWork, uow),
                owner_lockout_authenticator,
                owner_lockout_challenges,
                owner_lockout_factors,
            )
        )
    return facades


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


def _optional_blob(
    row: Mapping[str, object],
    key: str,
    *,
    minimum: int,
    maximum: int,
) -> bytes | None:
    if row.get(key) is None:
        return None
    return _blob(row, key, minimum=minimum, maximum=maximum)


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


_WEBAUTHN_PURPOSES = frozenset({"login", "registration", "step_up", "restore", "owner_recovery"})
_WEBAUTHN_CAPABILITIES = frozenset({"owner_admin", "adult_self_consent", "profile_persona"})
_WEBAUTHN_TRANSPORTS = frozenset({"ble", "hybrid", "internal", "nfc", "usb"})


def _digest_bytes(value: bytes, label: str) -> bytes:
    if type(value) is not bytes or len(value) != _HMAC_BYTES:
        raise ValueError(f"{label} must be a SHA-256 digest")
    return value


def _optional_capability(row: Mapping[str, object], key: str) -> str | None:
    if row.get(key) is None:
        return None
    return _literal(row.get(key), _WEBAUTHN_CAPABILITIES, "webauthn capability is invalid")


def _transport_json(transports: tuple[PasskeyTransport, ...]) -> str:
    if type(transports) is not tuple:
        raise TypeError("webauthn transports must be an exact tuple")
    for transport in transports:
        _literal(transport, _WEBAUTHN_TRANSPORTS, "webauthn transport is invalid")
    return json.dumps(list(transports), separators=(",", ":"))


def _transports_from_json(value: object) -> tuple[PasskeyTransport, ...]:
    if type(value) is not str:
        raise ValueError("webauthn transports row is invalid")
    try:
        payload = json.loads(value)
    except json.JSONDecodeError as error:
        raise ValueError("webauthn transports row is invalid") from error
    if type(payload) is not list or len(payload) > 5:
        raise ValueError("webauthn transports row is invalid")
    return tuple(
        cast(
            PasskeyTransport,
            _literal(item, _WEBAUTHN_TRANSPORTS, "webauthn transport is invalid"),
        )
        for item in payload
    )


def _webauthn_challenge_from_row(row: Mapping[str, object]) -> WebAuthnChallengeRecord:
    return WebAuthnChallengeRecord(
        id=_row_uuid(row, "id"),
        purpose=cast(
            WebAuthnChallengePurpose,
            _literal(row.get("purpose"), _WEBAUTHN_PURPOSES, "webauthn purpose is invalid"),
        ),
        challenge_bytes=_blob(row, "challenge_bytes", minimum=32, maximum=32),
        challenge_sha256=_blob(row, "challenge_sha256", minimum=_HMAC_BYTES, maximum=_HMAC_BYTES),
        public_key_options_json=_blob(
            row,
            "public_key_options_json",
            minimum=2,
            maximum=16_384,
        ),
        binding_json=_optional_blob(row, "binding_json", minimum=2, maximum=65_536),
        binding_hmac_key_id=_optional_text(row, "binding_hmac_key_id", maximum=128),
        binding_hmac=_optional_blob(
            row,
            "binding_hmac",
            minimum=_HMAC_BYTES,
            maximum=_HMAC_BYTES,
        ),
        snapshot_hmac_key_id=_row_text(row, "snapshot_hmac_key_id", maximum=128),
        snapshot_hmac=_blob(
            row,
            "snapshot_hmac",
            minimum=_HMAC_BYTES,
            maximum=_HMAC_BYTES,
        ),
        household_id=_row_uuid(row, "household_id"),
        subject_id=_optional_uuid(row, "subject_id"),
        credential_id=_optional_uuid(row, "credential_id"),
        prepared_mutation_id=_optional_uuid(row, "prepared_mutation_id"),
        auth_grant_id=_optional_uuid(row, "auth_grant_id"),
        admin_session_id=_optional_uuid(row, "admin_session_id"),
        idempotency_key=_optional_uuid(row, "idempotency_key"),
        access_mode=cast(
            Literal["loopback", "lan_https"],
            _literal(
                row.get("access_mode"),
                frozenset({"loopback", "lan_https"}),
                "webauthn access mode is invalid",
            ),
        ),
        rp_id=_row_text(row, "rp_id", maximum=253),
        origin=_row_text(row, "origin", maximum=512),
        capability=cast(
            Literal["owner_admin", "adult_self_consent", "profile_persona"] | None,
            _optional_capability(row, "capability"),
        ),
        owner_generation=_row_int(row, "owner_generation"),
        profile_version=_row_int(row, "profile_version"),
        session_version=_optional_int(row, "session_version"),
        issued_at=_time(row, "issued_at"),
        expires_at=_time(row, "expires_at"),
        consumed_at=_optional_time(row, "consumed_at"),
    )


def _webauthn_credential_from_row(row: Mapping[str, object]) -> WebAuthnCredentialRecord:
    return WebAuthnCredentialRecord(
        id=_row_uuid(row, "id"),
        household_id=_row_uuid(row, "household_id"),
        subject_id=_row_uuid(row, "subject_id"),
        capability=cast(
            Literal["owner_admin", "adult_self_consent", "profile_persona"],
            _literal(
                row.get("capability"),
                _WEBAUTHN_CAPABILITIES,
                "webauthn capability is invalid",
            ),
        ),
        credential_id_bytes=_blob(row, "credential_id_bytes", minimum=1, maximum=1024),
        credential_id_sha256=_blob(
            row,
            "credential_id_sha256",
            minimum=_HMAC_BYTES,
            maximum=_HMAC_BYTES,
        ),
        public_key_cose=_blob(row, "public_key_cose", minimum=16, maximum=8192),
        user_handle=_blob(row, "user_handle", minimum=1, maximum=64),
        sign_count=_row_int(row, "sign_count"),
        transports=_transports_from_json(row.get("transports_json")),
        rp_id=_row_text(row, "rp_id", maximum=253),
        origin=_row_text(row, "origin", maximum=512),
        owner_generation=_row_int(row, "owner_generation"),
        profile_version=_row_int(row, "profile_version"),
        credential_version=_row_int(row, "credential_version"),
        aaguid=_row_text(row, "aaguid", maximum=36),
        attestation_format=_row_text(row, "attestation_format", maximum=32),
        device_type=_row_text(row, "device_type", maximum=32),
        backed_up=bool(_row_int(row, "backed_up")),
        created_at=_time(row, "created_at"),
        last_used_at=_optional_time(row, "last_used_at"),
        revoked_at=_optional_time(row, "revoked_at"),
    )


def _insert_webauthn_challenge(
    tx: UnitOfWorkProtocol,
    record: WebAuthnChallengeRecord,
) -> WebAuthnChallengeRecord:
    tx.exec_driver_sql(
        "INSERT INTO webauthn_challenges "
        "(id,purpose,challenge_bytes,challenge_sha256,public_key_options_json,"
        "binding_json,binding_hmac_key_id,binding_hmac,snapshot_hmac_key_id,snapshot_hmac,"
        "household_id,subject_id,"
        "credential_id,prepared_mutation_id,auth_grant_id,admin_session_id,idempotency_key,"
        "access_mode,rp_id,origin,capability,owner_generation,profile_version,session_version,"
        "issued_at,expires_at,consumed_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            str(record.id),
            record.purpose,
            record.challenge_bytes,
            record.challenge_sha256,
            record.public_key_options_json,
            record.binding_json,
            record.binding_hmac_key_id,
            record.binding_hmac,
            record.snapshot_hmac_key_id,
            record.snapshot_hmac,
            str(record.household_id),
            None if record.subject_id is None else str(record.subject_id),
            None if record.credential_id is None else str(record.credential_id),
            None if record.prepared_mutation_id is None else str(record.prepared_mutation_id),
            None if record.auth_grant_id is None else str(record.auth_grant_id),
            None if record.admin_session_id is None else str(record.admin_session_id),
            None if record.idempotency_key is None else str(record.idempotency_key),
            record.access_mode,
            record.rp_id,
            record.origin,
            record.capability,
            record.owner_generation,
            record.profile_version,
            record.session_version,
            utc_storage(record.issued_at),
            utc_storage(record.expires_at),
            None if record.consumed_at is None else utc_storage(record.consumed_at),
        ),
    )
    return record


def _insert_webauthn_credential(
    tx: UnitOfWorkProtocol,
    record: WebAuthnCredentialRecord,
) -> WebAuthnCredentialRecord:
    tx.exec_driver_sql(
        "INSERT INTO webauthn_credentials "
        "(id,household_id,subject_id,capability,credential_id_bytes,credential_id_sha256,"
        "public_key_cose,user_handle,sign_count,transports_json,rp_id,origin,owner_generation,"
        "profile_version,credential_version,aaguid,attestation_format,device_type,backed_up,"
        "created_at,last_used_at,revoked_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            str(record.id),
            str(record.household_id),
            str(record.subject_id),
            record.capability,
            record.credential_id_bytes,
            record.credential_id_sha256,
            record.public_key_cose,
            record.user_handle,
            record.sign_count,
            _transport_json(record.transports),
            record.rp_id,
            record.origin,
            record.owner_generation,
            record.profile_version,
            record.credential_version,
            record.aaguid,
            record.attestation_format,
            record.device_type,
            1 if record.backed_up else 0,
            utc_storage(record.created_at),
            None if record.last_used_at is None else utc_storage(record.last_used_at),
            None if record.revoked_at is None else utc_storage(record.revoked_at),
        ),
    )
    if record.capability == "owner_admin":
        closed = close_ownership_in_tx(
            tx,
            state="closed_enrolled",
            closure_id=str(record.id),
            household_id=str(record.household_id),
            subject_id=str(record.subject_id),
        )
        if not closed:
            raise PermissionError("ownership_projection_unavailable")
        initialize_owner_recovery_epoch_in_tx(tx, record.household_id, record.subject_id)
    return record


class SqlWebAuthnChallengeRepository:
    def __init__(self, uow: AsyncUnitOfWorkProtocol) -> None:
        self._uow = uow

    async def insert_in_uow(
        self,
        record: WebAuthnChallengeRecord,
    ) -> WebAuthnChallengeRecord:
        if type(record) is not WebAuthnChallengeRecord:
            raise TypeError("webauthn challenge record must be exact")
        if type(record.challenge_bytes) is not bytes or len(record.challenge_bytes) != 32:
            raise ValueError("webauthn challenge bytes must be 32 bytes")
        _digest_bytes(record.challenge_sha256, "webauthn challenge hash")
        _digest_bytes(record.snapshot_hmac, "webauthn challenge snapshot hmac")
        if record.binding_hmac is not None:
            _digest_bytes(record.binding_hmac, "webauthn challenge binding hmac")
        return await self._uow.run_sync(lambda tx: _insert_webauthn_challenge(tx, record))

    async def find_open_by_id_in_uow(
        self,
        purpose: WebAuthnChallengePurpose,
        challenge_id: UUID,
        *,
        now: datetime,
    ) -> WebAuthnChallengeRecord:
        purpose = cast(
            WebAuthnChallengePurpose,
            _literal(purpose, _WEBAUTHN_PURPOSES, "webauthn purpose is invalid"),
        )
        if type(challenge_id) is not UUID or challenge_id.int == 0:
            raise TypeError("webauthn challenge ID must be an exact nonzero UUID")
        now = _require_datetime(now, "webauthn challenge observation")
        now_text = utc_storage(now)
        row = await self._uow.run_sync(
            lambda tx: _row_dict(
                tx.exec_driver_sql(
                    "SELECT * FROM webauthn_challenges "
                    "WHERE purpose=? AND id=? AND consumed_at IS NULL "
                    "AND issued_at<=? AND expires_at>?",
                    (purpose, str(challenge_id), now_text, now_text),
                ).fetchone()
            )
        )
        if row is None:
            raise PermissionError("webauthn_challenge_not_open")
        return _webauthn_challenge_from_row(row)

    async def find_open_by_challenge_hash_in_uow(
        self,
        purpose: WebAuthnChallengePurpose,
        challenge_sha256: bytes,
        *,
        now: datetime,
    ) -> WebAuthnChallengeRecord:
        purpose = cast(
            WebAuthnChallengePurpose,
            _literal(purpose, _WEBAUTHN_PURPOSES, "webauthn purpose is invalid"),
        )
        challenge_sha256 = _digest_bytes(challenge_sha256, "webauthn challenge hash")
        now = _require_datetime(now, "webauthn challenge observation")
        now_text = utc_storage(now)
        row = await self._uow.run_sync(
            lambda tx: _row_dict(
                tx.exec_driver_sql(
                    "SELECT * FROM webauthn_challenges "
                    "WHERE purpose=? AND challenge_sha256=? AND consumed_at IS NULL "
                    "AND issued_at<=? AND expires_at>?",
                    (purpose, challenge_sha256, now_text, now_text),
                ).fetchone()
            )
        )
        if row is None:
            raise PermissionError("webauthn_challenge_not_open")
        return _webauthn_challenge_from_row(row)

    async def consume_by_challenge_hash_in_uow(
        self,
        purpose: WebAuthnChallengePurpose,
        challenge_sha256: bytes,
        *,
        now: datetime,
    ) -> WebAuthnChallengeRecord:
        purpose = cast(
            WebAuthnChallengePurpose,
            _literal(purpose, _WEBAUTHN_PURPOSES, "webauthn purpose is invalid"),
        )
        challenge_sha256 = _digest_bytes(challenge_sha256, "webauthn challenge hash")
        now = _require_datetime(now, "webauthn challenge observation")
        now_text = utc_storage(now)

        def consume(tx: UnitOfWorkProtocol) -> WebAuthnChallengeRecord:
            row = _row_dict(
                tx.exec_driver_sql(
                    "UPDATE webauthn_challenges SET consumed_at=? "
                    "WHERE purpose=? AND challenge_sha256=? AND consumed_at IS NULL "
                    "AND issued_at<=? AND expires_at>? "
                    "RETURNING *",
                    (now_text, purpose, challenge_sha256, now_text, now_text),
                ).fetchone()
            )
            if row is not None:
                return _webauthn_challenge_from_row(row)
            existing = _row_dict(
                tx.exec_driver_sql(
                    "SELECT consumed_at,expires_at FROM webauthn_challenges "
                    "WHERE purpose=? AND challenge_sha256=?",
                    (purpose, challenge_sha256),
                ).fetchone()
            )
            if existing is None:
                raise PermissionError("webauthn_challenge_unknown")
            if existing.get("consumed_at") is not None:
                raise PermissionError("webauthn_challenge_consumed")
            raise PermissionError("webauthn_challenge_expired")

        return await self._uow.run_sync(consume)


class SqlWebAuthnCredentialRepository:
    def __init__(self, uow: AsyncUnitOfWorkProtocol) -> None:
        self._uow = uow

    async def insert_in_uow(
        self,
        record: WebAuthnCredentialRecord,
    ) -> WebAuthnCredentialRecord:
        if type(record) is not WebAuthnCredentialRecord:
            raise TypeError("webauthn credential record must be exact")
        _digest_bytes(record.credential_id_sha256, "webauthn credential hash")
        return await self._uow.run_sync(lambda tx: _insert_webauthn_credential(tx, record))

    async def find_active_by_credential_id_hash_in_uow(
        self,
        credential_id_sha256: bytes,
        *,
        now: datetime,
    ) -> WebAuthnCredentialRecord:
        credential_id_sha256 = _digest_bytes(credential_id_sha256, "webauthn credential hash")
        now = _require_datetime(now, "webauthn credential observation")
        now_text = utc_storage(now)
        row = await self._uow.run_sync(
            lambda tx: _row_dict(
                tx.exec_driver_sql(
                    "SELECT * FROM webauthn_credentials "
                    "WHERE credential_id_sha256=? AND revoked_at IS NULL AND created_at<=?",
                    (credential_id_sha256, now_text),
                ).fetchone()
            )
        )
        if row is None:
            raise PermissionError("webauthn_credential_not_active")
        return _webauthn_credential_from_row(row)

    async def list_active_for_subject_in_uow(
        self,
        household_id: UUID,
        subject_id: UUID,
        *,
        now: datetime,
    ) -> tuple[WebAuthnCredentialRecord, ...]:
        _require_uuid(household_id, "webauthn household id")
        _require_uuid(subject_id, "webauthn subject id")
        now = _require_datetime(now, "webauthn credential observation")
        now_text = utc_storage(now)

        def query(tx: UnitOfWorkProtocol) -> tuple[WebAuthnCredentialRecord, ...]:
            rows = tx.exec_driver_sql(
                "SELECT * FROM webauthn_credentials "
                "WHERE household_id=? AND subject_id=? AND revoked_at IS NULL "
                "AND created_at<=? ORDER BY created_at,id",
                (str(household_id), str(subject_id), now_text),
            ).fetchall()
            return tuple(_webauthn_credential_from_row(_row_dict(row) or {}) for row in rows)

        return await self._uow.run_sync(query)

    async def active_count_for_subject_in_uow(
        self,
        household_id: UUID,
        subject_id: UUID,
        *,
        now: datetime,
    ) -> int:
        _require_uuid(household_id, "webauthn household id")
        _require_uuid(subject_id, "webauthn subject id")
        now = _require_datetime(now, "webauthn credential observation")
        now_text = utc_storage(now)
        count = await self._uow.run_sync(
            lambda tx: tx.exec_driver_sql(
                "SELECT count(*) FROM webauthn_credentials "
                "WHERE household_id=? AND subject_id=? AND revoked_at IS NULL "
                "AND created_at<=?",
                (str(household_id), str(subject_id), now_text),
            ).scalar_one()
        )
        if type(count) is not int:
            raise RuntimeError("webauthn credential count is invalid")
        return count

    async def update_sign_count_in_uow(
        self,
        credential_id: UUID,
        *,
        current_sign_count: int,
        new_sign_count: int,
        now: datetime,
    ) -> WebAuthnCredentialRecord:
        _require_uuid(credential_id, "webauthn credential id")
        if (
            type(current_sign_count) is not int
            or type(new_sign_count) is not int
            or current_sign_count < 0
            or new_sign_count < 0
        ):
            raise ValueError("webauthn sign count must be non-negative")
        now = _require_datetime(now, "webauthn credential observation")
        now_text = utc_storage(now)

        def update(tx: UnitOfWorkProtocol) -> WebAuthnCredentialRecord:
            row = _row_dict(
                tx.exec_driver_sql(
                    "UPDATE webauthn_credentials SET sign_count=?, last_used_at=? "
                    "WHERE id=? AND sign_count=? AND revoked_at IS NULL RETURNING *",
                    (new_sign_count, now_text, str(credential_id), current_sign_count),
                ).fetchone()
            )
            if row is None:
                raise PermissionError("webauthn_sign_count_conflict")
            return _webauthn_credential_from_row(row)

        return await self._uow.run_sync(update)

    async def revoke_in_uow(
        self,
        credential_id: UUID,
        household_id: UUID,
        *,
        revoked_at: datetime,
    ) -> None:
        _require_uuid(credential_id, "webauthn credential id")
        _require_uuid(household_id, "webauthn household id")
        revoked_at = _require_datetime(revoked_at, "webauthn credential revocation")
        revoked_text = utc_storage(revoked_at)
        changed = await self._uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE webauthn_credentials "
                    "SET revoked_at=?,credential_version=credential_version+1 "
                    "WHERE id=? AND household_id=? AND revoked_at IS NULL",
                    (revoked_text, str(credential_id), str(household_id)),
                ).rowcount
            )
        )
        if changed != 1:
            raise PermissionError("webauthn_credential_not_active")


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
        authority_retired_at=retirement_time_from_row(row, "authority_retired_at"),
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


def require_current_admin_session_writer_in_tx(
    tx: UnitOfWorkProtocol,
    *,
    admin_session_id: UUID,
    now: datetime,
) -> tuple[AdminSessionPrincipal, int | None]:
    _require_uuid(admin_session_id, "admin session id")
    now_text = utc_storage(_require_datetime(now, "admin session writer observation"))
    row = _row_dict(
        tx.exec_driver_sql(
            "SELECT s.* FROM admin_sessions AS s "
            "JOIN current_owner_authority AS owner ON owner.household_id=s.household_id "
            "AND owner.subject_id=s.subject_id AND owner.owner_generation=s.owner_generation "
            "JOIN subjects AS subject ON subject.id=s.subject_id "
            "AND subject.household_id=s.household_id AND subject.profile_class='owner' "
            "AND subject.active=1 AND subject.revoked_at IS NULL "
            "AND subject.version=s.profile_version "
            "WHERE s.id=? AND s.revoked_at IS NULL AND owner.changed_at<=? "
            "AND s.authenticated_at<=? AND s.idle_expires_at>? AND s.absolute_expires_at>?",
            (str(admin_session_id), now_text, now_text, now_text, now_text),
        ).fetchone()
    )
    if row is None:
        raise PermissionError("current_owner_authority_required")
    principal = _admin_principal_from_row(row)
    if principal.access_mode == "loopback":
        return principal, None
    origin = tx.exec_driver_sql(
        "SELECT l.origin_generation FROM lan_admin_sessions AS l "
        "JOIN lan_origin_commissioning AS origin "
        "ON origin.singleton_id=1 AND origin.generation=l.origin_generation "
        "AND origin.state='enabled' AND origin.last_verified_at IS NOT NULL "
        "AND origin.committed_at<=? AND origin.last_verified_at>? "
        "AND origin.last_verified_at<=? "
        "WHERE l.admin_session_id=? AND l.revoked_at IS NULL",
        (now_text, _fresh_after(now), now_text, str(admin_session_id)),
    ).scalar_one_or_none()
    if type(origin) is not int or origin < 1:
        raise PermissionError("lan_session_authority_required")
    return principal, origin


def _insert_prepared(
    tx: UnitOfWorkProtocol,
    record: PreparedMutationRecord,
    *,
    now: datetime,
) -> int:
    conflict = tx.exec_driver_sql(
        "SELECT 1 FROM prepared_mutations WHERE id=? OR proposal_id=? "
        "OR (admin_session_id=? AND idempotency_key=?) LIMIT 1",
        (
            str(record.id),
            str(record.proposal_id),
            str(record.admin_session_id),
            str(record.idempotency_key),
        ),
    ).first()
    if conflict is not None:
        return 0  # Preserve the existing exact duplicate/conflict resolution.
    principal, lan_generation = require_current_admin_session_writer_in_tx(
        tx, admin_session_id=record.admin_session_id, now=now
    )
    if (
        principal.owner_generation,
        principal.profile_version,
        principal.session_version,
        principal.access_mode,
        lan_generation,
    ) != (
        record.owner_generation,
        record.profile_version,
        record.session_version,
        record.access_mode,
        record.lan_origin_generation,
    ):
        raise PermissionError("prepared_mutation_authority_mismatch")
    linked = tx.exec_driver_sql(
        "SELECT 1 FROM action_proposals WHERE id=? AND admin_session_id=? "
        "AND session_id=? AND household_id=? AND subject_id=? AND idempotency_key=? "
        "AND origin='admin' AND status='pending' AND authority_retired_at IS NULL",
        (
            str(record.proposal_id),
            str(record.admin_session_id),
            str(record.admin_session_id),
            str(principal.household_id),
            str(principal.subject_id),
            str(record.idempotency_key),
        ),
    ).scalar_one_or_none()
    if linked != 1:
        raise PermissionError("prepared_mutation_proposal_authority_required")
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


def _expire_stale_prepared(
    tx: UnitOfWorkProtocol,
    *,
    now: datetime,
    limit: int,
) -> int:
    now_text = utc_storage(now)
    rows = tx.exec_driver_sql(
        "SELECT pm.id AS prepared_id,pm.admin_session_id AS prepared_admin_session_id,"
        "pm.proposal_id AS prepared_proposal_id,"
        "pm.idempotency_key AS prepared_idempotency_key,pm.state AS prepared_state,"
        "pm.grant_id AS prepared_grant_id,pm.claim_id AS prepared_claim_id,"
        "pm.provider_name AS prepared_provider_name,pm.receipt_id AS prepared_receipt_id,"
        "pm.executed_at AS prepared_executed_at,pm.expires_at AS prepared_expires_at,"
        "pm.wrapped_dek AS prepared_wrapped_dek,"
        "p.id AS proposal_id,p.session_id AS proposal_session_id,"
        "p.admin_session_id AS proposal_admin_session_id,p.origin AS proposal_origin,"
        "p.idempotency_key AS proposal_idempotency_key,p.status AS proposal_status,"
        "p.execution_receipt_id AS proposal_execution_receipt_id,"
        "p.wrapped_dek AS proposal_wrapped_dek,"
        "EXISTS(SELECT 1 FROM action_execution_claims AS claim "
        "WHERE claim.proposal_id=p.id) AS has_claim,"
        "EXISTS(SELECT 1 FROM action_receipts AS receipt "
        "WHERE receipt.proposal_id=p.id) AS has_receipt "
        "FROM prepared_mutations AS pm "
        "JOIN action_proposals AS p ON p.id=pm.proposal_id "
        "WHERE pm.expires_at<=? AND pm.state IN ('open','expired') "
        "AND p.origin='admin' "
        "AND NOT (pm.state='expired' AND pm.wrapped_dek=zeroblob(48) "
        "AND p.status='expired' AND p.wrapped_dek=zeroblob(48)) "
        "ORDER BY pm.expires_at,pm.id LIMIT ?",
        (now_text, limit),
    ).fetchall()
    candidates: list[dict[str, object]] = []
    try:
        for raw in rows:
            row = _row_dict(raw)
            if row is None:
                raise ValueError(_PREPARED_EXPIRY_FAILURE)
            prepared_id = _row_uuid(row, "prepared_id")
            prepared_admin_session_id = _row_uuid(row, "prepared_admin_session_id")
            prepared_proposal_id = _row_uuid(row, "prepared_proposal_id")
            prepared_idempotency_key = _row_uuid(row, "prepared_idempotency_key")
            prepared_state = _literal(
                row.get("prepared_state"),
                frozenset({"open", "expired"}),
                _PREPARED_EXPIRY_FAILURE,
            )
            prepared_expires_at = _time(row, "prepared_expires_at")
            prepared_wrapped_dek = _blob(
                row,
                "prepared_wrapped_dek",
                minimum=_WRAPPED_DEK_BYTES,
                maximum=_WRAPPED_DEK_BYTES,
            )
            proposal_id = _row_uuid(row, "proposal_id")
            proposal_session_id = _row_uuid(row, "proposal_session_id")
            proposal_admin_session_id = _row_uuid(row, "proposal_admin_session_id")
            proposal_idempotency_key = _row_uuid(row, "proposal_idempotency_key")
            proposal_status = _literal(
                row.get("proposal_status"),
                frozenset({"pending", "expired"}),
                _PREPARED_EXPIRY_FAILURE,
            )
            proposal_wrapped_dek = _blob(
                row,
                "proposal_wrapped_dek",
                minimum=_WRAPPED_DEK_BYTES,
                maximum=_WRAPPED_DEK_BYTES,
            )
            if (
                prepared_expires_at > now
                or any(
                    row.get(column) is not None
                    for column in (
                        "prepared_grant_id",
                        "prepared_claim_id",
                        "prepared_provider_name",
                        "prepared_receipt_id",
                        "prepared_executed_at",
                        "proposal_execution_receipt_id",
                    )
                )
                or row.get("proposal_origin") != "admin"
                or proposal_id != prepared_proposal_id
                or proposal_session_id != prepared_admin_session_id
                or proposal_admin_session_id != prepared_admin_session_id
                or proposal_idempotency_key != prepared_idempotency_key
                or row.get("has_claim") != 0
                or row.get("has_receipt") != 0
            ):
                raise ValueError(_PREPARED_EXPIRY_FAILURE)
            candidates.append(
                {
                    "prepared_id": prepared_id,
                    "admin_session_id": prepared_admin_session_id,
                    "proposal_id": prepared_proposal_id,
                    "idempotency_key": prepared_idempotency_key,
                    "prepared_state": prepared_state,
                    "expires_at": prepared_expires_at,
                    "prepared_wrapped_dek": prepared_wrapped_dek,
                    "proposal_status": proposal_status,
                    "proposal_wrapped_dek": proposal_wrapped_dek,
                }
            )
    except (TypeError, ValueError):
        raise RuntimeError(_PREPARED_EXPIRY_FAILURE) from None

    for candidate in candidates:
        prepared_changed = tx.exec_driver_sql(
            "UPDATE prepared_mutations SET wrapped_dek=?,state='expired' "
            "WHERE id=? AND admin_session_id=? AND proposal_id=? AND idempotency_key=? "
            "AND expires_at=? AND state=? AND wrapped_dek=? "
            "AND grant_id IS NULL AND claim_id IS NULL AND provider_name IS NULL "
            "AND receipt_id IS NULL AND executed_at IS NULL",
            (
                _TOMBSTONED_DEK,
                str(candidate["prepared_id"]),
                str(candidate["admin_session_id"]),
                str(candidate["proposal_id"]),
                str(candidate["idempotency_key"]),
                utc_storage(cast(datetime, candidate["expires_at"])),
                candidate["prepared_state"],
                candidate["prepared_wrapped_dek"],
            ),
        ).rowcount
        if prepared_changed != 1:
            raise RuntimeError(_PREPARED_EXPIRY_FAILURE)
        proposal_changed = tx.exec_driver_sql(
            "UPDATE action_proposals SET wrapped_dek=?,status='expired' "
            "WHERE id=? AND origin='admin' AND session_id=? AND admin_session_id=? "
            "AND idempotency_key=? AND status=? AND execution_receipt_id IS NULL "
            "AND wrapped_dek=? "
            "AND NOT EXISTS(SELECT 1 FROM action_execution_claims AS claim "
            "WHERE claim.proposal_id=action_proposals.id) "
            "AND NOT EXISTS(SELECT 1 FROM action_receipts AS receipt "
            "WHERE receipt.proposal_id=action_proposals.id)",
            (
                _TOMBSTONED_DEK,
                str(candidate["proposal_id"]),
                str(candidate["admin_session_id"]),
                str(candidate["admin_session_id"]),
                str(candidate["idempotency_key"]),
                candidate["proposal_status"],
                candidate["proposal_wrapped_dek"],
            ),
        ).rowcount
        if proposal_changed != 1:
            raise RuntimeError(_PREPARED_EXPIRY_FAILURE)
    return len(candidates)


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
    if record.authority_retired_at is not None:
        raise PermissionError("owner_authority_retired")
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

    async def expire_stale_in_uow(self, *, now: datetime, limit: int) -> int:
        if type(now) is not datetime or now.tzinfo is None or now.utcoffset() != timedelta(0):
            raise TypeError("prepared expiry time must be an exact UTC datetime")
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("prepared expiry limit must be an exact integer from 1 to 1000")
        return await self._uow.run_sync(lambda tx: _expire_stale_prepared(tx, now=now, limit=limit))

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
        changed = await self._uow.run_sync(lambda tx: _insert_prepared(tx, record, now=now))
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
                    "AND receipt_id IS NULL AND executed_at IS NULL "
                    "AND authority_retired_at IS NULL",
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
                    "AND executed_at IS NULL "
                    "AND (state='external_pending' OR authority_retired_at IS NULL)",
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
