from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy
from uuid import UUID

import pytest
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.domain.profile import ConsentPurpose
from tuntun_core.services.data_lifecycle.export import (
    _profile_export_document,
    _profile_export_json_bytes,
)

NOW = "2026-09-13T01:05:00.000000Z"
PROFILE_ID = "00000000-0000-0000-0000-000000000101"
HOUSEHOLD_ID = "00000000-0000-0000-0000-000000000201"
ACTOR_ID = "00000000-0000-0000-0000-000000000301"


def _document() -> dict[str, object]:
    return {
        "schema_version": "tuntun.profile-export.v1",
        "exported_at": NOW,
        "profile": {
            "account_state": {
                "active": True,
                "active_session_count": 0,
                "admin_sessions": [],
                "audit_summary": {"available": False, "count": 0},
                "authentication_challenges": [],
                "authority_generation": 4,
                "backup_summary": {"available": False, "count": 0},
                "biometric_templates": [],
                "biometric_template_count": 0,
                "challenge_count": 0,
                "credentials": [],
                "credential_count": 0,
                "enrollment_sessions": [],
                "enrollment_session_count": 0,
                "export_warnings": [
                    {
                        "code": "owner_export_copy_not_revocable",
                        "text": "Owner-exported profile copies cannot be remotely revoked.",
                    }
                ],
                "guardian_generation": 0,
                "lifecycle_summary": {"available": False, "count": 0},
                "next_reenrollment_reminder_at": None,
                "provider_summary": {"available": False, "count": 0},
                "timers": [],
                "timer_count": 0,
            },
            "created_at": NOW,
            "display_label": "Shalini",
            "guardian_id": None,
            "household_id": HOUSEHOLD_ID,
            "profile_class": "owner",
            "profile_id": PROFILE_ID,
            "profile_version": 3,
            "updated_at": NOW,
        },
        "persona": {
            "traits": {
                "context": "technical_security",
                "depth": "detailed",
                "learning_level": "none",
                "tone": "precise",
            }
        },
        "consents": {"active_receipt_count": 0, "receipts": []},
        "memories": {
            "embedding_summary": {"available": False, "count": 0},
            "records": [],
            "proposals": [],
            "redacted_record_count": 0,
            "revision_summary": {"available": False, "count": 0},
        },
    }


def _memory(memory_id: str, value: str) -> dict[str, object]:
    UUID(memory_id)
    return {
        "audience": "subject_private",
        "body": {
            "kind": "preference",
            "category": "voice",
            "key": "detail",
            "value": value,
            "strength_micros": 900_000,
        },
        "body_redaction_reason": None,
        "body_visible": True,
        "kind": "preference",
        "memory_id": memory_id,
        "sensitivity": "personal",
        "valid_until": None,
        "version": 1,
    }


@pytest.mark.parametrize(
    "timestamp",
    (
        "2026-09-13T01:05:00+00:00",
        "2026-09-13 01:05:00.000000Z",
        "2026-02-30T01:05:00.000000Z",
        "2026-09-13T01:05:00.00000Z",
    ),
)
def test_profile_export_rejects_noncanonical_or_invalid_timestamp(timestamp: str) -> None:
    document = _document()
    document["exported_at"] = timestamp

    with pytest.raises(PermissionError, match="profile_export_document_invalid_exported_at"):
        _profile_export_document(document)


@pytest.mark.parametrize(
    ("section", "field", "value", "reason"),
    (
        ("account_state", "credential_count", True, "credential_count"),
        ("profile", "profile_version", True, "profile_version"),
        ("profile", "profile_class", "administrator", "profile_class"),
        ("persona", "tone", "unbounded", "persona_tone"),
    ),
)
def test_profile_export_rejects_type_confusion_and_unknown_literals(
    section: str,
    field: str,
    value: object,
    reason: str,
) -> None:
    document = _document()
    profile = document["profile"]
    assert type(profile) is dict
    if section == "account_state":
        state = profile["account_state"]
        assert type(state) is dict
        state[field] = value
    elif section == "profile":
        profile[field] = value
    else:
        persona = document["persona"]
        assert type(persona) is dict
        traits = persona["traits"]
        assert type(traits) is dict
        traits[field] = value

    with pytest.raises(PermissionError, match=f"profile_export_document_invalid_{reason}"):
        _profile_export_document(document)


def test_profile_export_rejects_mapping_subclass_and_unapproved_field() -> None:
    class HostileMapping(dict[str, object]):
        pass

    with pytest.raises(PermissionError, match="profile_export_document_invalid_document"):
        _profile_export_document(HostileMapping(_document()))

    document = _document()
    profile = document["profile"]
    assert type(profile) is dict
    profile["encrypted_display_label"] = "forbidden"
    with pytest.raises(PermissionError, match="profile_export_document_unapproved_field"):
        _profile_export_document(document)


def test_profile_export_memory_body_visibility_shape_is_total() -> None:
    document = _document()
    memory = _memory("00000000-0000-0000-0000-000000000401", "detailed")
    memory["body_visible"] = False
    memories = document["memories"]
    assert type(memories) is dict
    memories["records"] = [memory]

    with pytest.raises(PermissionError, match="profile_export_document_invalid_memory_body"):
        _profile_export_document(document)

    memory["body"] = None
    memory["body_redaction_reason"] = None
    with pytest.raises(
        PermissionError,
        match="profile_export_document_invalid_memory_body_redaction_reason",
    ):
        _profile_export_document(document)


def test_profile_export_rejects_visible_memory_body_kind_mismatch() -> None:
    document = _document()
    memory = _memory("00000000-0000-0000-0000-000000000401", "detailed")
    memory["body"] = {"kind": "policy", "key": "detail", "value": True}
    memories = document["memories"]
    assert type(memories) is dict
    memories["records"] = [memory]

    with pytest.raises(PermissionError, match="profile_export_document_invalid_memory_body"):
        _profile_export_document(document)


def test_profile_export_rejects_visible_memory_body_unexpected_field() -> None:
    document = _document()
    memory = _memory("00000000-0000-0000-0000-000000000401", "detailed")
    body = memory["body"]
    assert type(body) is dict
    body["unexpected"] = "source-controlled extra field"
    memories = document["memories"]
    assert type(memories) is dict
    memories["records"] = [memory]

    with pytest.raises(PermissionError, match="profile_export_document_invalid_memory_body"):
        _profile_export_document(document)


def test_profile_export_rejects_oversized_or_deep_memory_body() -> None:
    document = _document()
    memory = _memory("00000000-0000-0000-0000-000000000401", "x" * 2_001)
    memories = document["memories"]
    assert type(memories) is dict
    memories["records"] = [memory]

    with pytest.raises(PermissionError, match="profile_export_document_invalid_memory_body"):
        _profile_export_document(document)

    node: dict[str, object] = {"value": "leaf"}
    for _ in range(10):
        node = {"nested": node}
    memory["body"] = node
    with pytest.raises(PermissionError, match="profile_export_document_invalid_memory_body"):
        _profile_export_document(document)


@pytest.mark.parametrize("purpose", tuple(ConsentPurpose))
def test_profile_export_preserves_supported_consent_purposes(purpose: ConsentPurpose) -> None:
    document = _document()
    document["consents"] = {
        "active_receipt_count": 1,
        "receipts": [
            {
                "actor_id": ACTOR_ID,
                "created_at": NOW,
                "disclosure_version": "disclosure-v1",
                "expires_at": None,
                "granted": True,
                "guardian_generation": 1,
                "guardian_id": ACTOR_ID,
                "policy_version": "phase1-v1",
                "purpose": purpose.value,
                "receipt_id": "00000000-0000-0000-0000-000000000501",
            }
        ],
    }
    projected = _profile_export_document(document)
    consents = projected["consents"]
    assert type(consents) is dict
    assert consents["receipts"][0]["purpose"] == purpose.value


def test_profile_export_rejects_receipt_cap_and_duplicate_identity() -> None:
    document = _document()
    consents = document["consents"]
    assert type(consents) is dict
    receipt = {
        "actor_id": ACTOR_ID,
        "created_at": NOW,
        "disclosure_version": "disclosure-v1",
        "expires_at": None,
        "granted": True,
        "guardian_generation": None,
        "guardian_id": None,
        "policy_version": "policy-v1",
        "purpose": "personalization",
        "receipt_id": "00000000-0000-0000-0000-000000000501",
    }
    consents["receipts"] = [deepcopy(receipt) for _ in range(33)]
    with pytest.raises(PermissionError, match="profile_export_document_invalid_consent_receipts"):
        _profile_export_document(document)

    consents["receipts"] = [deepcopy(receipt), deepcopy(receipt)]
    with pytest.raises(PermissionError, match="duplicate_consent_receipt"):
        _profile_export_document(document)


def test_profile_export_rejects_duplicate_identity_in_account_lists() -> None:
    duplicate_id = "00000000-0000-0000-0000-000000000601"
    cases: tuple[tuple[str, str, dict[str, object], str], ...] = (
        (
            "enrollment_sessions",
            "enrollment_id",
            {
                "closed_at": None,
                "created_at": NOW,
                "enrollment_id": duplicate_id,
                "expires_at": NOW,
                "modality": "face",
                "reenrollment_days": 180,
                "state": "capturing",
            },
            "duplicate_enrollment_session",
        ),
        (
            "biometric_templates",
            "template_id",
            {
                "created_at": NOW,
                "expires_at": None,
                "modality": "face",
                "model_version": "face-v1",
                "revoked_at": None,
                "status": "active",
                "template_id": duplicate_id,
            },
            "duplicate_biometric_template",
        ),
        (
            "credentials",
            "credential_id",
            {
                "active": True,
                "authority_generation": 1,
                "capability": "owner_admin",
                "created_at": NOW,
                "credential_id": duplicate_id,
                "factor": "passkey",
                "failed_attempts": 0,
                "last_failed_at": None,
                "revoked_at": None,
                "throttle_until": None,
                "version": 1,
            },
            "duplicate_credential",
        ),
        (
            "authentication_challenges",
            "challenge_id",
            {
                "challenge_id": duplicate_id,
                "credential_id": None,
                "expires_at": NOW,
                "factor": "passkey",
                "issued_at": NOW,
                "requested_assurance": "passkey_verified",
                "state": "open",
                "verified_at": None,
            },
            "duplicate_authentication_challenge",
        ),
        (
            "admin_sessions",
            "admin_session_id",
            {
                "absolute_expires_at": NOW,
                "access_mode": "loopback",
                "admin_session_id": duplicate_id,
                "authenticated_at": NOW,
                "idle_expires_at": NOW,
                "owner_generation": 1,
                "profile_version": 3,
                "revoked_at": None,
                "session_version": 1,
            },
            "duplicate_admin_session",
        ),
        (
            "timers",
            "timer_id",
            {
                "created_at": NOW,
                "due_at": NOW,
                "duration_seconds": 60,
                "state": "scheduled",
                "terminal_at": None,
                "timer_id": duplicate_id,
                "version": 1,
            },
            "duplicate_timer",
        ),
    )
    for list_name, _id_field, item, reason in cases:
        document = _document()
        profile = document["profile"]
        assert type(profile) is dict
        state = profile["account_state"]
        assert type(state) is dict
        state[list_name] = [deepcopy(item), deepcopy(item)]

        with pytest.raises(PermissionError, match=reason):
            _profile_export_document(document)


@pytest.mark.parametrize(
    ("mutate", "reason"),
    (
        (
            lambda document: document["profile"].__setitem__(
                "profile_id",
                "AAAAAAAA-AAAA-4AAA-8AAA-AAAAAAAAAAAA",
            ),
            "profile_id",
        ),
        (
            lambda document: document["profile"].__setitem__(
                "guardian_id",
                "BBBBBBBB-BBBB-4BBB-8BBB-BBBBBBBBBBBB",
            ),
            "guardian_id",
        ),
    ),
)
def test_profile_export_rejects_noncanonical_uuid_text(
    mutate: Callable[[dict[str, object]], None],
    reason: str,
) -> None:
    document = _document()
    mutate(document)

    with pytest.raises(PermissionError, match=f"profile_export_document_invalid_{reason}"):
        _profile_export_document(document)


def test_profile_export_normalizes_nfc_text_before_canonical_bytes() -> None:
    precomposed = _document()
    decomposed = _document()
    profile = precomposed["profile"]
    assert type(profile) is dict
    profile["display_label"] = "Cafe\u00e9"
    decomposed_profile = decomposed["profile"]
    assert type(decomposed_profile) is dict
    decomposed_profile["display_label"] = "Cafee\u0301"

    normalized = _profile_export_document(decomposed)

    assert normalized["profile"]["display_label"] == "Cafe\u00e9"  # type: ignore[index]
    assert _profile_export_json_bytes(decomposed) == _profile_export_json_bytes(precomposed)
    assert _profile_export_json_bytes(decomposed) == canonical_mapping_bytes(normalized)


def test_profile_export_rejects_memory_body_key_normalization_collision() -> None:
    document = _document()
    memory = _memory("00000000-0000-0000-0000-000000000401", "detailed")
    memory["body"] = {"\u00e9": "first", "e\u0301": "second"}
    memories = document["memories"]
    assert type(memories) is dict
    memories["records"] = [memory]

    with pytest.raises(PermissionError, match="profile_export_document_invalid_memory_body"):
        _profile_export_document(document)


def test_profile_export_canonical_bytes_ignore_input_sequence_order() -> None:
    first = _document()
    memories = first["memories"]
    assert type(memories) is dict
    memories["records"] = [
        _memory("00000000-0000-0000-0000-000000000402", "second"),
        _memory("00000000-0000-0000-0000-000000000401", "first"),
    ]
    second = deepcopy(first)
    second_memories = second["memories"]
    assert type(second_memories) is dict
    records = second_memories["records"]
    assert type(records) is list
    records.reverse()

    assert _profile_export_json_bytes(first) == _profile_export_json_bytes(second)
