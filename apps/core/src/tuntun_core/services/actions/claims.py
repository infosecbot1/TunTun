from __future__ import annotations

import hmac
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from tuntun_contracts.base import Commitment, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private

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
