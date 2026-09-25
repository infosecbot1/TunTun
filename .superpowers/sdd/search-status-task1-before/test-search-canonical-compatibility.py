from __future__ import annotations

import copy
import hashlib
import json
import os
from datetime import UTC, datetime
from enum import Enum
from typing import cast
from uuid import UUID

import pytest
from tuntun_contracts.actions import SearchActionDraft
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AssuranceLevel

from tests.fixtures.search_canonical_compatibility import (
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
async def test_synthetic_authority_and_source_boundaries_deny_context_mismatch() -> None:
    await verify_synthetic_authority_boundary_denials()
    await verify_synthetic_source_context_mismatch_denial()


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


def test_legacy_encoder_rejects_future_session_shaped_search_draft() -> None:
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
    assert type(decode_lossless(encode_lossless(draft))) is SearchActionDraft

    unchecked = draft.model_copy()
    object.__setattr__(unchecked, "scope", "session")
    object.__setattr__(
        unchecked,
        "target_context_session_id",
        UUID("00000000-0000-0000-0000-000000000103"),
    )
    object.__setattr__(unchecked, "expected_context_revision", 7)
    with pytest.raises(ValueError, match="not exact historical shape"):
        encode_lossless(unchecked)
