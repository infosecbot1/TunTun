from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import Protocol
from uuid import UUID, uuid4

import httpx
import pytest
from alembic import command as alembic_command
from fastapi import FastAPI
from starlette.types import Message
from tuntun_contracts.actions import ActionReceipt
from tuntun_contracts.memory import MemoryAudience
from tuntun_contracts.policy import AdminSessionPrincipal, AuthContext
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.data_lifecycle import (
    SqlActionResultRepository,
    SqlOneTimeActionResultStore,
)
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.api.downloads import (
    ActionResultDownloadConsumer,
    DownloadArtifact,
    OwnerDownloadPorts,
    bounded_download_chunks,
    register_owner_download_route,
)
from tuntun_core.api.middleware import OwnerApiBoundaryConfig, OwnerApiSecurityMiddleware
from tuntun_core.api.owner_auth import (
    LoopbackProofRequest,
    LoopbackProofVerification,
    OwnerAuthPorts,
    OwnerProofNonceMiddleware,
    OwnerRequestContext,
)
from tuntun_core.services.data_lifecycle.export import (
    ACTION_RESULT_MAX_PAYLOAD_BYTES,
    ActionResult,
    memory_export_parameters,
)
from tuntun_core.services.data_lifecycle.recovery import DataLifecycleStartupReconciler
from tuntun_core.services.storage_time import utc_storage

from tests.integration.data_lifecycle.test_delete_backup_no_resurrection import (
    _run_delete_crash_boundary,
)
from tests.integration.data_lifecycle.test_export_delete import (
    NOW,
    SQLCIPHER_KEY,
    _action_result,
    _auth_with,
    _binding,
    _Clock,
    _insert_child_lifecycle_memory_fixture_sql,
    _lifecycle_config,
    _LifecycleDatabase,
    _MutableClock,
    _private_path,
    _profile_delete_command_for,
    _receipt_for_result,
    _result_auth,
    _seed_deleted_profile_memory,
    _seed_deletion_inventory,
    _sql_profile_deletion_service,
)

_OWNER_TOKEN = "owner_" + ("a" * 38)
_OWNER_PROOF = "proof." + ("b" * 64)
_NEXT_NONCE = "nonce_" + ("c" * 43)
_STREAM_TEST_TIMEOUT_SECONDS = 10.0


@pytest.fixture
def lifecycle_database(tmp_path: Path) -> Iterator[_LifecycleDatabase]:
    path = _private_path(tmp_path, "lifecycle.db")
    alembic_command.upgrade(_lifecycle_config(path), "head")
    engine = create_sqlcipher_engine(path, SQLCIPHER_KEY)
    try:
        yield _LifecycleDatabase(path, engine)
    finally:
        engine.dispose()


class _BytesStream:
    def __init__(self, payload: bytes) -> None:
        self._payload = payload
        self.closed = asyncio.Event()
        self._sent = False

    def __aiter__(self) -> _BytesStream:
        return self

    async def __anext__(self) -> bytes:
        if self._sent:
            raise StopAsyncIteration
        self._sent = True
        return self._payload

    async def aclose(self) -> None:
        self.closed.set()


class _ChunkedBytesStream:
    def __init__(self, *chunks: bytes) -> None:
        self._chunks = iter(chunks)
        self.closed = asyncio.Event()

    def __aiter__(self) -> _ChunkedBytesStream:
        return self

    async def __anext__(self) -> bytes:
        try:
            return next(self._chunks)
        except StopIteration:
            raise StopAsyncIteration from None

    async def aclose(self) -> None:
        self.closed.set()


class _GatedPayloadChunker:
    def __init__(self, split_after: int) -> None:
        self._split_after = split_after
        self.first_chunk_sent = asyncio.Event()
        self.allow_second_chunk = asyncio.Event()
        self.closed = asyncio.Event()

    def __call__(self, payload: bytes) -> AsyncIterator[bytes]:
        first = payload[: self._split_after]
        second = payload[self._split_after :]

        async def chunks() -> AsyncIterator[bytes]:
            try:
                yield first
                self.first_chunk_sent.set()
                await self.allow_second_chunk.wait()
                yield second
            finally:
                self.closed.set()

        return chunks()


class _DownloadConsumerPort(Protocol):
    def consume_once(
        self,
        token: str,
        context: OwnerRequestContext,
        max_age_seconds: int,
    ) -> Awaitable[DownloadArtifact]: ...


class _Proofs:
    def __init__(self, principal: AdminSessionPrincipal) -> None:
        self._principal = principal

    async def verify_once(self, request: LoopbackProofRequest) -> LoopbackProofVerification:
        if request.token != _OWNER_TOKEN or request.proof != _OWNER_PROOF:
            raise PermissionError("owner proof rejected")
        return LoopbackProofVerification(principal=self._principal, next_nonce=_NEXT_NONCE)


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


class _SqlDownloadConsumer:
    def __init__(
        self,
        store: SqlOneTimeActionResultStore,
        auth: AuthContext,
        receipt: ActionReceipt,
        *,
        split_after: int | None = None,
    ) -> None:
        self._store = store
        self._auth = auth
        self._receipt = receipt
        self._split_after = split_after
        self.streams: list[_BytesStream | _ChunkedBytesStream] = []
        self.max_age_seconds: list[int] = []

    async def consume_once(
        self,
        token: str,
        context: OwnerRequestContext,
        max_age_seconds: int,
    ) -> DownloadArtifact:
        if context.principal.subject_id != self._auth.subject_id:
            raise PermissionError("owner subject mismatch")
        self.max_age_seconds.append(max_age_seconds)
        result = await self._store.consume_authenticated_once(
            token,
            self._auth,
            receipt=self._receipt,
        )
        payload = _download_payload(result.document)
        if self._split_after is None:
            stream = _BytesStream(payload)
        else:
            stream = _ChunkedBytesStream(
                payload[: self._split_after],
                payload[self._split_after :],
            )
        self.streams.append(stream)
        return DownloadArtifact(
            safe_ascii_name=result.filename,
            media_type="application/json",
            content_length=len(payload),
            chunks=stream,
            revalidate_authority=lambda: self._store.require_target_live_for_result(result),
        )


def _principal(subject_id: UUID, household_id: UUID) -> AdminSessionPrincipal:
    return AdminSessionPrincipal(
        admin_session_id=uuid4(),
        household_id=household_id,
        subject_id=subject_id,
        owner_generation=1,
        profile_version=3,
        session_version=1,
        access_mode="loopback",
        authenticated_at=NOW,
        idle_expires_at=NOW + timedelta(minutes=15),
        absolute_expires_at=NOW + timedelta(hours=8),
    )


def _download_app(
    consumer: _DownloadConsumerPort,
    *,
    principal: AdminSessionPrincipal,
    monotonic: Callable[[], float] | None = None,
) -> tuple[OwnerApiSecurityMiddleware, _Sessions]:
    inner = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    inner.router.redirect_slashes = False
    sessions = _Sessions()
    inner.state.owner_access_mode = "loopback"
    inner.state.owner_auth_ports = OwnerAuthPorts(
        login=None,
        loopback_proofs=_Proofs(principal),
        sessions=sessions,
    )
    inner.state.owner_download_ports = OwnerDownloadPorts(
        consume_once=consumer.consume_once,
        monotonic=(lambda: NOW.timestamp()) if monotonic is None else monotonic,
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


async def _run_download_asgi_request(
    app: OwnerApiSecurityMiddleware,
    token: str,
    events: list[Message],
) -> None:
    request_complete = False
    response_complete = asyncio.Event()

    async def receive() -> Message:
        nonlocal request_complete
        if request_complete:
            await response_complete.wait()
            return {"type": "http.disconnect"}
        request_complete = True
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: Message) -> None:
        events.append(message)
        if message["type"] == "http.response.body" and not message.get("more_body", False):
            response_complete.set()

    try:
        await app(
            {
                "type": "http",
                "asgi": {"version": "3.0"},
                "http_version": "1.1",
                "method": "GET",
                "scheme": "http",
                "path": f"/api/v1/downloads/{token}",
                "raw_path": f"/api/v1/downloads/{token}".encode("ascii"),
                "query_string": b"",
                "root_path": "",
                "headers": [
                    (b"host", b"127.0.0.1:8787"),
                    (b"content-length", b"0"),
                    (b"authorization", f"Tuntun {_OWNER_TOKEN}".encode("ascii")),
                    (b"dpop", _OWNER_PROOF.encode("ascii")),
                ],
                "client": ("127.0.0.1", 47_000),
                "server": ("127.0.0.1", 8787),
            },
            receive,
            send,
        )
    finally:
        response_complete.set()


async def _get_download(app: OwnerApiSecurityMiddleware, token: str) -> httpx.Response:
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 47_000))
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://127.0.0.1:8787",
    ) as client:
        return await client.get(
            f"/api/v1/downloads/{token}",
            headers={"Authorization": f"Tuntun {_OWNER_TOKEN}", "DPoP": _OWNER_PROOF},
        )


def _download_payload(document: object) -> bytes:
    return json.dumps(
        document,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


async def _collect_payload(source: AsyncIterator[bytes]) -> bytes:
    return b"".join([chunk async for chunk in source])


def _result_with_receipt(
    *,
    household_id: UUID,
    subject_id: UUID,
    profile_id: UUID | None = None,
    grant_id: UUID | None = None,
    expires_at_offset: timedelta = timedelta(minutes=10),
    filename: str = "profile-export.json",
    document: dict[str, object] | None = None,
) -> tuple[ActionResult, ActionReceipt, AuthContext]:
    result = _action_result(
        subject_id=subject_id,
        grant_id=grant_id or uuid4(),
        receipt_id=uuid4(),
        expires_at=NOW + expires_at_offset,
        filename=filename,
        document=document or {"profile": "private-export"},
    )
    if profile_id is not None:
        result = replace(result, profile_id=profile_id)
    receipt = _receipt_for_result(result, household_id=household_id)
    result = replace(result, receipt=receipt)
    auth = _result_auth(
        proposal_id=result.proposal_id,
        subject_id=result.subject_id,
        idempotency_key=result.idempotency_key,
        grant_id=result.grant_id,
        household_id=household_id,
        resource_id=result.profile_id,
    )
    return result, receipt, auth


def _result_row(database: _LifecycleDatabase, proposal_id: UUID) -> dict[str, object]:
    with database.engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT state,document_json,token,token_sha256,filename,content_disposition "
            "FROM lifecycle_action_results WHERE proposal_id=?",
            (str(proposal_id),),
        ).one()
    return dict(row._mapping)


def _terminal_result_is_scrubbed(database: _LifecycleDatabase, proposal_id: UUID) -> None:
    row = _result_row(database, proposal_id)
    assert row["state"] in {"consumed", "cancelled", "expired"}
    assert row["document_json"] is None
    assert row["token"] is None
    assert row["token_sha256"] is None


def _target_profile_id_for_result(result: ActionResult) -> UUID | None:
    if result.profile_id is not None:
        return result.profile_id
    receipt = result.receipt
    if (
        type(receipt) is ActionReceipt
        and receipt.action_name == "profile.export"
        and type(receipt.resource_id) is UUID
    ):
        return receipt.resource_id
    return None


def _seed_live_profile(
    database: _LifecycleDatabase,
    *,
    household_id: UUID,
    profile_id: UUID,
    profile_class: str = "adult",
) -> None:
    now_text = utc_storage(NOW)
    with database.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT OR IGNORE INTO households"
            "(id,display_label_ciphertext,timezone,created_at) VALUES(?,?,?,?)",
            (str(household_id), b"download-test-household", "Asia/Singapore", now_text),
        )
        connection.exec_driver_sql(
            "INSERT OR IGNORE INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
            (
                str(profile_id),
                str(household_id),
                None,
                0,
                profile_class,
                b"profile-label-ciphertext-has-enough-bytes",
                None,
                b"[]",
                1,
                1,
                3,
                None,
                now_text,
                now_text,
            ),
        )


def _drop_subjects_table(database: _LifecycleDatabase) -> None:
    with database.engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
        connection.exec_driver_sql("DROP TABLE subjects")
        connection.commit()
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")


def _resource_id_only_profile_result_with_receipt(
    *,
    household_id: UUID,
    subject_id: UUID,
    target_profile_id: UUID,
    document: dict[str, object] | None = None,
) -> tuple[ActionResult, ActionReceipt, AuthContext]:
    result = _action_result(
        subject_id=subject_id,
        grant_id=uuid4(),
        receipt_id=uuid4(),
        document=document or {"profile": "legacy-resource-id-only-export"},
    )
    result = replace(result, profile_id=None)
    assert result.receipt_id is not None
    receipt = ActionReceipt(
        receipt_id=result.receipt_id,
        proposal_id=result.proposal_id,
        household_id=household_id,
        action_name="profile.export",
        resource_scope=f"profile:{target_profile_id}",
        resource_id=target_profile_id,
        idempotency_key=result.idempotency_key,
        outcome="executed",
        reason_code="lifecycle_executed",
        occurred_at=NOW,
    )
    result = replace(result, receipt=receipt)
    auth = _result_auth(
        proposal_id=result.proposal_id,
        subject_id=result.subject_id,
        idempotency_key=result.idempotency_key,
        grant_id=result.grant_id,
        household_id=household_id,
        resource_id=target_profile_id,
    )
    return result, receipt, auth


def _memory_result_with_receipt(
    *,
    household_id: UUID,
    actor_id: UUID,
    target_profile_id: UUID,
    memory_id: UUID,
    grant_id: UUID | None = None,
    profile_id: UUID | None = None,
    document: dict[str, object] | None = None,
) -> tuple[ActionResult, ActionReceipt, AuthContext]:
    result = ActionResult(
        proposal_id=uuid4(),
        idempotency_key=uuid4(),
        subject_id=actor_id,
        grant_id=grant_id or uuid4(),
        receipt_id=uuid4(),
        media_type="application/json",
        cache_control="no-store",
        document=document or {"memory": "private-export"},
        expires_at=NOW + timedelta(minutes=10),
        memory_id=memory_id,
        memory_version=1,
        profile_id=profile_id,
        filename="memory-export.json",
    )
    assert result.receipt_id is not None
    receipt = ActionReceipt(
        receipt_id=result.receipt_id,
        proposal_id=result.proposal_id,
        household_id=household_id,
        action_name="memory.export",
        resource_scope=f"memory:{memory_id}",
        resource_id=memory_id,
        idempotency_key=result.idempotency_key,
        outcome="executed",
        reason_code="lifecycle_executed",
        occurred_at=NOW,
    )
    result = replace(result, receipt=receipt)
    binding = _binding(
        household_id=household_id,
        proposal_id=result.proposal_id,
        idempotency_key=result.idempotency_key,
        action_name="memory.export",
        resource_type="memory",
        resource_id=memory_id,
        actor_id=actor_id,
        parameters=memory_export_parameters(
            subject_id=target_profile_id,
            memory_id=memory_id,
            expected_version=1,
            export_format="json",
        ),
    )
    auth = _auth_with(binding, subject_id=actor_id, grant_id=result.grant_id)
    return result, receipt, auth


async def _publish_sql_result(
    database: _LifecycleDatabase,
    clock: _MutableClock,
    result: ActionResult,
) -> tuple[AsyncUnitOfWorkFactory, SqlOneTimeActionResultStore, ActionResult]:
    target_profile_id = _target_profile_id_for_result(result)
    if target_profile_id is not None and type(result.receipt) is ActionReceipt:
        _seed_live_profile(
            database,
            household_id=result.receipt.household_id,
            profile_id=target_profile_id,
        )
    factory = AsyncUnitOfWorkFactory(database.engine)
    store = SqlOneTimeActionResultStore(factory, clock=clock)
    published = await store.publish_once(result)
    return factory, store, published


@pytest.mark.asyncio
async def test_profile_export_token_for_deleted_target_is_terminalized_by_profile_delete(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    owner_id = uuid4()
    child_id = uuid4()
    _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=child_id,
        actor_id=owner_id,
        profile_class="k2",
    )
    # Historical pre-action-boundary child row; cleanup must still handle it.
    _insert_child_lifecycle_memory_fixture_sql(
        lifecycle_database,
        household_id=household_id,
        subject_id=child_id,
        audience=MemoryAudience.SUBJECT_PRIVATE,
    )
    deleted_api_result, deleted_api_receipt, deleted_api_auth = _result_with_receipt(
        household_id=household_id,
        subject_id=owner_id,
        profile_id=child_id,
        document={"profile": "deleted-child-api-export"},
    )
    deleted_direct_result, deleted_direct_receipt, deleted_direct_auth = _result_with_receipt(
        household_id=household_id,
        subject_id=owner_id,
        profile_id=child_id,
        document={"profile": "deleted-child-direct-export"},
    )
    live_result, live_receipt, live_auth = _result_with_receipt(
        household_id=household_id,
        subject_id=owner_id,
        profile_id=owner_id,
        document={"profile": "live-owner-export"},
    )
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    store = SqlOneTimeActionResultStore(factory, clock=clock)
    try:
        deleted_api_published = await store.publish_once(deleted_api_result)
        deleted_direct_published = await store.publish_once(deleted_direct_result)
        live_published = await store.publish_once(live_result)
        assert deleted_api_published.token is not None
        assert deleted_direct_published.token is not None
        assert live_published.token is not None

        delete_factory, deletion = _sql_profile_deletion_service(
            lifecycle_database,
            clock=_Clock(),
            backups=None,
        )
        try:
            command, auth = _profile_delete_command_for(
                profile_id=child_id,
                household_id=household_id,
                actor_id=owner_id,
            )
            await deletion.delete(command, auth)
        finally:
            await delete_factory.aclose()

        with pytest.raises(PermissionError, match="action_result_cancelled"):
            await store.consume_authenticated_once(
                deleted_direct_published.token,
                deleted_direct_auth,
                receipt=deleted_direct_receipt,
            )

        deleted_consumer = _SqlDownloadConsumer(store, deleted_api_auth, deleted_api_receipt)
        deleted_app, _deleted_sessions = _download_app(
            deleted_consumer,
            principal=_principal(owner_id, household_id),
            monotonic=clock.monotonic,
        )
        deleted_response = await _get_download(deleted_app, deleted_api_published.token)
        assert deleted_response.status_code == 410
        assert deleted_api_published.token not in deleted_response.text
        assert deleted_consumer.streams == []
        _terminal_result_is_scrubbed(lifecycle_database, deleted_api_result.proposal_id)
        _terminal_result_is_scrubbed(lifecycle_database, deleted_direct_result.proposal_id)

        live_consumer = _SqlDownloadConsumer(store, live_auth, live_receipt)
        live_app, _live_sessions = _download_app(
            live_consumer,
            principal=_principal(owner_id, household_id),
            monotonic=clock.monotonic,
        )
        live_response = await _get_download(live_app, live_published.token)
        assert live_response.status_code == 200
        assert live_response.content == _download_payload(live_result.document)
        assert all(stream.closed.is_set() for stream in live_consumer.streams)
        _terminal_result_is_scrubbed(lifecycle_database, live_result.proposal_id)
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_profile_export_stream_rechecks_deleted_child_target_after_consumption(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    owner_id = uuid4()
    child_id = uuid4()
    _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=child_id,
        actor_id=owner_id,
        profile_class="k2",
    )
    # Historical pre-action-boundary child row; cleanup must still handle it.
    _insert_child_lifecycle_memory_fixture_sql(
        lifecycle_database,
        household_id=household_id,
        subject_id=child_id,
        audience=MemoryAudience.SUBJECT_PRIVATE,
    )
    result, receipt, auth = _result_with_receipt(
        household_id=household_id,
        subject_id=owner_id,
        profile_id=child_id,
        document={"profile": "first-chunk-and-second-chunk"},
    )
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    store = SqlOneTimeActionResultStore(factory, clock=clock)
    try:
        published = await store.publish_once(result)
        assert published.token is not None
        consumer = _SqlDownloadConsumer(
            store,
            auth,
            receipt,
            split_after=len(b'{"profile":"first'),
        )
        artifact = await consumer.consume_once(
            published.token,
            OwnerRequestContext(principal=_principal(owner_id, household_id)),
            60,
        )
        stream = bounded_download_chunks(
            artifact,
            revalidate=lambda: asyncio.sleep(0),
            monotonic=clock.monotonic,
        )
        try:
            first_chunk = await anext(stream)

            delete_factory, deletion = _sql_profile_deletion_service(
                lifecycle_database,
                clock=_Clock(),
                backups=None,
            )
            try:
                command, delete_auth = _profile_delete_command_for(
                    profile_id=child_id,
                    household_id=household_id,
                    actor_id=owner_id,
                )
                await deletion.delete(command, delete_auth)
            finally:
                await delete_factory.aclose()

            with pytest.raises(PermissionError, match="action_result_cancelled"):
                await anext(stream)
        finally:
            await stream.aclose()

        assert first_chunk == b'{"profile":"first'
        assert all(stream.closed.is_set() for stream in consumer.streams)
        _terminal_result_is_scrubbed(lifecycle_database, result.proposal_id)
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_production_action_result_download_consumer_rechecks_deleted_child_target(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    owner_id = uuid4()
    child_id = uuid4()
    _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=child_id,
        actor_id=owner_id,
        profile_class="k2",
    )
    # Historical pre-action-boundary child row; cleanup must still handle it.
    _insert_child_lifecycle_memory_fixture_sql(
        lifecycle_database,
        household_id=household_id,
        subject_id=child_id,
        audience=MemoryAudience.SUBJECT_PRIVATE,
    )
    result, receipt, auth = _result_with_receipt(
        household_id=household_id,
        subject_id=owner_id,
        profile_id=child_id,
        document={"profile": "production-consumer-first-and-second"},
    )
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    store = SqlOneTimeActionResultStore(factory, clock=clock)
    chunker = _GatedPayloadChunker(len(b'{"profile":"production'))
    events: list[Message] = []

    try:
        published = await store.publish_once(result)
        assert published.token is not None
        consumer = ActionResultDownloadConsumer(
            store=store,
            auth=auth,
            receipt=receipt,
            chunks_from_payload=chunker,
        )
        app, sessions = _download_app(
            consumer,
            principal=_principal(owner_id, household_id),
            monotonic=clock.monotonic,
        )
        request = asyncio.create_task(
            _run_download_asgi_request(app, published.token, events),
            name="production-owner-download",
        )
        try:
            await asyncio.wait_for(
                chunker.first_chunk_sent.wait(),
                timeout=_STREAM_TEST_TIMEOUT_SECONDS,
            )
        except TimeoutError:
            done = request.done()
            error = request.exception() if done and not request.cancelled() else None
            pytest.fail(
                f"production download stream did not reach first chunk; "
                f"done={done} error={error!r} events={events!r}"
            )

        delete_factory, deletion = _sql_profile_deletion_service(
            lifecycle_database,
            clock=_Clock(),
            backups=None,
        )
        try:
            command, delete_auth = _profile_delete_command_for(
                profile_id=child_id,
                household_id=household_id,
                actor_id=owner_id,
            )
            await deletion.delete(command, delete_auth)
        finally:
            await delete_factory.aclose()

        chunker.allow_second_chunk.set()
        with pytest.raises(RuntimeError, match="owner_api_response_protocol_violation"):
            await asyncio.wait_for(request, timeout=_STREAM_TEST_TIMEOUT_SECONDS)
        assert sessions.calls >= 2
        assert [
            event.get("body", b"")
            for event in events
            if event["type"] == "http.response.body" and event.get("body")
        ] == [b'{"profile":"production']
        assert any(
            event["type"] == "http.response.start" and event["status"] == 200 for event in events
        )
        assert chunker.closed.is_set()
        _terminal_result_is_scrubbed(lifecycle_database, result.proposal_id)
    finally:
        if "request" in locals() and not request.done():
            request.cancel()
            with pytest.raises(asyncio.CancelledError):
                await request
        await factory.aclose()


@pytest.mark.asyncio
async def test_startup_reconciliation_terminalizes_deleted_target_export_after_tombstone_crash(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    owner_id = uuid4()
    child_id = uuid4()
    _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=child_id,
        actor_id=owner_id,
        profile_class="k2",
    )
    # Historical pre-action-boundary child row; cleanup must still handle it.
    _insert_child_lifecycle_memory_fixture_sql(
        lifecycle_database,
        household_id=household_id,
        subject_id=child_id,
        audience=MemoryAudience.SUBJECT_PRIVATE,
    )
    result, receipt, auth = _result_with_receipt(
        household_id=household_id,
        subject_id=owner_id,
        profile_id=child_id,
        document={"profile": "crashed-deleted-child-export"},
    )
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    store = SqlOneTimeActionResultStore(factory, clock=clock)
    try:
        published = await store.publish_once(result)
        assert published.token is not None

        _run_delete_crash_boundary(
            lifecycle_database,
            household_id=household_id,
            profile_id=child_id,
            actor_id=owner_id,
            boundary="after_tombstone",
        )

        restart_factory, restarted_delete = _sql_profile_deletion_service(
            lifecycle_database,
            clock=_Clock(),
            backups=None,
        )
        restarted_store = SqlOneTimeActionResultStore(restart_factory, clock=clock)
        try:
            await DataLifecycleStartupReconciler(
                profile_deletions=restarted_delete,
                action_results=restarted_store,
            ).reconcile_pending()
        finally:
            await restart_factory.aclose()

        with pytest.raises(PermissionError, match="action_result_cancelled"):
            await store.consume_authenticated_once(published.token, auth, receipt=receipt)

        app, consumer_sessions = _download_app(
            _SqlDownloadConsumer(store, auth, receipt),
            principal=_principal(owner_id, household_id),
            monotonic=clock.monotonic,
        )
        response = await _get_download(app, published.token)
        assert response.status_code == 410
        assert consumer_sessions.calls == 1
        _terminal_result_is_scrubbed(lifecycle_database, result.proposal_id)
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_sql_download_consume_rechecks_target_liveness_and_scrubs_stale_export(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    owner_id = uuid4()
    child_id = uuid4()
    _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=child_id,
        actor_id=owner_id,
        profile_class="k2",
    )
    result, receipt, auth = _result_with_receipt(
        household_id=household_id,
        subject_id=owner_id,
        profile_id=child_id,
        document={"profile": "stale-deleted-child-export"},
    )
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    store = SqlOneTimeActionResultStore(factory, clock=clock)
    try:
        published = await store.publish_once(result)
        assert published.token is not None

        with lifecycle_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE subjects SET active=0,revoked_at=? WHERE id=?",
                (utc_storage(NOW), str(child_id)),
            )

        consumer = _SqlDownloadConsumer(store, auth, receipt)
        app, sessions = _download_app(
            consumer,
            principal=_principal(owner_id, household_id),
            monotonic=clock.monotonic,
        )
        response = await _get_download(app, published.token)
        assert response.status_code == 410
        assert sessions.calls == 1
        assert consumer.streams == []
        _terminal_result_is_scrubbed(lifecycle_database, result.proposal_id)
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_sql_publish_and_recover_recheck_deleted_target_liveness(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    owner_id = uuid4()
    child_id = uuid4()
    _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=child_id,
        actor_id=owner_id,
        profile_class="k2",
    )
    recover_result, recover_receipt, recover_auth = _result_with_receipt(
        household_id=household_id,
        subject_id=owner_id,
        profile_id=child_id,
        document={"profile": "recover-stale-deleted-child-export"},
    )
    publish_result, _publish_receipt, _publish_auth = _result_with_receipt(
        household_id=household_id,
        subject_id=owner_id,
        profile_id=child_id,
        document={"profile": "publish-after-deleted-child-export"},
    )
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    store = SqlOneTimeActionResultStore(factory, clock=clock)
    try:
        published = await store.publish_once(recover_result)
        assert published.token is not None

        with lifecycle_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE subjects SET active=0,revoked_at=? WHERE id=?",
                (utc_storage(NOW), str(child_id)),
            )

        with pytest.raises(PermissionError, match="action_result_cancelled"):
            await store.recover_token_for_receipt(recover_receipt, recover_auth)
        _terminal_result_is_scrubbed(lifecycle_database, recover_result.proposal_id)

        with pytest.raises(PermissionError, match="action_result_cancelled"):
            await store.publish_once(publish_result)
        with lifecycle_database.engine.connect() as connection:
            count = connection.exec_driver_sql(
                "SELECT COUNT(*) FROM lifecycle_action_results WHERE proposal_id=?",
                (str(publish_result.proposal_id),),
            ).scalar_one()
        assert count == 0
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_sql_publish_fails_closed_for_missing_target_profile(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    owner_id = uuid4()
    missing_child_id = uuid4()
    _seed_live_profile(lifecycle_database, household_id=household_id, profile_id=owner_id)
    result, _receipt, _auth = _result_with_receipt(
        household_id=household_id,
        subject_id=owner_id,
        profile_id=missing_child_id,
        document={"profile": "missing-child-export"},
    )
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    store = SqlOneTimeActionResultStore(factory, clock=clock)
    try:
        with pytest.raises(PermissionError, match="action_result_cancelled"):
            await store.publish_once(result)
        with lifecycle_database.engine.connect() as connection:
            count = connection.exec_driver_sql(
                "SELECT COUNT(*) FROM lifecycle_action_results WHERE proposal_id=?",
                (str(result.proposal_id),),
            ).scalar_one()
        assert count == 0
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_sql_publish_fails_closed_when_subjects_table_is_missing(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    owner_id = uuid4()
    child_id = uuid4()
    result, _receipt, _auth = _result_with_receipt(
        household_id=household_id,
        subject_id=owner_id,
        profile_id=child_id,
        document={"profile": "missing-subjects-table-must-not-publish"},
    )
    _drop_subjects_table(lifecycle_database)
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    store = SqlOneTimeActionResultStore(factory, clock=clock)
    try:
        with pytest.raises(PermissionError, match="action_result_cancelled"):
            await store.publish_once(result)
        with lifecycle_database.engine.connect() as connection:
            count = connection.exec_driver_sql(
                "SELECT COUNT(*) FROM lifecycle_action_results WHERE proposal_id=?",
                (str(result.proposal_id),),
            ).scalar_one()
        assert count == 0
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_sql_resource_id_only_profile_export_fails_closed_for_deleted_target(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    owner_id = uuid4()
    child_id = uuid4()
    _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=child_id,
        actor_id=owner_id,
        profile_class="k2",
    )
    result, receipt, auth = _resource_id_only_profile_result_with_receipt(
        household_id=household_id,
        subject_id=owner_id,
        target_profile_id=child_id,
        document={"profile": "legacy-resource-id-only-deleted-child-export"},
    )
    publish_after_delete, _publish_receipt, _publish_auth = (
        _resource_id_only_profile_result_with_receipt(
            household_id=household_id,
            subject_id=owner_id,
            target_profile_id=child_id,
            document={"profile": "legacy-resource-id-only-publish-after-delete"},
        )
    )
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    store = SqlOneTimeActionResultStore(factory, clock=clock)
    try:
        published = await store.publish_once(result)
        assert published.token is not None

        with lifecycle_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE subjects SET active=0,revoked_at=? WHERE id=?",
                (utc_storage(NOW), str(child_id)),
            )

        app, sessions = _download_app(
            _SqlDownloadConsumer(store, auth, receipt),
            principal=_principal(owner_id, household_id),
            monotonic=clock.monotonic,
        )
        response = await _get_download(app, published.token)
        assert response.status_code == 410
        assert sessions.calls == 1
        _terminal_result_is_scrubbed(lifecycle_database, result.proposal_id)

        with pytest.raises(PermissionError, match="action_result_cancelled"):
            await store.publish_once(publish_after_delete)
        with lifecycle_database.engine.connect() as connection:
            count = connection.exec_driver_sql(
                "SELECT COUNT(*) FROM lifecycle_action_results WHERE proposal_id=?",
                (str(publish_after_delete.proposal_id),),
            ).scalar_one()
        assert count == 0
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_sql_publish_in_uow_returns_commit_safe_cancelled_outcome_for_stale_target(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    owner_id = uuid4()
    child_id = uuid4()
    _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=child_id,
        actor_id=owner_id,
        profile_class="k2",
    )
    result, receipt, auth = _result_with_receipt(
        household_id=household_id,
        subject_id=owner_id,
        profile_id=child_id,
        document={"profile": "in-uow-stale-deleted-child-export"},
    )
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    store = SqlOneTimeActionResultStore(factory, clock=clock)
    try:
        published = await store.publish_once(result)
        assert published.token is not None
        with lifecycle_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE subjects SET active=0,revoked_at=? WHERE id=?",
                (utc_storage(NOW), str(child_id)),
            )

        async with factory() as uow:
            outcome = await SqlActionResultRepository(uow, store).publish_once_in_uow(result)
            assert outcome == ("action_result_cancelled",)
            await uow.commit()

        _terminal_result_is_scrubbed(lifecycle_database, result.proposal_id)
        with pytest.raises(PermissionError, match="action_result_cancelled"):
            await store.consume_authenticated_once(published.token, auth, receipt=receipt)
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_sql_target_liveness_is_household_bound_for_publish_consume_and_recover(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    stored_household_id = uuid4()
    other_household_id = uuid4()
    owner_id = uuid4()
    target_id = uuid4()
    _seed_live_profile(
        lifecycle_database,
        household_id=stored_household_id,
        profile_id=owner_id,
    )
    _seed_live_profile(
        lifecycle_database,
        household_id=stored_household_id,
        profile_id=target_id,
    )
    consume_result, consume_receipt, consume_auth = _result_with_receipt(
        household_id=stored_household_id,
        subject_id=owner_id,
        profile_id=target_id,
        document={"profile": "cross-household-consume-export"},
    )
    recover_result, recover_receipt, recover_auth = _result_with_receipt(
        household_id=stored_household_id,
        subject_id=owner_id,
        profile_id=target_id,
        document={"profile": "cross-household-recover-export"},
    )
    publish_result, _publish_receipt, _publish_auth = _result_with_receipt(
        household_id=stored_household_id,
        subject_id=owner_id,
        profile_id=target_id,
        document={"profile": "cross-household-publish-export"},
    )
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    store = SqlOneTimeActionResultStore(factory, clock=clock)
    try:
        consume_published = await store.publish_once(consume_result)
        recover_published = await store.publish_once(recover_result)
        assert consume_published.token is not None
        assert recover_published.token is not None
        _seed_live_profile(
            lifecycle_database,
            household_id=other_household_id,
            profile_id=uuid4(),
        )
        with lifecycle_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE subjects SET household_id=? WHERE id=?",
                (str(other_household_id), str(target_id)),
            )

        app, sessions = _download_app(
            _SqlDownloadConsumer(store, consume_auth, consume_receipt),
            principal=_principal(owner_id, stored_household_id),
            monotonic=clock.monotonic,
        )
        response = await _get_download(app, consume_published.token)
        assert response.status_code == 410
        assert sessions.calls == 1
        _terminal_result_is_scrubbed(lifecycle_database, consume_result.proposal_id)

        with pytest.raises(PermissionError, match="action_result_cancelled"):
            await store.recover_token_for_receipt(recover_receipt, recover_auth)
        _terminal_result_is_scrubbed(lifecycle_database, recover_result.proposal_id)

        with pytest.raises(PermissionError, match="action_result_cancelled"):
            await store.publish_once(publish_result)
        with lifecycle_database.engine.connect() as connection:
            count = connection.exec_driver_sql(
                "SELECT COUNT(*) FROM lifecycle_action_results WHERE proposal_id=?",
                (str(publish_result.proposal_id),),
            ).scalar_one()
        assert count == 0
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_memory_export_token_for_deleted_child_target_is_terminalized_by_profile_delete(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    owner_id = uuid4()
    child_id = uuid4()
    _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=child_id,
        actor_id=owner_id,
        profile_class="k2",
    )
    # Historical pre-action-boundary child row; cleanup must still handle it.
    child_memory_id = _insert_child_lifecycle_memory_fixture_sql(
        lifecycle_database,
        household_id=household_id,
        subject_id=child_id,
        audience=MemoryAudience.SUBJECT_PRIVATE,
    ).memory_id
    owner_memory_id = await _seed_deleted_profile_memory(
        lifecycle_database,
        household_id=household_id,
        profile_id=owner_id,
    )
    route_result, route_receipt, route_auth = _memory_result_with_receipt(
        household_id=household_id,
        actor_id=owner_id,
        target_profile_id=child_id,
        memory_id=child_memory_id,
        document={"memory": "deleted-child-route"},
    )
    direct_result, direct_receipt, direct_auth = _memory_result_with_receipt(
        household_id=household_id,
        actor_id=owner_id,
        target_profile_id=child_id,
        memory_id=child_memory_id,
        document={"memory": "deleted-child-direct"},
    )
    recover_result, recover_receipt, recover_auth = _memory_result_with_receipt(
        household_id=household_id,
        actor_id=owner_id,
        target_profile_id=child_id,
        memory_id=child_memory_id,
        document={"memory": "deleted-child-recover"},
    )
    publish_after_delete, _publish_after_delete_receipt, _publish_after_delete_auth = (
        _memory_result_with_receipt(
            household_id=household_id,
            actor_id=owner_id,
            target_profile_id=child_id,
            memory_id=child_memory_id,
            document={"memory": "deleted-child-publish-after-delete"},
        )
    )
    live_result, live_receipt, live_auth = _memory_result_with_receipt(
        household_id=household_id,
        actor_id=owner_id,
        target_profile_id=owner_id,
        memory_id=owner_memory_id,
        document={"memory": "live-owner-memory"},
    )
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    store = SqlOneTimeActionResultStore(factory, clock=clock)
    try:
        route_published = await store.publish_once(route_result)
        direct_published = await store.publish_once(direct_result)
        recover_published = await store.publish_once(recover_result)
        live_published = await store.publish_once(live_result)
        assert route_published.token is not None
        assert direct_published.token is not None
        assert recover_published.token is not None
        assert live_published.token is not None

        delete_factory, deletion = _sql_profile_deletion_service(
            lifecycle_database,
            clock=_Clock(),
            backups=None,
        )
        try:
            command, auth = _profile_delete_command_for(
                profile_id=child_id,
                household_id=household_id,
                actor_id=owner_id,
            )
            await deletion.delete(command, auth)
        finally:
            await delete_factory.aclose()

        with pytest.raises(PermissionError, match="action_result_cancelled"):
            await store.consume_authenticated_once(
                direct_published.token,
                direct_auth,
                receipt=direct_receipt,
            )
        with pytest.raises(PermissionError, match="action_result_cancelled"):
            await store.recover_token_for_receipt(recover_receipt, recover_auth)
        with pytest.raises(PermissionError, match="action_result_cancelled"):
            await store.publish_once(route_result)
        with pytest.raises(PermissionError, match="action_result_cancelled"):
            await store.publish_once(publish_after_delete)
        with lifecycle_database.engine.connect() as connection:
            count = connection.exec_driver_sql(
                "SELECT COUNT(*) FROM lifecycle_action_results WHERE proposal_id=?",
                (str(publish_after_delete.proposal_id),),
            ).scalar_one()
        assert count == 0

        app, sessions = _download_app(
            ActionResultDownloadConsumer(
                store=store,
                auth=route_auth,
                receipt=route_receipt,
            ),
            principal=_principal(owner_id, household_id),
            monotonic=clock.monotonic,
        )
        response = await _get_download(app, route_published.token)
        assert response.status_code == 410
        assert route_published.token not in response.text
        assert sessions.calls == 1
        _terminal_result_is_scrubbed(lifecycle_database, route_result.proposal_id)
        _terminal_result_is_scrubbed(lifecycle_database, direct_result.proposal_id)
        _terminal_result_is_scrubbed(lifecycle_database, recover_result.proposal_id)

        live_app, _live_sessions = _download_app(
            ActionResultDownloadConsumer(
                store=store,
                auth=live_auth,
                receipt=live_receipt,
            ),
            principal=_principal(owner_id, household_id),
            monotonic=clock.monotonic,
        )
        live_response = await _get_download(live_app, live_published.token)
        assert live_response.status_code == 200
        assert live_response.content == _download_payload(live_result.document)
        _terminal_result_is_scrubbed(lifecycle_database, live_result.proposal_id)
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_memory_export_stream_rechecks_deleted_child_target_after_consumption(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    owner_id = uuid4()
    child_id = uuid4()
    _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=child_id,
        actor_id=owner_id,
        profile_class="k2",
    )
    # Historical pre-action-boundary child row; cleanup must still handle it.
    child_memory_id = _insert_child_lifecycle_memory_fixture_sql(
        lifecycle_database,
        household_id=household_id,
        subject_id=child_id,
        audience=MemoryAudience.SUBJECT_PRIVATE,
    ).memory_id
    result, receipt, auth = _memory_result_with_receipt(
        household_id=household_id,
        actor_id=owner_id,
        target_profile_id=child_id,
        memory_id=child_memory_id,
        document={"memory": "first-chunk-and-second-chunk"},
    )
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    store = SqlOneTimeActionResultStore(factory, clock=clock)
    chunker = _GatedPayloadChunker(len(b'{"memory":"first'))
    events: list[Message] = []
    try:
        published = await store.publish_once(result)
        assert published.token is not None
        app, _sessions = _download_app(
            ActionResultDownloadConsumer(
                store=store,
                auth=auth,
                receipt=receipt,
                chunks_from_payload=chunker,
            ),
            principal=_principal(owner_id, household_id),
            monotonic=clock.monotonic,
        )
        request = asyncio.create_task(
            _run_download_asgi_request(app, published.token, events),
            name="production-owner-memory-download",
        )
        try:
            await asyncio.wait_for(
                chunker.first_chunk_sent.wait(),
                timeout=_STREAM_TEST_TIMEOUT_SECONDS,
            )
        except TimeoutError:
            done = request.done()
            error = request.exception() if done and not request.cancelled() else None
            pytest.fail(
                f"memory download stream did not reach first chunk; "
                f"done={done} error={error!r} events={events!r}"
            )

        delete_factory, deletion = _sql_profile_deletion_service(
            lifecycle_database,
            clock=_Clock(),
            backups=None,
        )
        try:
            command, delete_auth = _profile_delete_command_for(
                profile_id=child_id,
                household_id=household_id,
                actor_id=owner_id,
            )
            await deletion.delete(command, delete_auth)
        finally:
            await delete_factory.aclose()

        chunker.allow_second_chunk.set()
        with pytest.raises(RuntimeError, match="owner_api_response_protocol_violation"):
            await asyncio.wait_for(request, timeout=_STREAM_TEST_TIMEOUT_SECONDS)
        assert [
            event.get("body", b"")
            for event in events
            if event["type"] == "http.response.body" and event.get("body")
        ] == [b'{"memory":"first']
        assert chunker.closed.is_set()
        _terminal_result_is_scrubbed(lifecycle_database, result.proposal_id)
    finally:
        if "request" in locals() and not request.done():
            request.cancel()
            with pytest.raises(asyncio.CancelledError):
                await request
        await factory.aclose()


@pytest.mark.asyncio
async def test_startup_reconciliation_cancels_deleted_target_memory_export_after_crash(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    owner_id = uuid4()
    child_id = uuid4()
    _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=child_id,
        actor_id=owner_id,
        profile_class="k2",
    )
    # Historical pre-action-boundary child row; cleanup must still handle it.
    child_memory_id = _insert_child_lifecycle_memory_fixture_sql(
        lifecycle_database,
        household_id=household_id,
        subject_id=child_id,
        audience=MemoryAudience.SUBJECT_PRIVATE,
    ).memory_id
    result, receipt, auth = _memory_result_with_receipt(
        household_id=household_id,
        actor_id=owner_id,
        target_profile_id=child_id,
        memory_id=child_memory_id,
        document={"memory": "crashed-deleted-child-memory-export"},
    )
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    store = SqlOneTimeActionResultStore(factory, clock=clock)
    try:
        published = await store.publish_once(result)
        assert published.token is not None

        _run_delete_crash_boundary(
            lifecycle_database,
            household_id=household_id,
            profile_id=child_id,
            actor_id=owner_id,
            boundary="after_tombstone",
        )

        restart_factory, restarted_delete = _sql_profile_deletion_service(
            lifecycle_database,
            clock=_Clock(),
            backups=None,
        )
        restarted_store = SqlOneTimeActionResultStore(restart_factory, clock=clock)
        try:
            await DataLifecycleStartupReconciler(
                profile_deletions=restarted_delete,
                action_results=restarted_store,
            ).reconcile_pending()
        finally:
            await restart_factory.aclose()

        with pytest.raises(PermissionError, match="action_result_cancelled"):
            await store.consume_authenticated_once(published.token, auth, receipt=receipt)
        _terminal_result_is_scrubbed(lifecycle_database, result.proposal_id)
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_memory_export_publish_rejects_mismatched_memory_profile_binding(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    owner_id = uuid4()
    child_id = uuid4()
    _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=child_id,
        actor_id=owner_id,
        profile_class="k2",
    )
    # Historical pre-action-boundary child row; cleanup must still handle it.
    child_memory_id = _insert_child_lifecycle_memory_fixture_sql(
        lifecycle_database,
        household_id=household_id,
        subject_id=child_id,
        audience=MemoryAudience.SUBJECT_PRIVATE,
    ).memory_id
    result, _receipt, _auth = _memory_result_with_receipt(
        household_id=household_id,
        actor_id=owner_id,
        target_profile_id=child_id,
        memory_id=child_memory_id,
        profile_id=owner_id,
        document={"memory": "mismatched-memory-profile-binding"},
    )
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    store = SqlOneTimeActionResultStore(factory, clock=clock)
    try:
        with pytest.raises(PermissionError, match="action_result_cancelled"):
            await store.publish_once(result)
        with lifecycle_database.engine.connect() as connection:
            count = connection.exec_driver_sql(
                "SELECT COUNT(*) FROM lifecycle_action_results WHERE proposal_id=?",
                (str(result.proposal_id),),
            ).scalar_one()
        assert count == 0
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_sql_one_time_export_download_is_idempotent_single_use_and_no_store(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    subject_id = uuid4()
    result, receipt, auth = _result_with_receipt(
        household_id=household_id,
        subject_id=subject_id,
        document={"profile": "private-export", "sentinel": "do-not-cache"},
    )
    factory, store, published = await _publish_sql_result(lifecycle_database, clock, result)
    try:
        replayed = await store.publish_once(result)
        assert replayed.token == published.token
        assert published.token is not None
        consumer = _SqlDownloadConsumer(store, auth, receipt)
        app, sessions = _download_app(
            consumer,
            principal=_principal(subject_id, household_id),
            monotonic=clock.monotonic,
        )

        first = await _get_download(app, published.token)
        second = await _get_download(app, published.token)

        assert first.status_code == 200
        assert first.headers["cache-control"] == "no-store"
        assert first.headers["content-disposition"] == (
            'attachment; filename="profile-export.json"'
        )
        assert first.content == _download_payload(result.document)
        assert b"do-not-cache" in first.content
        assert second.status_code == 410
        assert published.token not in second.text
        assert consumer.max_age_seconds == [60, 60]
        assert sessions.calls >= 4
        assert all(stream.closed.is_set() for stream in consumer.streams)
        _terminal_result_is_scrubbed(lifecycle_database, result.proposal_id)
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_sql_one_time_export_download_preserves_ttbk_payload_and_scrubs_terminal_row(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    subject_id = uuid4()
    payload = b"TTBK1\x00\x00\x00\x02{}encrypted-profile-export"
    result, receipt, auth = _result_with_receipt(
        household_id=household_id,
        subject_id=subject_id,
        filename="profile-export.ttbk",
        document={"format": "TTBK1"},
    )
    result = replace(result, media_type="application/octet-stream", payload=payload)
    factory, store, published = await _publish_sql_result(lifecycle_database, clock, result)
    try:
        assert published.token is not None
        consumer = ActionResultDownloadConsumer(store=store, auth=auth, receipt=receipt)

        artifact = await consumer.consume_once(
            published.token,
            OwnerRequestContext(principal=_principal(subject_id, household_id)),
            60,
        )

        assert artifact.safe_ascii_name == "profile-export.ttbk"
        assert artifact.media_type == "application/octet-stream"
        assert artifact.content_length == len(payload)
        assert await _collect_payload(artifact.chunks) == payload
        _terminal_result_is_scrubbed(lifecycle_database, result.proposal_id)
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_sql_one_time_export_binary_payload_uses_exact_shared_bound(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    subject_id = uuid4()
    payload = b"TTBK1" + (b"x" * (ACTION_RESULT_MAX_PAYLOAD_BYTES - len(b"TTBK1")))
    result, _receipt, _auth = _result_with_receipt(
        household_id=household_id,
        subject_id=subject_id,
        filename="profile-export.ttbk",
        document={"format": "TTBK1"},
    )
    result = replace(result, media_type="application/octet-stream", payload=payload)
    factory, _store, published = await _publish_sql_result(lifecycle_database, clock, result)
    try:
        assert published.payload == payload
        with pytest.raises(ValueError, match="action result payload size is invalid"):
            replace(result, payload=payload + b"x")
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_sql_one_time_export_binary_envelope_rejects_extra_fields(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    subject_id = uuid4()
    payload = b"TTBK1\x00\x00\x00\x02{}encrypted-profile-export"
    result, receipt, auth = _result_with_receipt(
        household_id=household_id,
        subject_id=subject_id,
        filename="profile-export.ttbk",
        document={"format": "TTBK1"},
    )
    result = replace(result, media_type="application/octet-stream", payload=payload)
    factory, store, published = await _publish_sql_result(lifecycle_database, clock, result)
    try:
        assert published.token is not None
        with lifecycle_database.engine.begin() as connection:
            stored = connection.exec_driver_sql(
                "SELECT document_json FROM lifecycle_action_results WHERE proposal_id=?",
                (str(result.proposal_id),),
            ).scalar_one()
            envelope = json.loads(stored)
            envelope["__tuntun_action_result_binary_v1"]["unexpected"] = True
            connection.exec_driver_sql(
                "UPDATE lifecycle_action_results SET document_json=? WHERE proposal_id=?",
                (json.dumps(envelope), str(result.proposal_id)),
            )

        with pytest.raises(ValueError, match="action result document row corrupt"):
            await store.consume_authenticated_once(published.token, auth, receipt=receipt)
    finally:
        await factory.aclose()


@pytest.mark.parametrize(
    "cancel",
    ("cancel_for_disconnect", "cancel_for_logout", "cancel_for_privacy_activation"),
)
@pytest.mark.asyncio
async def test_sql_download_result_cancellations_block_real_api_path(
    lifecycle_database: _LifecycleDatabase,
    cancel: str,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    subject_id = uuid4()
    result, receipt, auth = _result_with_receipt(
        household_id=household_id,
        subject_id=subject_id,
    )
    factory, store, published = await _publish_sql_result(lifecycle_database, clock, result)
    try:
        assert published.token is not None
        cancelled = await getattr(store, cancel)(subject_id)
        assert cancelled == (published.token,)
        consumer = _SqlDownloadConsumer(store, auth, receipt)
        app, _sessions = _download_app(
            consumer,
            principal=_principal(subject_id, household_id),
            monotonic=clock.monotonic,
        )

        response = await _get_download(app, published.token)

        assert response.status_code == 410
        assert published.token not in response.text
        assert consumer.streams == []
        _terminal_result_is_scrubbed(lifecycle_database, result.proposal_id)
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_sql_download_expiry_and_startup_cleanup_scrub_orphaned_result(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    subject_id = uuid4()
    result, receipt, auth = _result_with_receipt(
        household_id=household_id,
        subject_id=subject_id,
        expires_at_offset=timedelta(seconds=5),
    )
    factory, store, published = await _publish_sql_result(lifecycle_database, clock, result)
    try:
        assert published.token is not None
        clock.advance(timedelta(seconds=6))
        startup = DataLifecycleStartupReconciler(action_results=store)

        summary = await startup.reconcile_pending()

        assert summary.expired_download_tokens == (published.token,)
        consumer = _SqlDownloadConsumer(store, auth, receipt)
        app, _sessions = _download_app(
            consumer,
            principal=_principal(subject_id, household_id),
            monotonic=clock.monotonic,
        )
        response = await _get_download(app, published.token)
        assert response.status_code == 410
        assert consumer.streams == []
        _terminal_result_is_scrubbed(lifecycle_database, result.proposal_id)
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_sql_download_filename_injection_is_sanitized_before_route_headers(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    subject_id = uuid4()
    result, receipt, auth = _result_with_receipt(
        household_id=household_id,
        subject_id=subject_id,
        filename="../profile\r\nX-Cache: public.ttbk",
    )
    factory, store, published = await _publish_sql_result(lifecycle_database, clock, result)
    try:
        assert published.token is not None
        assert published.filename == "profile.ttbk"
        consumer = _SqlDownloadConsumer(store, auth, receipt)
        app, _sessions = _download_app(
            consumer,
            principal=_principal(subject_id, household_id),
            monotonic=clock.monotonic,
        )

        response = await _get_download(app, published.token)

        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["content-disposition"] == 'attachment; filename="profile.ttbk"'
        assert "\r" not in response.headers["content-disposition"]
        assert "\n" not in response.headers["content-disposition"]
        _terminal_result_is_scrubbed(lifecycle_database, result.proposal_id)
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_sql_download_concurrent_consume_and_privacy_cancellation_is_terminal(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    household_id = uuid4()
    subject_id = uuid4()
    result, receipt, auth = _result_with_receipt(
        household_id=household_id,
        subject_id=subject_id,
    )
    factory, store, published = await _publish_sql_result(lifecycle_database, clock, result)
    try:
        assert published.token is not None

        async def consume() -> str:
            await store.consume_authenticated_once(published.token, auth, receipt=receipt)
            return "consumed"

        async def cancel_privacy() -> str:
            cancelled = await store.cancel_for_privacy_activation(subject_id)
            return f"cancelled:{len(cancelled)}"

        outcomes = await asyncio.gather(
            consume(),
            cancel_privacy(),
            return_exceptions=True,
        )

        row = _result_row(lifecycle_database, result.proposal_id)
        assert row["state"] in {"consumed", "cancelled"}
        if row["state"] == "consumed":
            assert "consumed" in outcomes
            assert "cancelled:0" in outcomes
        else:
            assert "cancelled:1" in outcomes
            assert any(
                isinstance(item, PermissionError) and str(item) == "action_result_cancelled"
                for item in outcomes
            )
        _terminal_result_is_scrubbed(lifecycle_database, result.proposal_id)
        with pytest.raises(PermissionError, match="action_result_(consumed|cancelled)"):
            await store.consume_authenticated_once(published.token, auth, receipt=receipt)
    finally:
        await factory.aclose()
