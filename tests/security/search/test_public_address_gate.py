from __future__ import annotations

import asyncio
import socket
from datetime import UTC, datetime

import pytest
from tuntun_contracts.search import SearchSourceCandidate
from tuntun_core.adapters.network.public_resolver import SystemPublicResolver
from tuntun_core.services.search.source_gate import SourceGate, SourceRejected

NOW = datetime(2026, 9, 6, 7, 0, tzinfo=UTC)


class RecordingResolver:
    def __init__(self, *answers: tuple[str, ...]) -> None:
        self._answers = list(answers)
        self.calls: list[tuple[str, int]] = []

    async def resolve(self, hostname: str, port: int) -> tuple[str, ...]:
        self.calls.append((hostname, port))
        if not self._answers:
            raise AssertionError("unexpected resolver call")
        return self._answers.pop(0)


def candidate(url: str = "https://Public.Example.test/article?q=1") -> SearchSourceCandidate:
    return SearchSourceCandidate(
        schema_version="1.0",
        source_url=url,
        title="Synthetic title",
        cited_text="Synthetic cited text",
        observed_at=NOW,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "address",
    (
        "127.0.0.1",
        "::1",
        "10.0.0.4",
        "172.16.1.2",
        "192.168.1.1",
        "169.254.169.254",
        "224.0.0.1",
        "0.0.0.0",
        "100.64.0.1",
        "192.0.2.1",
        "2001:db8::1",
        "::ffff:127.0.0.1",
    ),
)
async def test_non_public_addresses_are_rejected(address: str) -> None:
    resolver = RecordingResolver((address,))

    with pytest.raises(SourceRejected, match="non_public_address"):
        await SourceGate(resolver).validate(candidate())

    assert resolver.calls == [("public.example.test", 443)]


@pytest.mark.asyncio
async def test_mixed_public_and_private_resolution_is_rejected() -> None:
    resolver = RecordingResolver(("93.184.216.34", "192.168.1.1"))

    with pytest.raises(SourceRejected, match="non_public_address"):
        await SourceGate(resolver).validate(candidate())


@pytest.mark.asyncio
async def test_source_is_canonicalized_and_bound_to_every_public_address() -> None:
    resolver = RecordingResolver(
        ("2606:2800:220:1:248:1893:25c8:1946", "93.184.216.34", "93.184.216.34")
    )

    source = await SourceGate(resolver).validate(candidate())

    assert source.canonical_url == "https://public.example.test/article?q=1"
    assert source.hostname == "public.example.test"
    assert source.port == 443
    assert source.pinned_addresses == (
        "93.184.216.34",
        "2606:2800:220:1:248:1893:25c8:1946",
    )
    assert source.candidate == candidate()


@pytest.mark.asyncio
async def test_tracking_parameters_are_removed_without_reordering_real_query_fields() -> None:
    resolver = RecordingResolver(("93.184.216.34",))

    source = await SourceGate(resolver).validate(
        candidate(
            "https://public.example.test/article?utm_source=mail&q=first&"
            "GCLID=tracking&q=second&utm%5Fmedium=email"
        )
    )

    assert source.canonical_url == "https://public.example.test/article?q=first&q=second"


@pytest.mark.asyncio
async def test_unicode_and_spaces_are_canonicalized_to_an_ascii_request_url() -> None:
    resolver = RecordingResolver(("93.184.216.34",))

    source = await SourceGate(resolver).validate(
        candidate("https://public.example.test/हिंदी लेख?q=हिंदी value")
    )

    assert source.canonical_url == (
        "https://public.example.test/"
        "%E0%A4%B9%E0%A4%BF%E0%A4%82%E0%A4%A6%E0%A5%80%20"
        "%E0%A4%B2%E0%A5%87%E0%A4%96?"
        "q=%E0%A4%B9%E0%A4%BF%E0%A4%82%E0%A4%A6%E0%A5%80%20value"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "url",
    (
        "http://public.example.test/article",
        "https://user@public.example.test/article",
        "https://public.example.test:444/article",
        "https://%31%32%37.0.0.1/article",
        "https://public.example.test\\@127.0.0.1/article",
        "https://[fe80::1%25en0]/article",
        "https://public.example.test/article#fragment",
    ),
)
async def test_ambiguous_or_non_https_url_is_rejected_before_dns(url: str) -> None:
    resolver = RecordingResolver(("93.184.216.34",))

    with pytest.raises(SourceRejected, match="source_url_invalid"):
        await SourceGate(resolver).validate(candidate(url))

    assert resolver.calls == []


@pytest.mark.asyncio
async def test_empty_dns_answer_fails_closed() -> None:
    resolver = RecordingResolver(())

    with pytest.raises(SourceRejected, match="dns_resolution_invalid"):
        await SourceGate(resolver).validate(candidate())


@pytest.mark.asyncio
async def test_dns_rebinding_is_rejected_before_connection() -> None:
    resolver = RecordingResolver(("93.184.216.34",), ("93.184.216.35",))
    gate = SourceGate(resolver)
    source = await gate.validate(candidate())

    with pytest.raises(SourceRejected, match="dns_resolution_changed"):
        await gate.require_current_resolution(source)

    assert resolver.calls == [
        ("public.example.test", 443),
        ("public.example.test", 443),
    ]


@pytest.mark.asyncio
async def test_same_resolution_set_in_different_order_remains_bound() -> None:
    resolver = RecordingResolver(
        ("93.184.216.34", "2606:2800:220:1:248:1893:25c8:1946"),
        ("2606:2800:220:1:248:1893:25c8:1946", "93.184.216.34"),
    )
    gate = SourceGate(resolver)
    source = await gate.validate(candidate())

    assert await gate.require_current_resolution(source) == source.pinned_addresses


@pytest.mark.asyncio
async def test_system_public_resolver_requests_tcp_and_returns_the_complete_canonical_set() -> None:
    calls: list[tuple[object, ...]] = []

    async def lookup(
        hostname: str,
        port: int,
        *,
        family: int,
        type: int,
        proto: int,
        flags: int,
    ) -> list[tuple[int, int, int, str, tuple[object, ...]]]:
        calls.append((hostname, port, family, type, proto, flags))
        return [
            (
                socket.AF_INET6,
                socket.SOCK_STREAM,
                socket.IPPROTO_TCP,
                "",
                ("2606:2800:220:1:248:1893:25c8:1946", 443, 0, 0),
            ),
            (
                socket.AF_INET,
                socket.SOCK_STREAM,
                socket.IPPROTO_TCP,
                "",
                ("93.184.216.34", 443),
            ),
            (
                socket.AF_INET,
                socket.SOCK_STREAM,
                socket.IPPROTO_TCP,
                "",
                ("93.184.216.34", 443),
            ),
        ]

    addresses = await SystemPublicResolver(lookup=lookup).resolve("public.example.test", 443)

    assert calls == [
        (
            "public.example.test",
            443,
            socket.AF_UNSPEC,
            socket.SOCK_STREAM,
            socket.IPPROTO_TCP,
            0,
        )
    ]
    assert addresses == (
        "93.184.216.34",
        "2606:2800:220:1:248:1893:25c8:1946",
    )


@pytest.mark.asyncio
async def test_system_public_resolver_cancels_a_lookup_at_its_deadline() -> None:
    cancelled = asyncio.Event()

    async def lookup(*args: object, **kwargs: object) -> list[object]:
        del args, kwargs
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()
        return []

    resolver = SystemPublicResolver(lookup=lookup, timeout_seconds=0.01)

    with pytest.raises(OSError, match="dns_resolution_timeout"):
        await resolver.resolve("public.example.test", 443)

    assert cancelled.is_set()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "answer",
    (
        [],
        [(socket.AF_UNSPEC, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("93.184.216.34", 443))],
        [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("not-an-address", 443))],
        [
            (
                socket.AF_INET6,
                socket.SOCK_STREAM,
                socket.IPPROTO_TCP,
                "",
                ("93.184.216.34", 443, 0, 0),
            )
        ],
    ),
)
async def test_system_public_resolver_rejects_incomplete_or_malformed_answers(
    answer: list[tuple[object, ...]],
) -> None:
    async def lookup(*args: object, **kwargs: object) -> list[tuple[object, ...]]:
        del args, kwargs
        return answer

    with pytest.raises(OSError, match="dns_resolution_invalid"):
        await SystemPublicResolver(lookup=lookup).resolve("public.example.test", 443)


@pytest.mark.asyncio
async def test_default_system_resolver_reaches_the_source_gate_for_localhost() -> None:
    with pytest.raises(SourceRejected, match="non_public_address"):
        await SourceGate(SystemPublicResolver()).validate(candidate("https://localhost/article"))
