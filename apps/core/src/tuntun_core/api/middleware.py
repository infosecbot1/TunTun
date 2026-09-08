from __future__ import annotations

import hmac
from dataclasses import dataclass
from enum import Enum
from ipaddress import IPv4Address, IPv6Address, ip_address, ip_network
from typing import Final, Literal
from urllib.parse import urlsplit

from starlette.types import ASGIApp, Message, Receive, Scope, Send

OwnerAccessMode = Literal["loopback", "lan_https"]

_MAX_JSON_BODY_BYTES: Final = 1024 * 1024
_MAX_ERROR_RESPONSE_BYTES: Final = 64 * 1024
_MAX_REQUEST_MESSAGES: Final = 1024
_JSON_MEDIA_TYPE: Final = b"application/json"
_SAFE_METHODS: Final = frozenset({"GET"})
_ALLOWED_METHODS: Final = frozenset({"GET", "POST", "PUT", "PATCH", "DELETE"})
_FORBIDDEN_PROXY_HEADERS: Final = frozenset({b"forwarded", b"x-real-ip"})
_FORBIDDEN_REQUEST_HEADERS: Final = frozenset(
    {
        b"keep-alive",
        b"proxy-authenticate",
        b"proxy-authorization",
        b"proxy-connection",
        b"te",
        b"trailer",
        b"upgrade",
    }
)
_ALLOWED_CONNECTION_VALUES: Final = frozenset({b"close", b"keep-alive"})
_STRIPPED_REQUEST_HEADERS: Final = frozenset({b"connection", b"transfer-encoding"})
_WEBSOCKET_POLICY_CLOSE_CODE: Final = 1008
_HTTP_RESPONSE_STATUS_MIN: Final = 200
_HTTP_RESPONSE_STATUS_MAX: Final = 599
_LOOPBACK_HOST: Final = "127.0.0.1"
_LAN_SESSION_COOKIE_NAME: Final = "tuntun_session"
_LAN_SESSION_COOKIE_PATH: Final = "/api/v1"
_RFC1918_NETWORKS: Final = (
    ip_network("10.0.0.0/8"),
    ip_network("172.16.0.0/12"),
    ip_network("192.168.0.0/16"),
)
_FORBIDDEN_RESPONSE_HEADERS: Final = frozenset(
    {
        b"connection",
        b"keep-alive",
        b"proxy-authenticate",
        b"proxy-authorization",
        b"te",
        b"trailer",
        b"transfer-encoding",
        b"upgrade",
    }
)
_SECURITY_HEADERS: Final[tuple[tuple[bytes, bytes], ...]] = (
    (
        b"content-security-policy",
        b"default-src 'self'; base-uri 'none'; frame-ancestors 'none'; "
        b"form-action 'self'; object-src 'none'",
    ),
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
    (
        b"permissions-policy",
        b"camera=(), geolocation=(), microphone=(), payment=(), usb=()",
    ),
)
_NO_STORE_HEADER: Final = (b"cache-control", b"no-store")
_IMMUTABLE_STATIC_CACHE_HEADER: Final = (
    b"cache-control",
    b"public, max-age=31536000, immutable",
)
_MANAGED_RESPONSE_HEADERS: Final = frozenset(
    {name for name, _ in _SECURITY_HEADERS} | {_NO_STORE_HEADER[0]}
)
_HEADER_NAME_OCTETS: Final = frozenset(b"!#$%&'*+-.^_`|~0123456789abcdefghijklmnopqrstuvwxyz")
_HEADER_VALUE_CONTROL_OCTETS: Final = frozenset(range(0x20)) | frozenset({0x7F})
_COOKIE_VALUE_OCTETS: Final = (
    frozenset({0x21})
    | frozenset(range(0x23, 0x2C))
    | frozenset(range(0x2D, 0x3B))
    | frozenset(range(0x3C, 0x5C))
    | frozenset(range(0x5D, 0x7F))
)


@dataclass(frozen=True, slots=True)
class _DeclaredLength:
    present: bool
    value: int


@dataclass(frozen=True, slots=True)
class _BufferedRequest:
    messages: tuple[Message, ...]
    body_bytes: int


class _BodyReadStatus(Enum):
    DISCONNECTED = "disconnected"
    INVALID = "invalid"
    TOO_LARGE = "too_large"


class _UnsafeOwnerApiResponse(RuntimeError):
    pass


class _PublishedOwnerApiResponseProtocolError(RuntimeError):
    def __init__(self) -> None:
        super().__init__("owner_api_response_protocol_violation")


@dataclass(frozen=True, slots=True)
class OwnerApiBoundaryConfig:
    access_mode: OwnerAccessMode
    allowed_host: str
    allowed_origin: str
    max_body_bytes: int = _MAX_JSON_BODY_BYTES

    def __post_init__(self) -> None:
        if type(self.access_mode) is not str or self.access_mode not in {
            "loopback",
            "lan_https",
        }:
            raise ValueError("owner access mode must be closed")
        host_name, port = _parse_canonical_host(self.allowed_host)
        if type(self.max_body_bytes) is not int:
            raise TypeError("owner API body limit must be an exact int")
        if not 1 <= self.max_body_bytes <= _MAX_JSON_BODY_BYTES:
            raise ValueError("owner API body limit exceeds the fixed ceiling")

        required_scheme = "http" if self.access_mode == "loopback" else "https"
        if self.allowed_origin != f"{required_scheme}://{self.allowed_host}":
            raise ValueError("owner origin must exactly bind the configured host and mode")
        origin = urlsplit(self.allowed_origin)
        if (
            origin.scheme != required_scheme
            or origin.netloc != self.allowed_host
            or origin.path
            or origin.query
            or origin.fragment
            or origin.username is not None
            or origin.password is not None
            or origin.hostname != host_name
            or origin.port != port
        ):
            raise ValueError("owner origin must be canonical")

        address = _ip_literal(host_name)
        if self.access_mode == "loopback":
            if host_name != _LOOPBACK_HOST or address != IPv4Address(_LOOPBACK_HOST):
                raise ValueError("loopback owner host must be exact IPv4 loopback")
        elif host_name != "tuntun.home.arpa":
            raise ValueError("LAN owner host must be tuntun.home.arpa")


class OwnerApiSecurityMiddleware:
    """Fail-closed direct-listener boundary for the versioned owner API.

    Authentication remains a separate dependency. This boundary establishes the
    transport facts that authentication is allowed to trust: direct peer, exact
    host/scheme/origin, bounded request bytes, and fixed response protections.
    """

    def __init__(self, app: ASGIApp, config: OwnerApiBoundaryConfig) -> None:
        if not callable(app):
            raise TypeError("owner API application must be callable")
        if type(config) is not OwnerApiBoundaryConfig:
            raise TypeError("owner API boundary config must be exact")
        self._app = app
        self._config = config

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        scope_type = scope.get("type")
        if scope_type == "lifespan":
            await self._app(scope, receive, send)
            return
        if scope_type != "http":
            if scope_type == "websocket":
                await send(
                    {
                        "type": "websocket.close",
                        "code": _WEBSOCKET_POLICY_CLOSE_CODE,
                    }
                )
            return

        headers = _validated_headers(scope.get("headers"))
        if headers is None:
            await _send_json_error(send, status=400, body=b'{"status":"invalid_transport"}')
            return
        if any(
            name in _FORBIDDEN_PROXY_HEADERS or name.startswith(b"x-forwarded-")
            for name, _ in headers
        ):
            await _send_json_error(send, status=400, body=b'{"status":"invalid_transport"}')
            return
        if not _request_headers_are_safe(headers) or not _request_target_is_canonical(scope):
            await _send_json_error(send, status=400, body=b'{"status":"invalid_transport"}')
            return

        host_values = _header_values(headers, b"host")
        if len(host_values) != 1 or not _constant_time_ascii_equal(
            host_values[0], self._config.allowed_host
        ):
            await _send_json_error(send, status=421, body=b'{"status":"forbidden"}')
            return
        if not self._transport_is_allowed(scope):
            await _send_json_error(send, status=403, body=b'{"status":"forbidden"}')
            return

        method = scope.get("method")
        if type(method) is not str or method not in _ALLOWED_METHODS:
            await _send_json_error(send, status=405, body=b'{"status":"method_not_allowed"}')
            return
        origins = _header_values(headers, b"origin")
        if len(origins) > 1 or (
            origins and not _constant_time_ascii_equal(origins[0], self._config.allowed_origin)
        ):
            await _send_json_error(send, status=403, body=b'{"status":"forbidden"}')
            return
        if method not in _SAFE_METHODS and not origins:
            await _send_json_error(send, status=403, body=b'{"status":"forbidden"}')
            return
        content_types = _header_values(headers, b"content-type")
        requires_json_media_type = method not in _SAFE_METHODS
        if requires_json_media_type and (
            len(content_types) > 1 or (content_types and content_types[0] != _JSON_MEDIA_TYPE)
        ):
            await _send_json_error(
                send,
                status=415,
                body=b'{"status":"unsupported_media_type"}',
            )
            return

        declared_length = _content_length(headers)
        if declared_length is None:
            await _send_json_error(send, status=400, body=b'{"status":"invalid_transport"}')
            return
        if not _transfer_encoding_is_valid(
            headers,
            content_length_present=declared_length.present,
        ):
            await _send_json_error(send, status=400, body=b'{"status":"invalid_transport"}')
            return
        if declared_length.value > self._config.max_body_bytes:
            await _send_json_error(send, status=413, body=b'{"status":"too_large"}')
            return
        if (
            requires_json_media_type
            and not content_types
            and declared_length.present
            and declared_length.value > 0
        ):
            await _send_json_error(
                send,
                status=415,
                body=b'{"status":"unsupported_media_type"}',
            )
            return
        buffered = await _read_bounded_request(receive, self._config.max_body_bytes)
        if buffered is _BodyReadStatus.DISCONNECTED:
            return
        if buffered is _BodyReadStatus.INVALID:
            await _send_json_error(send, status=400, body=b'{"status":"invalid_transport"}')
            return
        if buffered is _BodyReadStatus.TOO_LARGE:
            await _send_json_error(send, status=413, body=b'{"status":"too_large"}')
            return
        if declared_length.present and buffered.body_bytes != declared_length.value:
            await _send_json_error(send, status=400, body=b'{"status":"invalid_transport"}')
            return
        if requires_json_media_type and not content_types and buffered.body_bytes > 0:
            await _send_json_error(
                send,
                status=415,
                body=b'{"status":"unsupported_media_type"}',
            )
            return

        replay_receive = _replay_receive(buffered.messages, receive)
        path = scope.get("path")
        owner_api_response = type(path) is str and (
            path == "/api/v1" or path.startswith("/api/v1/")
        )
        app_scope = dict(scope)
        app_scope["headers"] = [
            (name, value) for name, value in headers if name not in _STRIPPED_REQUEST_HEADERS
        ]

        response_rejected = False
        response_started = False
        response_closed = False
        response_body_bytes = 0
        response_declared_length = _DeclaredLength(present=False, value=0)

        async def protected_send(message: Message) -> None:
            nonlocal response_body_bytes, response_closed, response_declared_length
            nonlocal response_rejected, response_started
            if response_rejected:
                return
            if type(message) is not dict:
                response_rejected = True
                raise _UnsafeOwnerApiResponse()
            message_type = message.get("type")
            if type(message_type) is not str:
                response_rejected = True
                raise _published_or_unpublished_protocol_error(response_started)
            if message_type == "http.response.start":
                if response_started:
                    response_rejected = True
                    raise _PublishedOwnerApiResponseProtocolError()
                status = message.get("status")
                if (
                    type(status) is not int
                    or not _HTTP_RESPONSE_STATUS_MIN <= status <= _HTTP_RESPONSE_STATUS_MAX
                ):
                    response_rejected = True
                    raise _UnsafeOwnerApiResponse()
                protected_response = _protected_response_headers(
                    message.get("headers", []),
                    no_store=owner_api_response,
                    access_mode=self._config.access_mode,
                )
                if protected_response is None:
                    response_rejected = True
                    await _send_json_error(
                        send,
                        status=500,
                        body=b'{"status":"unsafe_response"}',
                    )
                    return
                protected_headers, response_declared_length = protected_response
                if status >= 400 and (
                    not response_declared_length.present
                    or response_declared_length.value > _MAX_ERROR_RESPONSE_BYTES
                ):
                    response_rejected = True
                    await _send_json_error(
                        send,
                        status=500,
                        body=b'{"status":"unsafe_response"}',
                    )
                    return
                response_started = True
                await send(
                    {
                        "type": "http.response.start",
                        "status": status,
                        "headers": protected_headers,
                    }
                )
                return
            if message_type == "http.response.body":
                if not response_started or response_closed:
                    response_rejected = True
                    raise _published_or_unpublished_protocol_error(response_started)
                body = message.get("body", b"")
                more_body = message.get("more_body", False)
                if type(body) is not bytes or type(more_body) is not bool:
                    response_rejected = True
                    raise _PublishedOwnerApiResponseProtocolError()
                next_body_bytes = response_body_bytes + len(body)
                if response_declared_length.present and (
                    next_body_bytes > response_declared_length.value
                    or (not more_body and next_body_bytes != response_declared_length.value)
                ):
                    response_rejected = True
                    raise _PublishedOwnerApiResponseProtocolError()
                await send(
                    {
                        "type": "http.response.body",
                        "body": body,
                        "more_body": more_body,
                    }
                )
                response_body_bytes = next_body_bytes
                if not more_body:
                    response_closed = True
                return
            response_rejected = True
            raise _published_or_unpublished_protocol_error(response_started)

        try:
            await self._app(app_scope, replay_receive, protected_send)
        except _UnsafeOwnerApiResponse:
            await _send_json_error(
                send,
                status=500,
                body=b'{"status":"unsafe_response"}',
            )
            return
        except _PublishedOwnerApiResponseProtocolError:
            raise
        except Exception:
            if response_started:
                raise _PublishedOwnerApiResponseProtocolError from None
            if not response_rejected:
                response_rejected = True
                await _send_json_error(
                    send,
                    status=500,
                    body=b'{"status":"error"}',
                )
            return
        if not response_started and not response_rejected:
            await _send_json_error(
                send,
                status=500,
                body=b'{"status":"unsafe_response"}',
            )
            return
        if response_started and not response_closed:
            raise _PublishedOwnerApiResponseProtocolError()

    def _transport_is_allowed(self, scope: Scope) -> bool:
        required_scheme = "http" if self._config.access_mode == "loopback" else "https"
        if scope.get("scheme") != required_scheme:
            return False
        client = scope.get("client")
        if (
            not isinstance(client, tuple)
            or len(client) != 2
            or type(client[0]) is not str
            or type(client[1]) is not int
            or not 1 <= client[1] <= 65_535
        ):
            return False
        address = _ip_literal(client[0])
        if address is None:
            return False
        if self._config.access_mode == "loopback":
            return client[0] == _LOOPBACK_HOST and address == IPv4Address(_LOOPBACK_HOST)
        return _is_rfc1918_ipv4_peer(address)


def _published_or_unpublished_protocol_error(
    response_started: bool,
) -> _PublishedOwnerApiResponseProtocolError | _UnsafeOwnerApiResponse:
    if response_started:
        return _PublishedOwnerApiResponseProtocolError()
    return _UnsafeOwnerApiResponse()


def _parse_canonical_host(value: object) -> tuple[str, int]:
    if type(value) is not str or not value or value != value.lower():
        raise ValueError("owner host must be canonical lowercase text")
    if any(character.isspace() for character in value) or any(
        marker in value for marker in ("*", "/", "@", ",", "\\")
    ):
        raise ValueError("owner host contains forbidden syntax")
    try:
        parsed = urlsplit(f"//{value}")
        host_name = parsed.hostname
        port = parsed.port
    except ValueError as error:
        raise ValueError("owner host is invalid") from error
    if (
        host_name is None
        or port is None
        or not 1 <= port <= 65_535
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("owner host must include an explicit port")
    return host_name, port


def _ip_literal(value: str) -> IPv4Address | IPv6Address | None:
    try:
        return ip_address(value)
    except ValueError:
        return None


def _is_rfc1918_ipv4_peer(address: IPv4Address | IPv6Address) -> bool:
    return (
        isinstance(address, IPv4Address)
        and not address.is_loopback
        and not address.is_link_local
        and not address.is_multicast
        and not address.is_reserved
        and not address.is_unspecified
        and any(address in network for network in _RFC1918_NETWORKS)
    )


def _validated_headers(value: object) -> list[tuple[bytes, bytes]] | None:
    if type(value) is not list:
        return None
    validated: list[tuple[bytes, bytes]] = []
    for item in value:
        if type(item) is not tuple or len(item) != 2:
            return None
        name, header_value = item
        if type(name) is not bytes or type(header_value) is not bytes:
            return None
        normalized_name = _canonical_header_name(name)
        if normalized_name is None:
            return None
        if not _header_value_has_no_controls(header_value):
            return None
        validated.append((normalized_name, header_value))
    return validated


def _request_headers_are_safe(headers: list[tuple[bytes, bytes]]) -> bool:
    if any(name in _FORBIDDEN_REQUEST_HEADERS for name, _ in headers):
        return False
    connection_values = _header_values(headers, b"connection")
    return len(connection_values) <= 1 and (
        not connection_values
        or connection_values[0].strip(b" ").lower() in _ALLOWED_CONNECTION_VALUES
    )


def _request_target_is_canonical(scope: Scope) -> bool:
    path = scope.get("path")
    raw_path = scope.get("raw_path")
    root_path = scope.get("root_path", "")
    query_string = scope.get("query_string", b"")
    if (
        type(path) is not str
        or type(raw_path) is not bytes
        or type(root_path) is not str
        or root_path
        or type(query_string) is not bytes
    ):
        return False
    try:
        encoded_path = path.encode("ascii")
    except UnicodeEncodeError:
        return False
    if (
        raw_path != encoded_path
        or not path.startswith("/")
        or "\\" in path
        or "%" in path
        or (path != "/" and path.endswith("/"))
        or any(octet <= 0x20 or octet >= 0x7F for octet in raw_path)
        or any(octet <= 0x20 or octet >= 0x7F for octet in query_string)
        or b"#" in query_string
    ):
        return False
    segments = path.split("/")[1:]
    return path == "/" or not any(segment in {"", ".", ".."} for segment in segments)


def _header_values(headers: list[tuple[bytes, bytes]], name: bytes) -> list[bytes]:
    return [value for header_name, value in headers if header_name == name]


def _constant_time_ascii_equal(value: bytes, expected: str) -> bool:
    try:
        expected_bytes = expected.encode("ascii")
    except UnicodeEncodeError:
        return False
    return hmac.compare_digest(value, expected_bytes)


def _canonical_header_name(value: bytes) -> bytes | None:
    try:
        normalized = value.decode("ascii").lower().encode("ascii")
    except UnicodeDecodeError:
        return None
    if (
        not normalized
        or normalized != value
        or any(octet not in _HEADER_NAME_OCTETS for octet in normalized)
    ):
        return None
    return normalized


def _content_length(headers: list[tuple[bytes, bytes]]) -> _DeclaredLength | None:
    values = _header_values(headers, b"content-length")
    if not values:
        return _DeclaredLength(present=False, value=0)
    if len(values) != 1:
        return None
    value = values[0]
    if not value or value != value.strip(b" \t") or not value.isdigit():
        return None
    if len(value) > 1 and value.startswith(b"0"):
        return None
    try:
        return _DeclaredLength(present=True, value=int(value))
    except ValueError:
        return None


def _transfer_encoding_is_valid(
    headers: list[tuple[bytes, bytes]],
    *,
    content_length_present: bool,
) -> bool:
    values = _header_values(headers, b"transfer-encoding")
    if not values:
        return True
    return (
        not content_length_present
        and len(values) == 1
        and values[0].strip(b" \t").lower() == b"chunked"
    )


async def _read_bounded_request(
    receive: Receive,
    limit: int,
) -> _BufferedRequest | _BodyReadStatus:
    total = 0
    messages: list[Message] = []
    while True:
        message = await receive()
        if type(message) is not dict:
            return _BodyReadStatus.INVALID
        if len(messages) >= _MAX_REQUEST_MESSAGES:
            return _BodyReadStatus.INVALID
        message_type = message.get("type")
        if message_type == "http.disconnect":
            return _BodyReadStatus.DISCONNECTED
        if message_type != "http.request":
            return _BodyReadStatus.INVALID
        body = message.get("body", b"")
        more_body = message.get("more_body", False)
        if type(body) is not bytes or type(more_body) is not bool:
            return _BodyReadStatus.INVALID
        total += len(body)
        if total > limit:
            return _BodyReadStatus.TOO_LARGE
        messages.append(message)
        if not more_body:
            return _BufferedRequest(messages=tuple(messages), body_bytes=total)


def _replay_receive(messages: tuple[Message, ...], upstream_receive: Receive) -> Receive:
    pending = iter(messages)

    async def receive() -> Message:
        try:
            return next(pending)
        except StopIteration:
            return await upstream_receive()

    return receive


def _protected_response_headers(
    value: object,
    *,
    no_store: bool,
    access_mode: OwnerAccessMode,
) -> tuple[list[tuple[bytes, bytes]], _DeclaredLength] | None:
    retained: list[tuple[bytes, bytes]] = []
    cache_control_values: list[bytes] = []
    session_cookie_seen = False
    if type(value) is not list:
        return None
    for item in value:
        if type(item) is not tuple or len(item) != 2:
            return None
        name, header_value = item
        if type(name) is not bytes or type(header_value) is not bytes:
            return None
        normalized_name = _canonical_header_name(name)
        if normalized_name is None:
            return None
        if normalized_name in _FORBIDDEN_RESPONSE_HEADERS:
            return None
        if normalized_name == b"set-cookie":
            if (
                session_cookie_seen
                or not _header_value_has_no_controls(header_value)
                or access_mode == "loopback"
                or not _lan_cookie_is_hardened(header_value)
            ):
                return None
            session_cookie_seen = True
            retained.append((normalized_name, header_value))
            continue
        if normalized_name == b"cache-control":
            if not _header_value_has_no_controls(header_value):
                return None
            cache_control_values.append(header_value)
            continue
        if normalized_name in _MANAGED_RESPONSE_HEADERS or normalized_name.startswith(
            b"access-control-"
        ):
            continue
        if not _header_value_has_no_controls(header_value):
            return None
        retained.append((normalized_name, header_value))
    declared_length = _content_length(retained)
    if declared_length is None:
        return None
    retained.extend(_SECURITY_HEADERS)
    if no_store:
        retained.append(_NO_STORE_HEADER)
    elif cache_control_values == [_IMMUTABLE_STATIC_CACHE_HEADER[1]]:
        retained.append(_IMMUTABLE_STATIC_CACHE_HEADER)
    else:
        retained.append(_NO_STORE_HEADER)
    return retained, declared_length


def _header_value_has_no_controls(value: bytes) -> bool:
    return all(octet not in _HEADER_VALUE_CONTROL_OCTETS for octet in value)


def _lan_cookie_is_hardened(value: bytes) -> bool:
    try:
        decoded = value.decode("ascii")
    except UnicodeDecodeError:
        return False
    if not decoded or any(character in decoded for character in ("\x00", "\r", "\n")):
        return False
    parts = [part.strip() for part in decoded.split(";")]
    if not parts or not parts[0] or "=" not in parts[0]:
        return False
    cookie_name, cookie_value = parts[0].split("=", 1)
    if (
        cookie_name != _LAN_SESSION_COOKIE_NAME
        or not cookie_value
        or any(ord(character) not in _COOKIE_VALUE_OCTETS for character in cookie_value)
        or any(ord(character) not in _HEADER_NAME_OCTETS for character in cookie_name)
    ):
        return False

    flags: set[str] = set()
    attributes: dict[str, str] = {}
    seen_attributes: set[str] = set()
    for part in parts[1:]:
        if not part:
            return False
        if "=" not in part:
            normalized = part.lower()
            if normalized in seen_attributes:
                return False
            seen_attributes.add(normalized)
            flags.add(normalized)
            continue
        name, attribute_value = part.split("=", 1)
        normalized_name = name.strip().lower()
        stripped_value = attribute_value.strip()
        if not normalized_name or not stripped_value or normalized_name in seen_attributes:
            return False
        seen_attributes.add(normalized_name)
        attributes[normalized_name] = stripped_value
    return (
        {"secure", "httponly"} <= flags
        and attributes.get("samesite", "").lower() == "strict"
        and attributes.get("path") == _LAN_SESSION_COOKIE_PATH
        and "domain" not in attributes
    )


async def _send_json_error(send: Send, *, status: int, body: bytes) -> None:
    headers = [
        (b"content-type", b"application/json"),
        (b"content-length", str(len(body)).encode("ascii")),
        *_SECURITY_HEADERS,
        _NO_STORE_HEADER,
    ]
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": body})


__all__ = ("OwnerApiBoundaryConfig", "OwnerApiSecurityMiddleware")
