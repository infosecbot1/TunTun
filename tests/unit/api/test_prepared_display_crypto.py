from __future__ import annotations

from dataclasses import replace
from typing import Any, cast
from uuid import UUID

import pytest
from pydantic import ValidationError
from tuntun_core.adapters.sqlcipher.crypto import RecordContext
from tuntun_core.adapters.sqlcipher.prepared_display_crypto import PreparedMutationDisplayCipher

HOUSEHOLD_ID = UUID(int=1)
PREPARED_MUTATION_ID = UUID(int=2)
PROPOSAL_ID = UUID(int=3)
ADMIN_SESSION_ID = UUID(int=4)
SOURCE_ROOT = bytes(range(32))
SOURCE_KEY_ID = "prepared-display-source-v1"
FOUR_BYTE_CHARACTER = chr(0x1F642)


def _cipher(
    *,
    root: bytes = SOURCE_ROOT,
    source_key_id: str = SOURCE_KEY_ID,
    household_id: UUID = HOUSEHOLD_ID,
) -> PreparedMutationDisplayCipher:
    return PreparedMutationDisplayCipher(
        root,
        source_key_id=source_key_id,
        household_id=household_id,
    )


def _seal(cipher: PreparedMutationDisplayCipher, text: str = "Turn on the kitchen lights"):
    return cipher.seal(
        text,
        prepared_mutation_id=PREPARED_MUTATION_ID,
        proposal_id=PROPOSAL_ID,
        admin_session_id=ADMIN_SESSION_ID,
    )


def _open(cipher: PreparedMutationDisplayCipher, envelope, **changes: UUID) -> str:
    context = {
        "prepared_mutation_id": PREPARED_MUTATION_ID,
        "proposal_id": PROPOSAL_ID,
        "admin_session_id": ADMIN_SESSION_ID,
    }
    context.update(changes)
    return cipher.open(envelope, **context)


def _assert_content_free_failure(
    cipher: PreparedMutationDisplayCipher,
    envelope,
    **context: UUID,
) -> None:
    with pytest.raises(PermissionError) as caught:
        _open(cipher, envelope, **context)
    assert caught.value.args == ("prepared_mutation_display_invalid",)


def test_prepared_display_round_trips_across_independent_instances() -> None:
    text = "Turn on café lights " + chr(0x1F4A1)
    envelope = _seal(_cipher(), text)

    assert text.encode() not in envelope.ciphertext
    assert len(envelope.nonce) == 24
    assert len(envelope.wrapped_dek) == 48
    assert _open(_cipher(), envelope) == text


@pytest.mark.parametrize(
    ("cipher", "context"),
    (
        (_cipher(root=bytes(reversed(range(32)))), {}),
        (_cipher(source_key_id="prepared-display-source-v2"), {}),
        (_cipher(household_id=UUID(int=10)), {}),
        (_cipher(), {"prepared_mutation_id": UUID(int=11)}),
        (_cipher(), {"proposal_id": UUID(int=12)}),
        (_cipher(), {"admin_session_id": UUID(int=13)}),
    ),
)
def test_prepared_display_is_bound_to_key_and_every_context_uuid(
    cipher: PreparedMutationDisplayCipher,
    context: dict[str, UUID],
) -> None:
    envelope = _seal(_cipher(), "private display sentinel")

    _assert_content_free_failure(cipher, envelope, **context)


@pytest.mark.parametrize(
    "mutation",
    (
        lambda envelope: replace(
            envelope,
            ciphertext=envelope.ciphertext[:-1] + bytes((envelope.ciphertext[-1] ^ 1,)),
        ),
        lambda envelope: replace(
            envelope,
            nonce=bytes((envelope.nonce[0] ^ 1,)) + envelope.nonce[1:],
        ),
        lambda envelope: replace(
            envelope,
            nonce=envelope.nonce[:12] + bytes((envelope.nonce[12] ^ 1,)) + envelope.nonce[13:],
        ),
        lambda envelope: replace(
            envelope,
            wrapped_dek=envelope.wrapped_dek[:-1] + bytes((envelope.wrapped_dek[-1] ^ 1,)),
        ),
        lambda envelope: replace(envelope, root_key_id=envelope.root_key_id + "x"),
    ),
)
def test_prepared_display_rejects_every_changed_envelope_field(mutation) -> None:
    cipher = _cipher()
    envelope = mutation(_seal(cipher, "private display sentinel"))

    _assert_content_free_failure(cipher, envelope)


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("ciphertext", bytearray(17)),
        ("ciphertext", bytes(16)),
        ("ciphertext", bytes(1041)),
        ("nonce", bytearray(24)),
        ("nonce", bytes(23)),
        ("nonce", bytes(25)),
        ("wrapped_dek", bytearray(48)),
        ("wrapped_dek", bytes(47)),
        ("wrapped_dek", bytes(49)),
        ("root_key_id", type("DerivedStr", (str,), {})("prepared-display-aead-v1")),
        ("root_key_id", ""),
    ),
)
def test_prepared_display_rejects_malformed_envelope_before_decryption(
    field: str,
    value: object,
) -> None:
    cipher = _cipher()
    envelope = replace(_seal(cipher), **{field: value})

    _assert_content_free_failure(cipher, envelope)


@pytest.mark.parametrize(
    "text",
    (
        "",
        "x" * 257,
        FOUR_BYTE_CHARACTER * 255 + "ab",
        "line\nbreak",
        "nul\x00byte",
        "unpaired-high-surrogate-\ud800",
        type("DerivedStr", (str,), {})("display"),
    ),
)
def test_prepared_display_rejects_invalid_or_unbounded_text(text: object) -> None:
    with pytest.raises((TypeError, ValueError), match="prepared mutation display"):
        _seal(_cipher(), cast(Any, text))


def test_prepared_display_accepts_exact_unicode_character_and_byte_caps() -> None:
    cipher = _cipher()
    ascii_envelope = _seal(cipher, "x" * 256)
    unicode_envelope = _seal(cipher, FOUR_BYTE_CHARACTER * 256)

    assert _open(cipher, ascii_envelope) == "x" * 256
    assert _open(cipher, unicode_envelope) == FOUR_BYTE_CHARACTER * 256


def test_prepared_display_encryption_is_randomized() -> None:
    cipher = _cipher()
    first = _seal(cipher)
    second = _seal(cipher)

    assert first.ciphertext != second.ciphertext
    assert first.nonce != second.nonce
    assert first.wrapped_dek != second.wrapped_dek


@pytest.mark.parametrize(
    ("root", "source_key_id", "household_id"),
    (
        (b"short", SOURCE_KEY_ID, HOUSEHOLD_ID),
        (SOURCE_ROOT, "bad key id", HOUSEHOLD_ID),
        (SOURCE_ROOT, SOURCE_KEY_ID, cast(Any, "not-a-uuid")),
    ),
)
def test_prepared_display_rejects_invalid_construction_inputs(
    root: bytes,
    source_key_id: str,
    household_id: UUID,
) -> None:
    with pytest.raises((TypeError, ValueError)):
        PreparedMutationDisplayCipher(
            root,
            source_key_id=source_key_id,
            household_id=household_id,
        )


def test_prepared_display_context_requires_all_dedicated_uuid_fields() -> None:
    base: dict[str, object] = {
        "household_id": HOUSEHOLD_ID,
        "table": "prepared_mutations",
        "row_id": PREPARED_MUTATION_ID,
        "purpose": "prepared-mutation-display",
        "schema_version": "1.0",
        "proposal_id": PROPOSAL_ID,
        "admin_session_id": ADMIN_SESSION_ID,
    }
    for missing in ("proposal_id", "admin_session_id"):
        with pytest.raises(ValidationError, match="table/purpose mismatch"):
            RecordContext.model_validate(base | {missing: None})
    with pytest.raises(ValidationError, match="table/purpose mismatch"):
        RecordContext.model_validate(
            RecordContext(
                household_id=HOUSEHOLD_ID,
                table="biometric_templates",
                row_id=UUID(int=20),
                purpose="voice-template",
                schema_version="1.0",
            ).model_dump()
            | {"proposal_id": PROPOSAL_ID}
        )


def test_record_context_preserves_existing_aad_and_binds_prepared_display_fields() -> None:
    legacy = RecordContext(
        household_id=UUID(int=1),
        table="biometric_templates",
        row_id=UUID(int=2),
        purpose="voice-template",
        schema_version="1.0",
    )
    assert legacy.associated_data("record-data") == (
        b'{"domain":"record-data","household_id":"00000000-0000-0000-0000-000000000001",'
        b'"purpose":"voice-template","row_id":"00000000-0000-0000-0000-000000000002",'
        b'"schema_version":"1.0","table":"biometric_templates"}'
    )

    prepared = RecordContext(
        household_id=HOUSEHOLD_ID,
        table="prepared_mutations",
        row_id=PREPARED_MUTATION_ID,
        purpose="prepared-mutation-display",
        schema_version="1.0",
        proposal_id=PROPOSAL_ID,
        admin_session_id=ADMIN_SESSION_ID,
    )
    assert prepared.associated_data("record-data") == (
        b'{"admin_session_id":"00000000-0000-0000-0000-000000000004",'
        b'"domain":"record-data","household_id":"00000000-0000-0000-0000-000000000001",'
        b'"proposal_id":"00000000-0000-0000-0000-000000000003",'
        b'"purpose":"prepared-mutation-display",'
        b'"row_id":"00000000-0000-0000-0000-000000000002",'
        b'"schema_version":"1.0","table":"prepared_mutations"}'
    )
