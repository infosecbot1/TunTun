from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI
from tuntun_contracts.actions import ActionBinding, ActionReceipt
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AdminSessionPrincipal, AssuranceLevel, AuthContext
from tuntun_core.api.downloads import (
    MAX_DOWNLOAD_BYTES,
    MAX_DOWNLOAD_SECONDS,
    ActionResultDownloadConsumer,
    DownloadArtifact,
    OwnerDownloadPorts,
    bounded_download_chunks,
    register_owner_download_route,
    safe_content_disposition,
)
from tuntun_core.api.middleware import OwnerApiBoundaryConfig, OwnerApiSecurityMiddleware
from tuntun_core.api.owner_auth import (
    LoopbackProofRequest,
    LoopbackProofVerification,
    OwnerAuthPorts,
    OwnerProofNonceMiddleware,
    OwnerRequestContext,
)
from tuntun_core.services.data_lifecycle.export import ActionResult

_NOW = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
_TOKEN = "tkn_" + ("a" * 39)
_PROOF = "proof." + ("d" * 64)
_NEXT_NONCE = "next_" + ("c" * 43)
_DOWNLOAD_TOKEN = "download_" + ("e" * 32)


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


def test_safe_content_disposition_accepts_a_bounded_ascii_leaf() -> None:
    assert (
        safe_content_disposition("profile-export.ttbk")
        == 'attachment; filename="profile-export.ttbk"'
    )


@pytest.mark.parametrize(
    "name",
    (
        "report\r\nX-Injected: yes.ttbk",
        "../secret",
        "..\\secret",
        "/tmp/secret",
        "folder/secret",
        ".",
        "..",
        'evil".ttbk',
        "%0d%0a.ttbk",
        "नमस्ते.ttbk",
        "a" * 128,
        "_hidden.ttbk",
    ),
)
def test_safe_content_disposition_rejects_injection_and_ambiguous_names(name: str) -> None:
    with pytest.raises(ValueError, match="unsafe_download_name"):
        safe_content_disposition(name)


@pytest.mark.parametrize("name", (None, b"report.json", 7, True))
def test_safe_content_disposition_requires_exact_text(name: object) -> None:
    with pytest.raises((TypeError, ValueError), match="unsafe_download_name"):
        safe_content_disposition(name)  # type: ignore[arg-type]


class _ChunkStream:
    def __init__(self, *chunks: object) -> None:
        self._chunks = iter(chunks)
        self.closed = asyncio.Event()

    def __aiter__(self) -> _ChunkStream:
        return self

    async def __anext__(self) -> bytes:
        try:
            return next(self._chunks)  # type: ignore[return-value]
        except StopIteration:
            raise StopAsyncIteration from None

    async def aclose(self) -> None:
        self.closed.set()


async def _collect(source: AsyncIterator[bytes]) -> bytes:
    return b"".join([chunk async for chunk in source])


async def _revalidate_ok() -> None:
    return None


class _ActionResultDownloadStore:
    def __init__(self, result: ActionResult) -> None:
        self.result = result
        self.live_checks = 0

    async def consume_authenticated_once(
        self,
        token: str,
        auth: AuthContext,
        *,
        receipt: ActionReceipt | None = None,
    ) -> ActionResult:
        assert token == _DOWNLOAD_TOKEN
        assert auth.subject_id == self.result.subject_id
        assert receipt == self.result.receipt
        return self.result

    async def require_target_live_for_result(self, result: ActionResult) -> None:
        assert result is self.result
        self.live_checks += 1


def _octet_stream_result(payload: bytes) -> tuple[ActionResult, ActionReceipt, AuthContext]:
    principal = _principal()
    proposal_id = UUID("00000000-0000-4000-8000-000000000301")
    idempotency_key = UUID("00000000-0000-4000-8000-000000000302")
    receipt_id = UUID("00000000-0000-4000-8000-000000000303")
    binding = ActionBinding(
        household_id=principal.household_id,
        proposal_id=proposal_id,
        turn_id=UUID("00000000-0000-4000-8000-000000000304"),
        idempotency_key=idempotency_key,
        action_name="profile.export",
        resource_type="profile",
        resource_id=principal.subject_id,
        parameter_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="test-key",
            value_b64="A" * 43 + "=",
        ),
        policy_version="phase1-test-v1",
        session_id=UUID("00000000-0000-4000-8000-000000000305"),
        subject_id=principal.subject_id,
    )
    receipt = ActionReceipt(
        receipt_id=receipt_id,
        proposal_id=proposal_id,
        household_id=principal.household_id,
        action_name="profile.export",
        resource_scope=f"profile:{principal.subject_id}",
        resource_id=principal.subject_id,
        idempotency_key=idempotency_key,
        outcome="executed",
        reason_code="lifecycle_executed",
        occurred_at=_NOW,
    )
    result = ActionResult(
        proposal_id=proposal_id,
        idempotency_key=idempotency_key,
        subject_id=principal.subject_id,
        grant_id=UUID("00000000-0000-4000-8000-000000000306"),
        receipt_id=receipt_id,
        receipt=receipt,
        media_type="application/octet-stream",
        cache_control="no-store",
        document={"format": "TTBK1"},
        payload=payload,
        expires_at=_NOW + timedelta(minutes=10),
        profile_id=principal.subject_id,
        filename="profile-export.ttbk",
    )
    auth = AuthContext(
        grant_id=result.grant_id,
        subject_id=principal.subject_id,
        binding=binding,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
        assurance_source="passkey",
        consumed_at=_NOW,
    )
    return result, receipt, auth


@pytest.mark.asyncio
async def test_bounded_download_stream_enforces_exact_size_and_revalidates_each_chunk() -> None:
    source = _ChunkStream(b"hello", b" ", b"world")
    artifact = DownloadArtifact(
        safe_ascii_name="profile-export.json",
        media_type="application/json",
        content_length=11,
        chunks=source,
        revalidate_authority=_revalidate_ok,
    )
    validations = 0

    async def revalidate() -> None:
        nonlocal validations
        validations += 1

    payload = await _collect(
        bounded_download_chunks(
            artifact,
            revalidate=revalidate,
            monotonic=lambda: 100.0,
        )
    )

    assert payload == b"hello world"
    assert validations == 4
    assert source.closed.is_set()


@pytest.mark.asyncio
async def test_action_result_download_consumer_streams_octet_stream_payload_bytes() -> None:
    payload = b"TTBK1\x00\x00\x00\x02{}encrypted-profile-export"
    result, receipt, auth = _octet_stream_result(payload)
    store = _ActionResultDownloadStore(result)
    consumer = ActionResultDownloadConsumer(store=store, auth=auth, receipt=receipt)

    artifact = await consumer.consume_once(
        _DOWNLOAD_TOKEN,
        OwnerRequestContext(principal=_principal()),
        60,
    )

    assert artifact.safe_ascii_name == "profile-export.ttbk"
    assert artifact.media_type == "application/octet-stream"
    assert artifact.content_length == len(payload)
    assert await _collect(artifact.chunks) == payload


@pytest.mark.asyncio
async def test_bounded_download_stream_runs_artifact_authority_before_later_chunks() -> None:
    source = _ChunkStream(b"first", b"second")
    checks = 0

    async def revalidate_artifact() -> None:
        nonlocal checks
        checks += 1
        if checks == 2:
            raise PermissionError("action_result_cancelled")

    artifact = DownloadArtifact(
        safe_ascii_name="profile-export.json",
        media_type="application/json",
        content_length=11,
        chunks=source,
        revalidate_authority=revalidate_artifact,
    )

    stream = bounded_download_chunks(
        artifact,
        revalidate=lambda: asyncio.sleep(0),
        monotonic=lambda: 100.0,
    )
    try:
        assert await anext(stream) == b"first"
        with pytest.raises(PermissionError, match="action_result_cancelled"):
            await anext(stream)
    finally:
        await stream.aclose()

    assert checks == 2
    assert source.closed.is_set()


def test_download_artifact_requires_authority_revalidator() -> None:
    with pytest.raises(TypeError, match="revalidate_authority"):
        DownloadArtifact(
            safe_ascii_name="profile-export.json",
            media_type="application/json",
            content_length=2,
            chunks=_ChunkStream(b"{}"),
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("chunks", "length", "error"),
    (
        ((b"too-long",), 3, "size"),
        ((b"short",), 6, "length"),
        ((b"",), 0, "chunk"),
        (("not-bytes",), 9, "chunk"),
    ),
)
async def test_bounded_download_stream_fails_closed_and_closes_source(
    chunks: tuple[object, ...],
    length: int,
    error: str,
) -> None:
    source = _ChunkStream(*chunks)
    artifact = DownloadArtifact(
        safe_ascii_name="profile-export.json",
        media_type="application/json",
        content_length=length,
        chunks=source,
        revalidate_authority=_revalidate_ok,
    )

    async def revalidate() -> None:
        return None

    with pytest.raises((TypeError, ValueError), match=error):
        await _collect(
            bounded_download_chunks(
                artifact,
                revalidate=revalidate,
                monotonic=lambda: 100.0,
            )
        )
    assert source.closed.is_set()


@pytest.mark.asyncio
async def test_bounded_download_stream_enforces_one_nonrenewable_deadline() -> None:
    clock = [100.0]

    async def chunks() -> AsyncIterator[bytes]:
        yield b"a"
        clock[0] += MAX_DOWNLOAD_SECONDS
        yield b"b"

    artifact = DownloadArtifact(
        safe_ascii_name="profile-export.json",
        media_type="application/json",
        content_length=2,
        chunks=chunks(),
        revalidate_authority=_revalidate_ok,
    )

    async def revalidate() -> None:
        return None

    with pytest.raises(TimeoutError, match="deadline"):
        await _collect(
            bounded_download_chunks(
                artifact,
                revalidate=revalidate,
                monotonic=lambda: clock[0],
            )
        )


@pytest.mark.asyncio
async def test_download_stream_revalidates_within_nonrenewable_deadline() -> None:
    clock = [100.0]
    source = _ChunkStream(b"private")
    artifact = DownloadArtifact(
        safe_ascii_name="profile-export.json",
        media_type="application/json",
        content_length=7,
        chunks=source,
        revalidate_authority=_revalidate_ok,
    )

    async def revalidate() -> None:
        clock[0] += MAX_DOWNLOAD_SECONDS

    stream = bounded_download_chunks(
        artifact,
        revalidate=revalidate,
        monotonic=lambda: clock[0],
    )
    try:
        with pytest.raises(TimeoutError, match="download stream deadline exceeded"):
            await anext(stream)
    finally:
        await stream.aclose()

    assert source.closed.is_set()


@pytest.mark.asyncio
async def test_bounded_download_stream_finishes_close_under_repeated_cancellation() -> None:
    read_started = asyncio.Event()
    close_started = asyncio.Event()
    allow_close = asyncio.Event()
    closed = asyncio.Event()

    class _BlockingChunks:
        def __aiter__(self) -> _BlockingChunks:
            return self

        async def __anext__(self) -> bytes:
            read_started.set()
            await asyncio.Event().wait()
            raise StopAsyncIteration

        async def aclose(self) -> None:
            close_started.set()
            await allow_close.wait()
            closed.set()

    async def revalidate() -> None:
        return None

    artifact = DownloadArtifact(
        safe_ascii_name="profile-export.json",
        media_type="application/json",
        content_length=0,
        chunks=_BlockingChunks(),
        revalidate_authority=_revalidate_ok,
    )
    collector = asyncio.create_task(
        _collect(
            bounded_download_chunks(
                artifact,
                revalidate=revalidate,
                monotonic=lambda: 100.0,
            )
        )
    )
    await read_started.wait()
    collector.cancel()
    await close_started.wait()
    collector.cancel()
    allow_close.set()

    with pytest.raises(asyncio.CancelledError):
        await collector
    assert closed.is_set()


@pytest.mark.parametrize(
    "mutation",
    (
        {"content_length": True},
        {"content_length": -1},
        {"content_length": MAX_DOWNLOAD_BYTES + 1},
        {"media_type": "text/html"},
        {"media_type": "application/x-tuntun-backup"},
        {"safe_ascii_name": "../escape"},
        {"chunks": object()},
    ),
)
def test_download_artifact_rejects_unsafe_metadata(mutation: dict[str, object]) -> None:
    values: dict[str, object] = {
        "safe_ascii_name": "profile-export.json",
        "media_type": "application/json",
        "content_length": 2,
        "chunks": _ChunkStream(b"{}"),
        "revalidate_authority": _revalidate_ok,
    }
    values.update(mutation)
    with pytest.raises((TypeError, ValueError)):
        DownloadArtifact(**values)  # type: ignore[arg-type]


class _OneTimeDownloads:
    def __init__(self, artifact: object) -> None:
        self._artifact = artifact
        self.consumed = False
        self.calls: list[tuple[str, OwnerRequestContext, int]] = []

    async def consume_once(
        self,
        token: str,
        context: OwnerRequestContext,
        max_age_seconds: int,
    ) -> DownloadArtifact:
        self.calls.append((token, context, max_age_seconds))
        if self.consumed:
            raise PermissionError("one-time result is terminal")
        self.consumed = True
        return self._artifact  # type: ignore[return-value]


def _download_app(
    downloads: _OneTimeDownloads,
    *,
    monotonic: object = None,
) -> tuple[OwnerApiSecurityMiddleware, _Sessions]:
    inner = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    inner.router.redirect_slashes = False
    sessions = _Sessions()
    inner.state.owner_access_mode = "loopback"
    inner.state.owner_auth_ports = OwnerAuthPorts(
        login=None,
        loopback_proofs=_Proofs(),
        sessions=sessions,
    )
    inner.state.owner_download_ports = OwnerDownloadPorts(
        consume_once=downloads.consume_once,
        monotonic=(lambda: 100.0) if monotonic is None else monotonic,
    )
    inner.add_middleware(OwnerProofNonceMiddleware)
    register_owner_download_route(inner)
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
    )


async def _get_download(
    app: OwnerApiSecurityMiddleware,
    path: str,
    *,
    content: bytes | None = None,
) -> httpx.Response:
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 47_000))
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://127.0.0.1:8787",
    ) as client:
        return await client.request(
            "GET",
            path,
            headers={"Authorization": f"Tuntun {_TOKEN}", "DPoP": _PROOF},
            content=content,
        )


@pytest.mark.asyncio
async def test_download_route_is_authenticated_bound_single_use_and_no_store() -> None:
    chunks = _ChunkStream(b'{"profile":"export"}')
    artifact = DownloadArtifact(
        safe_ascii_name="profile-export.json",
        media_type="application/json",
        content_length=20,
        chunks=chunks,
        revalidate_authority=_revalidate_ok,
    )
    downloads = _OneTimeDownloads(artifact)
    app, sessions = _download_app(downloads)

    first = await _get_download(app, f"/api/v1/downloads/{_DOWNLOAD_TOKEN}")
    second = await _get_download(app, f"/api/v1/downloads/{_DOWNLOAD_TOKEN}")

    assert first.status_code == 200
    assert first.content == b'{"profile":"export"}'
    assert first.headers["cache-control"] == "no-store"
    assert first.headers["content-type"] == "application/json"
    assert first.headers["content-disposition"] == ('attachment; filename="profile-export.json"')
    assert first.headers["content-length"] == "20"
    assert first.headers["dpop-nonce"] == _NEXT_NONCE
    assert second.status_code == 410
    assert second.json() == {"detail": {"code": "download_unavailable"}}
    assert _DOWNLOAD_TOKEN not in second.text
    assert [call[2] for call in downloads.calls] == [60, 60]
    assert all(call[1].principal == _principal() for call in downloads.calls)
    assert sessions.calls >= 4
    assert chunks.closed.is_set()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "path",
    (
        f"/api/v1/downloads/{_DOWNLOAD_TOKEN}?extra=1",
        "/api/v1/downloads/short",
        f"/api/v1/downloads/{'a' * 513}",
        f"/api/v1/downloads/{'a' * 31}%2F{'b' * 32}",
    ),
)
async def test_download_route_rejects_noncanonical_authority_before_consumption(path: str) -> None:
    downloads = _OneTimeDownloads(
        DownloadArtifact(
            safe_ascii_name="profile-export.json",
            media_type="application/json",
            content_length=2,
            chunks=_ChunkStream(b"{}"),
            revalidate_authority=_revalidate_ok,
        )
    )
    app, _sessions = _download_app(downloads)

    response = await _get_download(app, path)

    assert response.status_code in {400, 422}
    assert downloads.calls == []


@pytest.mark.asyncio
async def test_download_route_rejects_body_before_consumption() -> None:
    downloads = _OneTimeDownloads(
        DownloadArtifact(
            safe_ascii_name="profile-export.json",
            media_type="application/json",
            content_length=2,
            chunks=_ChunkStream(b"{}"),
            revalidate_authority=_revalidate_ok,
        )
    )
    app, _sessions = _download_app(downloads)

    response = await _get_download(
        app,
        f"/api/v1/downloads/{_DOWNLOAD_TOKEN}",
        content=b"unexpected",
    )

    assert response.status_code == 422
    assert downloads.calls == []


@pytest.mark.asyncio
async def test_download_route_rejects_wrong_port_result_without_reflection() -> None:
    sentinel = "private-sentinel"
    downloads = _OneTimeDownloads({"document": sentinel})
    app, _sessions = _download_app(downloads)

    response = await _get_download(app, f"/api/v1/downloads/{_DOWNLOAD_TOKEN}")

    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "download_unavailable"}}
    assert sentinel not in response.text


@pytest.mark.asyncio
async def test_download_route_closes_consumed_source_if_authority_changes_before_headers() -> None:
    chunks = _ChunkStream(b"{}")
    downloads = _OneTimeDownloads(
        DownloadArtifact(
            safe_ascii_name="profile-export.json",
            media_type="application/json",
            content_length=2,
            chunks=chunks,
            revalidate_authority=_revalidate_ok,
        )
    )
    app, sessions = _download_app(downloads)
    sessions.reject_after = 2

    response = await _get_download(app, f"/api/v1/downloads/{_DOWNLOAD_TOKEN}")

    assert response.status_code == 401
    assert downloads.consumed is True
    assert chunks.closed.is_set()


@pytest.mark.asyncio
async def test_download_route_closes_consumed_source_if_deadline_clock_is_invalid() -> None:
    chunks = _ChunkStream(b"{}")
    downloads = _OneTimeDownloads(
        DownloadArtifact(
            safe_ascii_name="profile-export.json",
            media_type="application/json",
            content_length=2,
            chunks=chunks,
            revalidate_authority=_revalidate_ok,
        )
    )
    app, _sessions = _download_app(downloads, monotonic=lambda: float("nan"))

    response = await _get_download(app, f"/api/v1/downloads/{_DOWNLOAD_TOKEN}")

    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "download_unavailable"}}
    assert downloads.consumed is True
    assert chunks.closed.is_set()
