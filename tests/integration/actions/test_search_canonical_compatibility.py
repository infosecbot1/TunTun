from __future__ import annotations

import base64
import copy
import hashlib
import json
import os
from datetime import UTC, datetime
from enum import Enum
from typing import cast
from uuid import UUID

import pytest
from tuntun_contracts.actions import SearchActionDraft, ValidatedActionProposal
from tuntun_contracts.base import (
    Commitment,
    ContractParseError,
    canonical_bytes,
    canonical_mapping_bytes,
    parse_contract_json,
)
from tuntun_contracts.policy import AssuranceLevel

from tests.fixtures.search_canonical_compatibility import (
    _case_ids,
    _Harness,
    _load_profile_case_state,
    _owner_context,
    _profile_intent,
    _State,
    capture_pre_extension_oracle,
    verify_frozen_oracle,
    verify_synthetic_authority_boundary_denials,
    verify_synthetic_source_context_mismatch_denial,
    verify_synthetic_uow_rollback_observation,
)
from tests.fixtures.search_canonical_compatibility_codec import (
    ORACLE_PATH,
    canonical_transport_bytes,
    decode_canonical_transport,
    decode_lossless,
    encode_lossless,
    load_frozen_oracle,
    require_pre_extension_sources,
)


def _record_fields(value: object) -> dict[str, object]:
    assert type(value) is dict
    document = cast(dict[str, object], value)
    assert set(document) in (
        {"$dataclass", "fields"},
        {"$model", "fields"},
    )
    fields = document["fields"]
    assert type(fields) is dict
    return cast(dict[str, object], fields)


def _flip_text(value: object) -> str:
    assert type(value) is str and value
    return ("A" if value[0] != "A" else "B") + value[1:]


def _flip_tagged_bytes(value: object) -> None:
    assert type(value) is dict
    tagged = cast(dict[str, object], value)
    assert set(tagged) == {"$bytes"}
    tagged["$bytes"] = _flip_text(tagged["$bytes"])


@pytest.mark.asyncio
async def test_capture_pre_extension_oracle() -> None:
    if os.environ.get("TUNTUN_CAPTURE_LEGACY_SEARCH") != "1":
        pytest.skip("explicit pre-extension capture only")
    assert not ORACLE_PATH.exists() and not ORACLE_PATH.is_symlink()
    require_pre_extension_sources()
    oracle = await capture_pre_extension_oracle()
    await verify_frozen_oracle(oracle)
    require_pre_extension_sources()
    payload = (json.dumps(oracle, ensure_ascii=True, sort_keys=True, indent=2) + "\n").encode()
    assert len(payload) <= 1_000_000
    digest = hashlib.sha256(payload).hexdigest()
    print(f"TUNTUN_SYNTHETIC_LEGACY_ORACLE_SHA256={digest}")
    print("BEGIN_TUNTUN_SYNTHETIC_LEGACY_ORACLE")
    print(payload.decode(), end="")
    print("END_TUNTUN_SYNTHETIC_LEGACY_ORACLE")


@pytest.mark.asyncio
async def test_frozen_pre_extension_oracle_reopens() -> None:
    oracle = load_frozen_oracle()

    result = await verify_frozen_oracle(oracle)

    assert result.case_names == (
        "profile_no_web",
        "profile_controlled",
        "experimental_evidence_only",
        "timer_control",
    )
    assert result.real_crypto_opens == 4
    assert result.real_provenance_checks == 4
    assert result.real_consumed_grant_reopens == 2
    assert result.real_restage_checks == 2
    assert result.prepared_redisplays == 2
    assert result.executed_receipt_replays == 2
    assert result.provider_dispatches_before_replay == 2
    assert result.provider_dispatches_after_replay == 2
    assert result.persisted_writes_before_replay == result.persisted_writes_after_replay
    assert result.null_claim_acceptance_checks == 2
    assert result.stray_claim_denials == 2


@pytest.mark.parametrize("case_name", ("profile_no_web", "profile_controlled"))
def test_frozen_profile_defaults_normalize_but_are_not_a_second_canonical_form(
    case_name: str,
) -> None:
    case = load_frozen_oracle()["cases"][case_name]
    draft_raw = base64.b64decode(case["draft_canonical_b64"], validate=True)
    proposal_raw = base64.b64decode(case["proposal_canonical_b64"], validate=True)
    draft_mapping = json.loads(draft_raw)
    proposal_mapping = json.loads(proposal_raw)
    explicit = {
        "scope": "profile",
        "target_context_session_id": None,
        "expected_context_revision": None,
    }
    explicit_draft = canonical_mapping_bytes(draft_mapping | explicit)
    explicit_proposal_mapping = copy.deepcopy(proposal_mapping)
    explicit_proposal_mapping["draft"].update(explicit)
    explicit_proposal = canonical_mapping_bytes(explicit_proposal_mapping)

    parsed_draft = parse_contract_json(
        SearchActionDraft,
        explicit_draft,
        max_bytes=100_000,
    )
    parsed_proposal = parse_contract_json(
        ValidatedActionProposal,
        explicit_proposal,
        max_bytes=100_000,
    )
    assert canonical_bytes(parsed_draft) == draft_raw
    assert canonical_bytes(parsed_proposal) == proposal_raw
    with pytest.raises(ContractParseError, match="not canonical"):
        parse_contract_json(
            SearchActionDraft,
            explicit_draft,
            max_bytes=100_000,
            require_canonical=True,
        )
    with pytest.raises(ContractParseError, match="not canonical"):
        parse_contract_json(
            ValidatedActionProposal,
            explicit_proposal,
            max_bytes=100_000,
            require_canonical=True,
        )


@pytest.mark.asyncio
async def test_frozen_loader_and_acceptance_evidence_fail_closed() -> None:
    oracle = load_frozen_oracle()
    unknown = copy.deepcopy(oracle)
    unknown["unknown"] = True
    missing_decision = copy.deepcopy(oracle)
    missing_decision["cases"]["profile_no_web"]["approval_decision"] = None

    with pytest.raises(ValueError, match="legacy oracle top-level fields are not exact"):
        await verify_frozen_oracle(unknown, require_approved_digest=False)
    with pytest.raises(PermissionError, match="approval_original_decision_mismatch"):
        await verify_frozen_oracle(missing_decision, require_approved_digest=False)


@pytest.mark.asyncio
async def test_frozen_unconsumed_and_intent_mismatch_denials_remain_active() -> None:
    oracle = load_frozen_oracle()
    revoked = copy.deepcopy(oracle)
    revoked["cases"]["profile_no_web"]["action_state"] = "pending"
    revoked["cases"]["profile_no_web"]["profile_active"] = False
    changed_intent = copy.deepcopy(oracle)
    changed_intent["cases"]["profile_controlled"]["replay_intent"]["mode"] = "no_web"
    expired = copy.deepcopy(oracle)
    expired["cases"]["profile_no_web"]["action_state"] = "pending"
    expired["cases"]["profile_no_web"]["prepared_open"]["fields"]["expires_at"] = {
        "$datetime": "2026-09-22T11:59:59Z"
    }

    with pytest.raises(PermissionError, match="current_subject_authority_required"):
        await verify_frozen_oracle(revoked, require_approved_digest=False)
    with pytest.raises(PermissionError, match="prepared_mutation_intent_mismatch"):
        await verify_frozen_oracle(changed_intent, require_approved_digest=False)
    with pytest.raises(PermissionError, match="prepared_mutation_expired"):
        await verify_frozen_oracle(expired, require_approved_digest=False)


@pytest.mark.asyncio
async def test_frozen_real_authenticators_reject_tampered_evidence() -> None:
    oracle = load_frozen_oracle()
    decision = copy.deepcopy(oracle)
    decision_fields = _record_fields(decision["cases"]["profile_no_web"]["approval_decision"])
    _flip_tagged_bytes(decision_fields["payload"])

    receipt = copy.deepcopy(oracle)
    receipt_fields = _record_fields(receipt["cases"]["profile_no_web"]["sealed_receipt"])
    receipt_commitment = _record_fields(receipt_fields["commitment"])
    receipt_commitment["value_b64"] = _flip_text(receipt_commitment["value_b64"])

    grant = copy.deepcopy(oracle)
    grant["cases"]["profile_no_web"]["action_state"] = "pending"
    _flip_tagged_bytes(grant["cases"]["profile_no_web"]["grant_row"]["binding_hmac"])

    consumed_grant = copy.deepcopy(oracle)
    _flip_tagged_bytes(consumed_grant["cases"]["profile_no_web"]["grant_row"]["binding_hmac"])

    provenance = copy.deepcopy(oracle)
    proposal_fields = _record_fields(provenance["cases"]["profile_no_web"]["executed_row"])
    provenance_fields = _record_fields(proposal_fields["provenance"])
    provenance_commitment = _record_fields(provenance_fields["commitment"])
    provenance_commitment["value_b64"] = _flip_text(provenance_commitment["value_b64"])

    with pytest.raises(ValueError, match="invalid approval evidence"):
        await verify_frozen_oracle(decision, require_approved_digest=False)
    with pytest.raises(PermissionError, match="action_receipt_authentication_failed"):
        await verify_frozen_oracle(receipt, require_approved_digest=False)
    with pytest.raises(PermissionError, match="auth_binding_hmac_invalid"):
        await verify_frozen_oracle(grant, require_approved_digest=False)
    with pytest.raises(PermissionError, match="auth_binding_hmac_invalid"):
        await verify_frozen_oracle(consumed_grant, require_approved_digest=False)
    with pytest.raises(PermissionError, match="action_proposal_provenance_mismatch"):
        await verify_frozen_oracle(provenance, require_approved_digest=False)


@pytest.mark.asyncio
async def test_synthetic_uow_rolls_back_rows_but_preserves_dispatch_observation() -> None:
    await verify_synthetic_uow_rollback_observation()


@pytest.mark.asyncio
async def test_malformed_mapper_output_rejects_without_persistence_or_dispatch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _State.empty()
    ids = _case_ids(950)
    harness = _Harness(state, ids)
    before = copy.deepcopy(state)
    original_map = harness.mapper.map_in_uow

    async def malformed_map_in_uow(
        uow: object,
        context: object,
        intent: object,
        idempotency_key: UUID,
    ) -> object:
        mapped = await original_map(uow, context, intent, idempotency_key)  # type: ignore[arg-type]
        object.__setattr__(
            mapped.draft,
            "target_context_session_id",
            UUID(int=951),
        )
        return mapped

    monkeypatch.setattr(harness.mapper, "map_in_uow", malformed_map_in_uow)

    with pytest.raises(PermissionError, match="action_proposal_provenance_mismatch"):
        await harness.owner.prepare(
            _owner_context(),
            _profile_intent("no_web", None),
            ids.idempotency_key,
        )

    assert state.proposals == before.proposals == {}
    assert state.prepared == before.prepared == {}
    assert state.receipts == before.receipts == {}
    assert state.approval_requests == before.approval_requests == {}
    assert state.approval_decisions == before.approval_decisions == {}
    assert state.grant_rows == before.grant_rows == {}
    assert state.stray_claims == before.stray_claims == {}
    assert state.write_count == before.write_count == 0
    assert state.commit_count == before.commit_count == 0
    assert state.provider_dispatches == before.provider_dispatches == 0


@pytest.mark.asyncio
async def test_synthetic_authority_and_source_boundaries_deny_context_mismatch() -> None:
    await verify_synthetic_authority_boundary_denials()
    await verify_synthetic_source_context_mismatch_denial()


@pytest.mark.parametrize(
    "field", ["staged_row", "executed_row", "prepared_open", "prepared_executed"]
)
def test_legacy_records_normalize_only_absent_retirement_marker(field) -> None:
    raw = load_frozen_oracle()["cases"]["profile_no_web"][field]
    before = copy.deepcopy(raw)
    assert "authority_retired_at" not in _record_fields(raw)

    decoded = decode_lossless(raw)

    assert decoded.authority_retired_at is None
    assert raw == before
    assert decode_lossless(encode_lossless(decoded)) == decoded

    explicit = copy.deepcopy(raw)
    _record_fields(explicit)["authority_retired_at"] = {"$datetime": "2026-09-22T12:00:00Z"}
    assert decode_lossless(explicit).authority_retired_at == datetime(2026, 9, 22, 12, tzinfo=UTC)
    _record_fields(explicit)["authority_retired_at"] = None
    assert decode_lossless(explicit) == decoded

    missing = copy.deepcopy(raw)
    _record_fields(missing).pop("expires_at")
    extra = copy.deepcopy(raw)
    _record_fields(extra)["unknown"] = None
    for invalid in (missing, extra):
        with pytest.raises(ValueError, match="^legacy oracle record fields are not exact$"):
            decode_lossless(invalid)

    unrelated = copy.deepcopy(load_frozen_oracle()["cases"]["profile_no_web"]["sealed_receipt"])
    _record_fields(unrelated).pop("commitment")
    with pytest.raises(ValueError, match="^legacy oracle record fields are not exact$"):
        decode_lossless(unrelated)


@pytest.mark.parametrize("case_name", ["profile_no_web", "profile_controlled"])
@pytest.mark.parametrize("damage", ["none", "explicit", "missing", "extra"])
def test_frozen_grant_projection_preserves_exact_current_schema(case_name, damage) -> None:
    case = copy.deepcopy(load_frozen_oracle()["cases"][case_name])
    if damage == "explicit":
        case["grant_row"]["revoked_at"] = "2026-09-22T12:00:00.000000Z"
    elif damage == "missing":
        case["grant_row"].pop("expires_at")
    elif damage == "extra":
        case["grant_row"]["unknown"] = None
    before = copy.deepcopy(case)
    if damage in {"missing", "extra"}:
        with pytest.raises(ValueError, match="^legacy oracle grant row fields are not exact$"):
            _load_profile_case_state(case)
    else:
        harness, ids, _, _ = _load_profile_case_state(case)
        row = harness.state.grant_rows[str(ids.grant_id)]
        assert row["revoked_at"] == (
            "2026-09-22T12:00:00.000000Z" if damage == "explicit" else None
        )
    assert case == before


@pytest.mark.asyncio
async def test_current_synthetic_grant_retains_production_retirement_guards() -> None:
    case = copy.deepcopy(load_frozen_oracle()["cases"]["profile_no_web"])
    case["grant_row"]["revoked_at"] = "2026-09-22T12:00:00.000000Z"
    harness, ids, _, _ = _load_profile_case_state(case)
    staged = await harness.proposals.reload_validated_in_uow(harness.uow, ids.proposal_id)
    row = harness.state.grant_rows[str(ids.grant_id)]
    with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
        await harness.auth.require_consumed_context_in_uow(
            harness.uow, ids.grant_id, staged.validated.binding
        )
    row["consumed_at"] = None
    before = copy.deepcopy(harness.state)
    changed = harness.uow.tx.exec_driver_sql(
        "UPDATE authentication_grants SET consumed_at=? "
        "WHERE id=? AND consumed_at IS NULL AND subject_authority_generation=? "
        "AND revoked_at IS NULL",
        ("2026-09-22T12:00:00.000000Z", str(ids.grant_id), row["subject_authority_generation"]),
    )
    assert changed.rowcount == 0
    assert harness.state == before
    row.pop("revoked_at")
    with pytest.raises(PermissionError, match="^owner_authority_retirement_schema_required$"):
        await harness.auth.require_consumed_context_in_uow(
            harness.uow, ids.grant_id, staged.validated.binding
        )
    harness.seed_grant(staged.validated.binding, consumed_at=datetime(2026, 9, 22, 12, tzinfo=UTC))
    assert harness.state.grant_rows[str(ids.grant_id)]["revoked_at"] is None
    auth = await harness.auth.require_consumed_context_in_uow(
        harness.uow, ids.grant_id, staged.validated.binding
    )
    assert auth.grant_id == ids.grant_id


def test_legacy_codec_is_closed_and_lossless() -> None:
    closed = {
        "bytes": {"$bytes": "AA=="},
        "tuple": {"$tuple": [1, "two"]},
        "uuid": {"$uuid": "00000000-0000-0000-0000-000000000001"},
    }
    assert encode_lossless(decode_lossless(closed)) == closed
    assert decode_canonical_transport(canonical_transport_bytes(closed)) == closed
    allowed_enum = encode_lossless(AssuranceLevel.PASSKEY_VERIFIED)
    assert decode_lossless(allowed_enum) is AssuranceLevel.PASSKEY_VERIFIED

    unrelated_assurance = Enum("AssuranceLevel", {"FAKE": "fake"})
    with pytest.raises(TypeError, match="undeclared legacy oracle enum"):
        encode_lossless(unrelated_assurance.FAKE)

    with pytest.raises(ValueError, match="legacy oracle tag is invalid"):
        decode_lossless({"$unknown": "value"})
    with pytest.raises(ValueError, match="legacy oracle tag is invalid"):
        decode_lossless({"$bytes": "AA==", "extra": True})
    with pytest.raises(ValueError, match="legacy oracle base64 is noncanonical"):
        decode_lossless({"$bytes": "AB=="})
    with pytest.raises(ValueError, match="invalid JSON"):
        decode_canonical_transport(b'{"duplicate":1,"duplicate":2}\n')
    with pytest.raises(ValueError, match="invalid JSON"):
        decode_canonical_transport(b'{"constant":NaN}\n')
    with pytest.raises(ValueError, match="not canonical transport JSON"):
        decode_canonical_transport(b"{}")


def test_legacy_encoder_rejects_every_post_extension_search_draft() -> None:
    subject_id = UUID("00000000-0000-0000-0000-000000000002")
    draft = SearchActionDraft(
        proposal_id=UUID("00000000-0000-0000-0000-000000000100"),
        schema_version="1.0",
        action_name="search.profile_mode.change",
        resource_type="search",
        resource_id=subject_id,
        parameters_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="synthetic-search-codec-v1",
            value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        ),
        uncertainty_micros=0,
        expires_at=datetime(2026, 9, 22, 12, 4, tzinfo=UTC),
        idempotency_key=UUID("00000000-0000-0000-0000-000000000102"),
        subject_id=subject_id,
        expected_profile_version=13,
        mode="no_web",
        expected_web_consent_receipt_id=None,
    )
    with pytest.raises(ValueError, match="not exact historical shape"):
        encode_lossless(draft)

    session = draft.model_copy(
        update={
            "scope": "conversation_session",
            "target_context_session_id": UUID("00000000-0000-0000-0000-000000000103"),
            "expected_context_revision": 7,
        }
    )
    with pytest.raises(ValueError, match="not exact historical shape"):
        encode_lossless(session)

    unchecked = draft.model_copy()
    object.__setattr__(unchecked, "scope", "conversation_session")
    object.__setattr__(
        unchecked,
        "target_context_session_id",
        UUID("00000000-0000-0000-0000-000000000103"),
    )
    object.__setattr__(unchecked, "expected_context_revision", 7)
    with pytest.raises(ValueError, match="not exact historical shape"):
        encode_lossless(unchecked)
