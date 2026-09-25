"""Closed primitive-transfer grammar only; no cryptographic/history verdicts.

Authoring-only preparation: execution waits for the root's dependency freeze.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID

import pytest
from tuntun_core.adapters.sqlcipher.owner_approval_history import (
    ApprovalHistorySnapshot,
    ApprovalSourceRow,
    approval_history_snapshot_from_data,
)

HOUSEHOLD = UUID(int=1)
ACTOR = UUID(int=2)
REQUEST = UUID(int=3)
NOW = datetime(2026, 9, 21, 12, 0, 0, 123456, tzinfo=UTC)
LATER = NOW + timedelta(minutes=5)
INVALID = (TypeError, ValueError)
TABLES = (
    "action",
    "memory",
    "prepared",
    "claim",
    "receipt",
    "grant",
    "enrollment",
    "request_evidence",
    "event_evidence",
)


def _fields(table: str) -> dict[str, object]:
    # These are deliberately NOT signed histories: normalizing does not verify them.
    rows = {
        "action": dict(
            request_id=REQUEST,
            version=1,
            household_id=HOUSEHOLD,
            actor_subject_id=ACTOR,
            actor_authority_generation=1,
            resource_type="memory",
            resource_id=None,
            resource_scope="memory:test",
            session_id=UUID(int=4),
            turn_id=UUID(int=5),
            idempotency_key=UUID(int=6),
            origin="local",
            action="memory.approve",
            required_assurance="passkey_verified",
            policy_version="phase1-v1",
            parameter_commitment_key_id="test-key-v1",
            parameter_commitment_hmac=b"p" * 32,
            created_at=NOW,
            expires_at=LATER,
            status="pending",
            execution_receipt_id=None,
            approval_evidence_format=1,
        ),
        "memory": dict(
            request_id=UUID(int=7),
            version=1,
            household_id=HOUSEHOLD,
            actor_subject_id=ACTOR,
            target_subject_id=ACTOR,
            session_id=UUID(int=4),
            turn_id=UUID(int=5),
            idempotency_key=UUID(int=9),
            operation="create",
            target_memory_id=None,
            expected_memory_version=None,
            sensitivity="personal",
            created_at=NOW,
            expires_at=LATER,
            status="pending",
            decided_at=None,
            decided_by_subject_id=None,
            decision_grant_id=None,
            approval_evidence_format=1,
        ),
        "prepared": dict(
            id=UUID(int=10),
            proposal_id=REQUEST,
            grant_id=None,
            claim_id=None,
            provider_name=None,
            receipt_id=None,
            state="open",
            admin_session_id=UUID(int=11),
            idempotency_key=UUID(int=12),
            created_at=NOW,
            expires_at=LATER,
            executed_at=None,
        ),
        "claim": dict(
            claim_id=UUID(int=12),
            proposal_id=REQUEST,
            grant_id=UUID(int=13),
            provider_name="reachy",
            state="pending",
            receipt_id=None,
            created_at=NOW,
            sent_at=None,
            finished_at=None,
        ),
        "receipt": dict(
            id=UUID(int=14),
            proposal_id=REQUEST,
            household_id=HOUSEHOLD,
            action_name="memory.approve",
            resource_scope="memory:test",
            resource_id=None,
            idempotency_key=UUID(int=6),
            outcome="executed",
            occurred_at=NOW,
        ),
        "grant": dict(
            id=UUID(int=13),
            household_id=HOUSEHOLD,
            subject_id=ACTOR,
            consumed_at=None,
        ),
        "enrollment": dict(
            id=UUID(int=15),
            household_id=HOUSEHOLD,
            subject_id=ACTOR,
            auth_receipt_id=UUID(int=13),
        ),
        "request_evidence": dict(
            namespace="action",
            request_id=REQUEST,
            request_version=1,
            payload=b"{}",
            key_id="test-key-v1",
            mac="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        ),
        "event_evidence": dict(
            namespace="action",
            request_id=REQUEST,
            request_version=1,
            record_kind="decision",
            payload=b"{}",
            key_id="test-key-v1",
            mac="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        ),
    }
    return rows[table]


def _row(table: str, **changes: object) -> tuple[str, tuple[tuple[str, object], ...]]:
    fields = _fields(table)
    fields.update(changes)
    return table, tuple(fields.items())


def _normalize(*rows: object):
    return approval_history_snapshot_from_data((HOUSEHOLD, NOW, rows))


@pytest.mark.parametrize("table", TABLES)
def test_each_closed_row_preserves_exact_typed_metadata(table):
    row = _row(table)
    snapshot = _normalize(row)
    assert type(snapshot) is ApprovalHistorySnapshot
    assert snapshot.household_id == HOUSEHOLD
    assert type(snapshot.household_id) is UUID
    assert snapshot.observed_at == NOW
    assert type(snapshot.observed_at) is datetime
    assert type(snapshot.rows) is tuple
    assert len(snapshot.rows) == 1
    normalized = snapshot.rows[0]
    assert type(normalized) is ApprovalSourceRow
    assert normalized.table == table
    assert type(normalized.fields) is tuple
    assert dict(normalized.fields) == dict(row[1])
    for name, value in normalized.fields:
        assert type(name) is str
        assert type(value) is type(dict(row[1])[name])
    assert not hasattr(snapshot, "__dict__")
    assert not hasattr(normalized, "__dict__")
    with pytest.raises(FrozenInstanceError):
        snapshot.household_id = UUID(int=99)
    with pytest.raises(FrozenInstanceError):
        normalized.table = "grant"


def test_all_nine_tables_can_coexist_without_requiring_verified_history():
    snapshot = _normalize(*(_row(table) for table in TABLES))
    assert len(snapshot.rows) == 9
    assert {row.table for row in snapshot.rows} == set(TABLES)


def test_empty_snapshot_is_a_valid_normalization_input():
    assert _normalize().rows == ()


@pytest.mark.parametrize(
    "table,field",
    (
        ("action", "request_id"),
        ("action", "session_id"),
        ("memory", "actor_subject_id"),
        ("memory", "target_subject_id"),
        ("prepared", "admin_session_id"),
        ("claim", "grant_id"),
        ("receipt", "household_id"),
        ("grant", "subject_id"),
        ("enrollment", "auth_receipt_id"),
        ("request_evidence", "request_id"),
    ),
)
def test_required_identifiers_do_not_become_nullable(table, field):
    with pytest.raises(INVALID):
        _normalize(_row(table, **{field: None}))


@pytest.mark.parametrize("table", ("action", "memory"))
def test_format_zero_normalizes_without_claiming_legacy_verification(table):
    result = _normalize(_row(table, approval_evidence_format=0))
    assert dict(result.rows[0].fields)["approval_evidence_format"] == 0


@pytest.mark.parametrize("operation", ("replace", "delete"))
def test_memory_target_version_is_original_memory_version_not_request_version(operation):
    result = _normalize(
        _row(
            "memory",
            operation=operation,
            target_memory_id=UUID(int=40),
            expected_memory_version=7,
        )
    )
    fields = dict(result.rows[0].fields)
    assert fields["version"] == 1
    assert fields["expected_memory_version"] == 7


def test_zero_uuid_is_not_silently_excluded_by_normalization():
    result = _normalize(_row("grant", id=UUID(int=0)))
    assert dict(result.rows[0].fields)["id"] == UUID(int=0)


@pytest.mark.parametrize("table", TABLES)
@pytest.mark.parametrize("mutation", ("missing", "extra", "duplicate"))
def test_every_table_rejects_nonclosed_field_set(table, mutation):
    fields = _row(table)[1]
    if mutation == "missing":
        fields = fields[1:]
    elif mutation == "extra":
        fields += (("private_body", b"never accepted"),)
    else:
        fields += (fields[0],)
    with pytest.raises(INVALID):
        _normalize((table, fields))


@pytest.mark.parametrize(
    "data",
    (
        None,
        {},
        [],
        (HOUSEHOLD, NOW),
        (HOUSEHOLD, NOW, (), "extra"),
        [HOUSEHOLD, NOW, ()],
        (HOUSEHOLD, NOW, []),
        (str(HOUSEHOLD), NOW, ()),
        (HOUSEHOLD, NOW.isoformat(), ()),
        (HOUSEHOLD, NOW.replace(tzinfo=None), ()),
        (HOUSEHOLD, NOW.astimezone(timezone(timedelta(hours=1))), ()),
    ),
)
def test_snapshot_requires_exact_typed_tuple_grammar(data):
    with pytest.raises(INVALID):
        approval_history_snapshot_from_data(data)


@pytest.mark.parametrize(
    "row",
    (
        {},
        [],
        ("grant",),
        ("grant", (), None),
        ["grant", ()],
        ("unknown", ()),
        (1, ()),
        ("grant", {}),
        ("grant", []),
        ("grant", (("id",),)),
        ("grant", (("id", UUID(int=13), None),)),
        ("grant", (["id", UUID(int=13)],)),
        ("grant", ((1, UUID(int=13)),)),
    ),
)
def test_row_and_field_pairs_require_exact_tuple_grammar(row):
    with pytest.raises(INVALID):
        _normalize(row)


@pytest.mark.parametrize(
    "table,field,value",
    (
        ("action", "version", True),
        ("action", "version", 2),
        ("memory", "version", False),
        ("memory", "version", 2),
        ("action", "approval_evidence_format", True),
        ("memory", "approval_evidence_format", 2),
        ("action", "actor_authority_generation", True),
        ("action", "actor_authority_generation", 0),
        ("action", "actor_authority_generation", "9007199254740992"),
        ("action", "origin", "unknown"),
        ("action", "status", "approved"),
        ("action", "required_assurance", "unknown"),
        ("memory", "operation", "unknown"),
        ("memory", "status", "executed"),
        ("memory", "sensitivity", "unavailable"),
        ("memory", "expected_memory_version", True),
        ("prepared", "state", "pending"),
        ("prepared", "provider_name", "Invalid Provider"),
        ("claim", "state", "expired"),
        ("receipt", "outcome", "approved"),
        ("request_evidence", "namespace", "unknown"),
        ("request_evidence", "request_version", True),
        ("request_evidence", "request_version", 2),
        ("event_evidence", "record_kind", "approved"),
        ("event_evidence", "request_version", 0),
        ("request_evidence", "payload", bytearray(b"{}")),
        ("request_evidence", "payload", "{}"),
        ("request_evidence", "key_id", b"test-key-v1"),
        ("request_evidence", "mac", b"A" * 44),
    ),
)
def test_source_scalars_reject_wrong_exact_types_and_unknown_enums(table, field, value):
    with pytest.raises(INVALID):
        _normalize(_row(table, **{field: value}))


@pytest.mark.parametrize("table", TABLES)
def test_uuid_text_is_not_a_second_normalization_grammar(table):
    fields = _fields(table)
    name = next(name for name, value in fields.items() if type(value) is UUID)
    with pytest.raises(INVALID):
        _normalize(_row(table, **{name: str(fields[name])}))


@pytest.mark.parametrize(
    "table,field",
    (
        ("action", "created_at"),
        ("memory", "expires_at"),
        ("prepared", "created_at"),
        ("claim", "created_at"),
        ("receipt", "occurred_at"),
        ("grant", "consumed_at"),
    ),
)
@pytest.mark.parametrize(
    "value",
    (
        NOW.isoformat(),
        NOW.replace(tzinfo=None),
        NOW.astimezone(timezone(timedelta(hours=1))),
    ),
)
def test_dates_are_exact_aware_zero_offset_datetimes(table, field, value):
    with pytest.raises(INVALID):
        _normalize(_row(table, **{field: value}))


@pytest.mark.parametrize("generation", (1, 2**53, 2**63 - 1))
def test_action_generation_preserves_existing_positive_integer_domain(generation):
    result = _normalize(_row("action", actor_authority_generation=generation))
    assert dict(result.rows[0].fields)["actor_authority_generation"] == generation


def test_actorless_action_has_no_fabricated_generation():
    result = _normalize(_row("action", actor_subject_id=None, actor_authority_generation=None))
    assert dict(result.rows[0].fields)["actor_subject_id"] is None
    assert dict(result.rows[0].fields)["actor_authority_generation"] is None


@pytest.mark.parametrize(
    "changes",
    (
        {"actor_subject_id": None},
        {"actor_authority_generation": None},
        {"status": "executed"},
        {"execution_receipt_id": UUID(int=14)},
        {"expires_at": NOW},
        {"expires_at": NOW - timedelta(microseconds=1)},
    ),
)
def test_action_source_local_shape_is_not_relaxed(changes):
    with pytest.raises(INVALID):
        _normalize(_row("action", **changes))


def test_executed_action_preserves_its_required_receipt():
    result = _normalize(_row("action", status="executed", execution_receipt_id=UUID(int=14)))
    assert dict(result.rows[0].fields)["execution_receipt_id"] == UUID(int=14)


@pytest.mark.parametrize(
    "state,sent,finished,receipt",
    (
        ("pending", None, None, None),
        ("sent", NOW, None, None),
        ("succeeded", NOW, LATER, UUID(int=14)),
        ("ambiguous", NOW, LATER, None),
        ("cancelled_subject_revoked", None, LATER, None),
        ("settled_subject_revoked", NOW, LATER, None),
    ),
)
def test_all_six_actual_claim_shapes_are_retained(state, sent, finished, receipt):
    result = _normalize(
        _row(
            "claim",
            state=state,
            sent_at=sent,
            finished_at=finished,
            receipt_id=receipt,
        )
    )
    assert dict(result.rows[0].fields)["state"] == state


@pytest.mark.parametrize(
    "changes",
    (
        {"state": "pending", "sent_at": NOW},
        {"state": "sent"},
        {"state": "succeeded", "sent_at": NOW, "finished_at": LATER},
        {"state": "ambiguous", "sent_at": NOW, "finished_at": LATER, "receipt_id": UUID(int=14)},
        {"state": "cancelled_subject_revoked", "sent_at": NOW, "finished_at": LATER},
        {"state": "settled_subject_revoked", "finished_at": LATER},
        {"state": "sent", "sent_at": NOW - timedelta(microseconds=1)},
        {"state": "ambiguous", "sent_at": LATER, "finished_at": NOW},
        {"provider_name": "Invalid Provider"},
    ),
)
def test_existing_claim_state_and_timestamp_invariants_are_enforced(changes):
    with pytest.raises(INVALID):
        _normalize(_row("claim", **changes))


@pytest.mark.parametrize("table", TABLES)
@pytest.mark.parametrize("conflict", (False, True))
def test_duplicate_identity_never_last_wins(table, conflict):
    original = _row(table)
    changes = {
        "action": {"policy_version": "other-policy"},
        "memory": {"sensitivity": "restricted"},
        "prepared": {"expires_at": LATER + timedelta(seconds=1)},
        "claim": {"provider_name": "other"},
        "receipt": {"outcome": "failed"},
        "grant": {"consumed_at": NOW},
        "enrollment": {"subject_id": UUID(int=99)},
        "request_evidence": {"payload": b"[]"},
        "event_evidence": {"payload": b"[]"},
    }
    duplicate = _row(table, **changes[table]) if conflict else original
    with pytest.raises(INVALID):
        _normalize(original, duplicate)


def test_namespace_and_event_kind_are_part_of_evidence_identity():
    rows = (
        _row("request_evidence"),
        _row("request_evidence", namespace="memory"),
        _row("event_evidence"),
        _row("event_evidence", record_kind="closure"),
        _row("event_evidence", namespace="memory"),
    )
    assert len(_normalize(*rows).rows) == len(rows)


@pytest.mark.parametrize("table", ("request_evidence", "event_evidence"))
@pytest.mark.parametrize("payload", (b"", b"x" * 8193))
def test_evidence_byte_envelope_has_its_existing_storage_bound(table, payload):
    with pytest.raises(INVALID):
        _normalize(_row(table, payload=payload))


@pytest.mark.parametrize("table", ("request_evidence", "event_evidence"))
def test_evidence_payload_at_storage_bound_is_preserved_without_authentication(table):
    payload = b'"' + b"x" * 8190 + b'"'
    result = _normalize(_row(table, payload=payload))
    assert dict(result.rows[0].fields)["payload"] == payload


def _candidates(count: int):
    return tuple(
        _row(
            "action" if index % 2 == 0 else "memory",
            request_id=UUID(int=100 + index),
            idempotency_key=UUID(int=10000 + index),
        )
        for index in range(count)
    )


def _support(count: int):
    return tuple(_row("grant", id=UUID(int=20000 + index)) for index in range(count))


def test_candidate_and_support_caps_are_independent_inclusive_4096():
    result = _normalize(*_candidates(4096), *_support(4096))
    assert len(result.rows) == 8192


@pytest.mark.parametrize("candidates,support", ((4097, 0), (0, 4097), (4097, 1), (1, 4097)))
def test_one_over_either_independent_cap_fails(candidates, support):
    with pytest.raises(INVALID):
        _normalize(*_candidates(candidates), *_support(support))


def test_support_cap_is_total_across_tables_not_per_table():
    rows = _support(4096) + (_row("receipt"),)
    with pytest.raises(INVALID):
        _normalize(*rows)


class _TupleSubclass(tuple):
    pass


class _StrSubclass(str):
    pass


class _IntSubclass(int):
    pass


class _DateSubclass(datetime):
    pass


@pytest.mark.parametrize("layer", ("snapshot", "rows", "row", "fields", "pair"))
def test_tuple_subclasses_are_not_the_closed_transfer_grammar(layer):
    table, fields = _row("grant")
    if layer == "pair":
        fields = (_TupleSubclass(fields[0]), *fields[1:])
    if layer == "fields":
        fields = _TupleSubclass(fields)
    row = (table, fields)
    if layer == "row":
        row = _TupleSubclass(row)
    rows = (row,)
    if layer == "rows":
        rows = _TupleSubclass(rows)
    data = (HOUSEHOLD, NOW, rows)
    if layer == "snapshot":
        data = _TupleSubclass(data)
    with pytest.raises(INVALID):
        approval_history_snapshot_from_data(data)


@pytest.mark.parametrize(
    "row",
    (
        (_StrSubclass("grant"), tuple(_fields("grant").items())),
        ("grant", ((_StrSubclass("id"), UUID(int=13)), *tuple(_fields("grant").items())[1:])),
        _row("action", origin=_StrSubclass("local")),
        _row("action", version=_IntSubclass(1)),
        _row("action", actor_authority_generation=_IntSubclass(1)),
        _row("grant", consumed_at=_DateSubclass(2026, 9, 21, tzinfo=UTC)),
    ),
)
def test_primitive_subclasses_cannot_escape_exact_scalar_checks(row):
    with pytest.raises(INVALID):
        _normalize(row)


def test_output_tuple_layers_are_fresh_without_changing_immutable_scalar_values():
    raw = _row("grant")
    result = _normalize(raw)
    assert result.rows[0].fields is not raw[1]
    for normalized, original in zip(result.rows[0].fields, raw[1], strict=True):
        assert normalized is not original
        assert normalized == original


@pytest.mark.parametrize(
    "changes",
    (
        {"parameter_commitment_key_id": "short"},
        {"parameter_commitment_key_id": ".invalid-key"},
        {"parameter_commitment_key_id": b"test-key-v1"},
        {"parameter_commitment_hmac": b"p" * 31},
        {"parameter_commitment_hmac": b"p" * 33},
        {"parameter_commitment_hmac": bytearray(b"p" * 32)},
        {"parameter_commitment_hmac": "p" * 32},
    ),
)
def test_action_parameter_commitment_has_exact_existing_envelope_grammar(changes):
    with pytest.raises(INVALID):
        _normalize(_row("action", **changes))


@pytest.mark.parametrize("field", ("parameter_commitment_key_id", "parameter_commitment_hmac"))
def test_action_parameter_commitment_fields_cannot_be_omitted(field):
    fields = _fields("action")
    del fields[field]
    with pytest.raises(INVALID):
        _normalize(("action", tuple(fields.items())))
