from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime
from uuid import UUID

import pytest
from tuntun_contracts.search import SearchSourceCandidate
from tuntun_core.services.search.citation_inspection import (
    CitationInspectionPresenter,
    CitationInspectionRejected,
    CitationLinkSafety,
    HeadInspectionResult,
)
from tuntun_core.services.search.citation_registry import CitationRegistry
from tuntun_core.services.search.normalizer import SourceNormalizer
from tuntun_core.services.search.source_gate import SourceGate, ValidatedSearchSource
from tuntun_testing.fake_clock import FakeClock

NOW = datetime(2026, 9, 6, 9, 0, tzinfo=UTC)
SESSION_ID = UUID("10000000-0000-4000-8000-000000000001")
TURN_ID = UUID("20000000-0000-4000-8000-000000000001")
PUBLIC_IP = "93.184.216.34"
REDIRECT_IP = "8.8.8.8"


class Resolver:
    def __init__(self) -> None:
        self.answers: dict[str, list[tuple[str, ...]]] = defaultdict(list)
        self.calls: list[tuple[str, int]] = []

    def route(self, hostname: str, *answers: tuple[str, ...]) -> None:
        self.answers[hostname].extend(answers)

    async def resolve(self, hostname: str, port: int) -> tuple[str, ...]:
        self.calls.append((hostname, port))
        values = self.answers[hostname]
        if not values:
            raise OSError("unrouted DNS")
        return values.pop(0)


class HeadTransport:
    def __init__(self) -> None:
        self.routes: dict[str, HeadInspectionResult] = {}
        self.requests: list[tuple[str, str]] = []
        self.connections: list[tuple[str, str]] = []
        self.response_body_bytes_read = 0

    def route(
        self,
        url: str,
        *,
        status: int,
        location: str | None = None,
        connected_address: str = PUBLIC_IP,
    ) -> None:
        self.routes[url] = HeadInspectionResult(
            status_code=status,
            locations=() if location is None else (location,),
            connected_address=connected_address,
            response_body_bytes_read=0,
        )

    async def head(
        self,
        *,
        url: str,
        hostname: str,
        port: int,
        pinned_addresses: tuple[str, ...],
        timeout_seconds: float,
    ) -> HeadInspectionResult:
        assert port == 443
        assert timeout_seconds > 0
        self.requests.append(("HEAD", url))
        response = self.routes[url]
        if type(response) is not HeadInspectionResult:
            return response  # type: ignore[return-value]
        self.connections.append((response.connected_address, hostname))
        self.response_body_bytes_read += response.response_body_bytes_read
        assert (
            response.connected_address in pinned_addresses
            or response.connected_address == "1.1.1.1"
        )
        return response


def source(url: str = "https://public.example.test/c") -> ValidatedSearchSource:
    return ValidatedSearchSource(
        candidate=SearchSourceCandidate(
            schema_version="1.0",
            source_url=url,
            observed_at=NOW,
            title="Synthetic title",
            cited_text="Synthetic cited fact.",
        ),
        canonical_url=url,
        hostname="public.example.test",
        port=443,
        pinned_addresses=(PUBLIC_IP,),
    )


def case(
    *, timeout_seconds: float = 5.0
) -> tuple[CitationLinkSafety, CitationRegistry, Resolver, HeadTransport, str]:
    clock = FakeClock(NOW)
    resolver = Resolver()
    transport = HeadTransport()
    citations = CitationRegistry(
        session_id=SESSION_ID,
        clock=clock,
        provider_review_version="openai-search-review-2026-09",
        policy_version="search-policy-v1",
        token_bytes=lambda size: b"a" * size,
    )
    material = SourceNormalizer(
        commitment_root=b"n" * 32,
        key_id="search-normalization-v1",
    ).normalize(source())
    citation_id = citations.issue(turn_id=TURN_ID, sources=(material,))[0].citation_id
    safety = CitationLinkSafety(
        registry=citations,
        source_gate=SourceGate(resolver),
        transport=transport,
        clock=clock,
        timeout_seconds=timeout_seconds,
    )
    return safety, citations, resolver, transport, citation_id


@pytest.mark.asyncio
async def test_private_redirect_is_rejected_before_follow() -> None:
    safety, _, resolver, transport, citation_id = case()
    resolver.route("public.example.test", (PUBLIC_IP,))
    resolver.route("192.168.1.1", ("192.168.1.1",))
    transport.route(
        "https://public.example.test/c",
        status=302,
        location="https://192.168.1.1/admin",
    )

    with pytest.raises(CitationInspectionRejected, match="non_public_redirect"):
        await safety.inspect(citation_id, TURN_ID, SESSION_ID)

    assert transport.requests == [("HEAD", "https://public.example.test/c")]
    assert transport.connections == [(PUBLIC_IP, "public.example.test")]
    assert transport.response_body_bytes_read == 0


@pytest.mark.asyncio
async def test_presenter_turns_a_safe_authority_failure_into_rejected_copy_only() -> None:
    safety, _, resolver, transport, citation_id = case()
    resolver.route("public.example.test", (PUBLIC_IP,))
    resolver.route("192.168.1.1", ("192.168.1.1",))
    transport.route(
        "https://public.example.test/c",
        status=302,
        location="https://192.168.1.1/admin",
    )
    presenter = CitationInspectionPresenter(safety=safety)

    result = await presenter.inspect(citation_id, TURN_ID, SESSION_ID)

    assert result.status == "rejected_copy_only"
    assert result.citation_id == citation_id
    assert result.display_url == "https://public.example.test/c"
    assert result.inspected_at == NOW
    assert result.expires_at > result.inspected_at
    assert transport.requests == [("HEAD", "https://public.example.test/c")]
    assert transport.response_body_bytes_read == 0


@pytest.mark.asyncio
async def test_presenter_does_not_disclose_a_citation_outside_its_session() -> None:
    safety, _, _, transport, citation_id = case()
    presenter = CitationInspectionPresenter(safety=safety)

    with pytest.raises(CitationInspectionRejected, match="wrong_session"):
        await presenter.inspect(
            citation_id,
            TURN_ID,
            UUID("30000000-0000-4000-8000-000000000001"),
        )

    assert transport.requests == []


@pytest.mark.asyncio
async def test_public_redirect_is_freshly_resolved_pinned_and_copy_only() -> None:
    safety, _, resolver, transport, citation_id = case()
    resolver.route("public.example.test", (PUBLIC_IP,))
    resolver.route("redirect.example.test", (REDIRECT_IP,), (REDIRECT_IP,))
    transport.route(
        "https://public.example.test/c",
        status=302,
        location="https://redirect.example.test/final",
    )
    transport.route(
        "https://redirect.example.test/final",
        status=204,
        connected_address=REDIRECT_IP,
    )

    result = await safety.inspect(citation_id, TURN_ID, SESSION_ID)

    assert result.status == "validated_copy_only"
    assert result.display_url == "https://public.example.test/c"
    assert transport.requests == [
        ("HEAD", "https://public.example.test/c"),
        ("HEAD", "https://redirect.example.test/final"),
    ]
    assert transport.connections == [
        (PUBLIC_IP, "public.example.test"),
        (REDIRECT_IP, "redirect.example.test"),
    ]
    assert transport.response_body_bytes_read == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("location", "reason"),
    (
        ("http://redirect.example.test/final", "non_public_redirect"),
        ("https://user@redirect.example.test/final", "non_public_redirect"),
        ("https://redirect.example.test/final#https://192.168.1.1", "non_public_redirect"),
        (" //redirect.example.test/final", "redirect_location_invalid"),
    ),
)
async def test_unsafe_or_ambiguous_redirect_location_is_rejected(
    location: str,
    reason: str,
) -> None:
    safety, _, resolver, transport, citation_id = case()
    resolver.route("public.example.test", (PUBLIC_IP,))
    transport.route("https://public.example.test/c", status=302, location=location)

    with pytest.raises(CitationInspectionRejected, match=reason):
        await safety.inspect(citation_id, TURN_ID, SESSION_ID)

    assert transport.requests == [("HEAD", "https://public.example.test/c")]


@pytest.mark.asyncio
async def test_redirect_loop_and_sixth_hop_are_rejected_without_extra_connection() -> None:
    safety, _, resolver, transport, citation_id = case()
    resolver.route("public.example.test", (PUBLIC_IP,))
    transport.route(
        "https://public.example.test/c",
        status=302,
        location="https://public.example.test/c",
    )
    with pytest.raises(CitationInspectionRejected, match="redirect_loop"):
        await safety.inspect(citation_id, TURN_ID, SESSION_ID)
    assert len(transport.requests) == 1

    safety, _, resolver, transport, citation_id = case()
    resolver.route("public.example.test", (PUBLIC_IP,))
    for index in range(1, 7):
        hostname = f"hop{index}.example.test"
        resolver.route(hostname, (REDIRECT_IP,), (REDIRECT_IP,))
    urls = ["https://public.example.test/c"] + [
        f"https://hop{index}.example.test/path" for index in range(1, 7)
    ]
    for current, following in zip(urls[:-1], urls[1:], strict=True):
        transport.route(
            current,
            status=302,
            location=following,
            connected_address=PUBLIC_IP if current == urls[0] else REDIRECT_IP,
        )

    with pytest.raises(CitationInspectionRejected, match="redirect_hop_limit"):
        await safety.inspect(citation_id, TURN_ID, SESSION_ID)
    assert len(transport.requests) == 6
