from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Literal, cast

import httpx
import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from starlette.responses import StreamingResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from tuntun_core.api.middleware import OwnerApiBoundaryConfig, OwnerApiSecurityMiddleware


def _inner_app() -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.api_route("/api/v1/probe", methods=["GET", "POST"])
    async def probe() -> JSONResponse:
        return JSONResponse({"status": "ok"})

    return app


def _wrapped_app(
    *,
    access_mode: Literal["loopback", "lan_https"] = "loopback",
    allowed_host: str = "127.0.0.1:8765",
    allowed_origin: str = "http://127.0.0.1:8765",
    max_body_bytes: int = 1024 * 1024,
) -> OwnerApiSecurityMiddleware:
    return OwnerApiSecurityMiddleware(
        _inner_app(),
        OwnerApiBoundaryConfig(
            access_mode=access_mode,
            allowed_host=allowed_host,
            allowed_origin=allowed_origin,
            max_body_bytes=max_body_bytes,
        ),
    )


def _wrapped_custom_app(
    app: ASGIApp,
    *,
    access_mode: Literal["loopback", "lan_https"] = "loopback",
    allowed_host: str = "127.0.0.1:8765",
    allowed_origin: str = "http://127.0.0.1:8765",
) -> OwnerApiSecurityMiddleware:
    return OwnerApiSecurityMiddleware(
        app,
        OwnerApiBoundaryConfig(
            access_mode=access_mode,
            allowed_host=allowed_host,
            allowed_origin=allowed_origin,
        ),
    )


def _raw_message_app(
    messages: list[object],
    *,
    error_after_messages: BaseException | None = None,
) -> OwnerApiSecurityMiddleware:
    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        _ = (scope, receive)
        for message in messages:
            await send(cast(Message, message))
        if error_after_messages is not None:
            raise error_after_messages

    return _wrapped_custom_app(app)


def _raw_response_app(response_headers: object) -> OwnerApiSecurityMiddleware:
    return _raw_message_app(
        [
            {
                "type": "http.response.start",
                "status": 204,
                "headers": response_headers,
            },
            {"type": "http.response.body", "body": b""},
        ]
    )


def _owner_http_scope(
    headers: list[tuple[bytes, bytes]],
    *,
    method: str = "POST",
    path: str = "/api/v1/probe",
) -> Scope:
    return {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.4"},
        "http_version": "1.1",
        "server": ("127.0.0.1", 8765),
        "client": ("127.0.0.1", 42_000),
        "scheme": "http",
        "method": method,
        "root_path": "",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "headers": headers,
        "state": {},
    }


async def _invoke_scope_capturing_exception(
    app: OwnerApiSecurityMiddleware,
    *,
    scope: Scope,
    incoming: list[Message],
) -> tuple[list[Message], BaseException | None]:
    pending = iter(incoming)
    sent: list[Message] = []

    async def receive() -> Message:
        return next(pending, {"type": "http.disconnect"})

    async def send(message: Message) -> None:
        sent.append(message)

    try:
        await app(scope, receive, send)
    except BaseException as error:
        return sent, error
    return sent, None


async def _invoke_raw_capturing_exception(
    app: OwnerApiSecurityMiddleware,
    *,
    headers: list[tuple[bytes, bytes]],
    incoming: list[Message],
) -> tuple[list[Message], BaseException | None]:
    request_headers = list(headers)
    if all(name.lower() != b"content-type" for name, _ in request_headers):
        request_headers.append((b"content-type", b"application/json"))
    return await _invoke_scope_capturing_exception(
        app,
        scope=_owner_http_scope(request_headers),
        incoming=incoming,
    )


async def _invoke_raw(
    app: OwnerApiSecurityMiddleware,
    *,
    headers: list[tuple[bytes, bytes]],
    incoming: list[Message],
) -> list[Message]:
    sent, raised = await _invoke_raw_capturing_exception(
        app,
        headers=headers,
        incoming=incoming,
    )
    if raised is not None:
        raise raised
    return sent


def _response_status(messages: list[Message]) -> int:
    starts = [message for message in messages if message["type"] == "http.response.start"]
    assert len(starts) == 1
    status = starts[0]["status"]
    assert type(status) is int
    return status


def _response_headers(messages: list[Message]) -> list[tuple[bytes, bytes]]:
    starts = [message for message in messages if message["type"] == "http.response.start"]
    assert len(starts) == 1
    headers = starts[0]["headers"]
    assert type(headers) is list
    return headers


def _response_body(messages: list[Message]) -> bytes:
    body = b""
    for message in messages:
        if message["type"] == "http.response.body":
            chunk = message.get("body", b"")
            assert type(chunk) is bytes
            body += chunk
    return body


def _assert_unsafe_response_without_attacker_headers(messages: list[Message]) -> None:
    assert _response_status(messages) == 500
    assert _response_body(messages) == b'{"status":"unsafe_response"}'
    assert all(name != b"x-attacker" for name, _ in _response_headers(messages))


def _assert_generic_error_without_attacker_headers(messages: list[Message]) -> None:
    assert _response_status(messages) == 500
    assert _response_body(messages) == b'{"status":"error"}'
    assert all(name != b"x-attacker" for name, _ in _response_headers(messages))


def _assert_sanitized_protocol_failure_after_publication(
    messages: list[Message],
    raised: BaseException | None,
) -> None:
    assert isinstance(raised, RuntimeError)
    assert str(raised) == "owner_api_response_protocol_violation"
    starts = [message for message in messages if message["type"] == "http.response.start"]
    assert len(starts) == 1
    assert starts[0]["status"] == 200
    headers = _response_headers(messages)
    assert all(name != b"x-attacker" for name, _ in headers)
    for message in messages:
        if message["type"] == "http.response.body":
            body = message.get("body", b"")
            assert type(body) is bytes
            assert b"leak" not in body


async def _request(
    app: OwnerApiSecurityMiddleware,
    method: str,
    *,
    url: str = "http://127.0.0.1:8765/api/v1/probe",
    client: tuple[str, int] = ("127.0.0.1", 42_000),
    headers: dict[str, str] | None = None,
    content: bytes | AsyncIterator[bytes] | None = None,
) -> httpx.Response:
    request_headers = dict(headers or {})
    if (
        method != "GET"
        and content is not None
        and all(name.lower() != "content-type" for name in request_headers)
    ):
        request_headers["Content-Type"] = "application/json"
    transport = httpx.ASGITransport(app=app, client=client)
    async with httpx.AsyncClient(transport=transport) as browser:
        return await browser.request(method, url, headers=request_headers, content=content)


@pytest.mark.asyncio
async def test_loopback_boundary_accepts_exact_local_transport() -> None:
    response = await _request(_wrapped_app(), "GET")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("url", "client", "expected_status"),
    (
        ("http://localhost:8765/api/v1/probe", ("127.0.0.1", 42_000), 421),
        ("http://127.0.0.1:8766/api/v1/probe", ("127.0.0.1", 42_000), 421),
        ("https://127.0.0.1:8765/api/v1/probe", ("127.0.0.1", 42_000), 403),
        ("http://127.0.0.1:8765/api/v1/probe", ("::1", 42_000), 403),
        ("http://127.0.0.1:8765/api/v1/probe", ("127.0.0.2", 42_000), 403),
        ("http://127.0.0.1:8765/api/v1/probe", ("127.1.2.3", 42_000), 403),
        ("http://127.0.0.1:8765/api/v1/probe", ("192.0.2.10", 42_000), 403),
    ),
)
async def test_loopback_boundary_rejects_host_scheme_or_peer_drift(
    url: str,
    client: tuple[str, int],
    expected_status: int,
) -> None:
    response = await _request(_wrapped_app(), "GET", url=url, client=client)

    assert response.status_code == expected_status
    assert response.json() == {"status": "forbidden"}


@pytest.mark.asyncio
async def test_lan_boundary_requires_https_and_exact_host() -> None:
    app = _wrapped_app(
        access_mode="lan_https",
        allowed_host="tuntun.home.arpa:8443",
        allowed_origin="https://tuntun.home.arpa:8443",
    )

    accepted = await _request(
        app,
        "GET",
        url="https://tuntun.home.arpa:8443/api/v1/probe",
        client=("192.168.1.30", 42_000),
    )
    wrong_scheme = await _request(
        app,
        "GET",
        url="http://tuntun.home.arpa:8443/api/v1/probe",
        client=("192.168.1.30", 42_000),
    )

    assert accepted.status_code == 200
    assert wrong_scheme.status_code == 403


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "client",
    (
        ("127.0.0.1", 42_000),
        ("::1", 42_000),
        ("fd00::1", 42_000),
        ("fe80::1", 42_000),
        ("169.254.1.5", 42_000),
        ("192.0.2.10", 42_000),
    ),
)
async def test_lan_boundary_accepts_only_exact_rfc1918_ipv4_peers(
    client: tuple[str, int],
) -> None:
    app = _wrapped_app(
        access_mode="lan_https",
        allowed_host="tuntun.home.arpa:8443",
        allowed_origin="https://tuntun.home.arpa:8443",
    )

    response = await _request(
        app,
        "GET",
        url="https://tuntun.home.arpa:8443/api/v1/probe",
        client=client,
    )

    assert response.status_code == 403
    assert response.json() == {"status": "forbidden"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "header",
    (
        "Forwarded",
        "X-Forwarded-For",
        "X-Forwarded-Host",
        "X-Forwarded-Proto",
        "X-Real-IP",
    ),
)
async def test_proxy_identity_headers_are_rejected_before_dispatch(header: str) -> None:
    response = await _request(
        _wrapped_app(),
        "GET",
        headers={header: "127.0.0.1"},
    )

    assert response.status_code == 400
    assert response.json() == {"status": "invalid_transport"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("header", "value"),
    (
        (b"upgrade", b"websocket"),
        (b"proxy-connection", b"keep-alive"),
        (b"keep-alive", b"timeout=5"),
        (b"te", b"trailers"),
        (b"trailer", b"x-checksum"),
        (b"proxy-authorization", b"secret"),
        (b"connection", b"upgrade"),
        (b"connection", b"x-owner-state"),
    ),
)
async def test_client_nominated_hop_by_hop_headers_are_rejected_before_dispatch(
    header: bytes,
    value: bytes,
) -> None:
    calls: list[str] = []

    async def inner(scope: Scope, receive: Receive, send: Send) -> None:
        _ = (scope, receive, send)
        calls.append("dispatched")

    headers = [(b"host", b"127.0.0.1:8765"), (header, value)]
    if value == b"x-owner-state":
        headers.append((b"x-owner-state", b"secret"))
    sent, raised = await _invoke_scope_capturing_exception(
        _wrapped_custom_app(inner),
        scope=_owner_http_scope(headers, method="GET"),
        incoming=[{"type": "http.request", "body": b"", "more_body": False}],
    )

    assert raised is None
    assert calls == []
    assert _response_status(sent) == 400
    assert _response_body(sent) == b'{"status":"invalid_transport"}'


@pytest.mark.asyncio
async def test_valid_transport_framing_headers_are_stripped_before_dispatch() -> None:
    dispatched_headers: list[tuple[bytes, bytes]] = []

    async def inner(scope: Scope, receive: Receive, send: Send) -> None:
        _ = receive
        dispatched_headers.extend(scope["headers"])
        await send({"type": "http.response.start", "status": 204, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    sent = await _invoke_raw(
        _wrapped_custom_app(inner),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"connection", b"keep-alive"),
            (b"transfer-encoding", b"chunked"),
        ],
        incoming=[{"type": "http.request", "body": b"", "more_body": False}],
    )

    assert _response_status(sent) == 204
    assert all(name not in {b"connection", b"transfer-encoding"} for name, _ in dispatched_headers)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("path", "raw_path", "root_path", "query_string"),
    (
        ("/api/v1/../probe", b"/api/v1/../probe", "", b""),
        ("/api/v1//probe", b"/api/v1//probe", "", b""),
        ("/api/v1/%70robe", b"/api/v1/%70robe", "", b""),
        ("/api/v1/probe", b"/api/v1/%70robe", "", b""),
        (
            "/api/v1/probe",
            b"http://127.0.0.1:8765/api/v1/probe",
            "",
            b"",
        ),
        ("/api/v1/probe", b"/api/v1/probe", "/prefix", b""),
        ("/api/v1/probe", b"/api/v1/probe", "", "not-bytes"),
    ),
)
async def test_ambiguous_request_target_is_rejected_before_dispatch(
    path: str,
    raw_path: bytes,
    root_path: str,
    query_string: object,
) -> None:
    calls: list[str] = []

    async def inner(scope: Scope, receive: Receive, send: Send) -> None:
        _ = (scope, receive, send)
        calls.append("dispatched")

    scope = _owner_http_scope([(b"host", b"127.0.0.1:8765")], method="GET")
    scope["path"] = path
    scope["raw_path"] = raw_path
    scope["root_path"] = root_path
    scope["query_string"] = query_string
    sent, raised = await _invoke_scope_capturing_exception(
        _wrapped_custom_app(inner),
        scope=scope,
        incoming=[{"type": "http.request", "body": b"", "more_body": False}],
    )

    assert raised is None
    assert calls == []
    assert _response_status(sent) == 400
    assert _response_body(sent) == b'{"status":"invalid_transport"}'


@pytest.mark.asyncio
async def test_missing_raw_request_target_is_rejected_before_dispatch() -> None:
    calls: list[str] = []

    async def inner(scope: Scope, receive: Receive, send: Send) -> None:
        _ = (scope, receive, send)
        calls.append("dispatched")

    scope = _owner_http_scope([(b"host", b"127.0.0.1:8765")], method="GET")
    del scope["raw_path"]
    sent, raised = await _invoke_scope_capturing_exception(
        _wrapped_custom_app(inner),
        scope=scope,
        incoming=[{"type": "http.request", "body": b"", "more_body": False}],
    )

    assert raised is None
    assert calls == []
    assert _response_status(sent) == 400


@pytest.mark.asyncio
@pytest.mark.parametrize("method", ("POST", "PUT", "PATCH", "DELETE"))
async def test_mutations_require_exact_same_origin(method: str) -> None:
    missing = await _request(_wrapped_app(), method, content=b"{}")
    foreign = await _request(
        _wrapped_app(),
        method,
        headers={"Origin": "http://evil.example"},
        content=b"{}",
    )
    accepted = await _request(
        _wrapped_app(),
        method,
        headers={"Origin": "http://127.0.0.1:8765"},
        content=b"{}",
    )

    assert missing.status_code == 403
    assert foreign.status_code == 403
    assert accepted.status_code in {200, 405}


@pytest.mark.asyncio
async def test_safe_request_rejects_a_present_foreign_origin() -> None:
    response = await _request(
        _wrapped_app(),
        "GET",
        headers={"Origin": "http://evil.example"},
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_head_requests_are_rejected_before_inner_dispatch() -> None:
    calls: list[str] = []

    async def inner(scope: Scope, receive: Receive, send: Send) -> None:
        _ = (scope, receive)
        calls.append("dispatched")
        await send({"type": "http.response.start", "status": 204, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    sent, raised = await _invoke_scope_capturing_exception(
        _wrapped_custom_app(inner),
        scope=_owner_http_scope(
            [(b"host", b"127.0.0.1:8765")],
            method="HEAD",
        ),
        incoming=[{"type": "http.request", "body": b"", "more_body": False}],
    )

    assert raised is None
    assert calls == []
    assert _response_status(sent) == 405
    assert _response_body(sent) == b'{"status":"method_not_allowed"}'


@pytest.mark.asyncio
async def test_websocket_scope_gets_policy_close_without_inner_dispatch() -> None:
    calls: list[str] = []

    async def inner(scope: Scope, receive: Receive, send: Send) -> None:
        _ = (scope, receive, send)
        calls.append("dispatched")

    sent, raised = await _invoke_scope_capturing_exception(
        _wrapped_custom_app(inner),
        scope={
            "type": "websocket",
            "asgi": {"version": "3.0", "spec_version": "2.4"},
            "path": "/api/v1/probe",
            "headers": [],
        },
        incoming=[{"type": "websocket.connect"}],
    )

    assert raised is None
    assert calls == []
    assert sent == [{"type": "websocket.close", "code": 1008}]


@pytest.mark.asyncio
async def test_unknown_non_http_scope_returns_without_incompatible_frames() -> None:
    calls: list[str] = []

    async def inner(scope: Scope, receive: Receive, send: Send) -> None:
        _ = (scope, receive, send)
        calls.append("dispatched")

    sent, raised = await _invoke_scope_capturing_exception(
        _wrapped_custom_app(inner),
        scope={"type": "tuntun.internal.probe"},
        incoming=[],
    )

    assert raised is None
    assert calls == []
    assert sent == []


@pytest.mark.asyncio
async def test_streamed_request_body_is_bounded_without_dispatch() -> None:
    async def oversized() -> AsyncIterator[bytes]:
        yield b"1234"
        yield b"5"

    response = await _request(
        _wrapped_app(max_body_bytes=4),
        "POST",
        headers={"Origin": "http://127.0.0.1:8765"},
        content=oversized(),
    )

    assert response.status_code == 413
    assert response.json() == {"status": "too_large"}


@pytest.mark.asyncio
async def test_declared_oversized_body_is_rejected_before_read() -> None:
    response = await _request(
        _wrapped_app(max_body_bytes=4),
        "POST",
        headers={
            "Origin": "http://127.0.0.1:8765",
            "Content-Length": "5",
        },
        content=b"",
    )

    assert response.status_code == 413


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("declared", "body"),
    ((b"1", b"{}"), (b"3", b"{}")),
)
async def test_declared_content_length_must_equal_received_bytes(
    declared: bytes,
    body: bytes,
) -> None:
    sent = await _invoke_raw(
        _wrapped_app(),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"content-length", declared),
        ],
        incoming=[{"type": "http.request", "body": body, "more_body": False}],
    )

    assert _response_status(sent) == 400


@pytest.mark.asyncio
async def test_disconnect_before_complete_body_never_dispatches() -> None:
    calls: list[str] = []
    inner = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @inner.post("/api/v1/probe")
    async def probe() -> JSONResponse:
        calls.append("dispatched")
        return JSONResponse({"status": "ok"})

    sent = await _invoke_raw(
        _wrapped_custom_app(inner),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"content-length", b"2"),
        ],
        incoming=[{"type": "http.disconnect"}],
    )

    assert calls == []
    assert sent == []


@pytest.mark.asyncio
async def test_conflicting_content_length_and_transfer_encoding_is_rejected() -> None:
    sent = await _invoke_raw(
        _wrapped_app(),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"content-length", b"2"),
            (b"transfer-encoding", b"chunked"),
        ],
        incoming=[{"type": "http.request", "body": b"{}", "more_body": False}],
    )

    assert _response_status(sent) == 400


@pytest.mark.asyncio
async def test_excessive_empty_request_frames_are_rejected_before_dispatch() -> None:
    calls: list[str] = []

    async def inner(scope: Scope, receive: Receive, send: Send) -> None:
        _ = (scope, receive, send)
        calls.append("dispatched")

    sent = await _invoke_raw(
        _wrapped_custom_app(inner),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
        ],
        incoming=[{"type": "http.request", "body": b"", "more_body": True} for _ in range(1025)],
    )

    assert calls == []
    assert _response_status(sent) == 400


@pytest.mark.asyncio
async def test_non_mapping_request_frame_is_rejected_before_dispatch() -> None:
    calls: list[str] = []

    async def inner(scope: Scope, receive: Receive, send: Send) -> None:
        _ = (scope, receive, send)
        calls.append("dispatched")

    sent, raised = await _invoke_raw_capturing_exception(
        _wrapped_custom_app(inner),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
        ],
        incoming=[cast(Message, "not-a-message")],
    )

    assert raised is None
    assert calls == []
    assert _response_status(sent) == 400


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "value",
    (
        b"ok\x01bad",
        b"ok\tbad",
        b"ok\x1fbad",
        b"ok\x7fbad",
    ),
)
async def test_request_header_values_reject_c0_and_del_controls(value: bytes) -> None:
    sent = await _invoke_raw(
        _raw_response_app([]),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"content-length", b"2"),
            (b"x-owner-state", value),
        ],
        incoming=[{"type": "http.request", "body": b"{}", "more_body": False}],
    )

    assert _response_status(sent) == 400


def _cookie_app(cookie: str) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/api/v1/probe")
    async def probe() -> JSONResponse:
        response = JSONResponse({"status": "ok"})
        response.headers.append("Set-Cookie", cookie)
        return response

    return app


@pytest.mark.asyncio
async def test_loopback_boundary_rejects_every_downstream_cookie() -> None:
    response = await _request(
        _wrapped_custom_app(_cookie_app("owner=secret; Path=/")),
        "GET",
    )

    assert response.status_code == 500
    assert response.json() == {"status": "unsafe_response"}
    assert "set-cookie" not in response.headers


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "cookie",
    (
        "tuntun_session=opaque; Path=/; Secure; HttpOnly; SameSite=Strict",
        "tuntun_session=opaque; Path=/API/V1; Secure; HttpOnly; SameSite=Strict",
        "owner=secret; Path=/; HttpOnly; SameSite=Strict",
        "owner=secret; Path=/; Secure; SameSite=Strict",
        "owner=secret; Path=/; Secure; HttpOnly; SameSite=Lax",
        "owner=secret; Domain=tuntun.home.arpa; Path=/; Secure; HttpOnly; SameSite=Strict",
        "owner=secret; Path=/; Secure; Secure=1; HttpOnly; SameSite=Strict",
    ),
)
async def test_lan_boundary_rejects_cookie_without_exact_security_attributes(cookie: str) -> None:
    response = await _request(
        _wrapped_custom_app(
            _cookie_app(cookie),
            access_mode="lan_https",
            allowed_host="tuntun.home.arpa:8443",
            allowed_origin="https://tuntun.home.arpa:8443",
        ),
        "GET",
        url="https://tuntun.home.arpa:8443/api/v1/probe",
        client=("192.168.1.30", 42_000),
    )

    assert response.status_code == 500
    assert "set-cookie" not in response.headers


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "cookie",
    (
        "owner=opaque; Path=/; Secure; HttpOnly; SameSite=Strict",
        "tuntun_session_extra=opaque; Path=/; Secure; HttpOnly; SameSite=Strict",
        "TUNTUN_SESSION=opaque; Path=/; Secure; HttpOnly; SameSite=Strict",
    ),
)
async def test_lan_boundary_rejects_hardened_cookie_with_unplanned_name(
    cookie: str,
) -> None:
    response = await _request(
        _wrapped_custom_app(
            _cookie_app(cookie),
            access_mode="lan_https",
            allowed_host="tuntun.home.arpa:8443",
            allowed_origin="https://tuntun.home.arpa:8443",
        ),
        "GET",
        url="https://tuntun.home.arpa:8443/api/v1/probe",
        client=("192.168.1.30", 42_000),
    )

    assert response.status_code == 500
    assert "set-cookie" not in response.headers


@pytest.mark.asyncio
async def test_lan_boundary_preserves_only_host_scoped_hardened_cookie() -> None:
    cookie = "tuntun_session=opaque; Path=/api/v1; Secure; HttpOnly; SameSite=Strict"
    response = await _request(
        _wrapped_custom_app(
            _cookie_app(cookie),
            access_mode="lan_https",
            allowed_host="tuntun.home.arpa:8443",
            allowed_origin="https://tuntun.home.arpa:8443",
        ),
        "GET",
        url="https://tuntun.home.arpa:8443/api/v1/probe",
        client=("192.168.1.30", 42_000),
    )

    assert response.status_code == 200
    assert response.headers.get_list("set-cookie") == [cookie]


@pytest.mark.asyncio
async def test_lan_boundary_rejects_multiple_session_cookies() -> None:
    cookie = "tuntun_session=opaque; Path=/api/v1; Secure; HttpOnly; SameSite=Strict"

    async def inner(scope: Scope, receive: Receive, send: Send) -> None:
        _ = (scope, receive)
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [
                    (b"set-cookie", cookie.encode("ascii")),
                    (
                        b"set-cookie",
                        cookie.replace("opaque", "different").encode("ascii"),
                    ),
                ],
            }
        )
        await send({"type": "http.response.body", "body": b""})

    response = await _request(
        _wrapped_custom_app(
            inner,
            access_mode="lan_https",
            allowed_host="tuntun.home.arpa:8443",
            allowed_origin="https://tuntun.home.arpa:8443",
        ),
        "GET",
        url="https://tuntun.home.arpa:8443/api/v1/probe",
        client=("192.168.1.30", 42_000),
    )

    assert response.status_code == 500
    assert "set-cookie" not in response.headers


@pytest.mark.asyncio
@pytest.mark.parametrize("cookie_value", ("opaque,second", 'opaque"quoted', "opaque\\slash"))
async def test_lan_boundary_rejects_non_cookie_octets(cookie_value: str) -> None:
    cookie = f"tuntun_session={cookie_value}; Path=/api/v1; Secure; HttpOnly; SameSite=Strict"
    response = await _request(
        _wrapped_custom_app(
            _cookie_app(cookie),
            access_mode="lan_https",
            allowed_host="tuntun.home.arpa:8443",
            allowed_origin="https://tuntun.home.arpa:8443",
        ),
        "GET",
        url="https://tuntun.home.arpa:8443/api/v1/probe",
        client=("192.168.1.30", 42_000),
    )

    assert response.status_code == 500
    assert "set-cookie" not in response.headers


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "name",
    (
        b"X-Trace",
        b"",
        b"bad name",
        b"bad:name",
        b"bad/name",
        b"bad\rname",
        b"bad\nname",
        b"bad\x00name",
        b"bad\x1fname",
    ),
)
async def test_retained_response_header_names_must_be_canonical_tokens(
    name: bytes,
) -> None:
    sent = await _invoke_raw(
        _raw_response_app([(b"x-attacker", b"leak"), (name, b"safe")]),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"content-length", b"2"),
        ],
        incoming=[{"type": "http.request", "body": b"{}", "more_body": False}],
    )

    _assert_unsafe_response_without_attacker_headers(sent)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "value",
    (
        b"ok\rset-cookie: injected=1",
        b"ok\nset-cookie: injected=1",
        b"ok\x00bad",
        b"ok\x1fbad",
        b"ok\x7fbad",
    ),
)
async def test_retained_response_header_values_must_not_contain_controls(
    value: bytes,
) -> None:
    sent = await _invoke_raw(
        _raw_response_app([(b"x-attacker", b"leak"), (b"x-owner-state", value)]),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"content-length", b"2"),
        ],
        incoming=[{"type": "http.request", "body": b"{}", "more_body": False}],
    )

    _assert_unsafe_response_without_attacker_headers(sent)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "malformed_item",
    (
        "not-a-tuple",
        (b"x-owner-state",),
        (b"x-owner-state", b"ok", b"extra"),
        ("x-owner-state", b"ok"),
        (b"x-owner-state", "ok"),
    ),
)
async def test_malformed_response_header_items_fail_closed(
    malformed_item: object,
) -> None:
    sent = await _invoke_raw(
        _raw_response_app([(b"x-attacker", b"leak"), malformed_item]),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"content-length", b"2"),
        ],
        incoming=[{"type": "http.request", "body": b"{}", "more_body": False}],
    )

    _assert_unsafe_response_without_attacker_headers(sent)


@pytest.mark.asyncio
async def test_response_protocol_rejects_non_mapping_message_before_start() -> None:
    sent, raised = await _invoke_raw_capturing_exception(
        _raw_message_app(["not-a-message"]),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"content-length", b"2"),
        ],
        incoming=[{"type": "http.request", "body": b"{}", "more_body": False}],
    )

    assert raised is None
    _assert_unsafe_response_without_attacker_headers(sent)


@pytest.mark.asyncio
async def test_response_protocol_rejects_body_before_start() -> None:
    sent, raised = await _invoke_raw_capturing_exception(
        _raw_message_app([{"type": "http.response.body", "body": b"leak"}]),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"content-length", b"2"),
        ],
        incoming=[{"type": "http.request", "body": b"{}", "more_body": False}],
    )

    assert raised is None
    _assert_unsafe_response_without_attacker_headers(sent)


@pytest.mark.asyncio
@pytest.mark.parametrize("status", (True, 99, 600, "200"))
async def test_response_start_status_must_be_exact_http_int(status: object) -> None:
    sent, raised = await _invoke_raw_capturing_exception(
        _raw_message_app(
            [
                {
                    "type": "http.response.start",
                    "status": status,
                    "headers": [(b"x-attacker", b"leak")],
                }
            ]
        ),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"content-length", b"2"),
        ],
        incoming=[{"type": "http.request", "body": b"{}", "more_body": False}],
    )

    assert raised is None
    _assert_unsafe_response_without_attacker_headers(sent)


@pytest.mark.asyncio
@pytest.mark.parametrize("status", (100, 101, 103, 199))
async def test_response_start_rejects_informational_statuses(status: int) -> None:
    sent, raised = await _invoke_raw_capturing_exception(
        _raw_message_app(
            [
                {
                    "type": "http.response.start",
                    "status": status,
                    "headers": [(b"x-attacker", b"leak")],
                },
                {"type": "http.response.body", "body": b"leak", "more_body": False},
            ]
        ),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"content-length", b"2"),
        ],
        incoming=[{"type": "http.request", "body": b"{}", "more_body": False}],
    )

    assert raised is None
    _assert_unsafe_response_without_attacker_headers(sent)
    assert b"leak" not in _response_body(sent)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "header",
    (
        b"connection",
        b"upgrade",
        b"transfer-encoding",
        b"te",
        b"trailer",
        b"keep-alive",
        b"proxy-authenticate",
        b"proxy-authorization",
    ),
)
async def test_response_headers_reject_hop_by_hop_or_upgrade_controls(
    header: bytes,
) -> None:
    sent, raised = await _invoke_raw_capturing_exception(
        _raw_message_app(
            [
                {
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [(b"x-attacker", b"leak"), (header, b"upgrade")],
                },
                {"type": "http.response.body", "body": b"leak", "more_body": False},
            ]
        ),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"content-length", b"2"),
        ],
        incoming=[{"type": "http.request", "body": b"{}", "more_body": False}],
    )

    assert raised is None
    _assert_unsafe_response_without_attacker_headers(sent)
    assert b"leak" not in _response_body(sent)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "headers",
    (
        [(b"content-length", b"1"), (b"content-length", b"1")],
        [(b"content-length", b"01")],
        [(b"content-length", b"not-an-integer")],
    ),
)
async def test_response_content_length_must_be_unambiguous_and_canonical(
    headers: list[tuple[bytes, bytes]],
) -> None:
    sent, raised = await _invoke_raw_capturing_exception(
        _raw_message_app(
            [
                {
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [(b"x-attacker", b"leak"), *headers],
                },
                {"type": "http.response.body", "body": b"x", "more_body": False},
            ]
        ),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"content-length", b"2"),
        ],
        incoming=[{"type": "http.request", "body": b"{}", "more_body": False}],
    )

    assert raised is None
    _assert_unsafe_response_without_attacker_headers(sent)
    assert b"leak" not in _response_body(sent)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("declared", "body"),
    ((b"2", b"leak"), (b"6", b"leak")),
)
async def test_response_body_must_match_declared_content_length(
    declared: bytes,
    body: bytes,
) -> None:
    sent, raised = await _invoke_raw_capturing_exception(
        _raw_message_app(
            [
                {
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [(b"content-length", declared)],
                },
                {"type": "http.response.body", "body": body, "more_body": False},
            ]
        ),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"content-length", b"2"),
        ],
        incoming=[{"type": "http.request", "body": b"{}", "more_body": False}],
    )

    _assert_sanitized_protocol_failure_after_publication(sent, raised)
    assert _response_body(sent) == b""


@pytest.mark.asyncio
async def test_inner_exception_before_response_start_becomes_generic_error() -> None:
    sent, raised = await _invoke_raw_capturing_exception(
        _raw_message_app([], error_after_messages=RuntimeError("secret leak")),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"content-length", b"2"),
        ],
        incoming=[{"type": "http.request", "body": b"{}", "more_body": False}],
    )

    assert raised is None
    _assert_generic_error_without_attacker_headers(sent)
    assert b"secret" not in _response_body(sent)


@pytest.mark.asyncio
async def test_inner_return_without_response_start_becomes_unsafe_response() -> None:
    sent, raised = await _invoke_raw_capturing_exception(
        _raw_message_app([]),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"content-length", b"2"),
        ],
        incoming=[{"type": "http.request", "body": b"{}", "more_body": False}],
    )

    assert raised is None
    _assert_unsafe_response_without_attacker_headers(sent)


@pytest.mark.asyncio
async def test_inner_return_without_final_response_body_aborts_sanitized() -> None:
    sent, raised = await _invoke_raw_capturing_exception(
        _raw_message_app([{"type": "http.response.start", "status": 200, "headers": []}]),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"content-length", b"2"),
        ],
        incoming=[{"type": "http.request", "body": b"{}", "more_body": False}],
    )

    _assert_sanitized_protocol_failure_after_publication(sent, raised)


@pytest.mark.asyncio
async def test_duplicate_response_start_after_publication_aborts_sanitized() -> None:
    sent, raised = await _invoke_raw_capturing_exception(
        _raw_message_app(
            [
                {"type": "http.response.start", "status": 200, "headers": []},
                {
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [(b"x-attacker", b"leak")],
                },
            ]
        ),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"content-length", b"2"),
        ],
        incoming=[{"type": "http.request", "body": b"{}", "more_body": False}],
    )

    _assert_sanitized_protocol_failure_after_publication(sent, raised)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "body_message",
    (
        {"type": "http.response.body", "body": "leak", "more_body": False},
        {"type": "http.response.body", "body": b"leak", "more_body": 1},
    ),
)
async def test_invalid_response_body_after_publication_aborts_sanitized(
    body_message: object,
) -> None:
    sent, raised = await _invoke_raw_capturing_exception(
        _raw_message_app(
            [
                {"type": "http.response.start", "status": 200, "headers": []},
                body_message,
            ]
        ),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"content-length", b"2"),
        ],
        incoming=[{"type": "http.request", "body": b"{}", "more_body": False}],
    )

    _assert_sanitized_protocol_failure_after_publication(sent, raised)


@pytest.mark.asyncio
async def test_response_body_after_final_body_aborts_sanitized() -> None:
    sent, raised = await _invoke_raw_capturing_exception(
        _raw_message_app(
            [
                {"type": "http.response.start", "status": 200, "headers": []},
                {"type": "http.response.body", "body": b"done", "more_body": False},
                {"type": "http.response.body", "body": b"leak", "more_body": False},
            ]
        ),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"content-length", b"2"),
        ],
        incoming=[{"type": "http.request", "body": b"{}", "more_body": False}],
    )

    _assert_sanitized_protocol_failure_after_publication(sent, raised)
    assert _response_body(sent) == b"done"


@pytest.mark.asyncio
async def test_streaming_response_chunks_are_forwarded_without_full_buffering() -> None:
    sent = await _invoke_raw(
        _raw_message_app(
            [
                {
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [(b"content-type", b"text/event-stream")],
                },
                {"type": "http.response.body", "body": b"data: one\n\n", "more_body": True},
                {"type": "http.response.body", "body": b"data: two\n\n", "more_body": False},
            ]
        ),
        headers=[
            (b"host", b"127.0.0.1:8765"),
            (b"origin", b"http://127.0.0.1:8765"),
            (b"content-length", b"2"),
        ],
        incoming=[{"type": "http.request", "body": b"{}", "more_body": False}],
    )

    assert _response_status(sent) == 200
    assert _response_body(sent) == b"data: one\n\ndata: two\n\n"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "asgi_version",
    (
        {},
        {"version": "3.0", "spec_version": "2.0"},
        {"version": "3.0", "spec_version": "2.4"},
    ),
)
async def test_real_streaming_response_waits_for_actual_disconnect(
    asgi_version: dict[str, str],
) -> None:
    inner = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    yielded: list[str] = []

    @inner.get("/api/v1/status/events")
    async def events() -> StreamingResponse:
        async def body() -> AsyncIterator[bytes]:
            yielded.append("one")
            yield b"data: one\n\n"
            await asyncio.sleep(0)
            yielded.append("two")
            yield b"data: two\n\n"

        return StreamingResponse(body(), media_type="text/event-stream")

    request_sent = False
    real_disconnect = asyncio.Event()
    sent: list[Message] = []

    async def receive() -> Message:
        nonlocal request_sent
        if not request_sent:
            request_sent = True
            return {"type": "http.request", "body": b"", "more_body": False}
        await real_disconnect.wait()
        return {"type": "http.disconnect"}

    async def send(message: Message) -> None:
        sent.append(message)

    scope = _owner_http_scope(
        [(b"host", b"127.0.0.1:8765")],
        method="GET",
        path="/api/v1/status/events",
    )
    scope["asgi"] = asgi_version

    await asyncio.wait_for(
        _wrapped_custom_app(inner)(scope, receive, send),
        timeout=1.0,
    )

    assert yielded == ["one", "two"]
    assert _response_status(sent) == 200
    assert _response_body(sent) == b"data: one\n\ndata: two\n\n"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method",
    ("GET", "POST"),
)
async def test_owner_api_responses_receive_fixed_security_headers(method: str) -> None:
    headers = {"Origin": "http://127.0.0.1:8765"} if method == "POST" else None
    response = await _request(_wrapped_app(), method, headers=headers, content=b"{}")

    assert response.headers["cache-control"] == "no-store"
    assert response.headers["content-security-policy"] == (
        "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; "
        "form-action 'self'; object-src 'none'"
    )
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["permissions-policy"] == (
        "camera=(), geolocation=(), microphone=(), payment=(), usb=()"
    )
    assert "access-control-allow-origin" not in response.headers


@pytest.mark.parametrize(
    "kwargs",
    (
        {"access_mode": "public"},
        {"allowed_host": "*"},
        {"allowed_host": "tuntun.home.arpa"},
        {
            "allowed_host": "127.0.0.2:8765",
            "allowed_origin": "http://127.0.0.2:8765",
        },
        {
            "allowed_host": "[::1]:8765",
            "allowed_origin": "http://[::1]:8765",
        },
        {"allowed_host": "127.0.0.1:0", "allowed_origin": "http://127.0.0.1:0"},
        {"allowed_origin": "*"},
        {"allowed_origin": "http://127.0.0.1:8765/path"},
        {"max_body_bytes": 0},
        {"max_body_bytes": 1024 * 1024 + 1},
    ),
)
def test_boundary_configuration_rejects_unsafe_or_unbounded_values(
    kwargs: dict[str, object],
) -> None:
    baseline: dict[str, object] = {
        "access_mode": "loopback",
        "allowed_host": "127.0.0.1:8765",
        "allowed_origin": "http://127.0.0.1:8765",
        "max_body_bytes": 1024 * 1024,
    }

    with pytest.raises((TypeError, ValueError)):
        OwnerApiBoundaryConfig(**(baseline | kwargs))  # type: ignore[arg-type]
