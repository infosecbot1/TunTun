from __future__ import annotations

import asyncio
import ipaddress
import math
import re
import socket
import ssl
from collections.abc import Awaitable
from typing import Protocol, cast
from urllib.parse import urlsplit, urlunsplit

from tuntun_core.services.search.citation_inspection import HeadInspectionResult

_MAX_URL_BYTES = 2_048
_MAX_ADDRESSES = 16
_MAX_HEADER_BYTES = 65_536
_MAX_HEADER_LINES = 100
_MAX_HEADER_LINE_BYTES = 8_192
_HEADER_NAME = re.compile(rb"^[!#$%&'*+\-.^_`|~0-9A-Za-z]+$")
_STATUS_LINE = re.compile(rb"^HTTP/1\.[01] ([1-5][0-9]{2})(?: [\x20-\x7e]{0,256})?\r\n$")


class BodylessPreflightError(OSError):
    """The credential-free pinned HEAD exchange failed closed."""


class _ReaderPort(Protocol):
    def readline(self) -> Awaitable[bytes]: ...


class _WriterPort(Protocol):
    def write(self, value: bytes) -> None: ...

    def drain(self) -> Awaitable[None]: ...

    def get_extra_info(self, name: str) -> object: ...

    def close(self) -> None: ...


class PinnedTlsConnectorPort(Protocol):
    async def open(
        self,
        *,
        hostname: str,
        address: str,
        port: int,
        timeout_seconds: float,
        read_limit: int,
    ) -> tuple[_ReaderPort, _WriterPort]: ...


class SystemPinnedTlsConnector:
    """Open TLS to one numeric address while verifying the original DNS host."""

    async def open(
        self,
        *,
        hostname: str,
        address: str,
        port: int,
        timeout_seconds: float,
        read_limit: int,
    ) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        parsed = ipaddress.ip_address(address)
        family = socket.AF_INET6 if parsed.version == 6 else socket.AF_INET
        target: tuple[object, ...] = (
            (address, port, 0, 0) if family == socket.AF_INET6 else (address, port)
        )
        owned_socket = socket.socket(family, socket.SOCK_STREAM)
        raw: socket.socket | None = owned_socket
        try:
            owned_socket.setblocking(False)
            loop = asyncio.get_running_loop()
            async with asyncio.timeout(timeout_seconds):
                await loop.sock_connect(raw, target)  # type: ignore[arg-type]
                context = ssl.create_default_context()
                reader, writer = await asyncio.open_connection(
                    sock=raw,
                    ssl=context,
                    server_hostname=hostname,
                    ssl_handshake_timeout=timeout_seconds,
                    limit=read_limit,
                )
            raw = None
            return reader, writer
        finally:
            if raw is not None:
                raw.close()


def _canonical_public_addresses(values: object) -> tuple[str, ...]:
    if type(values) is not tuple or not 1 <= len(values) <= _MAX_ADDRESSES:
        raise BodylessPreflightError("request_invalid")
    canonical: list[str] = []
    seen: set[str] = set()
    for value in values:
        if type(value) is not str or value != value.strip() or "%" in value:
            raise BodylessPreflightError("request_invalid")
        try:
            address = ipaddress.ip_address(value)
        except ValueError as error:
            raise BodylessPreflightError("request_invalid") from error
        if (
            address.compressed != value
            or not address.is_global
            or address.is_multicast
            or address.is_unspecified
            or address.is_loopback
            or address.is_link_local
            or address.is_private
            or address.is_reserved
            or (
                isinstance(address, ipaddress.IPv6Address)
                and (
                    address.ipv4_mapped is not None
                    or address.sixtofour is not None
                    or address.teredo
                )
            )
        ):
            raise BodylessPreflightError("request_invalid")
        if value in seen:
            raise BodylessPreflightError("request_invalid")
        seen.add(value)
        canonical.append(value)
    return tuple(canonical)


def _validated_request(
    *,
    url: object,
    hostname: object,
    port: object,
    pinned_addresses: object,
    timeout_seconds: object,
) -> tuple[str, str, int, tuple[str, ...], float, bytes]:
    if type(url) is not str:
        raise BodylessPreflightError("request_invalid")
    try:
        encoded_url = url.encode("utf-8", errors="strict")
    except UnicodeError as error:
        raise BodylessPreflightError("request_invalid") from error
    if (
        url != url.strip()
        or not 1 <= len(encoded_url) <= _MAX_URL_BYTES
        or type(hostname) is not str
        or hostname != hostname.strip()
        or not hostname
        or type(port) is not int
        or port != 443
        or type(timeout_seconds) is not float
        or not math.isfinite(timeout_seconds)
        or not 0 < timeout_seconds <= 10
    ):
        raise BodylessPreflightError("request_invalid")
    try:
        ascii_url = url.encode("ascii", errors="strict")
        ascii_hostname = hostname.encode("ascii", errors="strict")
        parsed = urlsplit(url)
        parsed_port = parsed.port
    except (UnicodeError, ValueError) as error:
        raise BodylessPreflightError("request_invalid") from error
    if (
        parsed.scheme != "https"
        or parsed.hostname != hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed_port not in {None, 443}
        or parsed.fragment
        or "\\" in url
        or any(octet < 0x20 or octet == 0x7F for octet in ascii_url)
        or any(octet < 0x21 or octet > 0x7E for octet in ascii_hostname)
    ):
        raise BodylessPreflightError("request_invalid")
    addresses = _canonical_public_addresses(pinned_addresses)
    target = urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
    try:
        target_bytes = target.encode("ascii", errors="strict")
    except UnicodeError as error:
        raise BodylessPreflightError("request_invalid") from error
    if not target_bytes.startswith(b"/") or any(
        octet < 0x21 or octet == 0x7F for octet in target_bytes
    ):
        raise BodylessPreflightError("request_invalid")
    return url, hostname, port, addresses, timeout_seconds, target_bytes


def _host_header(hostname: str) -> bytes:
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        value = hostname
    else:
        value = f"[{address.compressed}]" if address.version == 6 else address.compressed
    return value.encode("ascii", errors="strict")


def _request_bytes(hostname: str, target: bytes) -> bytes:
    return b"".join(
        (
            b"HEAD ",
            target,
            b" HTTP/1.1\r\nHost: ",
            _host_header(hostname),
            b"\r\nAccept: */*\r\nAccept-Encoding: identity\r\n",
            b"Cache-Control: no-store\r\nConnection: close\r\n",
            b"User-Agent: TunTun-Citation-Preflight/1\r\n\r\n",
        )
    )


async def _read_line(reader: _ReaderPort) -> bytes:
    try:
        line = await reader.readline()
    except asyncio.CancelledError:
        raise
    except Exception as error:
        raise BodylessPreflightError("response_invalid") from error
    if type(line) is not bytes or not line or len(line) > _MAX_HEADER_LINE_BYTES + 2:
        raise BodylessPreflightError("response_invalid")
    return line


async def _read_response(reader: _ReaderPort) -> tuple[int, tuple[str, ...]]:
    status_line = await _read_line(reader)
    match = _STATUS_LINE.fullmatch(status_line)
    if match is None:
        raise BodylessPreflightError("response_invalid")
    status_code = int(match.group(1))
    total_bytes = len(status_line)
    locations: list[str] = []
    for _ in range(_MAX_HEADER_LINES):
        line = await _read_line(reader)
        total_bytes += len(line)
        if total_bytes > _MAX_HEADER_BYTES:
            raise BodylessPreflightError("response_invalid")
        if line == b"\r\n":
            return status_code, tuple(locations)
        if not line.endswith(b"\r\n") or line[:1] in {b" ", b"\t"}:
            raise BodylessPreflightError("response_invalid")
        name, separator, raw_value = line[:-2].partition(b":")
        if not separator or _HEADER_NAME.fullmatch(name) is None:
            raise BodylessPreflightError("response_invalid")
        value = raw_value.strip(b" \t")
        if any(octet < 0x20 or octet == 0x7F for octet in value):
            raise BodylessPreflightError("response_invalid")
        if name.lower() == b"location":
            try:
                locations.append(value.decode("ascii", errors="strict"))
            except UnicodeError as error:
                raise BodylessPreflightError("response_invalid") from error
            if len(locations) > 2:
                raise BodylessPreflightError("response_invalid")
    raise BodylessPreflightError("response_invalid")


def _connected_address(writer: _WriterPort, expected: str) -> str:
    if writer.get_extra_info("ssl_object") is None:
        raise BodylessPreflightError("tls_required")
    peer = writer.get_extra_info("peername")
    if type(peer) not in {tuple, list}:
        raise BodylessPreflightError("connection_address_mismatch")
    peer_values = cast(tuple[object, ...] | list[object], peer)
    if (
        len(peer_values) < 2
        or type(peer_values[0]) is not str
        or type(peer_values[1]) is not int
        or peer_values[1] != 443
    ):
        raise BodylessPreflightError("connection_address_mismatch")
    try:
        address = ipaddress.ip_address(peer_values[0]).compressed
    except ValueError as error:
        raise BodylessPreflightError("connection_address_mismatch") from error
    if address != expected:
        raise BodylessPreflightError("connection_address_mismatch")
    return address


def _close_writer(writer: _WriterPort, primary: BaseException | None) -> None:
    try:
        writer.close()
    except BaseException as error:
        if primary is not None:
            primary.add_note("bodyless preflight connection cleanup failed")
            return
        raise BodylessPreflightError("connection_cleanup_failed") from error


class PinnedBodylessHeadTransport:
    def __init__(self, *, connector: PinnedTlsConnectorPort | None = None) -> None:
        selected = SystemPinnedTlsConnector() if connector is None else connector
        if not callable(getattr(selected, "open", None)):
            raise TypeError("pinned TLS connector required")
        self._connector = selected

    async def head(
        self,
        *,
        url: str,
        hostname: str,
        port: int,
        pinned_addresses: tuple[str, ...],
        timeout_seconds: float,
    ) -> HeadInspectionResult:
        url, hostname, port, addresses, timeout_seconds, target = _validated_request(
            url=url,
            hostname=hostname,
            port=port,
            pinned_addresses=pinned_addresses,
            timeout_seconds=timeout_seconds,
        )
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout_seconds
        last_open_error: Exception | None = None
        for address in addresses:
            remaining = deadline - loop.time()
            if remaining <= 0:
                raise TimeoutError("bodyless preflight timeout")
            try:
                async with asyncio.timeout(remaining):
                    reader, writer = await self._connector.open(
                        hostname=hostname,
                        address=address,
                        port=port,
                        timeout_seconds=remaining,
                        read_limit=_MAX_HEADER_LINE_BYTES + 2,
                    )
            except asyncio.CancelledError:
                raise
            except TimeoutError as error:
                raise TimeoutError("bodyless preflight timeout") from error
            except Exception as error:
                last_open_error = error
                continue
            if not callable(getattr(reader, "readline", None)) or not all(
                callable(getattr(writer, method, None))
                for method in ("write", "drain", "get_extra_info", "close")
            ):
                close = getattr(writer, "close", None)
                if callable(close):
                    close()
                raise BodylessPreflightError("connector_result_invalid")

            primary: BaseException | None = None
            try:
                connected_address = _connected_address(writer, address)
                writer.write(_request_bytes(hostname, target))
                remaining = deadline - loop.time()
                if remaining <= 0:
                    raise TimeoutError("bodyless preflight timeout")
                async with asyncio.timeout(remaining):
                    await writer.drain()
                    status_code, locations = await _read_response(reader)
                return HeadInspectionResult(
                    status_code=status_code,
                    locations=locations,
                    connected_address=connected_address,
                    response_body_bytes_read=0,
                )
            except BaseException as error:
                primary = error
                raise
            finally:
                _close_writer(writer, primary)
        raise BodylessPreflightError("connection_failed") from last_open_error


__all__ = (
    "BodylessPreflightError",
    "PinnedBodylessHeadTransport",
    "PinnedTlsConnectorPort",
    "SystemPinnedTlsConnector",
)
