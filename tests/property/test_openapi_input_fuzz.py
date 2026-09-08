from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import cast

from fastapi import FastAPI
from hypothesis import given, settings
from hypothesis import strategies as st
from starlette.types import Message, Receive, Scope, Send
from tuntun_core.api.auth_dtos import PasskeyOptionsRequest
from tuntun_core.api.middleware import OwnerApiBoundaryConfig, OwnerApiSecurityMiddleware


async def _parse_passkey_options(request: PasskeyOptionsRequest) -> dict[str, str]:
    _ = request
    return {"status": "ok"}


_PARSER_APP = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
_PARSER_APP.post("/api/v1/auth/login/passkey/options")(_parse_passkey_options)


def _scope(content_type: str | None, body_length: int | None) -> Scope:
    headers = [
        (b"host", b"127.0.0.1:8765"),
        (b"origin", b"http://127.0.0.1:8765"),
    ]
    if body_length is not None:
        headers.append((b"content-length", str(body_length).encode("ascii")))
    if content_type is not None:
        headers.append((b"content-type", content_type.encode("ascii")))
    return {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.4"},
        "http_version": "1.1",
        "server": ("127.0.0.1", 8765),
        "client": ("127.0.0.1", 42_000),
        "scheme": "http",
        "method": "POST",
        "root_path": "",
        "path": "/api/v1/auth/login/passkey/options",
        "raw_path": b"/api/v1/auth/login/passkey/options",
        "query_string": b"",
        "headers": headers,
        "state": {},
    }


def _invoke(
    body: bytes,
    content_type: str | None,
    app: Callable[[Scope, Receive, Send], Awaitable[None]],
    *,
    declare_length: bool = True,
) -> tuple[int, bytes]:
    async def run() -> tuple[int, bytes]:
        sent: list[Message] = []
        pending = iter(
            (
                cast(Message, {"type": "http.request", "body": body, "more_body": False}),
                cast(Message, {"type": "http.disconnect"}),
            )
        )

        async def receive() -> Message:
            return next(pending)

        async def send(message: Message) -> None:
            sent.append(message)

        wrapped = OwnerApiSecurityMiddleware(
            app,
            OwnerApiBoundaryConfig(
                access_mode="loopback",
                allowed_host="127.0.0.1:8765",
                allowed_origin="http://127.0.0.1:8765",
            ),
        )
        await wrapped(
            _scope(content_type, len(body) if declare_length else None),
            receive,
            send,
        )
        starts = [message for message in sent if message["type"] == "http.response.start"]
        assert len(starts) == 1
        status = starts[0]["status"]
        assert type(status) is int
        response_body = b"".join(
            message.get("body", b"") for message in sent if message["type"] == "http.response.body"
        )
        return status, response_body

    return asyncio.run(run())


async def _typed_reject_app(scope: Scope, receive: Receive, send: Send) -> None:
    _ = scope
    while True:
        message = await receive()
        if message["type"] != "http.request" or not message.get("more_body", False):
            break
    body = b'{"status":"invalid_request"}'
    await send(
        {
            "type": "http.response.start",
            "status": 422,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode("ascii")),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


@given(
    data=st.one_of(
        st.binary(max_size=1_048_576),
        st.sampled_from((b"{}", b'{"unexpected":true}')),
    ),
    content_type=st.sampled_from(("application/json", "application/cbor", "text/plain")),
)
@settings(max_examples=30, deadline=None)
def test_openapi_body_is_bounded_or_typed_reject(data: bytes, content_type: str) -> None:
    status, response_body = _invoke(data, content_type, _PARSER_APP)

    assert status in {200, 400, 401, 403, 413, 415, 422, 428, 429, 500}
    assert len(response_body) <= 65_536


def test_openapi_body_above_fixed_ceiling_is_rejected_before_dispatch() -> None:
    calls = 0

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        nonlocal calls
        _ = (scope, receive, send)
        calls += 1

    status, response_body = _invoke(
        b"x" * (1_048_576 + 1),
        "application/json",
        app,
    )

    assert status == 413
    assert response_body == b'{"status":"too_large"}'
    assert calls == 0


def test_non_json_media_type_is_rejected_before_dispatch() -> None:
    calls = 0

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        nonlocal calls
        _ = (scope, receive, send)
        calls += 1

    status, response_body = _invoke(b"\x80", "application/cbor", app)

    assert status == 415
    assert response_body == b'{"status":"unsupported_media_type"}'
    assert calls == 0


def test_nonempty_body_without_media_type_is_rejected_before_dispatch() -> None:
    calls = 0

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        nonlocal calls
        _ = (scope, receive, send)
        calls += 1

    responses = (
        _invoke(b"{}", None, app),
        _invoke(b"{}", None, app, declare_length=False),
    )

    assert responses == (
        (415, b'{"status":"unsupported_media_type"}'),
        (415, b'{"status":"unsupported_media_type"}'),
    )
    assert calls == 0


def test_typed_error_response_above_fixed_ceiling_is_replaced_before_publish() -> None:
    oversized = b'{"detail":"' + b"x" * 65_537 + b'"}'

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        _ = scope
        while True:
            message = await receive()
            if message["type"] != "http.request" or not message.get("more_body", False):
                break
        await send(
            {
                "type": "http.response.start",
                "status": 422,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(oversized)).encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": oversized})

    status, response_body = _invoke(b"{}", "application/json", app)

    assert status == 500
    assert response_body == b'{"status":"unsafe_response"}'
    assert len(response_body) <= 65_536


def test_streamed_error_without_a_declared_bound_is_replaced_before_publish() -> None:
    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        _ = scope
        while True:
            message = await receive()
            if message["type"] != "http.request" or not message.get("more_body", False):
                break
        await send(
            {
                "type": "http.response.start",
                "status": 422,
                "headers": [(b"content-type", b"application/json")],
            }
        )
        await send({"type": "http.response.body", "body": b"{}"})

    status, response_body = _invoke(b"{}", "application/json", app)

    assert status == 500
    assert response_body == b'{"status":"unsafe_response"}'
