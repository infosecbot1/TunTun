from __future__ import annotations

from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from uuid import UUID

from tuntun_core.adapters.sqlcipher.crypto import EncryptedRecord, RecordCipher, RecordContext
from tuntun_core.services.identity.face_enrollment import MAX_TEMPLATE_BYTES, FaceTemplateCiphertext


class SqlCipherFaceTemplateCodec:
    def __init__(self, cipher: RecordCipher) -> None:
        self._cipher = cipher

    def encrypt_face_template(
        self,
        plaintext: bytearray,
        *,
        household_id: UUID,
        template_id: UUID,
    ) -> FaceTemplateCiphertext:
        if type(plaintext) is not bytearray:
            raise TypeError("face_template_bytearray_required")
        record = self._cipher.encrypt(
            bytes(plaintext),
            RecordContext(
                household_id=household_id,
                table="biometric_templates",
                row_id=template_id,
                purpose="face-template",
                schema_version="1.0",
            ),
        )
        return FaceTemplateCiphertext(
            ciphertext=record.ciphertext,
            nonce_envelope=record.nonce + record.wrap_nonce,
            wrapped_dek=record.wrapped_dek,
            root_key_id=record.root_key_id,
        )

    def decrypted_face_template(
        self,
        encrypted: FaceTemplateCiphertext,
        *,
        household_id: UUID,
        template_id: UUID,
    ) -> AbstractContextManager[bytearray]:
        if type(encrypted) is not FaceTemplateCiphertext:
            raise TypeError("encrypted face template must be exact FaceTemplateCiphertext")
        if type(household_id) is not UUID or type(template_id) is not UUID:
            raise TypeError("face template context identifiers must be exact UUID values")
        validated = FaceTemplateCiphertext(
            ciphertext=encrypted.ciphertext,
            nonce_envelope=encrypted.nonce_envelope,
            wrapped_dek=encrypted.wrapped_dek,
            root_key_id=encrypted.root_key_id,
        )
        return self._managed_decryption(validated, household_id, template_id)

    @contextmanager
    def _managed_decryption(
        self,
        encrypted: FaceTemplateCiphertext,
        household_id: UUID,
        template_id: UUID,
    ) -> Iterator[bytearray]:
        plaintext_bytes = self._cipher.decrypt(
            EncryptedRecord(
                ciphertext=encrypted.ciphertext,
                nonce=encrypted.nonce_envelope[:12],
                wrap_nonce=encrypted.nonce_envelope[12:],
                wrapped_dek=encrypted.wrapped_dek,
                root_key_id=encrypted.root_key_id,
            ),
            RecordContext(
                household_id=household_id,
                table="biometric_templates",
                row_id=template_id,
                purpose="face-template",
                schema_version="1.0",
            ),
        )
        if type(plaintext_bytes) is not bytes or not 0 < len(plaintext_bytes) <= MAX_TEMPLATE_BYTES:
            plaintext_bytes = b""
            raise ValueError("face_template_plaintext_invalid")
        managed = bytearray(plaintext_bytes)
        plaintext_bytes = b""
        try:
            yield managed
        finally:
            managed[:] = b"\x00" * len(managed)
