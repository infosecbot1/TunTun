from __future__ import annotations

import base64
import binascii
from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import datetime
from typing import cast
from uuid import UUID, uuid4

from tuntun_contracts.base import Commitment
from tuntun_core.services.actions.claims import (
    ActionExecutionClaim,
    ActionExecutionClaimAuthenticator,
    ActionExecutionClaimAuthority,
    ActionExecutionClaimAuthorityPort,
    ActionExecutionClaimState,
    ActionExecutionReceiptAuthority,
    PersistedActionExecutionClaim,
)
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import (
    AsyncUnitOfWorkProtocol,
    UnitOfWorkProtocol,
)

_HMAC_BYTES = 32
_CLAIM_STATES = frozenset(
    {
        "pending",
        "sent",
        "succeeded",
        "ambiguous",
        "cancelled_subject_revoked",
        "settled_subject_revoked",
    }
)


class _FacadeFactory:
    def __init__(self, factory: Callable[[AsyncUnitOfWorkProtocol], object]) -> None:
        self._factory = factory

    def bind(self, uow: object) -> object:
        return self._factory(cast(AsyncUnitOfWorkProtocol, uow))


def action_claim_repository_facades(
    authenticator: ActionExecutionClaimAuthenticator,
    authority: ActionExecutionClaimAuthorityPort,
) -> Mapping[str, _FacadeFactory]:
    if type(authenticator) is not ActionExecutionClaimAuthenticator:
        raise TypeError("action execution claim authenticator must be exact")
    _require_authority_port(authority)
    return {
        "action_execution_claims": _FacadeFactory(
            lambda uow: SqlActionExecutionClaimRepository(uow, authenticator, authority)
        )
    }


def _require_authority_port(
    authority: ActionExecutionClaimAuthorityPort,
) -> ActionExecutionClaimAuthorityPort:
    claim = getattr(authority, "require_claim_authority_in_uow", None)
    receipt = getattr(authority, "require_receipt_authority_in_uow", None)
    if not callable(claim) or not callable(receipt):
        raise TypeError("action execution claim authority port is invalid")
    return authority


def _row_dict(row: object | None) -> dict[str, object] | None:
    if row is None:
        return None
    mapping = getattr(row, "_mapping", None)
    if mapping is None:
        raise ValueError("action execution claim row is invalid")
    return dict(cast(Mapping[str, object], mapping))


def _row_text(row: Mapping[str, object], key: str, *, maximum: int = 128) -> str:
    value = row.get(key)
    if type(value) is not str or not 1 <= len(value) <= maximum:
        raise ValueError("action execution claim row text is invalid")
    return value


def _row_uuid(row: Mapping[str, object], key: str) -> UUID:
    value = _row_text(row, key, maximum=36)
    if len(value) != 36:
        raise ValueError("action execution claim row UUID is invalid")
    try:
        parsed = UUID(value)
    except ValueError:
        raise ValueError("action execution claim row UUID is invalid") from None
    if str(parsed) != value:
        raise ValueError("action execution claim row UUID is invalid")
    return parsed


def _optional_uuid(row: Mapping[str, object], key: str) -> UUID | None:
    return None if row.get(key) is None else _row_uuid(row, key)


def _optional_datetime(row: Mapping[str, object], key: str) -> datetime | None:
    return None if row.get(key) is None else parse_utc_storage(_row_text(row, key, maximum=27))


def _blob(row: Mapping[str, object], key: str) -> bytes:
    value = row.get(key)
    if isinstance(value, bytes):
        result = value
    elif isinstance(value, bytearray):
        result = bytes(value)
    elif isinstance(value, memoryview):
        result = value.tobytes()
    else:
        raise ValueError("action execution claim row HMAC is invalid")
    if len(result) != _HMAC_BYTES:
        raise ValueError("action execution claim row HMAC is invalid")
    return result


def _digest(commitment: Commitment) -> bytes:
    try:
        digest = base64.b64decode(commitment.value_b64, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError("action execution claim commitment is invalid") from None
    if len(digest) != _HMAC_BYTES:
        raise ValueError("action execution claim commitment is invalid")
    return digest


def _claim_from_row(row: Mapping[str, object]) -> PersistedActionExecutionClaim:
    state_value = row.get("state")
    if type(state_value) is not str or state_value not in _CLAIM_STATES:
        raise ValueError("action execution claim row state is invalid")
    state = cast(ActionExecutionClaimState, state_value)
    return PersistedActionExecutionClaim(
        claim=ActionExecutionClaim(
            claim_id=_row_uuid(row, "id"),
            proposal_id=_row_uuid(row, "proposal_id"),
            grant_id=_row_uuid(row, "grant_id"),
            provider_name=_row_text(row, "provider_name", maximum=64),
            state=state,
            receipt_id=_optional_uuid(row, "receipt_id"),
            created_at=parse_utc_storage(_row_text(row, "created_at", maximum=27)),
            sent_at=_optional_datetime(row, "sent_at"),
            finished_at=_optional_datetime(row, "finished_at"),
        ),
        commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id=_row_text(row, "claim_hmac_key_id", maximum=128),
            value_b64=base64.b64encode(_blob(row, "claim_hmac")).decode("ascii"),
        ),
    )


class SqlActionExecutionClaimRepository:
    def __init__(
        self,
        uow: AsyncUnitOfWorkProtocol,
        authenticator: ActionExecutionClaimAuthenticator,
        authority: ActionExecutionClaimAuthorityPort,
    ) -> None:
        self._uow = uow
        self._authenticator = authenticator
        self._authority = _require_authority_port(authority)

    async def lock(self, claim_id: UUID) -> ActionExecutionClaim:
        if type(claim_id) is not UUID:
            raise TypeError("action execution claim id must be an exact UUID")
        row = await self._uow.run_sync(
            lambda tx: _row_dict(
                tx.exec_driver_sql(
                    "SELECT * FROM action_execution_claims WHERE id=?",
                    (str(claim_id),),
                ).fetchone()
            )
        )
        if row is None:
            raise KeyError(claim_id)
        return self._authenticator.require_valid(_claim_from_row(row))

    async def get_by_proposal(self, proposal_id: UUID) -> ActionExecutionClaim | None:
        if type(proposal_id) is not UUID:
            raise TypeError("action execution claim proposal id must be an exact UUID")
        row = await self._uow.run_sync(
            lambda tx: _row_dict(
                tx.exec_driver_sql(
                    "SELECT * FROM action_execution_claims WHERE proposal_id=?",
                    (str(proposal_id),),
                ).fetchone()
            )
        )
        if row is None:
            return None
        return self._authenticator.require_valid(_claim_from_row(row))

    async def claim(
        self,
        *,
        proposal_id: UUID,
        grant_id: UUID,
        provider_name: str,
        now: datetime,
    ) -> tuple[ActionExecutionClaim, bool]:
        try:
            authority = await self._authority.require_claim_authority_in_uow(
                self._uow,
                proposal_id=proposal_id,
                grant_id=grant_id,
                now=now,
            )
        except PermissionError as exc:
            raise PermissionError("action_execution_claim_authority_mismatch") from exc
        if type(authority) is not ActionExecutionClaimAuthority:
            raise PermissionError("action_execution_claim_authority_mismatch")
        candidate = ActionExecutionClaim(
            claim_id=uuid4(),
            proposal_id=authority.proposal_id,
            grant_id=authority.grant_id,
            provider_name=provider_name,
            state="pending",
            receipt_id=None,
            created_at=now,
            sent_at=None,
            finished_at=None,
        )
        persisted = self._authenticator.seal(candidate)
        changed = await self._uow.run_sync(lambda tx: _insert_claim_once(tx, persisted))
        if changed == 1:
            return candidate, True
        if changed != 0:
            raise RuntimeError("action_execution_claim_insert_lost_ownership")
        existing = await self.get_by_proposal(proposal_id)
        if (
            existing is None
            or existing.grant_id != authority.grant_id
            or existing.provider_name != provider_name
        ):
            raise PermissionError("action_execution_claim_conflict")
        return existing, False

    async def mark_sent(self, claim_id: UUID, now: datetime) -> ActionExecutionClaim:
        current = await self.lock(claim_id)
        if current.state == "sent":
            return current
        if current.state != "pending":
            raise PermissionError("action_execution_claim_state_invalid")
        authority = await self._authority.require_claim_authority_in_uow(
            self._uow,
            proposal_id=current.proposal_id,
            grant_id=current.grant_id,
            now=now,
        )
        if (
            type(authority) is not ActionExecutionClaimAuthority
            or authority.proposal_id != current.proposal_id
            or authority.grant_id != current.grant_id
        ):
            raise PermissionError("action_execution_claim_authority_mismatch")
        updated = replace(current, state="sent", sent_at=now)
        await self._replace_exact(current, updated)
        return updated

    async def mark_ambiguous_once(
        self,
        claim_id: UUID,
        now: datetime,
    ) -> tuple[ActionExecutionClaim, bool]:
        current = await self.lock(claim_id)
        if current.state == "ambiguous":
            return current, False
        if current.state != "sent":
            raise PermissionError("action_execution_claim_state_invalid")
        updated = replace(current, state="ambiguous", finished_at=now)
        await self._replace_exact(current, updated)
        return updated, True

    async def mark_succeeded(
        self,
        claim_id: UUID,
        receipt_id: UUID,
        now: datetime,
    ) -> ActionExecutionClaim:
        if type(receipt_id) is not UUID:
            raise TypeError("action execution receipt id must be an exact UUID")
        current = await self.lock(claim_id)
        if current.state == "succeeded":
            if current.receipt_id != receipt_id:
                raise PermissionError("action_execution_claim_conflict")
            return current
        if current.state not in {"sent", "ambiguous"}:
            raise PermissionError("action_execution_claim_state_invalid")
        receipt_authority = await self._authority.require_receipt_authority_in_uow(
            self._uow,
            claim=current,
            receipt_id=receipt_id,
            now=now,
        )
        if type(receipt_authority) is not ActionExecutionReceiptAuthority:
            raise PermissionError("action_execution_claim_receipt_mismatch")
        if (
            receipt_authority.claim_id != claim_id
            or receipt_authority.proposal_id != current.proposal_id
        ):
            raise PermissionError("action_execution_claim_receipt_mismatch")
        updated = replace(
            current,
            state="succeeded",
            receipt_id=receipt_authority.receipt_id,
            finished_at=now,
        )
        await self._replace_exact(current, updated)
        return updated

    async def dispose_subject_revoked(
        self,
        claim_id: UUID,
        now: datetime,
    ) -> ActionExecutionClaim:
        current = await self.lock(claim_id)
        if current.state in {"cancelled_subject_revoked", "settled_subject_revoked"}:
            return current
        if current.state == "pending":
            updated = replace(
                current,
                state="cancelled_subject_revoked",
                finished_at=now,
            )
        elif current.state in {"sent", "ambiguous"}:
            updated = replace(
                current,
                state="settled_subject_revoked",
                finished_at=now,
            )
        else:
            raise PermissionError("action_execution_claim_state_invalid")
        await self._replace_exact(current, updated)
        return updated

    async def _replace_exact(
        self,
        current: ActionExecutionClaim,
        updated: ActionExecutionClaim,
    ) -> None:
        old = self._authenticator.seal(current)
        new = self._authenticator.seal(updated)
        changed = await self._uow.run_sync(lambda tx: _update_claim_exact(tx, old, new))
        if changed != 1:
            raise RuntimeError("action_execution_claim_concurrent_transition")


def _insert_claim_once(
    tx: UnitOfWorkProtocol,
    persisted: PersistedActionExecutionClaim,
) -> int:
    claim = persisted.claim
    return int(
        tx.exec_driver_sql(
            "INSERT INTO action_execution_claims "
            "(id,proposal_id,grant_id,provider_name,state,receipt_id,claim_hmac_key_id,"
            "claim_hmac,created_at,sent_at,finished_at) VALUES (?,?,?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT DO NOTHING",
            (
                str(claim.claim_id),
                str(claim.proposal_id),
                str(claim.grant_id),
                claim.provider_name,
                claim.state,
                None if claim.receipt_id is None else str(claim.receipt_id),
                persisted.commitment.key_id,
                _digest(persisted.commitment),
                utc_storage(claim.created_at),
                None if claim.sent_at is None else utc_storage(claim.sent_at),
                None if claim.finished_at is None else utc_storage(claim.finished_at),
            ),
        ).rowcount
    )


def _update_claim_exact(
    tx: UnitOfWorkProtocol,
    old: PersistedActionExecutionClaim,
    new: PersistedActionExecutionClaim,
) -> int:
    claim = new.claim
    return int(
        tx.exec_driver_sql(
            "UPDATE action_execution_claims SET state=?,receipt_id=?,claim_hmac_key_id=?,"
            "claim_hmac=?,sent_at=?,finished_at=? WHERE id=? AND state=? AND claim_hmac_key_id=? "
            "AND claim_hmac=?",
            (
                claim.state,
                None if claim.receipt_id is None else str(claim.receipt_id),
                new.commitment.key_id,
                _digest(new.commitment),
                None if claim.sent_at is None else utc_storage(claim.sent_at),
                None if claim.finished_at is None else utc_storage(claim.finished_at),
                str(old.claim.claim_id),
                old.claim.state,
                old.commitment.key_id,
                _digest(old.commitment),
            ),
        ).rowcount
    )
