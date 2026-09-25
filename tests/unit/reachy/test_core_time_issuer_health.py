from __future__ import annotations

import asyncio
import base64
import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import cast

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from tuntun_contracts.reachy_time import CoreTimeProofV1
from tuntun_core.adapters.reachy.time_issuer import CoreTimeProofIssuer

NOW = datetime(2026, 9, 23, tzinfo=UTC)
CLIENT = "c" * 64
KEY_ID = "ed25519:time-proof:v1"
RESERVATION = (1, 7, CLIENT, KEY_ID)


@dataclass
class Health:
    generation: int = 7


class Authority:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.health = Health()
        self.observations = 0
        self.denial: BaseException | None = None
        self.on_second: Callable[[], None] | None = None

    async def require_synchronized_no_step(self) -> Health:
        self.observations += 1
        self.events.append("health")
        await asyncio.sleep(0)
        if self.observations == 2 and self.on_second is not None:
            self.on_second()
        if self.denial is not None:
            raise self.denial
        return self.health


class Sequences:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.keys: list[tuple[int, int, str, str]] = []
        self.on_reserve: Callable[[], None] | None = None

    async def reserve_next(
        self,
        endpoint_generation: int,
        authority_health_generation: int,
        client_certificate_sha256: str,
        signing_key_id: str,
    ) -> int:
        self.events.append("reserve")
        self.keys.append(
            (
                endpoint_generation,
                authority_health_generation,
                client_certificate_sha256,
                signing_key_id,
            )
        )
        await asyncio.sleep(0)
        if self.on_reserve is not None:
            self.on_reserve()
        return len(self.keys)


class Clock:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.calls = 0

    def now(self) -> datetime:
        self.events.append("clock")
        self.calls += 1
        return NOW


@dataclass
class Endpoint:
    server_public_key_sha256: str
    generation: int = 1
    client_certificate_sha256: str = CLIENT
    server_key_id: str = KEY_ID


@dataclass
class Case:
    issuer: CoreTimeProofIssuer
    authority: Authority
    sequences: Sequences
    clock: Clock
    endpoint: Endpoint
    signer: Ed25519PrivateKey
    events: list[str]

    async def issue(self, nonce: bytes = b"n" * 32) -> CoreTimeProofV1:
        return await self.issuer.issue(nonce, client_certificate_sha256=CLIENT)

    def assert_rejected_after_reservation(self) -> None:
        assert self.sequences.keys == [RESERVATION]
        assert self.authority.observations == 2
        assert self.clock.calls == 0
        assert self.events == ["health", "reserve", "health"]

    def verify(self, proof: CoreTimeProofV1, *, nonce: bytes, sequence: int) -> None:
        assert proof.endpoint_generation == 1
        assert proof.authority_health_generation == 7
        assert proof.time_sequence == sequence
        assert proof.signing_key_id == KEY_ID
        assert proof.request_nonce_b64 == base64.b64encode(nonce).decode("ascii")
        assert proof.core_utc == NOW
        self.signer.public_key().verify(
            base64.b64decode(proof.signature_b64, validate=True),
            proof.signing_payload(),
        )


def make_case() -> Case:
    events: list[str] = []
    signer = Ed25519PrivateKey.from_private_bytes(bytes(range(32)))
    endpoint = Endpoint(
        hashlib.sha256(signer.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).hexdigest()
    )
    authority = Authority(events)
    sequences = Sequences(events)
    clock = Clock(events)
    issuer = CoreTimeProofIssuer(
        authority=authority,
        sequences=sequences,
        signer=signer,
        endpoint=endpoint,
        clock=clock,
    )
    return Case(issuer, authority, sequences, clock, endpoint, signer, events)


@pytest.mark.asyncio
async def test_unhealthy_after_reservation_propagates_original_denial() -> None:
    case = make_case()
    denial = PermissionError("clock_no_longer_synchronized")

    def invalidate() -> None:
        case.authority.denial = denial

    case.sequences.on_reserve = invalidate
    with pytest.raises(PermissionError, match="^clock_no_longer_synchronized$") as raised:
        await case.issue()
    assert raised.value is denial
    case.assert_rejected_after_reservation()


@pytest.mark.asyncio
async def test_changed_generation_is_rejected_after_reservation() -> None:
    case = make_case()

    def invalidate() -> None:
        case.authority.health = Health(8)

    case.sequences.on_reserve = invalidate
    with pytest.raises(PermissionError, match="^secure_time_authority_generation_changed$"):
        await case.issue()
    case.assert_rejected_after_reservation()


@pytest.mark.asyncio
async def test_mutable_first_health_cannot_replace_captured_generation() -> None:
    case = make_case()
    first_health = case.authority.health

    def invalidate() -> None:
        first_health.generation = 8

    case.sequences.on_reserve = invalidate
    with pytest.raises(PermissionError, match="^secure_time_authority_generation_changed$"):
        await case.issue()
    assert case.authority.health is first_health
    case.assert_rejected_after_reservation()


class IntSubclass(int):
    pass


@pytest.mark.asyncio
@pytest.mark.parametrize("generation", [True, False, 0, -1, 7.0, "7", None, IntSubclass(7)])
async def test_malformed_second_generation_is_rejected(generation: object) -> None:
    case = make_case()

    def invalidate() -> None:
        # Deliberately violate the port at runtime to exercise defensive validation.
        case.authority.health = Health(cast(int, generation))

    case.sequences.on_reserve = invalidate
    with pytest.raises(ValueError, match="^secure_time_authority_generation_invalid$"):
        await case.issue()
    case.assert_rejected_after_reservation()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("generation", 2),
        ("client_certificate_sha256", "d" * 64),
        ("server_key_id", "ed25519:time-proof:v2"),
        ("server_public_key_sha256", "e" * 64),
    ],
)
async def test_endpoint_drift_during_second_health_await_is_rejected(
    field: str, value: object
) -> None:
    case = make_case()

    def invalidate() -> None:
        setattr(case.endpoint, field, value)

    case.authority.on_second = invalidate
    with pytest.raises(PermissionError, match="^secure_time_endpoint_changed$"):
        await case.issue()
    case.assert_rejected_after_reservation()


@pytest.mark.asyncio
async def test_second_health_check_cancellation_propagates_unchanged() -> None:
    case = make_case()
    cancellation = asyncio.CancelledError("second health observation cancelled")

    def cancel() -> None:
        case.authority.denial = cancellation

    case.authority.on_second = cancel
    with pytest.raises(asyncio.CancelledError) as raised:
        await case.issue()
    assert raised.value is cancellation
    case.assert_rejected_after_reservation()


@pytest.mark.asyncio
async def test_healthy_repeated_proofs_have_valid_signatures_and_unique_sequences() -> None:
    case = make_case()
    for sequence, nonce in enumerate((b"a" * 32, b"b" * 32), start=1):
        proof = await case.issue(nonce)
        case.verify(proof, nonce=nonce, sequence=sequence)
    assert case.sequences.keys == [RESERVATION, RESERVATION]
    assert case.authority.observations == 4
    assert case.clock.calls == 2
    assert case.events == ["health", "reserve", "health", "clock"] * 2


@pytest.mark.asyncio
async def test_initially_unhealthy_is_rejected_before_reservation() -> None:
    case = make_case()
    denial = PermissionError("clock_initially_unsynchronized")
    case.authority.denial = denial
    with pytest.raises(PermissionError, match="^clock_initially_unsynchronized$") as raised:
        await case.issue()
    assert raised.value is denial
    assert case.sequences.keys == []
    assert case.authority.observations == 1
    assert case.clock.calls == 0
    assert case.events == ["health"]


@pytest.mark.asyncio
async def test_failed_revalidation_leaves_gap_without_reusing_sequence() -> None:
    case = make_case()

    def invalidate() -> None:
        case.authority.denial = PermissionError("clock_no_longer_synchronized")

    case.sequences.on_reserve = invalidate
    with pytest.raises(PermissionError, match="^clock_no_longer_synchronized$"):
        await case.issue()
    case.assert_rejected_after_reservation()
    case.sequences.on_reserve = None
    case.authority.denial = None
    proof = await case.issue(b"r" * 32)
    case.verify(proof, nonce=b"r" * 32, sequence=2)
    assert case.sequences.keys == [RESERVATION, RESERVATION]
    assert case.authority.observations == 4
    assert case.clock.calls == 1
    assert case.events == [
        "health",
        "reserve",
        "health",
        "health",
        "reserve",
        "health",
        "clock",
    ]
