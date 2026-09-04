from __future__ import annotations

import hashlib
import hmac
from collections import OrderedDict
from threading import Lock
from typing import Literal, cast, get_args
from uuid import UUID

from tuntun_contracts.actions import ActionProposalDraft
from tuntun_contracts.base import (
    Commitment,
    ContractModel,
    canonical_bytes,
    canonical_mapping_bytes,
)
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.memory import ProposalContext
from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt

_PROVENANCE_PURPOSE = "action.proposal.provenance.v1"
_ACTION_DRAFT_TYPES = get_args(get_args(ActionProposalDraft)[0])


class ActionProvenanceAttestation(ContractModel):
    origin: Literal["provider", "admin", "local"]
    source_receipt_id: UUID
    household_id: UUID
    subject_id: UUID | None
    actor_subject_id: UUID | None
    session_id: UUID
    turn_id: UUID
    commitment: Commitment


class _AttachedProvenance:
    __slots__ = ("attestation", "context", "draft", "draft_bytes")

    def __init__(
        self,
        draft: object,
        draft_bytes: bytes,
        context: ProposalContext,
        attestation: ActionProvenanceAttestation,
    ) -> None:
        self.draft = draft
        self.draft_bytes = draft_bytes
        self.context = context
        self.attestation = attestation


class ActionProposalProvenance:
    def __init__(
        self,
        commitment_root: bytes,
        *,
        key_id: str,
        capacity: int = 512,
    ) -> None:
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("action provenance root must be 32 bytes")
        if type(capacity) is not int or not 1 <= capacity <= 4096:
            raise ValueError("action provenance capacity is invalid")
        # Validate key metadata at construction rather than first request.
        commit_private(commitment_root, key_id, _PROVENANCE_PURPOSE, b"validation")
        self._root = commitment_root
        self._key_id = key_id
        self._capacity = capacity
        self._entries: OrderedDict[int, _AttachedProvenance] = OrderedDict()
        self._lock = Lock()

    def attach(
        self,
        draft: object,
        verified_receipt: VerifiedProviderResponseReceipt,
    ) -> ActionProvenanceAttestation:
        if type(verified_receipt) is not VerifiedProviderResponseReceipt:
            raise PermissionError("provider_response_provenance_required")
        receipt = verified_receipt.receipt
        context = ProposalContext(
            household_id=receipt.household_id,
            subject_id=receipt.subject_id,
            actor_subject_id=receipt.subject_id,
            session_id=receipt.session_id,
            turn_id=receipt.turn_id,
        )
        return self._attach_exact(
            draft,
            context,
            source_receipt_id=receipt.receipt_id,
            origin="provider",
        )

    def attach_local(
        self,
        draft: object,
        context: ProposalContext,
        *,
        source_receipt_id: UUID,
        origin: Literal["admin", "local"],
    ) -> ActionProvenanceAttestation:
        if type(context) is not ProposalContext or type(source_receipt_id) is not UUID:
            raise TypeError("exact local action provenance required")
        if origin not in {"admin", "local"}:
            raise ValueError("local action provenance origin is invalid")
        return self._attach_exact(
            draft,
            context,
            source_receipt_id=source_receipt_id,
            origin=origin,
        )

    def _attach_exact(
        self,
        draft: object,
        context: ProposalContext,
        *,
        source_receipt_id: UUID,
        origin: Literal["provider", "admin", "local"],
    ) -> ActionProvenanceAttestation:
        if type(draft) not in _ACTION_DRAFT_TYPES:
            raise TypeError("typed action proposal draft required")
        draft_model = cast(ContractModel, draft)
        draft_bytes = canonical_bytes(draft_model)
        attestation = self._attestation(
            draft_bytes,
            context,
            source_receipt_id=source_receipt_id,
            origin=origin,
        )
        entry = _AttachedProvenance(draft, draft_bytes, context, attestation)
        with self._lock:
            self._entries.pop(id(draft), None)
            self._entries[id(draft)] = entry
            while len(self._entries) > self._capacity:
                self._entries.popitem(last=False)
        return attestation

    def require_exact_draft(
        self,
        draft: object,
        context: ProposalContext,
    ) -> ActionProvenanceAttestation:
        if type(context) is not ProposalContext:
            raise PermissionError("action_proposal_provenance_mismatch")
        with self._lock:
            entry = self._entries.get(id(draft))
        if entry is None or entry.draft is not draft or entry.context != context:
            raise PermissionError("action_proposal_provenance_mismatch")
        try:
            current_bytes = canonical_bytes(cast(ContractModel, draft))
        except (TypeError, ValueError) as exc:
            raise PermissionError("action_proposal_provenance_mismatch") from exc
        if not hmac.compare_digest(entry.draft_bytes, current_bytes):
            raise PermissionError("action_proposal_provenance_mismatch")
        self.require_persisted_attestation(entry.attestation, draft, context)
        return entry.attestation

    def require_persisted_attestation(
        self,
        attestation: ActionProvenanceAttestation,
        draft: object,
        context: ProposalContext,
    ) -> None:
        if (
            type(attestation) is not ActionProvenanceAttestation
            or type(context) is not ProposalContext
            or type(draft) not in _ACTION_DRAFT_TYPES
        ):
            raise PermissionError("action_proposal_provenance_mismatch")
        expected = self._attestation(
            canonical_bytes(cast(ContractModel, draft)),
            context,
            source_receipt_id=attestation.source_receipt_id,
            origin=attestation.origin,
        )
        ordinary = (
            attestation.origin == expected.origin
            and attestation.source_receipt_id == expected.source_receipt_id
            and attestation.household_id == expected.household_id
            and attestation.subject_id == expected.subject_id
            and attestation.actor_subject_id == expected.actor_subject_id
            and attestation.session_id == expected.session_id
            and attestation.turn_id == expected.turn_id
            and attestation.commitment.algorithm == expected.commitment.algorithm
            and attestation.commitment.key_id == expected.commitment.key_id
        )
        if not ordinary or not hmac.compare_digest(
            attestation.commitment.value_b64.encode("ascii"),
            expected.commitment.value_b64.encode("ascii"),
        ):
            raise PermissionError("action_proposal_provenance_mismatch")

    def _attestation(
        self,
        draft_bytes: bytes,
        context: ProposalContext,
        *,
        source_receipt_id: UUID,
        origin: Literal["provider", "admin", "local"],
    ) -> ActionProvenanceAttestation:
        payload = canonical_mapping_bytes(
            {
                "actor_subject_id": context.actor_subject_id,
                "draft_sha256": hashlib.sha256(draft_bytes).hexdigest(),
                "household_id": context.household_id,
                "origin": origin,
                "session_id": context.session_id,
                "source_receipt_id": source_receipt_id,
                "subject_id": context.subject_id,
                "turn_id": context.turn_id,
            }
        )
        return ActionProvenanceAttestation(
            origin=origin,
            source_receipt_id=source_receipt_id,
            household_id=context.household_id,
            subject_id=context.subject_id,
            actor_subject_id=context.actor_subject_id,
            session_id=context.session_id,
            turn_id=context.turn_id,
            commitment=commit_private(
                self._root,
                self._key_id,
                _PROVENANCE_PURPOSE,
                payload,
            ),
        )
