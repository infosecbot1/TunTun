from __future__ import annotations

import ipaddress
import re
import unicodedata
from collections.abc import Awaitable
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import quote, unquote_to_bytes, urlsplit, urlunsplit

import idna
from tuntun_contracts.search import SearchSourceCandidate

_MAX_RESOLVED_ADDRESSES = 16
_INVALID_PERCENT_ESCAPE = re.compile(r"%(?![0-9A-Fa-f]{2})")
_PERCENT_ESCAPE = re.compile(r"%([0-9A-Fa-f]{2})")
_TRACKING_QUERY_KEYS = frozenset(
    {
        "dclid",
        "fbclid",
        "gclid",
        "igshid",
        "mc_cid",
        "mc_eid",
        "msclkid",
    }
)


class SourceRejected(PermissionError):
    """A provider-supplied source cannot become a local citation capability."""


class PublicResolverPort(Protocol):
    def resolve(self, hostname: str, port: int) -> Awaitable[tuple[str, ...]]: ...


@dataclass(frozen=True, slots=True)
class ValidatedSearchSource:
    candidate: SearchSourceCandidate
    canonical_url: str
    hostname: str
    port: int
    pinned_addresses: tuple[str, ...]


def _canonical_component(value: str) -> str:
    if _INVALID_PERCENT_ESCAPE.search(value) is not None:
        raise SourceRejected("source_url_invalid")
    canonical = _PERCENT_ESCAPE.sub(lambda match: f"%{match.group(1).upper()}", value)
    encoded = canonical.encode("utf-8", errors="strict")
    index = 0
    while index < len(encoded):
        byte = encoded[index]
        if byte == 0x25:
            decoded = int(encoded[index + 1 : index + 3], 16)
            if decoded < 0x20 or decoded == 0x7F or decoded == 0x5C:
                raise SourceRejected("source_url_invalid")
            index += 3
            continue
        if byte < 0x20 or byte == 0x7F or byte == 0x5C:
            raise SourceRejected("source_url_invalid")
        index += 1
    return quote(canonical, safe="/?:@!$&'()*+,;=-._~%")


def _without_tracking_parameters(value: str) -> str:
    canonical = _canonical_component(value)
    retained: list[str] = []
    for field in canonical.split("&"):
        raw_key = field.partition("=")[0]
        try:
            key = unicodedata.normalize(
                "NFC",
                unquote_to_bytes(raw_key).decode("utf-8", errors="strict"),
            ).casefold()
        except UnicodeError as error:
            raise SourceRejected("source_url_invalid") from error
        if key.startswith("utm_") or key in _TRACKING_QUERY_KEYS:
            continue
        retained.append(field)
    return "&".join(retained)


def _canonical_hostname(hostname: str) -> tuple[str, bool]:
    if not hostname or hostname.endswith(".") or "%" in hostname:
        raise SourceRejected("source_url_invalid")
    try:
        literal = ipaddress.ip_address(hostname)
    except ValueError:
        normalized = unicodedata.normalize("NFC", hostname).lower()
        try:
            ascii_hostname = idna.encode(normalized, uts46=False, std3_rules=True).decode("ascii")
        except (idna.IDNAError, UnicodeError) as error:
            raise SourceRejected("source_url_invalid") from error
        if len(ascii_hostname) > 253 or any(
            not label or len(label) > 63 for label in ascii_hostname.split(".")
        ):
            raise SourceRejected("source_url_invalid") from None
        return ascii_hostname, False
    return literal.compressed, literal.version == 6


def _canonical_source_url(raw: str) -> tuple[str, str, int]:
    if (
        type(raw) is not str
        or raw != raw.strip()
        or "\\" in raw
        or any(ord(character) < 0x20 or ord(character) == 0x7F for character in raw)
    ):
        raise SourceRejected("source_url_invalid")
    try:
        parsed = urlsplit(raw)
        port = parsed.port
    except (UnicodeError, ValueError) as error:
        raise SourceRejected("source_url_invalid") from error
    if (
        parsed.scheme != "https"
        or not parsed.netloc
        or parsed.username is not None
        or parsed.password is not None
        or port not in {None, 443}
        or parsed.fragment
        or "%" in parsed.netloc
    ):
        raise SourceRejected("source_url_invalid")
    hostname = parsed.hostname
    if hostname is None:
        raise SourceRejected("source_url_invalid")
    canonical_hostname, ipv6_literal = _canonical_hostname(hostname)
    path = _canonical_component(parsed.path or "/")
    query = _without_tracking_parameters(parsed.query)
    authority = f"[{canonical_hostname}]" if ipv6_literal else canonical_hostname
    canonical = urlunsplit(("https", authority, path, query, ""))
    return canonical, canonical_hostname, 443


def canonicalize_source_reference(raw: str) -> str:
    """Canonicalize an untrusted provider URL without granting network authority."""

    canonical, _hostname, _port = _canonical_source_url(raw)
    return canonical


def _public_addresses(values: object) -> tuple[str, ...]:
    if type(values) is not tuple or not 1 <= len(values) <= _MAX_RESOLVED_ADDRESSES:
        raise SourceRejected("dns_resolution_invalid")
    parsed: dict[tuple[int, bytes], str] = {}
    for value in values:
        if type(value) is not str or value != value.strip() or "%" in value:
            raise SourceRejected("dns_resolution_invalid")
        try:
            address = ipaddress.ip_address(value)
        except ValueError as error:
            raise SourceRejected("dns_resolution_invalid") from error
        if (
            not address.is_global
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
            raise SourceRejected("non_public_address")
        parsed[(address.version, address.packed)] = address.compressed
    if not parsed:
        raise SourceRejected("dns_resolution_invalid")
    return tuple(parsed[key] for key in sorted(parsed))


class SourceGate:
    def __init__(self, resolver: PublicResolverPort) -> None:
        if not callable(getattr(resolver, "resolve", None)):
            raise TypeError("public resolver required")
        self._resolver = resolver

    async def validate(self, candidate: SearchSourceCandidate) -> ValidatedSearchSource:
        if type(candidate) is not SearchSourceCandidate:
            raise TypeError("exact search source candidate required")
        canonical_url, hostname, port = _canonical_source_url(candidate.source_url)
        try:
            addresses = _public_addresses(await self._resolver.resolve(hostname, port))
        except SourceRejected:
            raise
        except Exception as error:
            raise SourceRejected("dns_resolution_invalid") from error
        return ValidatedSearchSource(
            candidate=candidate,
            canonical_url=canonical_url,
            hostname=hostname,
            port=port,
            pinned_addresses=addresses,
        )

    async def require_current_resolution(
        self,
        source: ValidatedSearchSource,
    ) -> tuple[str, ...]:
        if type(source) is not ValidatedSearchSource:
            raise TypeError("exact validated search source required")
        try:
            addresses = _public_addresses(
                await self._resolver.resolve(source.hostname, source.port)
            )
        except SourceRejected:
            raise
        except Exception as error:
            raise SourceRejected("dns_resolution_invalid") from error
        if addresses != source.pinned_addresses:
            raise SourceRejected("dns_resolution_changed")
        return addresses


__all__ = (
    "PublicResolverPort",
    "SourceGate",
    "SourceRejected",
    "ValidatedSearchSource",
    "canonicalize_source_reference",
)
