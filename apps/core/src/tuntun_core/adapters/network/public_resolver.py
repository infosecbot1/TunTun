from __future__ import annotations

import asyncio
import ipaddress
import math
import socket
from collections.abc import Awaitable, Callable

_MAX_RESOLVED_ADDRESSES = 16
_MAX_LOOKUP_ROWS = 256
_MAX_TIMEOUT_SECONDS = 30.0

type GetAddressInfo = Callable[..., Awaitable[object]]


class SystemPublicResolver:
    """Resolve every TCP address without silently selecting or truncating one."""

    def __init__(
        self,
        *,
        lookup: GetAddressInfo | None = None,
        timeout_seconds: float = 3.0,
    ) -> None:
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or not math.isfinite(timeout_seconds)
            or not 0 < timeout_seconds <= _MAX_TIMEOUT_SECONDS
        ):
            raise ValueError("resolver timeout must be finite and bounded")
        if lookup is not None and not callable(lookup):
            raise TypeError("getaddrinfo lookup must be callable")
        self._lookup = lookup
        self._timeout_seconds = float(timeout_seconds)

    async def resolve(self, hostname: str, port: int) -> tuple[str, ...]:
        if (
            type(hostname) is not str
            or not hostname
            or hostname != hostname.strip()
            or not hostname.isascii()
            or len(hostname) > 253
        ):
            raise OSError("dns_resolution_invalid")
        if type(port) is not int or not 1 <= port <= 65_535:
            raise OSError("dns_resolution_invalid")

        try:
            lookup = self._lookup
            operation: Awaitable[object]
            if lookup is None:
                operation = asyncio.get_running_loop().getaddrinfo(
                    hostname,
                    port,
                    family=socket.AF_UNSPEC,
                    type=socket.SOCK_STREAM,
                    proto=socket.IPPROTO_TCP,
                    flags=0,
                )
            else:
                operation = lookup(
                    hostname,
                    port,
                    family=socket.AF_UNSPEC,
                    type=socket.SOCK_STREAM,
                    proto=socket.IPPROTO_TCP,
                    flags=0,
                )
            rows = await asyncio.wait_for(
                operation,
                timeout=self._timeout_seconds,
            )
        except asyncio.CancelledError:
            raise
        except TimeoutError as error:
            raise OSError("dns_resolution_timeout") from error
        except OSError as error:
            raise OSError("dns_resolution_failed") from error
        except Exception as error:
            raise OSError("dns_resolution_failed") from error

        if type(rows) is not list or not 1 <= len(rows) <= _MAX_LOOKUP_ROWS:
            raise OSError("dns_resolution_invalid")
        parsed: dict[tuple[int, bytes], str] = {}
        for row in rows:
            if type(row) is not tuple or len(row) != 5:
                raise OSError("dns_resolution_invalid")
            family, socktype, protocol, canonical_name, sockaddr = row
            if (
                family not in {socket.AF_INET, socket.AF_INET6}
                or socktype != socket.SOCK_STREAM
                or protocol != socket.IPPROTO_TCP
                or type(canonical_name) is not str
                or type(sockaddr) is not tuple
                or len(sockaddr) < 2
                or type(sockaddr[0]) is not str
                or type(sockaddr[1]) is not int
                or sockaddr[1] != port
                or "%" in sockaddr[0]
            ):
                raise OSError("dns_resolution_invalid")
            try:
                address = ipaddress.ip_address(sockaddr[0])
            except ValueError as error:
                raise OSError("dns_resolution_invalid") from error
            expected_family = socket.AF_INET if address.version == 4 else socket.AF_INET6
            if family != expected_family:
                raise OSError("dns_resolution_invalid")
            parsed[(address.version, address.packed)] = address.compressed

        if not 1 <= len(parsed) <= _MAX_RESOLVED_ADDRESSES:
            raise OSError("dns_resolution_invalid")
        return tuple(parsed[key] for key in sorted(parsed))


__all__ = ("SystemPublicResolver",)
