from __future__ import annotations

import asyncio
import contextlib
import math
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field
from typing import Final, NoReturn
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Request
from starlette.responses import StreamingResponse
from tuntun_contracts.base import canonical_bytes
from tuntun_core.api.owner_auth import (
    OwnerRequestContext,
    owner_context,
    revalidate_owner_request_context,
)
from tuntun_core.api.profile_consent_dtos import StatusEventView

MAX_STATUS_EVENT_BYTES: Final = 4_096
_STATUS_HEARTBEAT_FRAME: Final = b": keep-alive\n\n"
_DEFAULT_HEARTBEAT_SECONDS: Final = 15.0
_OWNER_CONTEXT_DEPENDENCY = Depends(owner_context)

type SubscribeStatusEvents = Callable[[OwnerRequestContext], AsyncIterator[StatusEventView]]


class StatusConnectionLimitError(PermissionError):
    """The authenticated session already owns its sole status connection."""


class OwnerStatusConnectionRegistry:
    """Process-local single-connection lease registry for the single Phase 1 worker."""

    def __init__(self) -> None:
        self._sessions: set[UUID] = set()

    async def reserve(self, admin_session_id: UUID) -> StatusConnectionLease:
        if type(admin_session_id) is not UUID:
            raise TypeError("status connection session id must be exact UUID")
        # No suspension occurs between the check and add, so this is atomic on
        # the single event loop that owns the process-local registry.
        if admin_session_id in self._sessions:
            raise StatusConnectionLimitError("status connection limit reached")
        self._sessions.add(admin_session_id)
        return StatusConnectionLease(self, admin_session_id)

    async def _release(self, admin_session_id: UUID) -> None:
        self._sessions.discard(admin_session_id)


class StatusConnectionLease:
    def __init__(self, registry: OwnerStatusConnectionRegistry, admin_session_id: UUID) -> None:
        self._registry = registry
        self._admin_session_id = admin_session_id
        self._released = False

    async def release(self) -> None:
        if self._released:
            return
        await self._registry._release(self._admin_session_id)
        self._released = True


@dataclass(frozen=True, slots=True, kw_only=True)
class OwnerStatusPorts:
    subscribe: SubscribeStatusEvents | None = None
    connections: OwnerStatusConnectionRegistry = field(
        default_factory=OwnerStatusConnectionRegistry
    )
    heartbeat_seconds: float = _DEFAULT_HEARTBEAT_SECONDS

    def __post_init__(self) -> None:
        if self.subscribe is not None and not callable(self.subscribe):
            raise TypeError("owner status subscriber must be callable")
        if type(self.connections) is not OwnerStatusConnectionRegistry:
            raise TypeError("owner status connection registry must be exact")
        if (
            type(self.heartbeat_seconds) is not float
            or not math.isfinite(self.heartbeat_seconds)
            or not 0.001 <= self.heartbeat_seconds <= 30.0
        ):
            raise ValueError("owner status heartbeat interval is invalid")


def canonical_status_event_frame(event: StatusEventView) -> bytes:
    if type(event) is not StatusEventView:
        raise TypeError("status stream event must be exact StatusEventView")
    body = canonical_bytes(event)
    frame = f"id: {event.event_id}\n".encode("ascii") + b"data: " + body + b"\n\n"
    if len(frame) > MAX_STATUS_EVENT_BYTES:
        raise ValueError("status stream event exceeds bound")
    return frame


def register_owner_status_route(app: FastAPI) -> None:
    async def status_events(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> StreamingResponse:
        if request.url.query or await request.body():
            _fail_status_request_invalid()
        accepts = request.headers.getlist("accept")
        if accepts != ["text/event-stream"]:
            _fail_status_not_acceptable()
        ports = _owner_status_ports_from_request(request)
        if ports.subscribe is None:
            _fail_status_unavailable()
        try:
            lease = await ports.connections.reserve(context.principal.admin_session_id)
        except StatusConnectionLimitError:
            _fail_status_conflict()

        source: AsyncIterator[StatusEventView] | None = None
        try:
            source = ports.subscribe(context)
            if not callable(getattr(source, "__aiter__", None)) or not callable(
                getattr(source, "__anext__", None)
            ):
                _fail_status_unavailable()
            await revalidate_owner_request_context(request, context)
        except BaseException:
            await _finish_status_cleanup(source, lease)
            raise

        body = _canonical_status_stream(
            request=request,
            context=context,
            source=source,
            lease=lease,
            heartbeat_seconds=ports.heartbeat_seconds,
        )
        return StreamingResponse(
            body,
            media_type="text/event-stream",
            headers={"Cache-Control": "no-store"},
        )

    app.add_api_route(
        "/api/v1/status/events",
        status_events,
        methods=["GET"],
        response_model=None,
        response_class=StreamingResponse,
        responses={
            200: {
                "content": {"text/event-stream": {"schema": {"type": "string"}}},
                "description": "Canonical owner status event stream",
            }
        },
        name="owner_delivery.status_events",
    )


async def _canonical_status_stream(
    *,
    request: Request,
    context: OwnerRequestContext,
    source: AsyncIterator[StatusEventView],
    lease: StatusConnectionLease,
    heartbeat_seconds: float,
) -> AsyncIterator[bytes]:
    next_event: asyncio.Task[StatusEventView] | None = None
    last_sequence: int | None = None
    try:
        while True:
            if next_event is None:
                next_event = asyncio.create_task(
                    _next_status_event(source),
                    name=f"owner-status:{context.principal.admin_session_id}",
                )
            done, _pending = await asyncio.wait({next_event}, timeout=heartbeat_seconds)
            if not done:
                if not await _authority_is_current(request, context):
                    return
                yield _STATUS_HEARTBEAT_FRAME
                continue
            completed = next_event
            next_event = None
            try:
                event = completed.result()
            except StopAsyncIteration:
                return
            except asyncio.CancelledError:
                return
            except Exception:
                return
            if type(event) is not StatusEventView or (
                last_sequence is not None and event.sequence <= last_sequence
            ):
                return
            try:
                frame = canonical_status_event_frame(event)
            except (TypeError, ValueError):
                return
            if not await _authority_is_current(request, context):
                return
            last_sequence = event.sequence
            yield frame
    finally:
        if next_event is not None:
            next_event.cancel()
            with contextlib.suppress(BaseException):
                await next_event
        await _finish_status_cleanup(source, lease)


async def _finish_status_cleanup(
    source: AsyncIterator[StatusEventView] | None,
    lease: StatusConnectionLease,
) -> None:
    async def cleanup() -> None:
        try:
            if source is None:
                return
            close = getattr(source, "aclose", None)
            if not callable(close):
                return
            result = close()
            if not isinstance(result, Awaitable):
                return
            await result
        finally:
            await lease.release()

    owner = asyncio.current_task()
    cleanup_task = asyncio.create_task(cleanup(), name="owner-status-cleanup")
    cancellation_count = 0
    try:
        while not cleanup_task.done():
            try:
                await asyncio.shield(cleanup_task)
            except asyncio.CancelledError:
                if owner is None or owner.cancelling() <= 0:
                    raise
                pending = owner.cancelling()
                for _ in range(pending):
                    owner.uncancel()
                cancellation_count += pending
        with contextlib.suppress(BaseException):
            cleanup_task.result()
    finally:
        for _ in range(cancellation_count):
            if owner is not None:
                owner.cancel()
    if cancellation_count:
        raise asyncio.CancelledError


async def _authority_is_current(request: Request, context: OwnerRequestContext) -> bool:
    try:
        await revalidate_owner_request_context(request, context)
    except HTTPException:
        return False
    return True


async def _next_status_event(source: AsyncIterator[StatusEventView]) -> StatusEventView:
    return await anext(source)


def _owner_status_ports_from_request(request: Request) -> OwnerStatusPorts:
    ports = getattr(request.app.state, "owner_status_ports", None)
    if type(ports) is not OwnerStatusPorts:
        _fail_status_unavailable()
    return ports


def _fail_status_unavailable() -> NoReturn:
    raise HTTPException(
        status_code=503,
        detail={"code": "status_stream_unavailable"},
        headers={"Cache-Control": "no-store"},
    )


def _fail_status_conflict() -> NoReturn:
    raise HTTPException(
        status_code=409,
        detail={"code": "status_stream_unavailable"},
        headers={"Cache-Control": "no-store"},
    )


def _fail_status_request_invalid() -> NoReturn:
    raise HTTPException(
        status_code=422,
        detail={"code": "status_stream_request_invalid"},
        headers={"Cache-Control": "no-store"},
    )


def _fail_status_not_acceptable() -> NoReturn:
    raise HTTPException(
        status_code=406,
        detail={"code": "status_stream_not_acceptable"},
        headers={"Cache-Control": "no-store"},
    )


__all__ = (
    "MAX_STATUS_EVENT_BYTES",
    "OwnerStatusConnectionRegistry",
    "OwnerStatusPorts",
    "StatusConnectionLimitError",
    "StatusConnectionLease",
    "canonical_status_event_frame",
    "register_owner_status_route",
)
