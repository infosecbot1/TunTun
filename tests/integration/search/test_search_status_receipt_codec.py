"""Transferred receipt codec regressions using genuine prepared baselines.

Pure decoding supplies structural equality, never SQL, owner or HMAC authority.
All receipt baselines below originate in genuine owned source preparation.
Parser controls explicitly isolate limits unreachable by a valid receipt schema.
"""

from __future__ import annotations

import json
from contextlib import asynccontextmanager, contextmanager
from datetime import timedelta
from uuid import UUID

import pytest
from tuntun_contracts.base import (
    ContractParseError,
    canonical_bytes,
    canonical_mapping_bytes,
    parse_bounded_json_value,
    parse_contract_json,
)
from tuntun_contracts.budget import MAX_CHARGE_MICROS_SGD
from tuntun_contracts.search import (
    NormalizedSearchExcerpt,
    SearchAnswer,
    SearchReceipt,
    SearchRouteAuthorization,
)
from tuntun_core.services.search import receipts

from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)
from tests.integration.search.test_search_status_receipt_signing import (
    _DECISIONS,
    _MARKER,
    _draft,
    _prepare,
    _stores,
    _validated,
)
from tests.integration.search.test_search_status_route_writes import _sql
from tests.integration.search.test_search_status_validation_transitions import _lifetime

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]

_FIELDS = {"version", "draft", "captured_now", "provider_call_id", "expected_receipt"}
_REJECT = (PermissionError, TypeError, ValueError)
_OTHER_UUID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"


@asynccontextmanager
async def _baseline(database, clock, catalog, evidence, decision="answered_with_citations"):
    # Entry is inline in the actual test task, never an async fixture owner task.
    async with _lifetime(database, clock, catalog, evidence) as owner:
        route, sources = await _validated(database, owner)
        a, _, _, originals = _stores(database, owner)
        draft = _draft(route, clock.now(), decision)
        permit, prepared = await _prepare(owner, a, draft, sources, originals)
        yield owner, originals, permit, prepared


@contextmanager
def _pure_decode(monkeypatch, database):
    calls = []
    real_sign, real_now = receipts.commit_private, receipts._trusted_now

    def signing(*args, **kwargs):
        calls.append("sign")
        return real_sign(*args, **kwargs)

    def clock(*args, **kwargs):
        calls.append("clock")
        return real_now(*args, **kwargs)

    with monkeypatch.context() as patch, _sql(database) as sql:
        patch.setattr(receipts, "commit_private", signing)
        patch.setattr(receipts, "_trusted_now", clock)
        yield calls, sql


async def _reject_payload(database, owner, originals, monkeypatch, raw):
    before, cursor, count = await _snapshot(database), _cursor(owner), len(originals)
    with _pure_decode(monkeypatch, database) as (calls, sql), pytest.raises(_REJECT):
        receipts._receipt_from_input(raw)
    assert calls == [] and sql == []
    assert len(originals) == count and _cursor(owner) == cursor
    assert await _snapshot(database) == before


def _nested_models_are_valid(value):
    # Revalidate independent public shapes before a pure coherence rejection.
    for model, item in (
        (SearchReceipt, value["expected_receipt"]),
        (SearchRouteAuthorization, value["draft"]["route"]),
        (SearchAnswer, value["draft"]["answer"]),
    ):
        parse_contract_json(
            model, canonical_mapping_bytes(item), max_bytes=32_768, require_canonical=True
        )
    for item in value["draft"]["excerpts"]:
        parse_contract_json(
            NormalizedSearchExcerpt,
            canonical_mapping_bytes(item),
            max_bytes=32_768,
            require_canonical=True,
        )


@pytest.mark.parametrize("decision", _DECISIONS)
async def test_genuine_canonical_round_trip_and_private_value_representations(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    decision,
):
    async with _baseline(database, route_clock, catalog, budget_evidence, decision) as values:
        owner, originals, permit, prepared = values
        raw = permit._receipt_input
        value = json.loads(raw)
        assert set(value) == _FIELDS and value["version"] == "receipt-input-v1"
        assert set(value["draft"]) == {
            "route",
            "excerpts",
            "answer",
            "decision_code",
            "first_pass_response_commitment",
        }
        assert len(raw) <= 1_048_576
        assert canonical_mapping_bytes(value["expected_receipt"]) == canonical_bytes(
            prepared.expected_receipt
        )
        assert len(canonical_bytes(prepared.expected_receipt)) <= 32_768
        parsed_models = []
        parse = receipts.parse_contract_json

        def observe_parse(*args, **kwargs):
            model = parse(*args, **kwargs)
            parsed_models.append((model, kwargs["max_bytes"]))
            return model

        before, count, cursor = await _snapshot(database), len(originals), _cursor(owner)
        with monkeypatch.context() as patch, _pure_decode(monkeypatch, database) as (calls, sql):
            patch.setattr(receipts, "parse_contract_json", observe_parse)
            decoded = receipts._receipt_from_input(raw)
            encoded = receipts._receipt_input(decoded)
        assert encoded == raw and decoded == prepared
        assert calls == [] and sql == [] and len(originals) == count
        assert _cursor(owner) == cursor and await _snapshot(database) == before
        # Observe the actual private closed envelope, without inventing its class name.
        envelopes = [
            model for model, bound in parsed_models if set(type(model).model_fields) == _FIELDS
        ]
        assert envelopes
        assert all(
            bound == 1_048_576
            for model, bound in parsed_models
            if set(type(model).model_fields) == _FIELDS
        )
        for private in (prepared, decoded, prepared.draft, permit, *envelopes):
            assert _MARKER not in repr(private)
        assert _MARKER.encode() in raw  # Raw serialized bytes are private, not redacted reprs.


@pytest.mark.parametrize(
    "change",
    (
        "missing_version",
        "missing_draft",
        "missing_captured_now",
        "missing_provider_call_id",
        "missing_expected_receipt",
        "unknown_root",
        "version",
        "obsolete",
        "unknown_draft",
        "missing_route_default",
    ),
)
async def test_closed_envelope_fields_version_and_obsolete_shape_reject(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    change,
):
    async with _baseline(database, route_clock, catalog, budget_evidence) as values:
        owner, originals, permit, prepared = values
        value = json.loads(permit._receipt_input)
        if change.startswith("missing_") and change != "missing_route_default":
            del value[change.removeprefix("missing_")]
        elif change == "unknown_root":
            value["root"] = "untrusted-extra-field"
        elif change == "version":
            value["version"] = "receipt-input-v2"
        elif change == "obsolete":
            expected = value.pop("expected_receipt")
            value.update(
                receipt_id=expected["receipt_id"],
                commitment_key_id=expected["source_set_commitment"]["key_id"],
                ledger_id=expected["budget_settlement_ids"][0],
                charged_micros_sgd=expected["actual_cost_micro_sgd"],
                settled_at=expected["occurred_at"],
            )
        elif change == "unknown_draft":
            value["draft"]["settlement"] = None
        else:
            del value["draft"]["route"]["experimental_parent_capability_id"]
        await _reject_payload(
            database, owner, originals, monkeypatch, canonical_mapping_bytes(value)
        )


@pytest.mark.parametrize(
    "change",
    (
        "text",
        "bytearray",
        "memoryview",
        "none",
        "empty",
        "leading_space",
        "trailing_space",
        "pretty",
        "duplicate_root",
        "duplicate_nested",
        "utf8",
        "bom",
        "nan",
        "truncated",
    ),
)
async def test_exact_bytes_duplicate_keys_and_noncanonical_json_reject(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    change,
):
    async with _baseline(database, route_clock, catalog, budget_evidence) as values:
        owner, originals, permit, _ = values
        raw = permit._receipt_input
        if change == "text":
            raw = raw.decode()
        elif change == "bytearray":
            raw = bytearray(raw)
        elif change == "memoryview":
            raw = memoryview(raw)
        elif change == "none":
            raw = None
        elif change == "empty":
            raw = b""
        elif change == "leading_space":
            raw = b" " + raw
        elif change == "trailing_space":
            raw += b" "
        elif change == "pretty":
            raw = json.dumps(json.loads(raw), indent=2).encode()
        elif change == "duplicate_root":
            raw = b'{"version":"receipt-input-v1",' + raw[1:]
        elif change == "duplicate_nested":
            raw = raw.replace(
                b'"schema_version":"1.0"', b'"schema_version":"1.0","schema_version":"1.0"', 1
            )
        elif change == "utf8":
            raw = b"\xff" + raw
        elif change == "bom":
            raw = b"\xef\xbb\xbf" + raw
        elif change == "nan":
            value = json.loads(raw)
            value["expected_receipt"]["actual_cost_micro_sgd"] = float("nan")
            raw = json.dumps(value).encode()
        else:
            raw = raw[:-1]
        await _reject_payload(database, owner, originals, monkeypatch, raw)


@pytest.mark.parametrize(
    "change",
    (
        "call_nil",
        "call_bad_uuid",
        "call_uppercase",
        "call_integer",
        "captured_naive",
        "captured_offset",
        "captured_boolean",
        "captured_integer",
        "charge_bool",
        "charge_text",
        "count_decimal",
        "bad_base64",
        "bad_algorithm",
        "unsupported_mode",
        "unsupported_decision",
    ),
)
async def test_strict_nested_scalar_time_uuid_and_supported_modes_reject(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    change,
):
    async with _baseline(database, route_clock, catalog, budget_evidence) as values:
        owner, originals, permit, _ = values
        value = json.loads(permit._receipt_input)
        expected = value["expected_receipt"]
        if change == "call_nil":
            value["provider_call_id"] = str(UUID(int=0))
        elif change == "call_bad_uuid":
            value["provider_call_id"] = "not-a-uuid"
        elif change == "call_uppercase":
            value["provider_call_id"] = _OTHER_UUID.upper()
        elif change == "call_integer":
            value["provider_call_id"] = 1
        elif change == "captured_naive":
            value["captured_now"] = value["captured_now"][:-1]
        elif change == "captured_offset":
            value["captured_now"] = value["captured_now"].replace("Z", "+00:00")
        elif change == "captured_boolean":
            value["captured_now"] = True
        elif change == "captured_integer":
            value["captured_now"] = 1
        elif change == "charge_bool":
            expected["actual_cost_micro_sgd"] = True
        elif change == "charge_text":
            expected["actual_cost_micro_sgd"] = "1"
        elif change == "count_decimal":
            raw = canonical_mapping_bytes(value).replace(b'"source_count":2', b'"source_count":2.0')
            assert raw != permit._receipt_input
            await _reject_payload(database, owner, originals, monkeypatch, raw)
            return
        elif change == "bad_base64":
            expected["result_commitment"]["value_b64"] = "!" * 44
        elif change == "bad_algorithm":
            expected["result_commitment"]["algorithm"] = "SHA-256"
        elif change == "unsupported_mode":
            expected["mode"] = "experimental_multi_pass"
        else:
            value["draft"]["decision_code"] = "other_decision"
        await _reject_payload(
            database, owner, originals, monkeypatch, canonical_mapping_bytes(value)
        )


@pytest.mark.parametrize(
    "change",
    (
        "receipt_id",
        "route_id",
        "reservation_id",
        "turn_id",
        "provider",
        "review",
        "request",
        "source_count",
        "citation_count",
        "decision",
        "future_settlement",
        "nil_ledger",
        "charge_bound",
        "key_mismatch",
        "route_parent",
        "duplicate_excerpts",
        "duplicate_source",
        "duplicate_citations",
        "unknown_citation",
        "future_excerpt",
        "expired_excerpt",
    ),
)
async def test_independently_valid_nested_models_fail_whole_envelope_coherence(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    change,
):
    async with _baseline(database, route_clock, catalog, budget_evidence) as values:
        owner, originals, permit, prepared = values
        value = json.loads(permit._receipt_input)
        expected, draft = value["expected_receipt"], value["draft"]
        if change == "receipt_id":
            expected["receipt_id"] = _OTHER_UUID
        elif change == "route_id":
            expected["route_authorization_ids"] = [_OTHER_UUID]
        elif change == "reservation_id":
            expected["budget_reservation_ids"] = [_OTHER_UUID]
        elif change == "turn_id":
            expected["turn_id"] = _OTHER_UUID
        elif change == "provider":
            expected["provider_id"] = "another-provider"
        elif change == "review":
            expected["provider_review_version"] = "another-review"
        elif change == "request":
            expected["request_commitment"] = draft["first_pass_response_commitment"]
        elif change == "source_count":
            expected["source_count"] += 1
        elif change == "citation_count":
            expected["citation_count"] -= 1
        elif change == "decision":
            expected["decision_code"] = "no_accepted_public_sources"
        elif change == "future_settlement":
            expected["occurred_at"] = prepared.captured_now + timedelta(seconds=1)
        elif change == "nil_ledger":
            expected["budget_settlement_ids"] = [str(UUID(int=0))]
        elif change == "charge_bound":
            expected["actual_cost_micro_sgd"] = MAX_CHARGE_MICROS_SGD + 1
        elif change == "key_mismatch":
            expected["result_commitment"]["key_id"] = "other-signing-v1"
        elif change == "route_parent":
            draft["route"]["experimental_parent_capability_id"] = _OTHER_UUID
        elif change == "duplicate_excerpts":
            draft["excerpts"][1] = draft["excerpts"][0]
        elif change == "duplicate_source":
            draft["excerpts"][1]["source_commitment"] = draft["excerpts"][0]["source_commitment"]
        elif change == "duplicate_citations":
            draft["answer"]["citation_ids"][1] = draft["answer"]["citation_ids"][0]
        elif change == "unknown_citation":
            draft["answer"]["citation_ids"][1] = "unknown-synthetic-citation"
        elif change == "future_excerpt":
            draft["excerpts"][0]["observed_at"] = prepared.captured_now + timedelta(seconds=1)
        else:
            draft["excerpts"][0]["observed_at"] = prepared.draft.route.issued_at
            draft["excerpts"][0]["valid_until"] = prepared.captured_now
        _nested_models_are_valid(value)
        await _reject_payload(
            database, owner, originals, monkeypatch, canonical_mapping_bytes(value)
        )


@pytest.mark.parametrize(
    "change", ("excerpt_order", "citation_order", "answer_text", "charge", "commitment")
)
async def test_pure_codec_preserves_order_and_does_not_claim_cryptographic_authority(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    change,
):
    async with _baseline(database, route_clock, catalog, budget_evidence) as values:
        owner, originals, permit, prepared = values
        value = json.loads(permit._receipt_input)
        if change == "excerpt_order":
            value["draft"]["excerpts"].reverse()
        elif change == "citation_order":
            value["draft"]["answer"]["citation_ids"].reverse()
        elif change == "answer_text":
            value["draft"]["answer"]["answer_text"] += " changed"
        elif change == "charge":
            value["expected_receipt"]["actual_cost_micro_sgd"] += 1
        else:
            value["expected_receipt"]["source_set_commitment"] = value["expected_receipt"][
                "result_commitment"
            ]
        raw = canonical_mapping_bytes(value)
        assert raw != permit._receipt_input
        _nested_models_are_valid(value)
        before, cursor, count = await _snapshot(database), _cursor(owner), len(originals)
        with _pure_decode(monkeypatch, database) as (calls, sql):
            decoded = receipts._receipt_from_input(raw)
            assert receipts._receipt_input(decoded) == raw
        assert calls == [] and sql == [] and len(originals) == count
        assert _cursor(owner) == cursor and await _snapshot(database) == before
        assert permit._receipt_input != raw
        assert receipts._receipt_from_input(permit._receipt_input) == prepared
        # No record/resume is attempted with this changed, unauthenticated value.
        # Store/permit full-baseline and real finance/HMAC checks own that rejection.


def _padded_mapping(value, size):
    value = {**value, "padding": ""}
    empty = canonical_mapping_bytes(value)
    assert len(empty) < size
    value["padding"] = "x" * (size - len(empty))
    raw = canonical_mapping_bytes(value)
    assert len(raw) == size
    return raw


@pytest.mark.parametrize("limit", (32_768, 1_048_576))
async def test_exact_generic_byte_limit_controls(limit):
    # Generic parser control: these JSON strings are NOT receipt models.
    at = b'"' + b"x" * (limit - 2) + b'"'
    above = b'"' + b"x" * (limit - 1) + b'"'
    assert len(at) == limit and len(above) == limit + 1
    assert type(parse_bounded_json_value(at, max_bytes=limit)) is str
    with pytest.raises(ContractParseError):
        parse_bounded_json_value(above, max_bytes=limit)


@pytest.mark.parametrize("kind", ("depth", "containers", "tokens"))
async def test_exact_generic_json_shape_limit_controls(kind):
    # Isolates the actual shared parser guard, not an earlier envelope schema guard.
    if kind == "depth":
        at, above = b"[" * 32 + b"0" + b"]" * 32, b"[" * 33 + b"0" + b"]" * 33
    elif kind == "containers":
        at = b"[" + b",".join([b"{}"] * 4095) + b"]"
        above = b"[" + b",".join([b"{}"] * 4096) + b"]"
    else:
        at = b"[" + b",".join([b"0"] * 16384) + b"]"
        above = b"[" + b",".join([b"0"] * 16385) + b"]"
    assert parse_bounded_json_value(at, max_bytes=1_048_576) is not None
    with pytest.raises(ContractParseError):
        parse_bounded_json_value(above, max_bytes=1_048_576)


@pytest.mark.parametrize(
    "kind",
    ("envelope_at", "envelope_over", "receipt_at", "receipt_over", "depth", "containers", "tokens"),
)
async def test_codec_rejects_hostile_bounds_without_claiming_guard_precedence(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    kind,
):
    async with _baseline(database, route_clock, catalog, budget_evidence) as values:
        owner, originals, permit, _ = values
        value = json.loads(permit._receipt_input)
        if kind.startswith("envelope_"):
            raw = _padded_mapping(value, 1_048_576 + int(kind.endswith("over")))
        elif kind.startswith("receipt_"):
            nested = _padded_mapping(value["expected_receipt"], 32_768 + int(kind.endswith("over")))
            value["expected_receipt"] = json.loads(nested)
            raw = canonical_mapping_bytes(value)
            assert len(raw) < 1_048_576
        elif kind == "depth":
            raw = b'{"padding":' + b"[" * 33 + b"0" + b"]" * 33 + b"," + permit._receipt_input[1:]
        elif kind == "containers":
            value["padding"] = [{}] * 4096
            raw = canonical_mapping_bytes(value)
        else:
            value["padding"] = [0] * 16385
            raw = canonical_mapping_bytes(value)
        await _reject_payload(database, owner, originals, monkeypatch, raw)
        # Unknown fields/nested schema also reject these; this test does not claim
        # which guard fired. Exact isolated parser controls are separate above.
