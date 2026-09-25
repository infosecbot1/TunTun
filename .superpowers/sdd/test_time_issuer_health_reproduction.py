from __future__ import annotations

import asyncio
import base64
import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from tuntun_core.adapters.reachy.time_issuer import CoreTimeProofIssuer

NOW = datetime(2026, 9, 23, 0, 0, tzinfo=UTC)
CLIENT = "c" * 64


@dataclass(frozen=True)
class Health:
    generation: int


class Authority:
    def __init__(self) -> None:
        self.generation = 1
        self.healthy = True
        self.observations = 0

    async def require_synchronized_no_step(self) -> Health:
        self.observations += 1
        if not self.healthy:
            raise PermissionError("clock_no_longer_synchronized")
        return Health(self.generation)


class Sequences:
    def __init__(self, authority: Authority, fault: str | None) -> None:
        self.authority = authority
        self.fault = fault
        self.reservations = 0

    async def reserve_next(self, *args: object) -> int:
        self.reservations += 1
        if self.fault == "unhealthy":
            self.authority.healthy = False
        elif self.fault == "generation_changed":
            self.authority.generation += 1
        await asyncio.sleep(0)
        return self.reservations


class Clock:
    def now(self) -> datetime:
        return NOW


@dataclass(frozen=True)
class Endpoint:
    server_public_key_sha256: str
    generation: int = 1
    client_certificate_sha256: str = CLIENT
    server_key_id: str = "ed25519:time-proof:v1"


def make_issuer(fault: str | None) -> tuple[CoreTimeProofIssuer, Authority, Sequences, Ed25519PrivateKey]:
    signer = Ed25519PrivateKey.from_private_bytes(bytes(range(32)))
    authority = Authority()
    sequences = Sequences(authority, fault)
    endpoint = Endpoint(hashlib.sha256(signer.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).hexdigest())
    issuer = CoreTimeProofIssuer(authority=authority, sequences=sequences, signer=signer, endpoint=endpoint, clock=Clock())
    return issuer, authority, sequences, signer


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["unhealthy", "generation_changed"])
async def test_no_proof_after_time_authority_changes_during_sequence_await(fault: str) -> None:
    issuer, authority, sequences, _ = make_issuer(fault)
    with pytest.raises(PermissionError):
        await issuer.issue(b"n" * 32, client_certificate_sha256=CLIENT)
    assert sequences.reservations == 1
    assert authority.observations >= 2


@pytest.mark.asyncio
async def test_already_unhealthy_authority_is_rejected_before_reservation() -> None:
    issuer, authority, sequences, _ = make_issuer(None)
    authority.healthy = False
    with pytest.raises(PermissionError, match="clock_no_longer_synchronized"):
        await issuer.issue(b"n" * 32, client_certificate_sha256=CLIENT)
    assert sequences.reservations == 0


@pytest.mark.asyncio
async def test_unchanged_healthy_authority_issues_valid_signed_proof() -> None:
    issuer, authority, sequences, signer = make_issuer(None)
    proof = await issuer.issue(b"n" * 32, client_certificate_sha256=CLIENT)
    assert proof.time_sequence == sequences.reservations == 1
    assert proof.authority_health_generation == authority.generation == 1
    assert proof.core_utc == NOW
    signer.public_key().verify(base64.b64decode(proof.signature_b64, validate=True), proof.signing_payload())
