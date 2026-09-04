from __future__ import annotations

import hashlib
import hmac
import re
from dataclasses import dataclass
from uuid import UUID

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from pydantic import ValidationError
from tuntun_contracts.actions import ValidatedActionProposal
from tuntun_contracts.base import (
    Commitment,
    ContractParseError,
    canonical_bytes,
    parse_contract_json,
)
from tuntun_contracts.commitments import commit_private

from .crypto import EncryptedRecord, RecordCipher, RecordContext

_MAX_ACTION_PROPOSAL_BYTES = 131_072
_NONCE_BYTES = 12
_COMBINED_NONCE_BYTES = 2 * _NONCE_BYTES
_WRAPPED_DEK_BYTES = 48
_GCM_TAG_BYTES = 16
_SOURCE_KEY_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{7,127}$", re.ASCII)
_HKDF_SALT = b"TunTun/action-proposal/key-split/v1"
_DRAFT_COMMITMENT_PURPOSE = "action.proposal.frozen-draft.v1"


def _derive(source_root: bytes, label: bytes) -> bytes:
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=_HKDF_SALT,
        info=b"TunTun/" + label,
    ).derive(source_root)


def _derived_key_id(kind: str, source_key_id: str) -> str:
    fingerprint = hashlib.sha256(source_key_id.encode("ascii")).hexdigest()
    return f"action-proposal-{kind}-v1:{fingerprint}"


@dataclass(frozen=True, slots=True)
class EncryptedActionProposal:
    ciphertext: bytes
    nonce: bytes
    wrapped_dek: bytes
    root_key_id: str
    draft_commitment: Commitment

    def __post_init__(self) -> None:
        if type(self.ciphertext) is not bytes or len(self.ciphertext) < _GCM_TAG_BYTES:
            raise ValueError("action proposal ciphertext is invalid")
        if type(self.nonce) is not bytes or len(self.nonce) != _COMBINED_NONCE_BYTES:
            raise ValueError("action proposal nonce envelope is invalid")
        if type(self.wrapped_dek) is not bytes or len(self.wrapped_dek) != _WRAPPED_DEK_BYTES:
            raise ValueError("action proposal wrapped DEK is invalid")
        if type(self.root_key_id) is not str or not self.root_key_id:
            raise ValueError("action proposal root key id is invalid")
        if type(self.draft_commitment) is not Commitment:
            raise TypeError("action proposal draft commitment must be exact")


class ActionProposalCrypto:
    """Purpose-separated AEAD and commitment service for frozen action proposals."""

    def __init__(self, source_root: bytes, *, source_key_id: str) -> None:
        if type(source_root) is not bytes or len(source_root) != 32:
            raise ValueError("action proposal source root must be exact 32 bytes")
        if type(source_key_id) is not str or _SOURCE_KEY_ID.fullmatch(source_key_id) is None:
            raise ValueError("action proposal source key id is invalid")
        self._aead_key_id = _derived_key_id("aead", source_key_id)
        self._commitment_key_id = _derived_key_id("draft", source_key_id)
        self._cipher = RecordCipher(
            _derive(source_root, b"proposal-aead"),
            self._aead_key_id,
        )
        self._commitment_root = _derive(source_root, b"draft-commitment")

    def seal(self, proposal: ValidatedActionProposal) -> EncryptedActionProposal:
        if type(proposal) is not ValidatedActionProposal:
            raise TypeError("validated action proposal must be exact")
        try:
            revalidated = ValidatedActionProposal.model_validate(proposal.model_dump(mode="python"))
        except ValidationError as exc:
            raise ValueError("validated action proposal is invalid") from exc
        if revalidated != proposal:
            raise ValueError("validated action proposal is invalid")
        plaintext = canonical_bytes(proposal)
        if not 1 <= len(plaintext) <= _MAX_ACTION_PROPOSAL_BYTES:
            raise ValueError("action proposal exceeds persistence byte cap")
        commitment = self._commit(plaintext)
        record = self._cipher.encrypt(
            plaintext,
            self._context(
                household_id=proposal.binding.household_id,
                proposal_id=proposal.draft.proposal_id,
            ),
        )
        return EncryptedActionProposal(
            ciphertext=record.ciphertext,
            nonce=record.nonce + record.wrap_nonce,
            wrapped_dek=record.wrapped_dek,
            root_key_id=record.root_key_id,
            draft_commitment=commitment,
        )

    def open(
        self,
        envelope: EncryptedActionProposal,
        *,
        household_id: UUID,
        proposal_id: UUID,
    ) -> ValidatedActionProposal:
        if type(envelope) is not EncryptedActionProposal:
            raise TypeError("encrypted action proposal must be exact")
        if type(household_id) is not UUID or type(proposal_id) is not UUID:
            raise TypeError("action proposal context identifiers must be exact UUID values")
        try:
            record = EncryptedRecord(
                ciphertext=envelope.ciphertext,
                nonce=envelope.nonce[:_NONCE_BYTES],
                wrap_nonce=envelope.nonce[_NONCE_BYTES:],
                wrapped_dek=envelope.wrapped_dek,
                root_key_id=envelope.root_key_id,
            )
            plaintext = self._cipher.decrypt(
                record,
                self._context(household_id=household_id, proposal_id=proposal_id),
            )
            expected = self._commit(plaintext)
            commitment_matches = (
                envelope.draft_commitment.algorithm == expected.algorithm
                and envelope.draft_commitment.key_id == expected.key_id
                and hmac.compare_digest(
                    envelope.draft_commitment.value_b64.encode("ascii"),
                    expected.value_b64.encode("ascii"),
                )
            )
            if not commitment_matches:
                raise PermissionError("action_proposal_envelope_invalid")
            return parse_contract_json(
                ValidatedActionProposal,
                plaintext,
                max_bytes=_MAX_ACTION_PROPOSAL_BYTES,
                require_canonical=True,
            )
        except PermissionError:
            raise
        except (ContractParseError, InvalidTag, TypeError, ValueError) as exc:
            raise PermissionError("action_proposal_envelope_invalid") from exc

    def _commit(self, plaintext: bytes) -> Commitment:
        return commit_private(
            self._commitment_root,
            self._commitment_key_id,
            _DRAFT_COMMITMENT_PURPOSE,
            plaintext,
        )

    @staticmethod
    def _context(*, household_id: UUID, proposal_id: UUID) -> RecordContext:
        return RecordContext(
            household_id=household_id,
            table="action_proposals",
            row_id=proposal_id,
            purpose="action-proposal",
            schema_version="1.0",
        )
