from __future__ import annotations

import hashlib
import re
import unicodedata
from uuid import UUID

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from tuntun_core.services.auth.persistence import EncryptedPreparedMutationDisplay

from .crypto import EncryptedRecord, RecordCipher, RecordContext

_MAX_DISPLAY_CHARACTERS = 256
_MAX_DISPLAY_BYTES = 1024
_NONCE_BYTES = 12
_SOURCE_KEY_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{7,127}$", re.ASCII)
_HKDF_SALT = b"TunTun/prepared-mutation-display/key-split/v1"
_FAILURE = "prepared_mutation_display_invalid"


def _derive_aead_root(source_root: bytes) -> bytes:
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=_HKDF_SALT,
        info=b"TunTun/prepared-mutation-display-aead",
    ).derive(source_root)


def _derived_key_id(source_key_id: str) -> str:
    fingerprint = hashlib.sha256(source_key_id.encode("ascii")).hexdigest()
    return f"prepared-mutation-display-aead-v1:{fingerprint}"


def _validated_display_bytes(display_text: str) -> bytes:
    if type(display_text) is not str:
        raise TypeError("prepared mutation display must be an exact string")
    if not display_text or len(display_text) > _MAX_DISPLAY_CHARACTERS:
        raise ValueError("prepared mutation display character length is invalid")
    if any(unicodedata.category(character) == "Cc" for character in display_text):
        raise ValueError("prepared mutation display contains control characters")
    try:
        encoded = display_text.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise ValueError("prepared mutation display contains invalid Unicode") from exc
    if len(encoded) > _MAX_DISPLAY_BYTES:
        raise ValueError("prepared mutation display byte length is invalid")
    return encoded


class PreparedMutationDisplayCipher:
    """Purpose-separated encryption for owner-visible prepared-mutation text."""

    __slots__ = ("_cipher", "_household_id", "_root_key_id")

    def __init__(
        self,
        source_root: bytes,
        *,
        source_key_id: str,
        household_id: UUID,
    ) -> None:
        if type(source_root) is not bytes or len(source_root) != 32:
            raise ValueError("prepared mutation display source root must be exact 32 bytes")
        if type(source_key_id) is not str or _SOURCE_KEY_ID.fullmatch(source_key_id) is None:
            raise ValueError("prepared mutation display source key id is invalid")
        if type(household_id) is not UUID:
            raise TypeError("prepared mutation display household id must be an exact UUID")
        self._household_id = household_id
        self._root_key_id = _derived_key_id(source_key_id)
        self._cipher = RecordCipher(_derive_aead_root(source_root), self._root_key_id)

    def seal(
        self,
        display_text: str,
        *,
        prepared_mutation_id: UUID,
        proposal_id: UUID,
        admin_session_id: UUID,
    ) -> EncryptedPreparedMutationDisplay:
        plaintext = _validated_display_bytes(display_text)
        context = self._context(
            prepared_mutation_id=prepared_mutation_id,
            proposal_id=proposal_id,
            admin_session_id=admin_session_id,
        )
        record = self._cipher.encrypt(plaintext, context)
        return EncryptedPreparedMutationDisplay(
            ciphertext=record.ciphertext,
            nonce=record.nonce + record.wrap_nonce,
            wrapped_dek=record.wrapped_dek,
            root_key_id=record.root_key_id,
        )

    def open(
        self,
        envelope: EncryptedPreparedMutationDisplay,
        *,
        prepared_mutation_id: UUID,
        proposal_id: UUID,
        admin_session_id: UUID,
    ) -> str:
        try:
            if type(envelope) is not EncryptedPreparedMutationDisplay:
                raise TypeError("encrypted prepared mutation display must be exact")
            self._validate_envelope(envelope)
            context = self._context(
                prepared_mutation_id=prepared_mutation_id,
                proposal_id=proposal_id,
                admin_session_id=admin_session_id,
            )
            record = EncryptedRecord(
                ciphertext=envelope.ciphertext,
                nonce=envelope.nonce[:_NONCE_BYTES],
                wrap_nonce=envelope.nonce[_NONCE_BYTES:],
                wrapped_dek=envelope.wrapped_dek,
                root_key_id=envelope.root_key_id,
            )
            plaintext = self._cipher.decrypt(record, context)
            display_text = plaintext.decode("utf-8", errors="strict")
            if _validated_display_bytes(display_text) != plaintext:
                raise ValueError("prepared mutation display encoding is invalid")
            return display_text
        except (InvalidTag, TypeError, ValueError) as exc:
            raise PermissionError(_FAILURE) from exc

    def _validate_envelope(self, envelope: EncryptedPreparedMutationDisplay) -> None:
        if type(envelope.ciphertext) is not bytes:
            raise TypeError("prepared mutation display ciphertext must be exact bytes")
        if not 17 <= len(envelope.ciphertext) <= _MAX_DISPLAY_BYTES + 16:
            raise ValueError("prepared mutation display ciphertext length is invalid")
        if type(envelope.nonce) is not bytes or len(envelope.nonce) != 2 * _NONCE_BYTES:
            raise ValueError("prepared mutation display nonce is invalid")
        if type(envelope.wrapped_dek) is not bytes or len(envelope.wrapped_dek) != 48:
            raise ValueError("prepared mutation display wrapped DEK is invalid")
        if type(envelope.root_key_id) is not str or envelope.root_key_id != self._root_key_id:
            raise ValueError("prepared mutation display root key id is invalid")

    def _context(
        self,
        *,
        prepared_mutation_id: UUID,
        proposal_id: UUID,
        admin_session_id: UUID,
    ) -> RecordContext:
        if (
            type(prepared_mutation_id) is not UUID
            or type(proposal_id) is not UUID
            or type(admin_session_id) is not UUID
        ):
            raise TypeError(
                "prepared mutation display context identifiers must be exact UUID values"
            )
        return RecordContext(
            household_id=self._household_id,
            table="prepared_mutations",
            row_id=prepared_mutation_id,
            purpose="prepared-mutation-display",
            schema_version="1.0",
            proposal_id=proposal_id,
            admin_session_id=admin_session_id,
        )
