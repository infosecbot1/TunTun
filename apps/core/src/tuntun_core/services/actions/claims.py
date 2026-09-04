from __future__ import annotations

import hmac
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal, Protocol, TypeVar, cast
from uuid import UUID

from pydantic import ValidationError
from tuntun_contracts.actions import ActionBinding, ActionReceipt
from tuntun_contracts.base import Commitment, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.services.storage_time import parse_utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

from .parameter_binding import ActionBindingVerifier
from .proposals import ActionProposalUnitOfWork, StagedActionProposal
from .receipts import ActionReceiptValidator

ActionExecutionClaimState = Literal[
    "pending",
    "sent",
    "succeeded",
    "ambiguous",
    "cancelled_subject_revoked",
    "settled_subject_revoked",
]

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
_PROVIDER_NAME = re.compile(r"^[a-z][a-z0-9_.-]{0,63}$", re.ASCII)
_ACTION_CLAIM_PURPOSE = "action.execution-claim.v1"
_ASSURANCE_RANK = {
    AssuranceLevel.GUEST: 0,
    AssuranceLevel.IDENTIFIED: 1,
    AssuranceLevel.CONFIRMED: 2,
    AssuranceLevel.PIN_VERIFIED: 3,
    AssuranceLevel.PASSKEY_VERIFIED: 4,
    AssuranceLevel.RECOVERY_VERIFIED: 5,
}
_ResultT = TypeVar("_ResultT")


def _is_utc(value: object) -> bool:
    return (
        type(value) is datetime and value.tzinfo is not None and value.utcoffset() == timedelta(0)
    )


@dataclass(frozen=True, slots=True)
class ActionExecutionClaim:
    claim_id: UUID
    proposal_id: UUID
    grant_id: UUID
    provider_name: str
    state: ActionExecutionClaimState
    receipt_id: UUID | None
    created_at: datetime
    sent_at: datetime | None
    finished_at: datetime | None

    def __post_init__(self) -> None:
        if any(
            type(value) is not UUID for value in (self.claim_id, self.proposal_id, self.grant_id)
        ):
            raise TypeError("action execution claim identifiers must be exact UUID values")
        if self.receipt_id is not None and type(self.receipt_id) is not UUID:
            raise TypeError("action execution claim receipt id must be an exact UUID")
        if (
            type(self.provider_name) is not str
            or _PROVIDER_NAME.fullmatch(self.provider_name) is None
        ):
            raise ValueError("action execution claim provider name is invalid")
        if self.state not in _CLAIM_STATES:
            raise ValueError("action execution claim state is invalid")
        if (
            not _is_utc(self.created_at)
            or (self.sent_at is not None and not _is_utc(self.sent_at))
            or (self.finished_at is not None and not _is_utc(self.finished_at))
        ):
            raise ValueError("action execution claim timestamps are invalid")
        if self.sent_at is not None and self.sent_at < self.created_at:
            raise ValueError("action execution claim timestamps are invalid")
        last_started = self.sent_at or self.created_at
        if self.finished_at is not None and self.finished_at < last_started:
            raise ValueError("action execution claim timestamps are invalid")
        expected_shape = {
            "pending": (False, False, False),
            "sent": (True, False, False),
            "succeeded": (True, True, True),
            "ambiguous": (True, True, False),
            "cancelled_subject_revoked": (False, True, False),
            "settled_subject_revoked": (True, True, False),
        }[self.state]
        actual_shape = (
            self.sent_at is not None,
            self.finished_at is not None,
            self.receipt_id is not None,
        )
        if actual_shape != expected_shape:
            raise ValueError("action execution claim state projection is invalid")


@dataclass(frozen=True, slots=True)
class PersistedActionExecutionClaim:
    claim: ActionExecutionClaim
    commitment: Commitment

    def __post_init__(self) -> None:
        if type(self.claim) is not ActionExecutionClaim or type(self.commitment) is not Commitment:
            raise TypeError("persisted action execution claim fields must be exact")


@dataclass(frozen=True, slots=True)
class ActionExecutionClaimAuthority:
    proposal_id: UUID
    grant_id: UUID
    consumed_at: datetime

    def __post_init__(self) -> None:
        if type(self.proposal_id) is not UUID or type(self.grant_id) is not UUID:
            raise TypeError(
                "action execution claim authority identifiers must be exact UUID values"
            )
        if not _is_utc(self.consumed_at):
            raise ValueError("action execution claim authority timestamp is invalid")


@dataclass(frozen=True, slots=True)
class ActionExecutionReceiptAuthority:
    claim_id: UUID
    proposal_id: UUID
    receipt_id: UUID
    occurred_at: datetime

    def __post_init__(self) -> None:
        if any(
            type(value) is not UUID for value in (self.claim_id, self.proposal_id, self.receipt_id)
        ):
            raise TypeError(
                "action execution receipt authority identifiers must be exact UUID values"
            )
        if not _is_utc(self.occurred_at):
            raise ValueError("action execution receipt authority timestamp is invalid")


class ActionExecutionClaimAuthorityPort(Protocol):
    async def require_claim_authority_in_uow(
        self,
        uow: object,
        *,
        proposal_id: UUID,
        grant_id: UUID,
        now: datetime,
    ) -> ActionExecutionClaimAuthority: ...

    async def require_receipt_authority_in_uow(
        self,
        uow: object,
        *,
        claim: ActionExecutionClaim,
        receipt_id: UUID,
        now: datetime,
    ) -> ActionExecutionReceiptAuthority: ...


class _ActionProposalAuthorityPort(Protocol):
    async def reload_validated_in_uow(
        self,
        uow: ActionProposalUnitOfWork,
        proposal_id: UUID,
    ) -> StagedActionProposal: ...

    async def require_pending_current_in_uow(
        self,
        uow: ActionProposalUnitOfWork,
        proposal_id: UUID,
        binding: ActionBinding,
    ) -> StagedActionProposal: ...


class _AuthenticationAuthorityPort(Protocol):
    async def require_consumed_context_in_uow(
        self,
        uow: IdentityUnitOfWork,
        grant_id: UUID,
        binding: object,
    ) -> AuthContext: ...


class _ActionReceiptRepositoryPort(Protocol):
    async def get_by_proposal(self, proposal_id: UUID) -> ActionReceipt: ...


class _ActionReceiptAuthorityUnitOfWork(Protocol):
    action_receipts: _ActionReceiptRepositoryPort


class _RunSyncUnitOfWork(Protocol):
    async def run_sync(self, func: Callable[[UnitOfWorkProtocol], _ResultT]) -> _ResultT: ...


class ActionExecutionClaimAuthorityService:
    def __init__(
        self,
        *,
        proposals: _ActionProposalAuthorityPort,
        authentication: _AuthenticationAuthorityPort,
        binding_verifier: ActionBindingVerifier,
        receipt_validator: ActionReceiptValidator,
    ) -> None:
        if type(binding_verifier) is not ActionBindingVerifier:
            raise TypeError("action execution binding verifier must be exact")
        if type(receipt_validator) is not ActionReceiptValidator:
            raise TypeError("action execution receipt validator must be exact")
        self._proposals = proposals
        self._authentication = authentication
        self._bindings = binding_verifier
        self._receipts = receipt_validator

    async def require_claim_authority_in_uow(
        self,
        uow: object,
        *,
        proposal_id: UUID,
        grant_id: UUID,
        now: datetime,
    ) -> ActionExecutionClaimAuthority:
        try:
            if type(proposal_id) is not UUID or type(grant_id) is not UUID or not _is_utc(now):
                raise PermissionError("action_execution_claim_authority_mismatch")
            proposal_uow = cast(ActionProposalUnitOfWork, uow)
            loaded = await self._proposals.reload_validated_in_uow(proposal_uow, proposal_id)
            proposal = await self._proposals.require_pending_current_in_uow(
                proposal_uow,
                proposal_id,
                loaded.validated.binding,
            )
            auth = await self._authentication.require_consumed_context_in_uow(
                cast(IdentityUnitOfWork, uow),
                grant_id,
                proposal.validated.binding,
            )
            revalidated_auth = AuthContext.model_validate(
                {field: getattr(auth, field) for field in AuthContext.model_fields}
            )
            if revalidated_auth != auth:
                raise PermissionError("action_execution_claim_authority_mismatch")
            if auth.grant_id != grant_id:
                raise PermissionError("action_execution_claim_authority_mismatch")
            self._bindings.require_exact(proposal.validated.binding, auth.binding)
            await _require_consumed_grant_temporal_boundary(uow, grant_id, auth.consumed_at)
            if proposal.expires_at <= now or auth.consumed_at > now:
                raise PermissionError("action_execution_claim_authority_mismatch")
            required = AssuranceLevel(proposal.validated.required_assurance)
            if _ASSURANCE_RANK[auth.assurance] < _ASSURANCE_RANK[required]:
                raise PermissionError("action_execution_claim_authority_mismatch")
            return ActionExecutionClaimAuthority(
                proposal_id=proposal.proposal_id,
                grant_id=grant_id,
                consumed_at=auth.consumed_at,
            )
        except (AttributeError, KeyError, TypeError, ValueError, ValidationError) as exc:
            raise PermissionError("action_execution_claim_authority_mismatch") from exc

    async def require_receipt_authority_in_uow(
        self,
        uow: object,
        *,
        claim: ActionExecutionClaim,
        receipt_id: UUID,
        now: datetime,
    ) -> ActionExecutionReceiptAuthority:
        if type(claim) is not ActionExecutionClaim:
            raise PermissionError("action_execution_claim_receipt_mismatch")
        if type(receipt_id) is not UUID or not _is_utc(now):
            raise PermissionError("action_execution_claim_receipt_mismatch")
        try:
            proposal = await self._proposals.reload_validated_in_uow(
                cast(ActionProposalUnitOfWork, uow),
                claim.proposal_id,
            )
            receipts_uow = _require_receipt_uow(uow)
            receipt = await receipts_uow.action_receipts.get_by_proposal(claim.proposal_id)
            exact = self._receipts.require_exact(
                receipt,
                proposal_id=proposal.proposal_id,
                household_id=proposal.validated.binding.household_id,
                action_name=proposal.validated.binding.action_name,
                resource_scope=proposal.validated.resource_scope,
                resource_id=proposal.validated.binding.resource_id,
                idempotency_key=proposal.validated.binding.idempotency_key,
            )
            if (
                claim.proposal_id != proposal.proposal_id
                or exact.receipt_id != receipt_id
                or exact.occurred_at < (claim.sent_at or claim.created_at)
                or exact.occurred_at > now
            ):
                raise PermissionError("action_execution_claim_receipt_mismatch")
            return ActionExecutionReceiptAuthority(
                claim_id=claim.claim_id,
                proposal_id=proposal.proposal_id,
                receipt_id=exact.receipt_id,
                occurred_at=exact.occurred_at,
            )
        except KeyError as exc:
            raise PermissionError("action_execution_claim_receipt_mismatch") from exc
        except (AttributeError, TypeError, ValueError, ValidationError) as exc:
            raise PermissionError("action_execution_claim_receipt_mismatch") from exc


def _require_receipt_uow(uow: object) -> _ActionReceiptAuthorityUnitOfWork:
    receipts = getattr(uow, "action_receipts", None)
    if receipts is None:
        raise PermissionError("action_execution_claim_receipt_mismatch")
    return cast(_ActionReceiptAuthorityUnitOfWork, uow)


async def _require_consumed_grant_temporal_boundary(
    uow: object,
    grant_id: UUID,
    consumed_at: datetime,
) -> None:
    runner = getattr(uow, "run_sync", None)
    if not callable(runner):
        raise PermissionError("action_execution_claim_authority_mismatch")
    try:
        is_valid = await cast(_RunSyncUnitOfWork, uow).run_sync(
            lambda tx: _consumed_grant_temporal_boundary_matches(tx, grant_id, consumed_at)
        )
    except (AttributeError, TypeError, ValueError) as exc:
        raise PermissionError("action_execution_claim_authority_mismatch") from exc
    if not is_valid:
        raise PermissionError("action_execution_claim_authority_mismatch")


def _consumed_grant_temporal_boundary_matches(
    tx: UnitOfWorkProtocol,
    grant_id: UUID,
    consumed_at: datetime,
) -> bool:
    row = tx.exec_driver_sql(
        "SELECT expires_at,consumed_at FROM authentication_grants WHERE id=?",
        (str(grant_id),),
    ).fetchone()
    mapping = getattr(row, "_mapping", None)
    if mapping is None:
        return False
    values = cast(Mapping[str, object], mapping)
    stored_consumed = values.get("consumed_at")
    if stored_consumed is None:
        return False
    stored_consumed_at = parse_utc_storage(_authority_row_text(values, "consumed_at", maximum=27))
    expires_at = parse_utc_storage(_authority_row_text(values, "expires_at", maximum=27))
    return stored_consumed_at == consumed_at and stored_consumed_at < expires_at


def _authority_row_text(row: Mapping[str, object], key: str, *, maximum: int) -> str:
    value = row.get(key)
    if type(value) is not str or not 1 <= len(value) <= maximum:
        raise ValueError("action execution claim authority row text is invalid")
    return value


class ActionExecutionClaimAuthenticator:
    def __init__(self, root: bytes, *, key_id: str) -> None:
        commit_private(root, key_id, _ACTION_CLAIM_PURPOSE, b"validation")
        self._root = root
        self._key_id = key_id

    def seal(self, claim: ActionExecutionClaim) -> PersistedActionExecutionClaim:
        if type(claim) is not ActionExecutionClaim:
            raise PermissionError("action_execution_claim_authentication_failed")
        # Rebuilding catches dataclasses.replace/object-construction bypasses if
        # a future implementation ever circumvents the frozen constructor.
        try:
            exact = ActionExecutionClaim(
                claim_id=claim.claim_id,
                proposal_id=claim.proposal_id,
                grant_id=claim.grant_id,
                provider_name=claim.provider_name,
                state=claim.state,
                receipt_id=claim.receipt_id,
                created_at=claim.created_at,
                sent_at=claim.sent_at,
                finished_at=claim.finished_at,
            )
        except (TypeError, ValueError) as exc:
            raise PermissionError("action_execution_claim_authentication_failed") from exc
        return PersistedActionExecutionClaim(exact, self._commitment(exact))

    def require_valid(
        self,
        persisted: PersistedActionExecutionClaim,
    ) -> ActionExecutionClaim:
        if type(persisted) is not PersistedActionExecutionClaim:
            raise PermissionError("action_execution_claim_authentication_failed")
        resealed = self.seal(persisted.claim)
        actual = persisted.commitment
        expected = resealed.commitment
        ordinary = (
            type(actual) is Commitment
            and actual.algorithm == expected.algorithm
            and actual.key_id == expected.key_id
        )
        try:
            digest_matches = hmac.compare_digest(
                actual.value_b64.encode("ascii"),
                expected.value_b64.encode("ascii"),
            )
        except (AttributeError, UnicodeEncodeError):
            digest_matches = False
        if not ordinary or not digest_matches:
            raise PermissionError("action_execution_claim_authentication_failed")
        return resealed.claim

    def _commitment(self, claim: ActionExecutionClaim) -> Commitment:
        return commit_private(
            self._root,
            self._key_id,
            _ACTION_CLAIM_PURPOSE,
            canonical_mapping_bytes(
                {
                    "claim_id": claim.claim_id,
                    "created_at": claim.created_at,
                    "finished_at": claim.finished_at,
                    "grant_id": claim.grant_id,
                    "proposal_id": claim.proposal_id,
                    "provider_name": claim.provider_name,
                    "receipt_id": claim.receipt_id,
                    "sent_at": claim.sent_at,
                    "state": claim.state,
                }
            ),
        )
