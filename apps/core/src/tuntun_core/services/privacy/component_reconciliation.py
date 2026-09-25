from __future__ import annotations

import hmac
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal, Protocol, cast
from uuid import UUID, uuid5

from tuntun_contracts.reachy import SafetyReceipt

if TYPE_CHECKING:
    from .observations import (
        PrivacyObservationOperation,
        PrivacyObservationRequestHandle,
        PrivacyObservationStore,
    )

PrivacyAckName = Literal[
    "reachy",
    "stt",
    "llm",
    "tts",
    "outputs",
    "graph",
    "ephemeral",
    "identity_buffers",
    "admin_cache",
]

ACK_NAMES: tuple[PrivacyAckName, ...] = (
    "reachy",
    "stt",
    "llm",
    "tts",
    "outputs",
    "graph",
    "ephemeral",
    "identity_buffers",
    "admin_cache",
)
ACK_NAME_SET = frozenset(ACK_NAMES)


def require_ack_name(value: str) -> PrivacyAckName:
    if type(value) is not str or value not in ACK_NAME_SET:
        raise ValueError("privacy_ack_component_unknown")
    return value


def privacy_component_idempotency_key(job_id: UUID, component_code: str) -> str:
    if type(job_id) is not UUID:
        raise TypeError("privacy job id must be exact UUID")
    component = require_ack_name(component_code)
    return f"privacy-job:{job_id}:component:{component}"


@dataclass(frozen=True, slots=True)
class PrivacyComponentAckSet:
    codes: tuple[PrivacyAckName, ...]

    @classmethod
    def from_missing(cls, codes: tuple[str, ...]) -> PrivacyComponentAckSet:
        if type(codes) is not tuple:
            raise TypeError("privacy ack component set must be a tuple")
        seen: set[PrivacyAckName] = set()
        for code in codes:
            component = require_ack_name(code)
            if component in seen:
                raise ValueError("privacy_ack_component_duplicate")
            seen.add(component)
        return cls(tuple(code for code in ACK_NAMES if code in seen))


@dataclass(frozen=True, slots=True)
class PrivacyComponentAckRequest:
    job_id: UUID
    component_code: PrivacyAckName
    authority_generation: int
    idempotency_key: str
    turn_id: UUID | None

    @classmethod
    def for_job(
        cls,
        job_id: UUID,
        component_code: str,
        *,
        authority_generation: int,
        turn_id: UUID | None,
    ) -> PrivacyComponentAckRequest:
        component = require_ack_name(component_code)
        return cls(
            job_id=job_id,
            component_code=component,
            authority_generation=authority_generation,
            idempotency_key=privacy_component_idempotency_key(job_id, component),
            turn_id=turn_id,
        )

    def __post_init__(self) -> None:
        if type(self.job_id) is not UUID:
            raise TypeError("privacy job id must be exact UUID")
        if type(self.turn_id) is not UUID and self.turn_id is not None:
            raise TypeError("privacy turn id must be exact UUID or None")
        if type(self.authority_generation) is not int or self.authority_generation < 1:
            raise ValueError("privacy authority generation must be positive")
        component = require_ack_name(self.component_code)
        expected = privacy_component_idempotency_key(self.job_id, component)
        if type(self.idempotency_key) is not str or not hmac.compare_digest(
            self.idempotency_key,
            expected,
        ):
            raise ValueError("privacy component idempotency key mismatch")


@dataclass(frozen=True, slots=True)
class PrivacyComponentAckReceipt:
    job_id: UUID
    component_code: PrivacyAckName
    authority_generation: int
    idempotency_key: str
    downstream_receipt_id: UUID
    reachy_safety_receipt: SafetyReceipt | None = None

    def __post_init__(self) -> None:
        if type(self.job_id) is not UUID:
            raise TypeError("privacy job id must be exact UUID")
        if type(self.authority_generation) is not int or self.authority_generation < 1:
            raise ValueError("privacy authority generation must be positive")
        require_ack_name(self.component_code)
        if type(self.idempotency_key) is not str or not self.idempotency_key:
            raise ValueError("privacy component idempotency key required")
        if (
            self.reachy_safety_receipt is not None
            and type(self.reachy_safety_receipt) is not SafetyReceipt
        ):
            raise RuntimeError("reachy_safety_receipt_contract_mismatch")


def component_receipt_matches_request(
    request: PrivacyComponentAckRequest,
    receipt: PrivacyComponentAckReceipt,
) -> bool:
    try:
        require_component_receipt_matches_request(request, receipt)
    except (RuntimeError, TypeError):
        return False
    return True


def require_component_receipt_matches_request(
    request: PrivacyComponentAckRequest,
    receipt: PrivacyComponentAckReceipt,
) -> None:
    if type(request) is not PrivacyComponentAckRequest:
        raise TypeError("privacy_component_ack_request_contract_mismatch")
    if type(receipt) is not PrivacyComponentAckReceipt:
        raise RuntimeError("privacy_component_ack_receipt_contract_mismatch")
    if (
        receipt.job_id != request.job_id
        or receipt.component_code != request.component_code
        or receipt.authority_generation != request.authority_generation
        or not hmac.compare_digest(receipt.idempotency_key, request.idempotency_key)
    ):
        raise RuntimeError("privacy_component_ack_receipt_scope_mismatch")
    if type(receipt.downstream_receipt_id) is not UUID:
        raise TypeError("privacy downstream receipt id must be exact UUID")
    if request.component_code == "reachy":
        require_reachy_safety_receipt(request, receipt.reachy_safety_receipt)


def require_reachy_safety_receipt(
    request: PrivacyComponentAckRequest,
    receipt: SafetyReceipt | None,
) -> None:
    if type(request) is not PrivacyComponentAckRequest:
        raise TypeError("privacy_component_ack_request_contract_mismatch")
    if type(receipt) is not SafetyReceipt:
        raise RuntimeError("privacy_reachy_safety_receipt_incomplete")
    if receipt.turn_id != request.turn_id:
        raise RuntimeError("privacy_reachy_safety_receipt_binding_mismatch")
    if (
        receipt.playback_stopped is not True
        or receipt.motion_stopped is not True
        or receipt.buffers_cleared is not True
    ):
        raise RuntimeError("privacy_reachy_safety_receipt_incomplete")


class PrivacyComponentAckPort(Protocol):
    async def acknowledge_privacy_component(
        self,
        request: PrivacyComponentAckRequest,
    ) -> PrivacyComponentAckReceipt: ...


class ReachyStopAllPort(Protocol):
    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt: ...


class ReachyPrivacyAckAdapter:
    def __init__(self, reachy: ReachyStopAllPort) -> None:
        self._reachy = reachy

    async def acknowledge_privacy_component(
        self,
        request: PrivacyComponentAckRequest,
    ) -> PrivacyComponentAckReceipt:
        if type(request) is not PrivacyComponentAckRequest:
            raise TypeError("privacy component ack request must be exact")
        if request.component_code != "reachy":
            raise ValueError("reachy privacy adapter can only ack reachy")
        safety = await self._reachy.stop_all(request.turn_id)
        if type(safety) is not SafetyReceipt:
            raise RuntimeError("reachy_safety_receipt_contract_mismatch")
        if safety.turn_id != request.turn_id:
            raise RuntimeError("reachy_safety_receipt_binding_mismatch")
        if not (safety.playback_stopped and safety.motion_stopped and safety.buffers_cleared):
            raise RuntimeError("reachy_safety_receipt_incomplete")
        receipt_id = uuid5(
            request.job_id,
            f"reachy-safety:{request.authority_generation}:{request.turn_id}",
        )
        return PrivacyComponentAckReceipt(
            job_id=request.job_id,
            component_code="reachy",
            authority_generation=request.authority_generation,
            idempotency_key=request.idempotency_key,
            downstream_receipt_id=receipt_id,
            reachy_safety_receipt=safety,
        )


class PrivacyComponentReconciler:
    def __init__(
        self,
        ports: Mapping[PrivacyAckName, PrivacyComponentAckPort],
        *,
        observations: PrivacyObservationStore | None = None,
    ) -> None:
        seen: set[PrivacyAckName] = set()
        normalized: dict[PrivacyAckName, PrivacyComponentAckPort] = {}
        for raw_code in ports:
            try:
                code = require_ack_name(raw_code)
            except ValueError as error:
                raise ValueError("privacy_component_ack_ports_unknown") from error
            if code in seen:
                raise ValueError("privacy_component_ack_ports_duplicate")
            seen.add(code)
            normalized[code] = ports[raw_code]
        if seen != ACK_NAME_SET:
            raise ValueError("privacy_component_ack_ports_missing")
        self._ports = normalized
        self._observations = observations

    @property
    def registered_ack_names(self) -> tuple[PrivacyAckName, ...]:
        return tuple(code for code in ACK_NAMES if code in self._ports)

    async def reconcile(
        self,
        request: PrivacyComponentAckRequest,
        *,
        observation_operation: PrivacyObservationOperation | None = None,
    ) -> PrivacyComponentAckReceipt:
        if type(request) is not PrivacyComponentAckRequest:
            raise TypeError("privacy component ack request must be exact")
        try:
            port = self._ports[request.component_code]
        except KeyError as error:
            raise RuntimeError("privacy_component_ack_port_missing") from error
        request_handle = (
            self._observations.request_started(
                cast("PrivacyObservationOperation", observation_operation),
                request,
            )
            if self._observations is not None
            else None
        )
        receipt = await port.acknowledge_privacy_component(request)
        require_component_receipt_matches_request(request, receipt)
        if self._observations is not None:
            self._observations.acknowledgement_received(
                cast("PrivacyObservationRequestHandle", request_handle),
                request,
                receipt,
            )
        return receipt
