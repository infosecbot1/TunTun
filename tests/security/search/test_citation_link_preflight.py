from __future__ import annotations

import asyncio
from collections import deque
from datetime import timedelta

import pytest
from tuntun_core.adapters.network import bodyless_link_preflight as preflight_module
from tuntun_core.adapters.network.bodyless_link_preflight import (
    BodylessPreflightError,
    PinnedBodylessHeadTransport,
    SystemPinnedTlsConnector,
)
from tuntun_core.services.search.citation_inspection import (
    CitationInspectionRejected,
    HeadInspectionResult,
)

from tests.security.search.test_redirect_gate import (
    PUBLIC_IP,
    REDIRECT_IP,
    SESSION_ID,
    TURN_ID,
    case,
)


@pytest.mark.asyncio
async def test_dns_drift_and_connection_address_mismatch_fail_before_next_hop() -> None:
    safety, _, resolver, transport, citation_id = case()
    resolver.route("public.example.test", (REDIRECT_IP,))
    transport.route("https://public.example.test/c", status=200)

    with pytest.raises(CitationInspectionRejected, match="dns_resolution_changed"):
        await safety.inspect(citation_id, TURN_ID, SESSION_ID)
    assert transport.requests == []

    safety, _, resolver, transport, citation_id = case()
    resolver.route("public.example.test", (PUBLIC_IP,))
    transport.route(
        "https://public.example.test/c",
        status=200,
        connected_address="1.1.1.1",
    )
    with pytest.raises(CitationInspectionRejected, match="connection_address_mismatch"):
        await safety.inspect(citation_id, TURN_ID, SESSION_ID)
    assert transport.requests == [("HEAD", "https://public.example.test/c")]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "reason"),
    (
        (405, "head_unsupported"),
        (501, "head_unsupported"),
        (404, "head_rejected"),
        (304, "redirect_status_invalid"),
    ),
)
async def test_head_failure_never_falls_back_to_get(status: int, reason: str) -> None:
    safety, _, resolver, transport, citation_id = case()
    resolver.route("public.example.test", (PUBLIC_IP,))
    transport.route("https://public.example.test/c", status=status)

    with pytest.raises(CitationInspectionRejected, match=reason):
        await safety.inspect(citation_id, TURN_ID, SESSION_ID)

    assert transport.requests == [("HEAD", "https://public.example.test/c")]
    assert transport.response_body_bytes_read == 0


@pytest.mark.asyncio
async def test_body_read_evidence_and_malformed_transport_result_fail_closed() -> None:
    safety, _, resolver, transport, citation_id = case()
    resolver.route("public.example.test", (PUBLIC_IP,))
    transport.routes["https://public.example.test/c"] = HeadInspectionResult(
        status_code=200,
        locations=(),
        connected_address=PUBLIC_IP,
        response_body_bytes_read=1,
    )
    with pytest.raises(CitationInspectionRejected, match="response_body_observed"):
        await safety.inspect(citation_id, TURN_ID, SESSION_ID)

    safety, _, resolver, transport, citation_id = case()
    resolver.route("public.example.test", (PUBLIC_IP,))
    transport.routes["https://public.example.test/c"] = object()  # type: ignore[assignment]
    with pytest.raises(CitationInspectionRejected, match="transport_result_invalid"):
        await safety.inspect(citation_id, TURN_ID, SESSION_ID)


@pytest.mark.asyncio
async def test_privacy_close_during_head_discards_late_result() -> None:
    safety, citations, resolver, transport, citation_id = case()
    resolver.route("public.example.test", (PUBLIC_IP,))

    original_head = transport.head

    async def closing_head(**kwargs: object) -> HeadInspectionResult:
        result = await original_head(**kwargs)  # type: ignore[arg-type]
        citations.close(reason="privacy_shield")
        return result

    transport.head = closing_head  # type: ignore[method-assign]
    transport.route("https://public.example.test/c", status=200)

    with pytest.raises(CitationInspectionRejected, match="registry_closed:privacy_shield"):
        await safety.inspect(citation_id, TURN_ID, SESSION_ID)
    assert transport.requests == [("HEAD", "https://public.example.test/c")]


@pytest.mark.asyncio
async def test_total_deadline_is_rechecked_after_transport() -> None:
    safety, _, resolver, transport, citation_id = case()
    resolver.route("public.example.test", (PUBLIC_IP,))
    original_head = transport.head

    async def slow_head(**kwargs: object) -> HeadInspectionResult:
        result = await original_head(**kwargs)  # type: ignore[arg-type]
        safety.clock.advance(timedelta(seconds=5))
        return result

    transport.head = slow_head  # type: ignore[method-assign]
    transport.route("https://public.example.test/c", status=200)

    with pytest.raises(CitationInspectionRejected, match="inspection_timeout"):
        await safety.inspect(citation_id, TURN_ID, SESSION_ID)


@pytest.mark.asyncio
async def test_transport_timeout_is_reported_as_inspection_timeout() -> None:
    safety, _, resolver, transport, citation_id = case()
    resolver.route("public.example.test", (PUBLIC_IP,))

    async def timeout_head(**_kwargs: object) -> HeadInspectionResult:
        raise TimeoutError("scripted timeout")

    transport.head = timeout_head  # type: ignore[method-assign]

    with pytest.raises(CitationInspectionRejected, match="inspection_timeout"):
        await safety.inspect(citation_id, TURN_ID, SESSION_ID)


@pytest.mark.asyncio
@pytest.mark.parametrize("blocked_boundary", ("dns", "head"))
async def test_service_deadline_cancels_a_stalled_boundary(
    blocked_boundary: str,
) -> None:
    safety, _, resolver, transport, citation_id = case(timeout_seconds=0.01)
    cancelled = asyncio.Event()

    async def stall(*_args: object, **_kwargs: object) -> object:
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()

    if blocked_boundary == "dns":
        resolver.resolve = stall  # type: ignore[method-assign,assignment]
    else:
        resolver.route("public.example.test", (PUBLIC_IP,))
        transport.head = stall  # type: ignore[method-assign,assignment]

    with pytest.raises(CitationInspectionRejected, match="inspection_timeout"):
        await asyncio.wait_for(
            safety.inspect(citation_id, TURN_ID, SESSION_ID),
            timeout=0.25,
        )

    assert cancelled.is_set()


class Reader:
    def __init__(self, *lines: bytes) -> None:
        self.lines = deque(lines)
        self.calls = 0

    async def readline(self) -> bytes:
        self.calls += 1
        return self.lines.popleft() if self.lines else b""


class Writer:
    def __init__(
        self,
        peer: str,
        *,
        peer_port: int = 443,
        drain_error: BaseException | None = None,
    ) -> None:
        self.peer = peer
        self.peer_port = peer_port
        self.drain_error = drain_error
        self.writes: list[bytes] = []
        self.closed = False

    def write(self, value: bytes) -> None:
        self.writes.append(value)

    async def drain(self) -> None:
        if self.drain_error is not None:
            raise self.drain_error

    def get_extra_info(self, name: str) -> object:
        if name == "peername":
            return (self.peer, self.peer_port)
        if name == "ssl_object":
            return object()
        return None

    def close(self) -> None:
        self.closed = True


class Connector:
    def __init__(self, *outcomes: object) -> None:
        self.outcomes = deque(outcomes)
        self.calls: list[tuple[str, str, int, float, int]] = []

    async def open(
        self,
        *,
        hostname: str,
        address: str,
        port: int,
        timeout_seconds: float,
        read_limit: int,
    ) -> tuple[Reader, Writer]:
        self.calls.append((hostname, address, port, timeout_seconds, read_limit))
        outcome = self.outcomes.popleft()
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome  # type: ignore[return-value]


@pytest.mark.asyncio
async def test_real_transport_emits_only_minimal_head_and_never_reads_body() -> None:
    reader = Reader(
        b"HTTP/1.1 302 Found\r\n",
        b"Location: https://redirect.example.test/final\r\n",
        b"\r\n",
        b"secret body that must remain unread",
    )
    writer = Writer(PUBLIC_IP)
    connector = Connector((reader, writer))
    transport = PinnedBodylessHeadTransport(connector=connector)

    result = await transport.head(
        url="https://public.example.test/c?q=1",
        hostname="public.example.test",
        port=443,
        pinned_addresses=(PUBLIC_IP,),
        timeout_seconds=2.0,
    )

    assert result.status_code == 302
    assert result.locations == ("https://redirect.example.test/final",)
    assert result.connected_address == PUBLIC_IP
    assert result.response_body_bytes_read == 0
    assert reader.calls == 3
    assert tuple(reader.lines) == (b"secret body that must remain unread",)
    request = b"".join(writer.writes)
    assert request.startswith(b"HEAD /c?q=1 HTTP/1.1\r\n")
    assert request.count(b"\r\nHost: public.example.test\r\n") == 1
    assert b"Cookie:" not in request
    assert b"Authorization:" not in request
    assert b"Proxy-Authorization:" not in request
    assert b"GET " not in request
    assert writer.closed


@pytest.mark.asyncio
async def test_transport_tries_only_validated_pins_and_verifies_actual_peer() -> None:
    reader = Reader(b"HTTP/1.1 204 No Content\r\n", b"\r\n")
    writer = Writer(REDIRECT_IP)
    connector = Connector(OSError("first address unavailable"), (reader, writer))
    transport = PinnedBodylessHeadTransport(connector=connector)

    result = await transport.head(
        url="https://public.example.test/c",
        hostname="public.example.test",
        port=443,
        pinned_addresses=(PUBLIC_IP, REDIRECT_IP),
        timeout_seconds=2.0,
    )

    assert result.connected_address == REDIRECT_IP
    assert [call[1] for call in connector.calls] == [PUBLIC_IP, REDIRECT_IP]

    mismatch_reader = Reader(b"HTTP/1.1 200 OK\r\n", b"\r\n")
    mismatch_writer = Writer("1.1.1.1")
    with pytest.raises(BodylessPreflightError, match="connection_address_mismatch"):
        await PinnedBodylessHeadTransport(
            connector=Connector((mismatch_reader, mismatch_writer))
        ).head(
            url="https://public.example.test/c",
            hostname="public.example.test",
            port=443,
            pinned_addresses=(PUBLIC_IP,),
            timeout_seconds=2.0,
        )
    assert mismatch_writer.closed

    wrong_port_reader = Reader(b"HTTP/1.1 200 OK\r\n", b"\r\n")
    wrong_port_writer = Writer(PUBLIC_IP, peer_port=8443)
    with pytest.raises(BodylessPreflightError, match="connection_address_mismatch"):
        await PinnedBodylessHeadTransport(
            connector=Connector((wrong_port_reader, wrong_port_writer))
        ).head(
            url="https://public.example.test/c",
            hostname="public.example.test",
            port=443,
            pinned_addresses=(PUBLIC_IP,),
            timeout_seconds=2.0,
        )
    assert wrong_port_writer.closed


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "lines",
    (
        (b"HTTP/1.1 200 OK\r\n", b" folded: bad\r\n", b"\r\n"),
        (b"HTTP/1.1 200 OK\r\n", b"Bad Header: x\r\n", b"\r\n"),
        (b"HTTP/1.1 two OK\r\n", b"\r\n"),
        (b"HTTP/1.1 200 OK\r\n", b"Location: \xff\r\n", b"\r\n"),
    ),
)
async def test_malformed_response_headers_fail_closed_and_release_connection(
    lines: tuple[bytes, ...],
) -> None:
    reader = Reader(*lines)
    writer = Writer(PUBLIC_IP)
    transport = PinnedBodylessHeadTransport(connector=Connector((reader, writer)))

    with pytest.raises(BodylessPreflightError, match="response_invalid"):
        await transport.head(
            url="https://public.example.test/c",
            hostname="public.example.test",
            port=443,
            pinned_addresses=(PUBLIC_IP,),
            timeout_seconds=2.0,
        )
    assert writer.closed


@pytest.mark.asyncio
async def test_transport_cancellation_closes_connection_and_propagates() -> None:
    reader = Reader(b"HTTP/1.1 200 OK\r\n", b"\r\n")
    writer = Writer(PUBLIC_IP, drain_error=asyncio.CancelledError())
    transport = PinnedBodylessHeadTransport(connector=Connector((reader, writer)))

    with pytest.raises(asyncio.CancelledError):
        await transport.head(
            url="https://public.example.test/c",
            hostname="public.example.test",
            port=443,
            pinned_addresses=(PUBLIC_IP,),
            timeout_seconds=2.0,
        )
    assert writer.closed


@pytest.mark.asyncio
async def test_transport_rejects_private_or_ambiguous_inputs_before_connect() -> None:
    connector = Connector()
    transport = PinnedBodylessHeadTransport(connector=connector)

    for url, hostname, pins in (
        ("http://public.example.test/c", "public.example.test", (PUBLIC_IP,)),
        ("https://user@public.example.test/c", "public.example.test", (PUBLIC_IP,)),
        ("https://public.example.test/c", "other.example.test", (PUBLIC_IP,)),
        ("https://public.example.test/c", "public.example.test", ("127.0.0.1",)),
    ):
        with pytest.raises(BodylessPreflightError, match="request_invalid"):
            await transport.head(
                url=url,
                hostname=hostname,
                port=443,
                pinned_addresses=pins,
                timeout_seconds=2.0,
            )
    assert connector.calls == []

    with pytest.raises(BodylessPreflightError, match="request_invalid"):
        await transport.head(
            url="https://public.example.test/\ud800",
            hostname="public.example.test",
            port=443,
            pinned_addresses=(PUBLIC_IP,),
            timeout_seconds=2.0,
        )
    assert connector.calls == []


@pytest.mark.asyncio
async def test_system_connector_closes_socket_when_nonblocking_setup_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class BrokenSocket:
        def __init__(self) -> None:
            self.closed = False

        def setblocking(self, _enabled: bool) -> None:
            raise OSError("scripted setup failure")

        def close(self) -> None:
            self.closed = True

    owned = BrokenSocket()
    monkeypatch.setattr(preflight_module.socket, "socket", lambda *_args: owned)

    with pytest.raises(OSError, match="scripted setup failure"):
        await SystemPinnedTlsConnector().open(
            hostname="public.example.test",
            address=PUBLIC_IP,
            port=443,
            timeout_seconds=2.0,
            read_limit=8_194,
        )
    assert owned.closed
