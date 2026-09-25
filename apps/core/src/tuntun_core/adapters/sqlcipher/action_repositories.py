from __future__ import annotations

import base64
import binascii
import hmac
import json
from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Literal, cast
from uuid import UUID

from tuntun_contracts.actions import ActionBinding, ActionReceipt
from tuntun_contracts.base import Commitment, canonical_bytes
from tuntun_core.adapters.sqlcipher.owner_auth_repositories import (
    require_current_admin_session_writer_in_tx,
)
from tuntun_core.services.actions.proposals import (
    ActionIdempotencyScope,
    EncryptedActionProposal,
    PersistedActionProposal,
)
from tuntun_core.services.actions.provenance import (
    ActionProvenanceAttestation,
)
from tuntun_core.services.actions.receipts import (
    ActionReceiptAuthenticator,
    PersistedActionReceipt,
)
from tuntun_core.services.auth.persistence import retirement_time_from_row
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import (
    AsyncUnitOfWorkProtocol,
    UnitOfWorkProtocol,
)

_HMAC_BYTES = 32
_NONCE_ENVELOPE_BYTES = 24
_WRAPPED_DEK_BYTES = 48
_MAX_CIPHERTEXT_BYTES = 131_088
_MAX_PACKED_ACTION_ROW_BYTES = 1_000_000


class _FacadeFactory:
    def __init__(self, factory: Callable[[AsyncUnitOfWorkProtocol], object]) -> None:
        self._factory = factory

    def bind(self, uow: object) -> object:
        return self._factory(cast(AsyncUnitOfWorkProtocol, uow))


def action_repository_facades() -> Mapping[str, _FacadeFactory]:
    return {
        "action_proposals": _FacadeFactory(SqlActionProposalRepository),
    }


class SqlEnrollmentActionOwnershipBoundary:
    async def require_unstaged_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        binding: ActionBinding,
    ) -> None:
        if type(binding) is not ActionBinding or type(binding.proposal_id) is not UUID:
            raise TypeError("exact enrollment action binding required")

        def action_owned(tx: UnitOfWorkProtocol) -> bool:
            installed = tx.exec_driver_sql(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='action_proposals'"
            ).first()
            if installed is None:
                raise PermissionError("action_ownership_store_unavailable")
            return (
                tx.exec_driver_sql(
                    "SELECT 1 FROM action_proposals WHERE id=?",
                    (str(binding.proposal_id),),
                ).first()
                is not None
            )

        if await uow.run_sync(action_owned):
            raise PermissionError("staged_action_requires_action_coordinator")


def action_receipt_repository_facades(
    authenticator: ActionReceiptAuthenticator,
) -> Mapping[str, _FacadeFactory]:
    if type(authenticator) is not ActionReceiptAuthenticator:
        raise TypeError("action receipt authenticator must be exact")
    return {
        "action_receipts": _FacadeFactory(
            lambda uow: SqlActionReceiptRepository(uow, authenticator)
        ),
    }


def _row_dict(row: object | None) -> dict[str, object] | None:
    if row is None:
        return None
    mapping = getattr(row, "_mapping", None)
    if mapping is None:
        raise ValueError("action proposal row is invalid")
    return dict(cast(Mapping[str, object], mapping))


def _row_text(row: Mapping[str, object], key: str, *, maximum: int = 256) -> str:
    value = row.get(key)
    if type(value) is not str or not 1 <= len(value) <= maximum:
        raise ValueError("action proposal row text is invalid")
    return value


def _row_uuid(row: Mapping[str, object], key: str) -> UUID:
    value = _row_text(row, key, maximum=36)
    if len(value) != 36:
        raise ValueError("action proposal row UUID is invalid")
    try:
        parsed = UUID(value)
    except ValueError:
        raise ValueError("action proposal row UUID is invalid") from None
    if str(parsed) != value:
        raise ValueError("action proposal row UUID is invalid")
    return parsed


def _optional_uuid(row: Mapping[str, object], key: str) -> UUID | None:
    return None if row.get(key) is None else _row_uuid(row, key)


def _row_int(row: Mapping[str, object], key: str) -> int:
    value = row.get(key)
    if type(value) is not int:
        raise ValueError("action proposal row integer is invalid")
    return value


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
        raise ValueError("action proposal row blob is invalid")
    if not minimum <= len(result) <= maximum:
        raise ValueError("action proposal row blob is invalid")
    return result


def _commitment(row: Mapping[str, object], prefix: str) -> Commitment:
    digest = _blob(
        row,
        f"{prefix}_hmac",
        minimum=_HMAC_BYTES,
        maximum=_HMAC_BYTES,
    )
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id=_row_text(row, f"{prefix}_key_id", maximum=128),
        value_b64=base64.b64encode(digest).decode("ascii"),
    )


def _digest(commitment: Commitment) -> bytes:
    try:
        value = base64.b64decode(commitment.value_b64, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError("action proposal commitment is invalid") from None
    if len(value) != _HMAC_BYTES:
        raise ValueError("action proposal commitment is invalid")
    return value


def _literal(
    value: object,
    allowed: frozenset[str],
    reason: str,
) -> str:
    if type(value) is not str or value not in allowed:
        raise ValueError(reason)
    return value


def _proposal_from_row(row: Mapping[str, object]) -> PersistedActionProposal:
    household_id = _row_uuid(row, "household_id")
    subject_id = _optional_uuid(row, "subject_id")
    session_id = _row_uuid(row, "session_id")
    turn_id = _row_uuid(row, "turn_id")
    origin = cast(
        Literal["provider", "admin", "local"],
        _literal(
            row.get("origin"),
            frozenset({"provider", "admin", "local"}),
            "action proposal row origin is invalid",
        ),
    )
    parameter_commitment = _commitment(row, "parameter_commitment")
    draft_commitment = _commitment(row, "draft_commitment")
    provenance_commitment = _commitment(row, "provenance_commitment")
    context_subject = subject_id
    provenance = ActionProvenanceAttestation(
        origin=origin,
        source_receipt_id=_row_uuid(row, "provenance_receipt_id"),
        household_id=household_id,
        subject_id=context_subject,
        actor_subject_id=context_subject,
        session_id=session_id,
        turn_id=turn_id,
        commitment=provenance_commitment,
    )
    status = cast(
        Literal["pending", "executed", "expired"],
        _literal(
            row.get("status"),
            frozenset({"pending", "executed", "expired"}),
            "action proposal row status is invalid",
        ),
    )
    assurance = cast(
        Literal[
            "guest",
            "identified",
            "confirmed",
            "pin_verified",
            "passkey_verified",
            "recovery_verified",
        ],
        _literal(
            row.get("required_assurance"),
            frozenset(
                {
                    "guest",
                    "identified",
                    "confirmed",
                    "pin_verified",
                    "passkey_verified",
                    "recovery_verified",
                }
            ),
            "action proposal row assurance is invalid",
        ),
    )
    generation = (
        None
        if row.get("subject_authority_generation") is None
        else _row_int(row, "subject_authority_generation")
    )
    uncertainty = _row_int(row, "uncertainty_micros")
    return PersistedActionProposal(
        proposal_id=_row_uuid(row, "id"),
        household_id=household_id,
        subject_id=subject_id,
        subject_authority_generation=generation,
        session_id=session_id,
        turn_id=turn_id,
        origin=origin,
        schema_version=cast(Literal["1.0"], _row_text(row, "schema_version", maximum=16)),
        action_name=_row_text(row, "action_name", maximum=128),
        resource_type=_row_text(row, "resource_type", maximum=64),
        resource_id=_optional_uuid(row, "resource_id"),
        resource_scope=_row_text(row, "resource_scope", maximum=256),
        encrypted_draft=EncryptedActionProposal(
            ciphertext=_blob(
                row,
                "draft_ciphertext",
                minimum=16,
                maximum=_MAX_CIPHERTEXT_BYTES,
            ),
            nonce=_blob(
                row,
                "draft_nonce",
                minimum=_NONCE_ENVELOPE_BYTES,
                maximum=_NONCE_ENVELOPE_BYTES,
            ),
            wrapped_dek=_blob(
                row,
                "wrapped_dek",
                minimum=_WRAPPED_DEK_BYTES,
                maximum=_WRAPPED_DEK_BYTES,
            ),
            root_key_id=_row_text(row, "root_key_id", maximum=128),
            draft_commitment=draft_commitment,
        ),
        parameter_commitment=parameter_commitment,
        provenance=provenance,
        uncertainty_micros=uncertainty,
        idempotency_key=_row_uuid(row, "idempotency_key"),
        policy_version=_row_text(row, "policy_version", maximum=128),
        required_assurance=assurance,
        status=status,
        execution_receipt_id=_optional_uuid(row, "execution_receipt_id"),
        created_at=parse_utc_storage(_row_text(row, "created_at", maximum=27)),
        expires_at=parse_utc_storage(_row_text(row, "expires_at", maximum=27)),
        authority_retired_at=retirement_time_from_row(row, "authority_retired_at"),
    )


def _pack_action_proposal_values(row: Mapping[str, object]) -> bytes:
    fields: list[list[object]] = []
    for key, value in sorted(row.items()):
        if type(key) is not str:
            raise ValueError("action proposal row key is invalid")
        if value is None:
            encoded: list[object] = [key, "n"]
        elif type(value) is str:
            encoded = [key, "s", value]
        elif type(value) is int:
            encoded = [key, "i", value]
        elif isinstance(value, (bytes, bytearray, memoryview)):
            encoded = [key, "b", base64.b64encode(bytes(value)).decode("ascii")]
        else:
            raise ValueError("action proposal row scalar is invalid")
        fields.append(encoded)
    packed = json.dumps(fields, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    if len(packed) > _MAX_PACKED_ACTION_ROW_BYTES:
        raise ValueError("action proposal row is too large")
    return packed


def _unpack_action_proposal_row(packed: bytes) -> dict[str, object]:
    if type(packed) is not bytes or not 1 <= len(packed) <= _MAX_PACKED_ACTION_ROW_BYTES:
        raise ValueError("packed action proposal row is invalid")
    try:
        fields = json.loads(packed.decode("ascii"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("packed action proposal row is invalid") from error
    if type(fields) is not list:
        raise ValueError("packed action proposal row is invalid")
    result: dict[str, object] = {}
    for field in fields:
        if (
            type(field) is not list
            or len(field) not in {2, 3}
            or type(field[0]) is not str
            or type(field[1]) is not str
            or field[0] in result
        ):
            raise ValueError("packed action proposal row is invalid")
        key, tag = field[0], field[1]
        if tag == "n" and len(field) == 2:
            value: object = None
        elif len(field) == 3 and (
            (tag == "s" and type(field[2]) is str) or (tag == "i" and type(field[2]) is int)
        ):
            value = field[2]
        elif tag == "b" and len(field) == 3 and type(field[2]) is str:
            encoded = field[2]
            try:
                value = base64.b64decode(encoded, validate=True)
            except (ValueError, binascii.Error) as error:
                raise ValueError("packed action proposal row is invalid") from error
            if base64.b64encode(value).decode("ascii") != encoded:
                raise ValueError("packed action proposal row is invalid")
        else:
            raise ValueError("packed action proposal row is invalid")
        result[key] = value
    return result


def _pack_action_proposal_row(
    tx: UnitOfWorkProtocol,
    proposal_id: UUID,
) -> bytes | None:
    row = (
        tx.exec_driver_sql(
            "SELECT * FROM action_proposals WHERE id=?",
            (str(proposal_id),),
        )
        .mappings()
        .first()
    )
    if row is None:
        return None
    values = cast(Mapping[str, object], row)
    for key in ("subject_authority_generation", "uncertainty_micros"):
        if values.get(key) is not None:
            _row_int(values, key)
    return _pack_action_proposal_values(values)


class SqlActionProposalRepository:
    def __init__(self, uow: AsyncUnitOfWorkProtocol) -> None:
        self._uow = uow

    async def find_scope_locked(
        self,
        scope: ActionIdempotencyScope,
    ) -> PersistedActionProposal | None:
        if (
            type(scope) is not tuple
            or len(scope) != 4
            or type(scope[0]) is not UUID
            or type(scope[1]) is not str
            or type(scope[2]) is not str
            or type(scope[3]) is not UUID
        ):
            raise TypeError("action proposal idempotency scope is invalid")
        row = await self._uow.run_sync(
            lambda tx: _row_dict(
                tx.exec_driver_sql(
                    "SELECT * FROM action_proposals WHERE household_id=? "
                    "AND action_name=? AND resource_scope=? AND idempotency_key=?",
                    (str(scope[0]), scope[1], scope[2], str(scope[3])),
                ).fetchone()
            )
        )
        return None if row is None else _proposal_from_row(row)

    async def lock(self, proposal_id: UUID) -> PersistedActionProposal:
        if type(proposal_id) is not UUID:
            raise TypeError("action proposal id must be an exact UUID")
        packed = await self._uow.run_sync(lambda tx: _pack_action_proposal_row(tx, proposal_id))
        if packed is None:
            raise KeyError(proposal_id)
        return _proposal_from_row(_unpack_action_proposal_row(packed))

    async def insert(self, proposal: PersistedActionProposal, *, now: datetime) -> None:
        if type(proposal) is not PersistedActionProposal:
            raise TypeError("persisted action proposal must be exact")
        changed = await self._uow.run_sync(lambda tx: _insert_proposal(tx, proposal, now=now))
        if changed != 1:
            raise RuntimeError("action_proposal_insert_lost_ownership")

    async def mark_executed(
        self,
        proposal_id: UUID,
        receipt_id: UUID,
    ) -> PersistedActionProposal:
        if type(proposal_id) is not UUID or type(receipt_id) is not UUID:
            raise TypeError("action proposal execution identifiers must be exact UUID values")
        current = await self.lock(proposal_id)
        if current.status == "executed":
            if current.execution_receipt_id != receipt_id:
                raise PermissionError("action_proposal_receipt_mismatch")
            return current
        if current.status != "pending":
            raise PermissionError("action_proposal_not_pending")
        receipt_matches = await self._uow.run_sync(
            lambda tx: _receipt_id_matches_proposal(tx, receipt_id, proposal_id)
        )
        if not receipt_matches:
            raise PermissionError("action_proposal_receipt_mismatch")
        changed = await self._uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE action_proposals SET status='executed',execution_receipt_id=? "
                    "WHERE id=? AND status='pending' AND execution_receipt_id IS NULL",
                    (str(receipt_id), str(proposal_id)),
                ).rowcount
            )
        )
        if changed != 1:
            raise RuntimeError("action_proposal_concurrent_transition")
        return await self.lock(proposal_id)


def _insert_proposal(
    tx: UnitOfWorkProtocol,
    proposal: PersistedActionProposal,
    *,
    now: datetime,
) -> int:
    if proposal.origin == "admin":
        principal, _ = require_current_admin_session_writer_in_tx(
            tx, admin_session_id=proposal.session_id, now=now
        )
        if (principal.household_id, principal.subject_id) != (
            proposal.household_id,
            proposal.subject_id,
        ):
            raise PermissionError("admin_session_proposal_mismatch")
    envelope = proposal.encrypted_draft
    provenance = proposal.provenance
    return int(
        tx.exec_driver_sql(
            "INSERT INTO action_proposals "
            "(id,household_id,subject_id,subject_authority_generation,session_id,turn_id,"
            "origin,schema_version,action_name,resource_type,resource_id,resource_scope,"
            "draft_ciphertext,draft_nonce,wrapped_dek,root_key_id,"
            "parameter_commitment_key_id,parameter_commitment_hmac,"
            "draft_commitment_key_id,draft_commitment_hmac,provenance_receipt_id,"
            "provenance_commitment_key_id,provenance_commitment_hmac,uncertainty_micros,"
            "idempotency_key,policy_version,required_assurance,status,execution_receipt_id,"
            "created_at,expires_at,admin_session_id) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,"
            "(SELECT id FROM admin_sessions WHERE ?='admin' "
            "AND id=? AND household_id=? AND subject_id=?))",
            (
                str(proposal.proposal_id),
                str(proposal.household_id),
                None if proposal.subject_id is None else str(proposal.subject_id),
                proposal.subject_authority_generation,
                str(proposal.session_id),
                str(proposal.turn_id),
                proposal.origin,
                proposal.schema_version,
                proposal.action_name,
                proposal.resource_type,
                None if proposal.resource_id is None else str(proposal.resource_id),
                proposal.resource_scope,
                envelope.ciphertext,
                envelope.nonce,
                envelope.wrapped_dek,
                envelope.root_key_id,
                proposal.parameter_commitment.key_id,
                _digest(proposal.parameter_commitment),
                envelope.draft_commitment.key_id,
                _digest(envelope.draft_commitment),
                str(provenance.source_receipt_id),
                provenance.commitment.key_id,
                _digest(provenance.commitment),
                proposal.uncertainty_micros,
                str(proposal.idempotency_key),
                proposal.policy_version,
                proposal.required_assurance,
                proposal.status,
                None
                if proposal.execution_receipt_id is None
                else str(proposal.execution_receipt_id),
                utc_storage(proposal.created_at),
                utc_storage(proposal.expires_at),
                proposal.origin,
                str(proposal.session_id),
                str(proposal.household_id),
                None if proposal.subject_id is None else str(proposal.subject_id),
            ),
        ).rowcount
    )


def _receipt_from_row(row: Mapping[str, object]) -> PersistedActionReceipt:
    receipt = ActionReceipt(
        receipt_id=_row_uuid(row, "id"),
        proposal_id=_row_uuid(row, "proposal_id"),
        household_id=_row_uuid(row, "household_id"),
        action_name=_row_text(row, "action_name", maximum=128),
        resource_scope=_row_text(row, "resource_scope", maximum=256),
        resource_id=_optional_uuid(row, "resource_id"),
        idempotency_key=_row_uuid(row, "idempotency_key"),
        outcome=cast(
            Literal["executed", "denied", "duplicate", "failed"],
            _literal(
                row.get("outcome"),
                frozenset({"executed", "denied", "duplicate", "failed"}),
                "action receipt row outcome is invalid",
            ),
        ),
        reason_code=_row_text(row, "reason_code", maximum=128),
        occurred_at=parse_utc_storage(_row_text(row, "occurred_at", maximum=27)),
    )
    return PersistedActionReceipt(
        receipt=receipt,
        commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id=_row_text(row, "receipt_hmac_key_id", maximum=128),
            value_b64=base64.b64encode(
                _blob(row, "receipt_hmac", minimum=_HMAC_BYTES, maximum=_HMAC_BYTES)
            ).decode("ascii"),
        ),
    )


class SqlActionReceiptRepository:
    def __init__(
        self,
        uow: AsyncUnitOfWorkProtocol,
        authenticator: ActionReceiptAuthenticator,
    ) -> None:
        self._uow = uow
        self._authenticator = authenticator

    async def get_optional_by_proposal(self, proposal_id: UUID) -> ActionReceipt | None:
        if type(proposal_id) is not UUID:
            raise TypeError("action receipt proposal id must be an exact UUID")
        row = await self._uow.run_sync(
            lambda tx: _row_dict(
                tx.exec_driver_sql(
                    "SELECT * FROM action_receipts WHERE proposal_id=?",
                    (str(proposal_id),),
                ).fetchone()
            )
        )
        if row is None:
            return None
        return self._authenticator.require_valid(_receipt_from_row(row))

    async def get_by_proposal(self, proposal_id: UUID) -> ActionReceipt:
        receipt = await self.get_optional_by_proposal(proposal_id)
        if receipt is None:
            raise KeyError(proposal_id)
        return receipt

    async def add_or_get_exact(self, receipt: ActionReceipt) -> tuple[ActionReceipt, bool]:
        persisted = self._authenticator.seal(receipt)
        projection_matches = await self._uow.run_sync(
            lambda tx: _receipt_matches_proposal_projection(tx, persisted.receipt)
        )
        if not projection_matches:
            raise PermissionError("action_receipt_scope_conflict")
        changed = await self._uow.run_sync(lambda tx: _insert_receipt_once(tx, persisted))
        if changed == 1:
            return persisted.receipt, True
        if changed != 0:
            raise RuntimeError("action_receipt_insert_lost_ownership")
        existing_by_proposal = await self.get_optional_by_proposal(receipt.proposal_id)
        existing_by_scope = await self._find_scope(receipt)
        if (
            existing_by_proposal is None
            or existing_by_scope is None
            or existing_by_proposal.receipt_id != existing_by_scope.receipt_id
            or not hmac.compare_digest(
                canonical_bytes(existing_by_proposal),
                canonical_bytes(receipt),
            )
        ):
            raise PermissionError("action_receipt_scope_conflict")
        return existing_by_proposal, False

    async def _find_scope(self, receipt: ActionReceipt) -> ActionReceipt | None:
        row = await self._uow.run_sync(
            lambda tx: _row_dict(
                tx.exec_driver_sql(
                    "SELECT * FROM action_receipts WHERE household_id=? AND action_name=? "
                    "AND resource_scope=? AND idempotency_key=?",
                    (
                        str(receipt.household_id),
                        receipt.action_name,
                        receipt.resource_scope,
                        str(receipt.idempotency_key),
                    ),
                ).fetchone()
            )
        )
        if row is None:
            return None
        return self._authenticator.require_valid(_receipt_from_row(row))


def _receipt_matches_proposal_projection(
    tx: UnitOfWorkProtocol,
    receipt: ActionReceipt,
) -> bool:
    row = _row_dict(
        tx.exec_driver_sql(
            "SELECT household_id,action_name,resource_scope,resource_id,idempotency_key "
            "FROM action_proposals WHERE id=?",
            (str(receipt.proposal_id),),
        ).fetchone()
    )
    if row is None:
        return False
    try:
        stored = (
            _row_uuid(row, "household_id"),
            _row_text(row, "action_name", maximum=128),
            _row_text(row, "resource_scope", maximum=256),
            _optional_uuid(row, "resource_id"),
            _row_uuid(row, "idempotency_key"),
        )
    except (TypeError, ValueError):
        return False
    expected = (
        receipt.household_id,
        receipt.action_name,
        receipt.resource_scope,
        receipt.resource_id,
        receipt.idempotency_key,
    )
    return stored == expected


def _receipt_id_matches_proposal(
    tx: UnitOfWorkProtocol,
    receipt_id: UUID,
    proposal_id: UUID,
) -> bool:
    row = tx.exec_driver_sql(
        "SELECT proposal_id FROM action_receipts WHERE id=?",
        (str(receipt_id),),
    ).fetchone()
    if row is None:
        return False
    mapping = getattr(row, "_mapping", None)
    if mapping is None:
        return False
    try:
        stored = _row_uuid(cast(Mapping[str, object], mapping), "proposal_id")
    except (TypeError, ValueError):
        return False
    return stored == proposal_id


def _insert_receipt_once(
    tx: UnitOfWorkProtocol,
    persisted: PersistedActionReceipt,
) -> int:
    receipt = persisted.receipt
    commitment = persisted.commitment
    return int(
        tx.exec_driver_sql(
            "INSERT INTO action_receipts "
            "(id,proposal_id,household_id,action_name,resource_scope,resource_id,"
            "idempotency_key,outcome,reason_code,receipt_hmac_key_id,receipt_hmac,occurred_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING",
            (
                str(receipt.receipt_id),
                str(receipt.proposal_id),
                str(receipt.household_id),
                receipt.action_name,
                receipt.resource_scope,
                None if receipt.resource_id is None else str(receipt.resource_id),
                str(receipt.idempotency_key),
                receipt.outcome,
                receipt.reason_code,
                commitment.key_id,
                _digest(commitment),
                utc_storage(receipt.occurred_at),
            ),
        ).rowcount
    )
