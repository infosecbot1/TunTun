from __future__ import annotations

from uuid import UUID

from tuntun_core.adapters.sqlcipher.crypto import RecordCipher, RecordContext
from tuntun_core.services.identity.face_enrollment import FaceTemplateCiphertext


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
