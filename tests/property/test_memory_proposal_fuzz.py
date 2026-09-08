from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import TypeAdapter, ValidationError
from tuntun_contracts.base import ContractParseError, parse_bounded_json_value
from tuntun_contracts.memory import MemoryProposalDraft
from tuntun_contracts.provider import ProviderResponseReceipt
from tuntun_core.services.providers.output_validator import (
    ProposalMapper,
    ProviderMemoryIntent,
)
from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt

_ADAPTER: TypeAdapter[ProviderMemoryIntent] = TypeAdapter(ProviderMemoryIntent)
_FORBIDDEN = {
    "proposal_id",
    "household_id",
    "subject_id",
    "target_memory_id",
    "source_receipt_ids",
    "parameters_commitment",
    "idempotency_key",
}
_NOW = datetime(2026, 9, 7, tzinfo=UTC)


@given(data=st.binary(max_size=262_144))
@settings(max_examples=80, deadline=None)
def test_provider_memory_intent_is_closed_pseudonymous_or_typed_reject(
    data: bytes,
) -> None:
    try:
        parse_bounded_json_value(data, max_bytes=262_144)
        value = _ADAPTER.validate_json(data, strict=True)
    except (ContractParseError, ValidationError, TypeError, ValueError, UnicodeError):
        return

    assert _FORBIDDEN.isdisjoint(value.model_dump(mode="json"))


def _verified_receipt() -> VerifiedProviderResponseReceipt:
    from tuntun_contracts.base import Commitment

    return VerifiedProviderResponseReceipt(
        ProviderResponseReceipt(
            receipt_id=UUID(int=1),
            request_id=UUID(int=2),
            attempt_id=UUID(int=3),
            authorization_id=UUID(int=4),
            household_id=UUID(int=5),
            subject_id=UUID(int=6),
            session_id=UUID(int=7),
            turn_id=UUID(int=8),
            provider="openai",
            model="gpt-5.6-sol",
            output_schema_version="assistant-turn-v1",
            response_commitment=Commitment(
                algorithm="HMAC-SHA-256",
                key_id="response-hmac-v1",
                value_b64="A" * 43 + "=",
            ),
            receipt_hmac_key_id="response-hmac-v1",
            receipt_hmac_b64="A" * 43 + "=",
            produced_at=_NOW,
        )
    )


@given(
    unknown_ref=st.from_regex(r"subject:[a-z0-9_-]{1,32}", fullmatch=True).filter(
        lambda value: value != "subject:issued"
    )
)
@settings(max_examples=60, deadline=None)
def test_mapper_rejects_every_unissued_subject_reference(unknown_ref: str) -> None:
    verified = _verified_receipt()

    class Refs:
        def subject(self, ref: str, **binding: object) -> UUID:
            _ = binding
            if ref != "subject:issued":
                raise LookupError("unissued provider subject reference")
            return UUID(int=6)

        def profile_class(self, subject_id: UUID, **binding: object) -> str:
            _ = (subject_id, binding)
            return "adult"

    class Provenance:
        def attach(self, *args: object) -> None:
            _ = args

    intent = _ADAPTER.validate_python(
        {
            "kind": "remember_preference",
            "subject_ref": unknown_ref,
            "category": "food",
            "key": "spice",
            "value": "mild",
            "confidence_micros": 900_000,
            "reason": "asked",
        }
    )
    mapper = ProposalMapper(
        Refs(),
        Provenance(),
        verified,
        b"k" * 32,
        "proposal-hmac-v1",
        object(),
    )

    with pytest.raises((LookupError, PermissionError)):
        mapper.map_memory(
            intent,
            verified.receipt.household_id,
            verified.receipt.subject_id,
            verified.receipt.session_id,
            verified.receipt.turn_id,
        )


def test_mapper_is_only_internal_memory_draft_boundary() -> None:
    verified = _verified_receipt()

    class Refs:
        def subject(self, ref: str, **binding: object) -> UUID:
            _ = binding
            if ref != "subject:issued":
                raise LookupError("unissued provider subject reference")
            return UUID(int=6)

        def profile_class(self, subject_id: UUID, **binding: object) -> str:
            _ = (subject_id, binding)
            return "adult"

    class Provenance:
        def attach(self, *args: object) -> None:
            _ = args

    intent = _ADAPTER.validate_python(
        {
            "kind": "remember_preference",
            "subject_ref": "subject:issued",
            "category": "food",
            "key": "spice",
            "value": "mild",
            "confidence_micros": 900_000,
            "reason": "asked",
        }
    )
    value = ProposalMapper(
        Refs(),
        Provenance(),
        verified,
        b"k" * 32,
        "proposal-hmac-v1",
        object(),
    ).map_memory(
        intent,
        verified.receipt.household_id,
        verified.receipt.subject_id,
        verified.receipt.session_id,
        verified.receipt.turn_id,
    )

    assert type(value) is MemoryProposalDraft
    assert value.household_id == verified.receipt.household_id
    assert value.source_receipt_ids == (verified.receipt.receipt_id,)
