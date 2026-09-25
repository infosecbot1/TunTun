from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from cryptography.exceptions import InvalidTag
from tuntun_core.adapters.identity.face_template_crypto import SqlCipherFaceTemplateCodec
from tuntun_core.adapters.sqlcipher.crypto import EncryptedRecord, RecordCipher, RecordContext
from tuntun_core.adapters.sqlcipher.identity_repositories import SqlBiometricTemplateRepository
from tuntun_core.services.identity.face_enrollment import MAX_TEMPLATE_BYTES, FaceTemplateCiphertext

ROOT_KEY = b"r" * 32
HOUSEHOLD_ID = UUID("11111111-1111-4111-8111-111111111111")
SUBJECT_ID = UUID("22222222-2222-4222-8222-222222222222")
NOW = datetime(2026, 8, 27, 10, 0, tzinfo=UTC)


class ScriptedNonces:
    def __init__(self) -> None:
        self._values = [b"a" * 12, b"b" * 12]

    def __call__(self) -> bytes:
        return self._values.pop(0)


def test_face_template_codec_binds_biometric_record_context_to_template_id() -> None:
    template_id = uuid4()
    cipher = RecordCipher(ROOT_KEY, nonce_source=ScriptedNonces())
    codec = SqlCipherFaceTemplateCodec(cipher)

    encrypted = codec.encrypt_face_template(
        bytearray(b"face-template-secret"),
        household_id=HOUSEHOLD_ID,
        template_id=template_id,
    )
    record = EncryptedRecord(
        ciphertext=encrypted.ciphertext,
        nonce=encrypted.nonce_envelope[:12],
        wrap_nonce=encrypted.nonce_envelope[12:],
        wrapped_dek=encrypted.wrapped_dek,
        root_key_id=encrypted.root_key_id,
    )

    assert (
        cipher.decrypt(
            record,
            RecordContext(
                household_id=HOUSEHOLD_ID,
                table="biometric_templates",
                row_id=template_id,
                purpose="face-template",
                schema_version="1.0",
            ),
        )
        == b"face-template-secret"
    )
    with pytest.raises(InvalidTag):
        cipher.decrypt(
            record,
            RecordContext(
                household_id=HOUSEHOLD_ID,
                table="biometric_templates",
                row_id=uuid4(),
                purpose="face-template",
                schema_version="1.0",
            ),
        )


def test_face_template_codec_manages_plaintext_buffer_lifetime() -> None:
    template_id = uuid4()
    codec = SqlCipherFaceTemplateCodec(RecordCipher(ROOT_KEY))
    plaintext = bytearray(b"face-template-secret")
    encrypted = codec.encrypt_face_template(
        plaintext,
        household_id=HOUSEHOLD_ID,
        template_id=template_id,
    )

    with codec.decrypted_face_template(
        encrypted,
        household_id=HOUSEHOLD_ID,
        template_id=template_id,
    ) as managed:
        assert managed == plaintext
        retained_after_success = managed
    assert retained_after_success == bytearray(len(plaintext))

    with (
        pytest.raises(
            RuntimeError,
            match="synthetic matcher failure",
        ),
        codec.decrypted_face_template(
            encrypted,
            household_id=HOUSEHOLD_ID,
            template_id=template_id,
        ) as managed,
    ):
        retained_after_error = managed
        raise RuntimeError("synthetic matcher failure")
    assert retained_after_error == bytearray(len(plaintext))


def test_face_template_codec_decryption_rejects_wrong_context_and_key() -> None:
    template_id = uuid4()
    codec = SqlCipherFaceTemplateCodec(RecordCipher(ROOT_KEY))
    encrypted = codec.encrypt_face_template(
        bytearray(b"face-template-secret"),
        household_id=HOUSEHOLD_ID,
        template_id=template_id,
    )

    with (
        pytest.raises(InvalidTag),
        codec.decrypted_face_template(
            encrypted,
            household_id=HOUSEHOLD_ID,
            template_id=uuid4(),
        ),
    ):
        raise AssertionError("wrong context must not yield plaintext")
    with (
        pytest.raises(
            ValueError,
            match="record root key id mismatch",
        ),
        SqlCipherFaceTemplateCodec(
            RecordCipher(ROOT_KEY, root_key_id="replacement-root-v1")
        ).decrypted_face_template(
            encrypted,
            household_id=HOUSEHOLD_ID,
            template_id=template_id,
        ),
    ):
        raise AssertionError("unknown root must not yield plaintext")
    with pytest.raises(TypeError, match="exact UUID"):
        codec.decrypted_face_template(
            encrypted,
            household_id=cast(Any, str(HOUSEHOLD_ID)),
            template_id=template_id,
        )


def test_face_template_codec_revalidates_bypassed_envelope_before_decrypt() -> None:
    class DecryptProbe:
        def __init__(self) -> None:
            self.called = False

        def decrypt(self, record: object, context: object) -> bytes:
            del record, context
            self.called = True
            raise AssertionError("invalid envelope reached record cipher")

    probe = DecryptProbe()
    codec = SqlCipherFaceTemplateCodec(cast(Any, probe))
    bypassed = object.__new__(FaceTemplateCiphertext)
    object.__setattr__(bypassed, "ciphertext", b"c" * (MAX_TEMPLATE_BYTES + 17))
    object.__setattr__(bypassed, "nonce_envelope", (b"n" * 12) + (b"w" * 12))
    object.__setattr__(bypassed, "wrapped_dek", b"d" * 48)
    object.__setattr__(bypassed, "root_key_id", "records-v1")

    with pytest.raises(ValueError, match="face_template_ciphertext_invalid"):
        codec.decrypted_face_template(
            bypassed,
            household_id=HOUSEHOLD_ID,
            template_id=uuid4(),
        )
    assert probe.called is False


@pytest.mark.parametrize("plaintext", (b"", b"x" * (MAX_TEMPLATE_BYTES + 1)))
def test_face_template_codec_rejects_plaintext_outside_matcher_bound(plaintext: bytes) -> None:
    class PlaintextCipher:
        def decrypt(self, record: object, context: object) -> bytes:
            del record, context
            return plaintext

    codec = SqlCipherFaceTemplateCodec(cast(Any, PlaintextCipher()))
    encrypted = FaceTemplateCiphertext(
        ciphertext=b"c" * 17,
        nonce_envelope=(b"n" * 12) + (b"w" * 12),
        wrapped_dek=b"d" * 48,
        root_key_id="records-v1",
    )

    with (
        pytest.raises(ValueError, match="face_template_plaintext_invalid"),
        codec.decrypted_face_template(
            encrypted,
            household_id=HOUSEHOLD_ID,
            template_id=uuid4(),
        ),
    ):
        raise AssertionError("out-of-bound plaintext must not be yielded")


@pytest.mark.parametrize(
    "kwargs",
    (
        {"ciphertext": b""},
        {"ciphertext": b"c" * 15},
        {"ciphertext": b"c" * 16},
        {"ciphertext": b"c" * (MAX_TEMPLATE_BYTES + 17)},
        {"nonce_envelope": b"n" * 23},
        {"nonce_envelope": (b"n" * 12) + (b"n" * 12)},
        {"wrapped_dek": b"d" * 47},
        {"root_key_id": ""},
        {"root_key_id": "bad key id"},
        {"root_key_id": "r" * 129},
    ),
)
def test_face_template_ciphertext_rejects_malformed_envelopes(
    kwargs: dict[str, object],
) -> None:
    fields: dict[str, object] = {
        "ciphertext": b"c" * 17,
        "nonce_envelope": (b"n" * 12) + (b"w" * 12),
        "wrapped_dek": b"d" * 48,
        "root_key_id": "records-v1",
    }
    fields.update(kwargs)

    with pytest.raises(ValueError, match="face_template_ciphertext_invalid"):
        FaceTemplateCiphertext(**fields)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_sql_template_repository_revalidates_factory_bypassed_unbounded_dto() -> None:
    class NoPersistenceUow:
        def __init__(self) -> None:
            self.run_sync_called = False

        async def run_sync(self, callback: object) -> object:
            del callback
            self.run_sync_called = True
            raise AssertionError("unbounded face template must fail before persistence")

    uow = NoPersistenceUow()
    repository = SqlBiometricTemplateRepository(cast(Any, uow), cast(Any, object()))
    bypassed = object.__new__(FaceTemplateCiphertext)
    object.__setattr__(bypassed, "ciphertext", b"c" * (MAX_TEMPLATE_BYTES + 17))
    object.__setattr__(bypassed, "nonce_envelope", (b"n" * 12) + (b"w" * 12))
    object.__setattr__(bypassed, "wrapped_dek", b"d" * 48)
    object.__setattr__(bypassed, "root_key_id", "records-v1")

    with pytest.raises(ValueError, match="face_template_ciphertext_invalid"):
        await repository.write_preallocated_face_template(
            template_id=uuid4(),
            enrollment_session_id=uuid4(),
            household_id=HOUSEHOLD_ID,
            subject_id=SUBJECT_ID,
            model_version="face-yunet-sface:synthetic-v1",
            encrypted_template=bypassed,
            consent_receipt_id=uuid4(),
            now=NOW,
        )

    assert uow.run_sync_called is False
