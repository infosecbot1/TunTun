from __future__ import annotations

import asyncio
import json
import math
import re
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated, Final, Literal, NoReturn, Protocol, cast

from fastapi import Depends, FastAPI, HTTPException, Path, Request
from starlette.responses import StreamingResponse
from tuntun_contracts.actions import ActionReceipt
from tuntun_contracts.policy import AuthContext
from tuntun_core.api.dtos import ONE_TIME_DOWNLOAD_TOKEN_PATTERN
from tuntun_core.api.owner_auth import (
    OwnerRequestContext,
    owner_context,
    revalidate_owner_request_context,
)
from tuntun_core.api.route_contract import (
    OWNER_DOWNLOAD_MEDIA_TYPES,
    owner_download_response_content,
)
from tuntun_core.services.data_lifecycle.export import ActionResult

_SAFE_DOWNLOAD_NAME: Final = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9._-]{0,126}\Z")
MAX_DOWNLOAD_BYTES: Final = 512 << 20
MAX_DOWNLOAD_SECONDS: Final = 600.0
_DOWNLOAD_MEDIA_TYPES: Final = frozenset(OWNER_DOWNLOAD_MEDIA_TYPES)
_OWNER_CONTEXT_DEPENDENCY = Depends(owner_context)

type DownloadMediaType = Literal[
    "application/json",
    "application/octet-stream",
]
type RevalidateDownloadAuthority = Callable[[], Awaitable[None]]
type DownloadPayloadChunker = Callable[[bytes], AsyncIterator[bytes]]
type Monotonic = Callable[[], float]
type ConsumeDownloadOnce = Callable[
    [str, OwnerRequestContext, int],
    Awaitable[DownloadArtifact],
]
type OneTimeDownloadTokenPath = Annotated[
    str,
    Path(min_length=32, max_length=512, pattern=ONE_TIME_DOWNLOAD_TOKEN_PATTERN),
]


class ActionResultDownloadStorePort(Protocol):
    async def consume_authenticated_once(
        self,
        token: str,
        auth: AuthContext,
        *,
        receipt: ActionReceipt | None = None,
    ) -> ActionResult: ...

    async def require_target_live_for_result(self, result: ActionResult) -> None: ...


async def _single_download_chunk(payload: bytes) -> AsyncIterator[bytes]:
    yield payload


@dataclass(frozen=True, slots=True, kw_only=True)
class DownloadArtifact:
    """Already-authorized, single-owner stream returned by a one-time-token store."""

    safe_ascii_name: str
    media_type: DownloadMediaType
    content_length: int
    chunks: AsyncIterator[bytes]
    revalidate_authority: RevalidateDownloadAuthority

    def __post_init__(self) -> None:
        safe_content_disposition(self.safe_ascii_name)
        if type(self.media_type) is not str or self.media_type not in _DOWNLOAD_MEDIA_TYPES:
            raise ValueError("unsafe_download_media_type")
        if (
            type(self.content_length) is not int
            or not 0 <= self.content_length <= MAX_DOWNLOAD_BYTES
        ):
            raise ValueError("unsafe_download_size")
        if not callable(getattr(self.chunks, "__aiter__", None)) or not callable(
            getattr(self.chunks, "__anext__", None)
        ):
            raise TypeError("unsafe_download_chunks")
        if not callable(self.revalidate_authority):
            raise TypeError("unsafe_download_revalidator")


@dataclass(frozen=True, slots=True, kw_only=True)
class ActionResultDownloadConsumer:
    """Production one-time action-result download consumer with target revalidation."""

    store: ActionResultDownloadStorePort
    auth: AuthContext
    receipt: ActionReceipt
    chunks_from_payload: DownloadPayloadChunker = _single_download_chunk

    def __post_init__(self) -> None:
        consume = getattr(self.store, "consume_authenticated_once", None)
        revalidate = getattr(self.store, "require_target_live_for_result", None)
        if not callable(consume) or not callable(revalidate):
            raise TypeError("action result download store is invalid")
        if type(self.auth) is not AuthContext or type(self.receipt) is not ActionReceipt:
            raise TypeError("action result download authority is invalid")
        if not callable(self.chunks_from_payload):
            raise TypeError("action result download chunker is invalid")

    async def consume_once(
        self,
        token: str,
        context: OwnerRequestContext,
        max_age_seconds: int,
    ) -> DownloadArtifact:
        if type(context) is not OwnerRequestContext:
            raise PermissionError("owner download context invalid")
        if type(max_age_seconds) is not int or max_age_seconds < 1:
            raise ValueError("owner download max age invalid")
        if (
            context.principal.subject_id != self.auth.subject_id
            or context.principal.household_id != self.receipt.household_id
        ):
            raise PermissionError("owner download authority mismatch")
        result = await self.store.consume_authenticated_once(
            token,
            self.auth,
            receipt=self.receipt,
        )
        payload = _action_result_download_payload(result)
        return DownloadArtifact(
            safe_ascii_name=result.filename,
            media_type=cast(DownloadMediaType, result.media_type),
            content_length=len(payload),
            chunks=self.chunks_from_payload(payload),
            revalidate_authority=lambda: self.store.require_target_live_for_result(result),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class OwnerDownloadPorts:
    """Closed API seam for atomically consuming a session-bound result token."""

    consume_once: ConsumeDownloadOnce | None = None
    monotonic: Monotonic | None = None

    def __post_init__(self) -> None:
        if self.consume_once is not None and not callable(self.consume_once):
            raise TypeError("owner download consumer must be callable")
        if self.monotonic is not None and not callable(self.monotonic):
            raise TypeError("owner download monotonic clock must be callable")


def safe_content_disposition(name: str) -> str:
    """Build a fixed-form attachment header from a safe ASCII leaf name."""

    if type(name) is not str or _SAFE_DOWNLOAD_NAME.fullmatch(name) is None or name in {".", ".."}:
        raise ValueError("unsafe_download_name")
    return f'attachment; filename="{name}"'


def bounded_download_chunks(
    artifact: DownloadArtifact,
    *,
    revalidate: RevalidateDownloadAuthority,
    monotonic: Monotonic,
    deadline_monotonic: float | None = None,
) -> AsyncIterator[bytes]:
    """Enforce one non-renewable stream deadline, exact bytes, and live authority."""

    if type(artifact) is not DownloadArtifact:
        raise TypeError("download artifact must be exact")
    if not callable(revalidate) or not callable(monotonic):
        raise TypeError("download stream dependencies must be callable")
    if deadline_monotonic is not None and (
        type(deadline_monotonic) is not float or not math.isfinite(deadline_monotonic)
    ):
        raise ValueError("download stream deadline is invalid")

    async def revalidate_all() -> None:
        await revalidate()
        await artifact.revalidate_authority()

    async def stream() -> AsyncIterator[bytes]:
        started_at = _monotonic_now(monotonic)
        deadline = (
            started_at + MAX_DOWNLOAD_SECONDS if deadline_monotonic is None else deadline_monotonic
        )
        iterator = artifact.chunks
        total = 0
        primary: BaseException | None = None
        try:
            while True:
                try:
                    chunk = await _await_before_download_deadline(
                        lambda: anext(iterator),
                        deadline=deadline,
                        monotonic=monotonic,
                    )
                except StopAsyncIteration:
                    break
                if type(chunk) is not bytes or not chunk:
                    raise TypeError("download stream chunk invalid")
                total += len(chunk)
                if total > artifact.content_length or total > MAX_DOWNLOAD_BYTES:
                    raise ValueError("download stream size exceeded")
                await _await_before_download_deadline(
                    revalidate_all,
                    deadline=deadline,
                    monotonic=monotonic,
                )
                yield chunk
            if total != artifact.content_length:
                raise ValueError("download stream length mismatch")
            await _await_before_download_deadline(
                revalidate_all,
                deadline=deadline,
                monotonic=monotonic,
            )
        except BaseException as error:
            primary = error
            raise
        finally:
            await _close_stream(iterator, primary)

    return stream()


async def _await_before_download_deadline[ResultT](
    operation: Callable[[], Awaitable[ResultT]],
    *,
    deadline: float,
    monotonic: Monotonic,
) -> ResultT:
    remaining = deadline - _monotonic_now(monotonic)
    if remaining <= 0:
        raise TimeoutError("download stream deadline exceeded")
    try:
        async with asyncio.timeout(remaining):
            result = await operation()
    except TimeoutError:
        raise TimeoutError("download stream deadline exceeded") from None
    if _monotonic_now(monotonic) >= deadline:
        raise TimeoutError("download stream deadline exceeded")
    return result


def _monotonic_now(monotonic: Monotonic) -> float:
    value = monotonic()
    if type(value) not in {int, float} or not math.isfinite(value):
        raise RuntimeError("download monotonic clock invalid")
    return float(value)


def _action_result_download_payload(result: ActionResult) -> bytes:
    if type(result) is not ActionResult:
        raise PermissionError("action_result_download_invalid")
    if result.payload is not None:
        return result.payload
    try:
        return json.dumps(
            result.document,
            allow_nan=False,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    except (TypeError, ValueError) as error:
        raise PermissionError("action_result_document_mismatch") from error


async def _close_stream(iterator: AsyncIterator[bytes], primary: BaseException | None) -> None:
    close = getattr(iterator, "aclose", None)
    if not callable(close):
        return
    cleanup_error: BaseException | None = None
    cancellation_count = 0
    owner = asyncio.current_task()
    close_task: asyncio.Task[None] | None = None
    try:
        result = close()
        if not isinstance(result, Awaitable):
            raise TypeError("download stream close must be awaitable")

        async def await_close() -> None:
            await result

        close_task = asyncio.create_task(await_close(), name="owner-download-close")
        while not close_task.done():
            try:
                await asyncio.shield(close_task)
            except asyncio.CancelledError:
                if owner is None or owner.cancelling() <= 0:
                    raise
                pending = owner.cancelling()
                for _ in range(pending):
                    owner.uncancel()
                cancellation_count += pending
        close_task.result()
    except BaseException as error:
        cleanup_error = error
    finally:
        close_task = None
        if owner is not None:
            for _ in range(cancellation_count):
                owner.cancel()
    if cleanup_error is not None:
        if primary is None:
            if isinstance(cleanup_error, asyncio.CancelledError):
                raise cleanup_error
            raise RuntimeError("download stream cleanup failed") from cleanup_error
        primary.add_note("additional download stream cleanup failure")
    if cancellation_count and primary is None:
        raise asyncio.CancelledError


def register_owner_download_route(app: FastAPI) -> None:
    """Register the protected, path-token-only download endpoint."""

    async def download(
        one_time_token: OneTimeDownloadTokenPath,
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> StreamingResponse:
        if request.url.query or await request.body():
            _fail_download_request_invalid()
        ports = _owner_download_ports_from_request(request)
        if ports.consume_once is None or ports.monotonic is None:
            _fail_download_unavailable()
        try:
            artifact = await ports.consume_once(one_time_token, context, 60)
        except PermissionError:
            _fail_download_gone()
        except Exception as error:
            raise _download_unavailable() from error
        if type(artifact) is not DownloadArtifact:
            _fail_download_unavailable()
        try:
            disposition = safe_content_disposition(artifact.safe_ascii_name)
            await revalidate_owner_request_context(request, context)
            deadline_monotonic = _monotonic_now(ports.monotonic) + MAX_DOWNLOAD_SECONDS
        except asyncio.CancelledError as error:
            await _close_stream(artifact.chunks, error)
            raise
        except HTTPException as error:
            await _close_stream(artifact.chunks, error)
            raise
        except Exception as error:
            await _close_stream(artifact.chunks, error)
            raise _download_unavailable() from error

        async def revalidate() -> None:
            await revalidate_owner_request_context(request, context)

        body = bounded_download_chunks(
            artifact,
            revalidate=revalidate,
            monotonic=ports.monotonic,
            deadline_monotonic=deadline_monotonic,
        )
        return StreamingResponse(
            body,
            media_type=artifact.media_type,
            headers={
                "Cache-Control": "no-store",
                "Content-Disposition": disposition,
                "Content-Length": str(artifact.content_length),
            },
        )

    app.add_api_route(
        "/api/v1/downloads/{one_time_token}",
        download,
        methods=["GET"],
        response_model=None,
        response_class=StreamingResponse,
        responses={
            200: {
                "content": owner_download_response_content(),
                "description": "Bounded one-time attachment stream",
            }
        },
        name="owner_delivery.download",
    )


def _owner_download_ports_from_request(request: Request) -> OwnerDownloadPorts:
    ports = getattr(request.app.state, "owner_download_ports", None)
    if type(ports) is not OwnerDownloadPorts:
        _fail_download_unavailable()
    return ports


def _download_unavailable() -> HTTPException:
    return HTTPException(
        status_code=503,
        detail={"code": "download_unavailable"},
        headers={"Cache-Control": "no-store"},
    )


def _fail_download_unavailable() -> NoReturn:
    raise _download_unavailable()


def _fail_download_gone() -> NoReturn:
    raise HTTPException(
        status_code=410,
        detail={"code": "download_unavailable"},
        headers={"Cache-Control": "no-store"},
    )


def _fail_download_request_invalid() -> NoReturn:
    raise HTTPException(
        status_code=422,
        detail={"code": "download_request_invalid"},
        headers={"Cache-Control": "no-store"},
    )


__all__ = (
    "ActionResultDownloadConsumer",
    "ActionResultDownloadStorePort",
    "DownloadPayloadChunker",
    "MAX_DOWNLOAD_BYTES",
    "MAX_DOWNLOAD_SECONDS",
    "DownloadArtifact",
    "DownloadMediaType",
    "Monotonic",
    "OneTimeDownloadTokenPath",
    "OwnerDownloadPorts",
    "RevalidateDownloadAuthority",
    "bounded_download_chunks",
    "register_owner_download_route",
    "safe_content_disposition",
)
