from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from tuntun_contracts.search import SearchSourceCandidate
from tuntun_core.services.search.citation_registry import CitationRegistry, CitationRejected
from tuntun_core.services.search.normalizer import NormalizedSourceMaterial, SourceNormalizer
from tuntun_core.services.search.source_gate import ValidatedSearchSource
from tuntun_testing.fake_clock import FakeClock

NOW = datetime(2026, 9, 6, 8, 0, tzinfo=UTC)
SESSION_A = UUID("10000000-0000-4000-8000-000000000001")
SESSION_B = UUID("10000000-0000-4000-8000-000000000002")
TURN_A = UUID("20000000-0000-4000-8000-000000000001")
TURN_B = UUID("20000000-0000-4000-8000-000000000002")


class TokenBytes:
    def __init__(self, values: tuple[bytes, ...]) -> None:
        self._values: Iterator[bytes] = iter(values)

    def __call__(self, size: int) -> bytes:
        assert size == 24
        return next(self._values)


def material(
    *,
    url: str = "https://public.example.test/article?topic=reachy",
    text: str = "A bounded synthetic fact.",
    observed_at: datetime = NOW,
) -> NormalizedSourceMaterial:
    source = ValidatedSearchSource(
        candidate=SearchSourceCandidate(
            schema_version="1.0",
            source_url=url,
            title="Synthetic title",
            cited_text=text,
            observed_at=observed_at,
        ),
        canonical_url=url,
        hostname="public.example.test",
        port=443,
        pinned_addresses=("93.184.216.34",),
    )
    return SourceNormalizer(
        commitment_root=b"n" * 32,
        key_id="search-normalization-v1",
    ).normalize(source)


def registry(
    clock: FakeClock,
    *tokens: bytes,
    session_id: UUID = SESSION_A,
) -> CitationRegistry:
    return CitationRegistry(
        session_id=session_id,
        clock=clock,
        provider_review_version="openai-search-review-2026-09",
        policy_version="search-policy-v1",
        token_bytes=TokenBytes(tokens or (b"a" * 24,)),
    )


def test_issued_citation_is_opaque_and_binds_private_source_material() -> None:
    clock = FakeClock(NOW)
    source = material()
    citations = registry(clock, b"a" * 24).issue(turn_id=TURN_A, sources=(source,))

    assert len(citations) == 1
    citation = citations[0]
    assert citation.citation_id == "YWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFh"
    assert "public.example.test" not in citation.citation_id
    assert citation.source_commitment == source.source_commitment
    assert citation.domain_commitment == source.domain_commitment
    assert citation.normalized_text == source.normalized_text
    assert citation.observed_at == NOW
    assert citation.valid_until == NOW + timedelta(minutes=10)


def test_retired_citation_id_cannot_alias_a_later_turn() -> None:
    clock = FakeClock(NOW)
    citations = registry(clock, b"a" * 24, b"a" * 24, b"b" * 24)
    first = citations.issue(turn_id=TURN_A, sources=(material(),))[0]

    second = citations.issue(
        turn_id=TURN_B,
        sources=(material(observed_at=clock.now()),),
    )[0]

    assert second.citation_id != first.citation_id
    with pytest.raises(CitationRejected, match="unknown_citation"):
        citations.resolve_for_inspection(
            citation_id=first.citation_id,
            turn_id=TURN_A,
            session_id=SESSION_A,
        )


def test_cross_turn_cross_session_unknown_duplicate_and_wrong_revision_are_rejected() -> None:
    clock = FakeClock(NOW)
    citations = registry(clock, b"a" * 24)
    issued = citations.issue(turn_id=TURN_A, sources=(material(),))
    citation_id = issued[0].citation_id

    assert (
        citations.validate(
            turn_id=TURN_A,
            session_id=SESSION_A,
            citation_ids=(citation_id,),
            provider_review_version="openai-search-review-2026-09",
            policy_version="search-policy-v1",
        )
        == issued
    )
    with pytest.raises(CitationRejected, match="wrong_turn"):
        citations.validate(
            turn_id=TURN_B,
            session_id=SESSION_A,
            citation_ids=(citation_id,),
        )
    with pytest.raises(CitationRejected, match="wrong_session"):
        citations.validate(
            turn_id=TURN_A,
            session_id=SESSION_B,
            citation_ids=(citation_id,),
        )
    with pytest.raises(CitationRejected, match="unknown_citation"):
        citations.validate(
            turn_id=TURN_A,
            session_id=SESSION_A,
            citation_ids=("unknown-citation-000000000000",),
        )
    with pytest.raises(CitationRejected, match="duplicate_citation"):
        citations.validate(
            turn_id=TURN_A,
            session_id=SESSION_A,
            citation_ids=(citation_id, citation_id),
        )
    with pytest.raises(CitationRejected, match="provider_review_changed"):
        citations.validate(
            turn_id=TURN_A,
            session_id=SESSION_A,
            citation_ids=(citation_id,),
            provider_review_version="changed-review",
        )
    with pytest.raises(CitationRejected, match="policy_changed"):
        citations.validate(
            turn_id=TURN_A,
            session_id=SESSION_A,
            citation_ids=(citation_id,),
            policy_version="changed-policy",
        )


def test_expiry_equality_turn_replacement_dismissal_and_privacy_close_fail_closed() -> None:
    clock = FakeClock(NOW)
    citations = registry(clock, b"a" * 24, b"b" * 24, b"c" * 24)
    first = citations.issue(turn_id=TURN_A, sources=(material(),))[0]

    clock.advance(timedelta(minutes=10))
    with pytest.raises(CitationRejected, match="citation_expired"):
        citations.validate(
            turn_id=TURN_A,
            session_id=SESSION_A,
            citation_ids=(first.citation_id,),
        )

    current = citations.issue(
        turn_id=TURN_B,
        sources=(material(observed_at=clock.now()),),
    )[0]
    with pytest.raises(CitationRejected, match="unknown_citation"):
        citations.validate(
            turn_id=TURN_A,
            session_id=SESSION_A,
            citation_ids=(first.citation_id,),
        )

    citations.dismiss(turn_id=TURN_B)
    with pytest.raises(CitationRejected, match="unknown_citation"):
        citations.resolve_for_inspection(
            citation_id=current.citation_id,
            turn_id=TURN_B,
            session_id=SESSION_A,
        )

    final = citations.issue(
        turn_id=TURN_B,
        sources=(material(observed_at=clock.now()),),
    )[0]
    citations.close(reason="privacy_shield")
    with pytest.raises(CitationRejected, match="registry_closed:privacy_shield"):
        citations.resolve_for_inspection(
            citation_id=final.citation_id,
            turn_id=TURN_B,
            session_id=SESSION_A,
        )
    with pytest.raises(CitationRejected, match="registry_closed:privacy_shield"):
        citations.issue(
            turn_id=TURN_B,
            sources=(material(observed_at=clock.now()),),
        )


def test_issue_is_atomic_when_token_generation_collides_or_source_is_stale() -> None:
    clock = FakeClock(NOW)
    duplicate = b"a" * 24
    citations = registry(clock, *(duplicate for _ in range(18)))

    with pytest.raises(CitationRejected, match="citation_id_collision"):
        citations.issue(
            turn_id=TURN_A,
            sources=(
                material(url="https://public.example.test/a"),
                material(url="https://public.example.test/b"),
            ),
        )
    assert citations.count == 0

    stale = registry(clock, b"c" * 24)
    with pytest.raises(CitationRejected, match="source_observation_stale"):
        stale.issue(
            turn_id=TURN_A,
            sources=(material(observed_at=NOW - timedelta(minutes=10)),),
        )
    assert stale.count == 0


def test_inspection_resolution_returns_only_current_immutable_record() -> None:
    clock = FakeClock(NOW)
    source = material()
    citations = registry(clock, b"a" * 24)
    issued = citations.issue(turn_id=TURN_A, sources=(source,))[0]

    record = citations.resolve_for_inspection(
        citation_id=issued.citation_id,
        turn_id=TURN_A,
        session_id=SESSION_A,
    )

    assert record.excerpt == issued
    assert record.source == source.source
    assert record.text_commitment == source.text_commitment
    assert record.provider_review_version == "openai-search-review-2026-09"
    assert record.policy_version == "search-policy-v1"
    assert source.source.canonical_url not in repr(record)
    assert source.normalized_text not in repr(record)


def test_post_presentation_minimization_retains_only_link_capability_and_commitments() -> None:
    clock = FakeClock(NOW)
    source = material(text="Ephemeral normalized source body.")
    citations = registry(clock, b"a" * 24)
    issued = citations.issue(turn_id=TURN_A, sources=(source,))[0]

    citations.minimize_after_presentation(turn_id=TURN_A)
    record = citations.resolve_for_inspection(
        citation_id=issued.citation_id,
        turn_id=TURN_A,
        session_id=SESSION_A,
    )

    assert record.source.canonical_url == source.source.canonical_url
    assert record.source.pinned_addresses == source.source.pinned_addresses
    assert record.source.candidate.cited_text is None
    assert record.excerpt.normalized_text == ""
    assert record.excerpt.source_commitment == source.source_commitment
    assert record.excerpt.domain_commitment == source.domain_commitment
    assert record.text_commitment == source.text_commitment
    assert "Ephemeral normalized source body." not in repr(record)


@pytest.mark.parametrize("reason", ("arbitrary", "privacy\nshield", "", " cancel"))
def test_close_reason_is_a_closed_non_content_code(reason: str) -> None:
    citations = registry(FakeClock(NOW), b"a" * 24)

    with pytest.raises(ValueError, match="close reason invalid"):
        citations.close(reason=reason)
