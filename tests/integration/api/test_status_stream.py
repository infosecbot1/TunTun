from __future__ import annotations

import asyncio
import base64
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI
from starlette.requests import Request
from tuntun_contracts.base import canonical_bytes
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.api.middleware import OwnerApiBoundaryConfig, OwnerApiSecurityMiddleware
from tuntun_core.api.owner_auth import (
    LoopbackProofRequest,
    LoopbackProofVerification,
    OwnerAuthPorts,
    OwnerProofNonceMiddleware,
    OwnerRequestContext,
)
from tuntun_core.api.profile_consent_dtos import StatusEventView
from tuntun_core.api.routes.status import (
    MAX_STATUS_EVENT_BYTES,
    OwnerStatusConnectionRegistry,
    OwnerStatusPorts,
    StatusConnectionLimitError,
    _canonical_status_stream,
    canonical_status_event_frame,
    register_owner_status_route,
)

_NOW = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
_TOKEN = "tkn_" + ("a" * 39)
_PROOF = "proof." + ("d" * 64)
_NEXT_NONCE = "next_" + ("c" * 43)


def _principal() -> AdminSessionPrincipal:
    return AdminSessionPrincipal(
        admin_session_id=UUID("00000000-0000-4000-8000-000000000001"),
        household_id=UUID("00000000-0000-4000-8000-000000000101"),
        subject_id=UUID("00000000-0000-4000-8000-000000000201"),
        owner_generation=1,
        profile_version=1,
        session_version=1,
        access_mode="loopback",
        authenticated_at=_NOW,
        idle_expires_at=_NOW + timedelta(minutes=15),
        absolute_expires_at=_NOW + timedelta(hours=8),
    )


def _event(*, sequence: int = 7) -> StatusEventView:
    return StatusEventView(
        event_id=UUID(f"00000000-0000-4000-8000-{sequence:012d}"),
        sequence=sequence,
        kind="provider_state_changed",
        occurred_at=_NOW,
        profile_id=None,
        profile_class=None,
        summary="Provider status changed.",
    )


class _Proofs:
    async def verify_once(self, request: LoopbackProofRequest) -> LoopbackProofVerification:
        if request.token != _TOKEN or request.proof != _PROOF:
            raise PermissionError("invalid proof")
        return LoopbackProofVerification(principal=_principal(), next_nonce=_NEXT_NONCE)


class _Sessions:
    def __init__(self) -> None:
        self.calls = 0
        self.reject_after: int | None = None

    async def require_current_loopback_principal(
        self,
        principal: AdminSessionPrincipal,
    ) -> AdminSessionPrincipal:
        self.calls += 1
        if self.reject_after is not None and self.calls >= self.reject_after:
            raise PermissionError("session revoked")
        return principal

    async def revoke_loopback_token(self, token: str) -> None:
        del token


class _Source:
    def __init__(self, events: tuple[object, ...]) -> None:
        self.events = events
        self.contexts: list[OwnerRequestContext] = []
        self.closed = asyncio.Event()

    def subscribe(self, context: OwnerRequestContext) -> AsyncIterator[StatusEventView]:
        self.contexts.append(context)

        async def stream() -> AsyncIterator[StatusEventView]:
            try:
                for event in self.events:
                    await asyncio.sleep(0)
                    yield event  # type: ignore[misc]
            finally:
                self.closed.set()

        return stream()


def _status_app(
    source: _Source,
    *,
    registry: OwnerStatusConnectionRegistry | None = None,
    heartbeat_seconds: float = 15.0,
) -> tuple[OwnerApiSecurityMiddleware, _Sessions, OwnerStatusConnectionRegistry]:
    inner = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    inner.router.redirect_slashes = False
    sessions = _Sessions()
    connections = registry or OwnerStatusConnectionRegistry()
    inner.state.owner_access_mode = "loopback"
    inner.state.owner_auth_ports = OwnerAuthPorts(
        login=None,
        loopback_proofs=_Proofs(),
        sessions=sessions,
    )
    inner.state.owner_status_ports = OwnerStatusPorts(
        subscribe=source.subscribe,
        connections=connections,
        heartbeat_seconds=heartbeat_seconds,
    )
    inner.add_middleware(OwnerProofNonceMiddleware)
    register_owner_status_route(inner)
    return (
        OwnerApiSecurityMiddleware(
            inner,
            OwnerApiBoundaryConfig(
                access_mode="loopback",
                allowed_host="127.0.0.1:8787",
                allowed_origin="http://127.0.0.1:8787",
            ),
        ),
        sessions,
        connections,
    )


async def _get_status(
    app: OwnerApiSecurityMiddleware, path: str = "/api/v1/status/events"
) -> httpx.Response:
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 47_000))
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://127.0.0.1:8787",
    ) as client:
        return await client.get(
            path,
            headers={
                "Accept": "text/event-stream",
                "Authorization": f"Tuntun {_TOKEN}",
                "DPoP": _PROOF,
            },
        )


def test_status_event_frame_is_exact_canonical_jcs_and_bounded() -> None:
    event = _event()

    frame = canonical_status_event_frame(event)

    assert frame == (
        f"id: {event.event_id}\n".encode("ascii") + b"data: " + canonical_bytes(event) + b"\n\n"
    )
    assert len(frame) <= MAX_STATUS_EVENT_BYTES
    encoded_data = frame.split(b"data: ", maxsplit=1)[1].removesuffix(b"\n\n")
    assert base64.b64encode(encoded_data)


def test_status_event_frame_rejects_subclasses_and_wrong_values() -> None:
    class _Subclass(StatusEventView):
        pass

    with pytest.raises(TypeError, match="exact"):
        canonical_status_event_frame(_Subclass(**_event().model_dump(mode="python")))
    with pytest.raises(TypeError, match="exact"):
        canonical_status_event_frame({"summary": "private"})  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_status_connection_registry_allows_exactly_one_connection_per_session() -> None:
    registry = OwnerStatusConnectionRegistry()
    session_id = _principal().admin_session_id
    first = await registry.reserve(session_id)

    with pytest.raises(StatusConnectionLimitError):
        await registry.reserve(session_id)

    await first.release()
    second = await registry.reserve(session_id)
    await second.release()


@pytest.mark.asyncio
async def test_status_connection_lease_can_retry_release_after_cancellation() -> None:
    registry = OwnerStatusConnectionRegistry()
    session_id = _principal().admin_session_id
    lease = await registry.reserve(session_id)
    release = asyncio.create_task(lease.release())
    release.cancel()
    with pytest.raises(asyncio.CancelledError):
        await release

    await lease.release()
    replacement = await registry.reserve(session_id)
    await replacement.release()


@pytest.mark.asyncio
async def test_status_route_is_authenticated_canonical_no_store_and_releases_lease() -> None:
    source = _Source((_event(sequence=7), _event(sequence=8)))
    app, sessions, connections = _status_app(source)

    response = await _get_status(app)

    assert response.status_code == 200
    assert response.headers["content-type"] == "text/event-stream; charset=utf-8"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert response.content == (
        canonical_status_event_frame(_event(sequence=7))
        + canonical_status_event_frame(_event(sequence=8))
    )
    assert source.contexts == [OwnerRequestContext(principal=_principal())]
    assert sessions.calls >= 4
    assert source.closed.is_set()
    lease = await connections.reserve(_principal().admin_session_id)
    await lease.release()


@pytest.mark.asyncio
async def test_status_route_rejects_second_connection_before_subscribing() -> None:
    source = _Source((_event(),))
    registry = OwnerStatusConnectionRegistry()
    occupied = await registry.reserve(_principal().admin_session_id)
    app, _sessions, _connections = _status_app(source, registry=registry)
    try:
        response = await _get_status(app)
    finally:
        await occupied.release()

    assert response.status_code == 409
    assert response.json() == {"detail": {"code": "status_stream_unavailable"}}
    assert source.contexts == []


@pytest.mark.asyncio
async def test_status_route_closes_subscribed_source_if_authority_changes_during_setup() -> None:
    closed = asyncio.Event()

    class _EagerSource:
        def subscribe(self, context: OwnerRequestContext) -> AsyncIterator[StatusEventView]:
            del context

            class _Iterator:
                def __aiter__(self) -> _Iterator:
                    return self

                async def __anext__(self) -> StatusEventView:
                    await asyncio.Event().wait()
                    raise StopAsyncIteration

                async def aclose(self) -> None:
                    closed.set()

            return _Iterator()

    source = _EagerSource()
    app, sessions, connections = _status_app(source)  # type: ignore[arg-type]
    sessions.reject_after = 2

    response = await _get_status(app)

    assert response.status_code == 401
    assert closed.is_set()
    lease = await connections.reserve(_principal().admin_session_id)
    await lease.release()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("path", "headers"),
    (
        ("/api/v1/status/events?extra=1", None),
        ("/api/v1/status/events", {"Accept": "application/json"}),
    ),
)
async def test_status_route_rejects_noncanonical_request_before_subscribing(
    path: str,
    headers: dict[str, str] | None,
) -> None:
    source = _Source((_event(),))
    app, _sessions, _connections = _status_app(source)
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 47_000))
    request_headers = {
        "Authorization": f"Tuntun {_TOKEN}",
        "DPoP": _PROOF,
        **({"Accept": "text/event-stream"} if headers is None else headers),
    }
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://127.0.0.1:8787",
    ) as client:
        response = await client.get(path, headers=request_headers)

    assert response.status_code in {406, 422}
    assert source.contexts == []


@pytest.mark.asyncio
async def test_status_stream_stops_before_publishing_non_monotonic_or_wrong_event() -> None:
    source = _Source((_event(sequence=8), _event(sequence=7), {"private": "sentinel"}))
    app, _sessions, _connections = _status_app(source)

    response = await _get_status(app)

    assert response.status_code == 200
    assert response.content == canonical_status_event_frame(_event(sequence=8))
    assert b"sentinel" not in response.content
    assert source.closed.is_set()


@pytest.mark.asyncio
async def test_status_stream_heartbeats_revalidate_and_close_after_session_revocation() -> None:
    closed = asyncio.Event()

    class _BlockingSource:
        def subscribe(self, context: OwnerRequestContext) -> AsyncIterator[StatusEventView]:
            del context

            async def stream() -> AsyncIterator[StatusEventView]:
                try:
                    await asyncio.Event().wait()
                    yield _event()
                finally:
                    closed.set()

            return stream()

    source = _BlockingSource()
    app, sessions, connections = _status_app(  # type: ignore[arg-type]
        source,
        heartbeat_seconds=0.001,
    )
    sessions.reject_after = 3

    response = await _get_status(app)

    assert response.status_code == 200
    assert response.content == b""
    assert sessions.calls == 3
    assert closed.is_set()
    lease = await connections.reserve(_principal().admin_session_id)
    await lease.release()


@pytest.mark.asyncio
async def test_status_stream_emits_content_free_heartbeat_while_waiting() -> None:
    class _DelayedSource(_Source):
        def subscribe(self, context: OwnerRequestContext) -> AsyncIterator[StatusEventView]:
            self.contexts.append(context)

            async def stream() -> AsyncIterator[StatusEventView]:
                try:
                    await asyncio.sleep(0.01)
                    yield _event()
                finally:
                    self.closed.set()

            return stream()

    source = _DelayedSource(())
    app, _sessions, _connections = _status_app(source, heartbeat_seconds=0.001)

    response = await _get_status(app)

    assert response.status_code == 200
    assert response.content.endswith(canonical_status_event_frame(_event()))
    heartbeats = response.content.removesuffix(canonical_status_event_frame(_event()))
    assert heartbeats
    assert set(heartbeats.split(b"\n\n")) <= {b"", b": keep-alive"}


@pytest.mark.asyncio
async def test_status_stream_finishes_source_cleanup_under_repeated_cancellation() -> None:
    read_started = asyncio.Event()
    close_started = asyncio.Event()
    allow_close = asyncio.Event()
    closed = asyncio.Event()

    class _BlockingIterator:
        def __aiter__(self) -> _BlockingIterator:
            return self

        async def __anext__(self) -> StatusEventView:
            read_started.set()
            await asyncio.Event().wait()
            raise StopAsyncIteration

        async def aclose(self) -> None:
            close_started.set()
            await allow_close.wait()
            closed.set()

    inner = FastAPI()
    inner.state.owner_access_mode = "loopback"
    inner.state.owner_auth_ports = OwnerAuthPorts(
        login=None,
        loopback_proofs=_Proofs(),
        sessions=_Sessions(),
    )
    request = Request({"type": "http", "app": inner})
    context = OwnerRequestContext(principal=_principal())
    connections = OwnerStatusConnectionRegistry()
    lease = await connections.reserve(_principal().admin_session_id)
    stream = _canonical_status_stream(
        request=request,
        context=context,
        source=_BlockingIterator(),
        lease=lease,
        heartbeat_seconds=15.0,
    )
    reader = asyncio.create_task(anext(stream))
    await read_started.wait()
    reader.cancel()
    await close_started.wait()
    reader.cancel()
    allow_close.set()

    with pytest.raises(asyncio.CancelledError):
        await reader
    assert closed.is_set()
    replacement = await connections.reserve(_principal().admin_session_id)
    await replacement.release()
