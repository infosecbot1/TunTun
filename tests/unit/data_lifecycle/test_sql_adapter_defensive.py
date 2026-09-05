from __future__ import annotations

import hashlib
from dataclasses import dataclass
from enum import Enum
from typing import Any, cast
from uuid import UUID

import pytest
from tuntun_core.adapters.sqlcipher.data_lifecycle import (
    _action_result_from_row,
    _int_field,
    _json_dumps,
    _json_object,
    _json_ready,
    _optional_int_value,
    _optional_uuid_text,
    _optional_uuid_value,
    _post_deletion_backup_id,
    _profile_deletion_job_id,
    _profile_deletion_tombstone_id,
    _profile_from_deletion_scope,
    _receipt_from_action_result_row,
    _row_to_dict,
    _state_field,
    _terminal_field,
    _text_field,
    _timer_cancel_idempotency_key,
    _token_sha256,
    _uuid_field,
)

PROFILE_ID = UUID("00000000-0000-0000-0000-000000000101")
IDEMPOTENCY_KEY = UUID("00000000-0000-0000-0000-000000000102")


@dataclass(frozen=True)
class _MappedRow:
    _mapping: dict[str, object]


class _Value(Enum):
    READY = "ready"


class _Dumpable:
    def model_dump(self, *, mode: str) -> dict[str, object]:
        assert mode == "json"
        return {"profile_id": PROFILE_ID, "state": _Value.READY}


def test_row_normalization_preserves_exact_mapping_and_absence() -> None:
    assert _row_to_dict(None) is None
    source: dict[str, object] = {"profile_id": str(PROFILE_ID), "state": "open"}
    normalized = _row_to_dict(_MappedRow(source))
    assert normalized == source
    assert normalized is not source


@pytest.mark.parametrize("bad", (None, True, 1, b"uuid", "short", "x" * 36))
def test_uuid_field_rejects_noncanonical_storage_values(bad: object) -> None:
    with pytest.raises(ValueError, match="row corrupt"):
        _uuid_field(bad, "row corrupt")


def test_uuid_and_optional_storage_fields_are_exact() -> None:
    encoded = str(PROFILE_ID)
    assert _uuid_field(encoded, "row corrupt") == PROFILE_ID
    assert _optional_uuid_text(None) is None
    assert _optional_uuid_text(encoded) == encoded
    assert _optional_uuid_value(None, "row corrupt") is None
    assert _optional_uuid_value(encoded, "row corrupt") == PROFILE_ID
    assert _optional_int_value(None, "row corrupt") is None
    assert _optional_int_value(7, "row corrupt") == 7


@pytest.mark.parametrize("bad", (True, False, 1.0, "1"))
def test_integer_storage_fields_reject_bool_and_coercion(bad: object) -> None:
    with pytest.raises(ValueError, match="row corrupt"):
        _int_field(bad, "row corrupt")
    with pytest.raises(ValueError, match="row corrupt"):
        _optional_int_value(bad, "row corrupt")


def test_required_integer_rejects_none_while_optional_integer_accepts_it() -> None:
    with pytest.raises(ValueError, match="row corrupt"):
        _int_field(None, "row corrupt")
    assert _optional_int_value(None, "row corrupt") is None


@pytest.mark.parametrize(
    "bad",
    (None, True, 1, "", "profile", "profile:", "subject:" + str(PROFILE_ID)),
)
def test_profile_deletion_scope_rejects_malformed_or_wrong_namespace(bad: object) -> None:
    with pytest.raises(ValueError, match="profile deletion job scope corrupt"):
        _profile_from_deletion_scope(bad)


def test_profile_deletion_identifiers_are_deterministic_and_domain_separated() -> None:
    assert _profile_from_deletion_scope(f"profile:{PROFILE_ID}") == PROFILE_ID
    identifiers = {
        _profile_deletion_job_id(PROFILE_ID, IDEMPOTENCY_KEY),
        _profile_deletion_tombstone_id(PROFILE_ID, IDEMPOTENCY_KEY),
        _timer_cancel_idempotency_key(PROFILE_ID, IDEMPOTENCY_KEY),
    }
    assert len(identifiers) == 3
    job_id = _profile_deletion_job_id(PROFILE_ID, IDEMPOTENCY_KEY)
    assert _post_deletion_backup_id(job_id, PROFILE_ID) not in identifiers
    assert _profile_deletion_job_id(PROFILE_ID, IDEMPOTENCY_KEY) == job_id


def test_deletion_state_parser_accepts_only_closed_domain() -> None:
    for state in ("open", "backup_reconciliation_pending", "complete"):
        assert _state_field(state) == state
    for bad_state in (None, True, "failed", "COMPLETE"):
        with pytest.raises(ValueError, match="profile deletion job state corrupt"):
            _state_field(bad_state)


@pytest.mark.parametrize("bad", (None, True, b"x" * 32, "x" * 31, "x" * 129))
def test_action_result_token_hash_rejects_wrong_type_and_bounds(bad: object) -> None:
    with pytest.raises(PermissionError, match="action_result_token_invalid"):
        _token_sha256(cast(Any, bad))


def test_action_result_token_hash_is_exact_sha256() -> None:
    token = "t" * 32
    assert _token_sha256(token) == hashlib.sha256(token.encode("utf-8")).hexdigest()


def test_json_ready_normalizes_supported_values_without_stringifying_types() -> None:
    value = {
        "none": None,
        "text": "ok",
        "integer": 2,
        "decimal": 1.5,
        "flag": True,
        "uuid": PROFILE_ID,
        "enum": _Value.READY,
        "tuple": (PROFILE_ID, _Value.READY),
        "list": [False, 3],
        "model": _Dumpable(),
    }
    ready = _json_ready(value)
    assert ready == {
        "none": None,
        "text": "ok",
        "integer": 2,
        "decimal": 1.5,
        "flag": True,
        "uuid": str(PROFILE_ID),
        "enum": "ready",
        "tuple": [str(PROFILE_ID), "ready"],
        "list": [False, 3],
        "model": {"profile_id": str(PROFILE_ID), "state": "ready"},
    }


def test_json_ready_rejects_nontext_keys_and_unsupported_values() -> None:
    with pytest.raises(TypeError, match="object keys must be text"):
        _json_ready({1: "not text"})
    with pytest.raises(TypeError, match="must be JSON compatible"):
        _json_ready({"unsupported"})


def test_json_dump_is_deterministic_compact_and_unicode_preserving() -> None:
    assert _json_dumps({"z": "हिन्दी", "a": (2, 1)}) == '{"a":[2,1],"z":"हिन्दी"}'


@pytest.mark.parametrize("bad", (None, True, b"{}", "{", "[]", '"text"'))
def test_json_object_rejects_wrong_type_syntax_and_nonobject_roots(bad: object) -> None:
    with pytest.raises(ValueError, match="document row corrupt"):
        _json_object(bad, "document row corrupt")


def test_json_object_returns_detached_mapping() -> None:
    assert _json_object('{"a":1,"nested":{"ok":true}}', "corrupt") == {
        "a": 1,
        "nested": {"ok": True},
    }


@pytest.mark.parametrize("bad", (None, True, 1, "", "abcde"))
def test_text_field_rejects_wrong_type_empty_and_over_limit(bad: object) -> None:
    with pytest.raises(ValueError, match="row corrupt"):
        _text_field(bad, "row corrupt", maximum=4)


def test_terminal_field_accepts_only_terminal_result_states() -> None:
    assert _terminal_field("consumed") == "consumed_at"
    assert _terminal_field("cancelled") == "cancelled_at"
    assert _terminal_field("expired") == "expired_at"
    for state in ("available", "unknown", ""):
        with pytest.raises(ValueError, match="terminal state invalid"):
            _terminal_field(state)


@pytest.mark.parametrize(
    "row",
    (
        {},
        {"receipt_json": None},
        {"receipt_json": "{}"},
        {"receipt_json": "not-json"},
    ),
)
def test_action_result_receipt_row_rejects_missing_or_invalid_contract(
    row: dict[str, object],
) -> None:
    with pytest.raises((KeyError, ValueError)):
        _receipt_from_action_result_row(row)


def test_action_result_row_rejects_corrupt_document_before_other_fields() -> None:
    with pytest.raises(ValueError, match="action result document row corrupt"):
        _action_result_from_row({"document_json": "[]"})


def test_helpers_do_not_accept_mapping_subclasses_as_scalar_json_values() -> None:
    class _HostileMapping(dict[str, Any]):
        pass

    assert _json_ready(_HostileMapping(ok=True)) == {"ok": True}
