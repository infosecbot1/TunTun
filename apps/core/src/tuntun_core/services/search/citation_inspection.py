from __future__ import annotations

import asyncio
import ipaddress
import math
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol
from urllib.parse import urljoin
from uuid import UUID

from tuntun_contracts.ports import ClockPort
from tuntun_contracts.search import CitationInspection, SearchSourceCandidate
from tuntun_core.services.search.citation_registry import (
    CitationRecord,
    CitationRegistry,
    CitationRejected,
)
from tuntun_core.services.search.source_gate import (
    SourceGate,
    SourceRejected,
    ValidatedSearchSource,
)

_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
_MAX_REDIRECT_HOPS = 5


class CitationInspectionRejected(PermissionError):
    """A bodyless citation inspection could not be proven safe."""


@dataclass(frozen=True, slots=True)
class HeadInspectionResult:
    status_code: int
    locations: tuple[str, ...]
    connected_address: str
    response_body_bytes_read: int


class PinnedHeadPort(Protocol):
    async def head(
        self,
        *,
        url: str,
        hostname: str,
        port: int,
        pinned_addresses: tuple[str, ...],
        timeout_seconds: float,
    ) -> HeadInspectionResult: ...


def _trusted_wall(clock: ClockPort) -> datetime:
    value = clock.now()
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise RuntimeError("citation inspection clock must return an aware datetime")
    return value.astimezone(UTC)


def _trusted_monotonic(clock: ClockPort) -> float:
    value = clock.monotonic()
    if type(value) is not float or not math.isfinite(value) or value < 0:
        raise RuntimeError("citation inspection clock must return a finite monotonic value")
    return value


class CitationLinkSafety:
    """Validate citation hops with bodyless pinned connections; never navigate."""

    def __init__(
        self,
        *,
        registry: CitationRegistry,
        source_gate: SourceGate,
        transport: PinnedHeadPort,
        clock: ClockPort,
        timeout_seconds: float,
    ) -> None:
        if type(registry) is not CitationRegistry:
            raise TypeError("exact citation registry required")
        if type(source_gate) is not SourceGate:
            raise TypeError("exact source gate required")
        if not callable(getattr(transport, "head", None)):
            raise TypeError("pinned HEAD transport required")
        if not callable(getattr(clock, "now", None)) or not callable(
            getattr(clock, "monotonic", None)
        ):
            raise TypeError("citation inspection clock required")
        if (
            type(timeout_seconds) is not float
            or not math.isfinite(timeout_seconds)
            or not 0 < timeout_seconds <= 10
        ):
            raise ValueError("citation inspection timeout invalid")
        self._registry = registry
        self._source_gate = source_gate
        self._transport = transport
        self._clock = clock
        self._timeout_seconds = timeout_seconds

    @property
    def clock(self) -> ClockPort:
        return self._clock

    async def inspect(
        self,
        citation_id: str,
        turn_id: UUID,
        session_id: UUID,
    ) -> CitationInspection:
        record = self._resolve(citation_id, turn_id, session_id)
        trusted_deadline = _trusted_monotonic(self._clock) + self._timeout_seconds
        runtime_deadline = asyncio.get_running_loop().time() + self._timeout_seconds
        current_source = record.source
        current_url = current_source.canonical_url
        visited = {current_url}
        redirects_followed = 0

        while True:
            self._require_time(trusted_deadline, runtime_deadline)
            addresses = await self._require_current_resolution(
                current_source,
                redirect=redirects_followed > 0,
                timeout_seconds=self._remaining(trusted_deadline, runtime_deadline),
            )
            self._require_same_record(record)
            remaining = self._remaining(trusted_deadline, runtime_deadline)
            try:
                async with asyncio.timeout(remaining):
                    response = await self._transport.head(
                        url=current_url,
                        hostname=current_source.hostname,
                        port=current_source.port,
                        pinned_addresses=addresses,
                        timeout_seconds=remaining,
                    )
            except CitationInspectionRejected:
                raise
            except TimeoutError as error:
                raise CitationInspectionRejected("inspection_timeout") from error
            except Exception as error:
                raise CitationInspectionRejected("head_transport_failed") from error
            self._require_time(trusted_deadline, runtime_deadline)
            self._require_same_record(record)
            self._validate_transport_result(response, addresses)

            status = response.status_code
            if 200 <= status < 300:
                if response.locations:
                    raise CitationInspectionRejected("unexpected_location")
                inspected_at = _trusted_wall(self._clock)
                self._require_same_record(record)
                return CitationInspection(
                    schema_version="1.0",
                    citation_id=record.citation_id,
                    status="validated_copy_only",
                    display_url=record.source.canonical_url,
                    inspected_at=inspected_at,
                    expires_at=record.excerpt.valid_until,
                )
            if status in {405, 501}:
                raise CitationInspectionRejected("head_unsupported")
            if 300 <= status < 400:
                if status not in _REDIRECT_STATUSES:
                    raise CitationInspectionRejected("redirect_status_invalid")
                if len(response.locations) != 1:
                    raise CitationInspectionRejected("redirect_location_invalid")
                if redirects_followed >= _MAX_REDIRECT_HOPS:
                    raise CitationInspectionRejected("redirect_hop_limit")
                location = response.locations[0]
                if (
                    type(location) is not str
                    or location != location.strip()
                    or not 1 <= len(location) <= 2_048
                ):
                    raise CitationInspectionRejected("redirect_location_invalid")
                next_url = urljoin(current_url, location)
                if next_url in visited:
                    raise CitationInspectionRejected("redirect_loop")
                current_source = await self._validate_redirect(
                    next_url,
                    timeout_seconds=self._remaining(trusted_deadline, runtime_deadline),
                )
                self._require_same_record(record)
                current_url = current_source.canonical_url
                if current_url in visited:
                    raise CitationInspectionRejected("redirect_loop")
                visited.add(current_url)
                redirects_followed += 1
                continue
            raise CitationInspectionRejected("head_rejected")

    def _resolve(self, citation_id: str, turn_id: UUID, session_id: UUID) -> CitationRecord:
        try:
            return self._registry.resolve_for_inspection(
                citation_id=citation_id,
                turn_id=turn_id,
                session_id=session_id,
            )
        except CitationRejected as error:
            raise CitationInspectionRejected(str(error)) from error

    def _require_same_record(self, expected: CitationRecord) -> None:
        current = self._resolve(
            expected.citation_id,
            expected.turn_id,
            expected.session_id,
        )
        if current != expected or current.generation != expected.generation:
            raise CitationInspectionRejected("citation_generation_changed")

    async def _require_current_resolution(
        self,
        source: ValidatedSearchSource,
        *,
        redirect: bool,
        timeout_seconds: float,
    ) -> tuple[str, ...]:
        try:
            async with asyncio.timeout(timeout_seconds):
                return await self._source_gate.require_current_resolution(source)
        except TimeoutError as error:
            raise CitationInspectionRejected("inspection_timeout") from error
        except SourceRejected as error:
            reason = str(error)
            if redirect and reason == "non_public_address":
                reason = "non_public_redirect"
            raise CitationInspectionRejected(reason) from error

    async def _validate_redirect(
        self,
        url: str,
        *,
        timeout_seconds: float,
    ) -> ValidatedSearchSource:
        try:
            async with asyncio.timeout(timeout_seconds):
                return await self._source_gate.validate(
                    SearchSourceCandidate(
                        schema_version="1.0",
                        source_url=url,
                        observed_at=_trusted_wall(self._clock),
                        title=None,
                        cited_text=None,
                    )
                )
        except TimeoutError as error:
            raise CitationInspectionRejected("inspection_timeout") from error
        except (SourceRejected, ValueError) as error:
            raise CitationInspectionRejected("non_public_redirect") from error

    def _remaining(self, trusted_deadline: float, runtime_deadline: float) -> float:
        remaining = min(
            trusted_deadline - _trusted_monotonic(self._clock),
            runtime_deadline - asyncio.get_running_loop().time(),
        )
        if remaining <= 0:
            raise CitationInspectionRejected("inspection_timeout")
        return remaining

    def _require_time(self, trusted_deadline: float, runtime_deadline: float) -> None:
        self._remaining(trusted_deadline, runtime_deadline)

    @staticmethod
    def _validate_transport_result(
        response: object,
        pinned_addresses: tuple[str, ...],
    ) -> None:
        if type(response) is not HeadInspectionResult:
            raise CitationInspectionRejected("transport_result_invalid")
        if (
            type(response.status_code) is not int
            or not 100 <= response.status_code <= 599
            or type(response.locations) is not tuple
            or any(type(location) is not str for location in response.locations)
            or len(response.locations) > 2
            or type(response.response_body_bytes_read) is not int
            or response.response_body_bytes_read < 0
        ):
            raise CitationInspectionRejected("transport_result_invalid")
        if response.response_body_bytes_read != 0:
            raise CitationInspectionRejected("response_body_observed")
        if type(response.connected_address) is not str:
            raise CitationInspectionRejected("transport_result_invalid")
        try:
            address = ipaddress.ip_address(response.connected_address)
        except ValueError as error:
            raise CitationInspectionRejected("transport_result_invalid") from error
        if address.compressed != response.connected_address:
            raise CitationInspectionRejected("transport_result_invalid")
        if response.connected_address not in pinned_addresses:
            raise CitationInspectionRejected("connection_address_mismatch")


class CitationInspectionPresenter:
    """Convert an authorized failed inspection into a copy-only result."""

    def __init__(self, *, safety: CitationLinkSafety) -> None:
        if type(safety) is not CitationLinkSafety:
            raise TypeError("exact citation link safety required")
        self._safety = safety

    async def inspect(
        self,
        citation_id: str,
        turn_id: UUID,
        session_id: UUID,
    ) -> CitationInspection:
        record = self._safety._resolve(citation_id, turn_id, session_id)
        try:
            return await self._safety.inspect(citation_id, turn_id, session_id)
        except CitationInspectionRejected as error:
            current = self._safety._resolve(citation_id, turn_id, session_id)
            inspected_at = _trusted_wall(self._safety.clock)
            if current != record or current.generation != record.generation:
                raise CitationInspectionRejected("citation_generation_changed") from error
            if current.excerpt.valid_until <= inspected_at:
                raise CitationInspectionRejected("citation_expired") from error
            return CitationInspection(
                schema_version="1.0",
                citation_id=current.citation_id,
                status="rejected_copy_only",
                display_url=current.source.canonical_url,
                inspected_at=inspected_at,
                expires_at=current.excerpt.valid_until,
            )


__all__ = (
    "CitationInspectionPresenter",
    "CitationInspectionRejected",
    "CitationLinkSafety",
    "HeadInspectionResult",
    "PinnedHeadPort",
)
