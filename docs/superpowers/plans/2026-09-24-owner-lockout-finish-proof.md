# Owner Lockout Finish-Intent Proof Staging Plan

> **For agentic workers:** Use executing-plans with ROOT as sole Python/runtime owner; parallel reviewers are source-only.

**Goal:** Implement the pure internal signature verifier needed by the approved owner-lockout writer, without exposing or claiming the connected recovery transaction.

**Architecture:** Extract only the independently reviewed finish-proof seam from the unaccepted larger transaction draft (section "Exact internal finish proof implementation"). Its trusted caller supplies an authenticated immutable run commitment and frozen recovery public key; its result is signed intent, never factor, session, replacement or cleanup authority. The larger schema/consumer/writer boundary remains unaccepted until its own complete review and connected qualification.

**Tech Stack:** Existing Python, cryptography P-256, bounded canonical JSON and pytest.

## Global Constraints

- Cwd: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition
- ROOT alone edits/imports/runs Python; use existing .venv, no installs, Git writes or new worktree.
- No SQL, native authentication/clock, installed state, credentials, listener, network, browser, device, VPN or provider actions.
- Two new files only: apps/core/src/tuntun_core/services/auth/owner_lockout_proof.py and tests/unit/auth/test_owner_lockout_proof.py. Do not edit source composition, migration, DPoP, or the larger draft.
- Preserve the approved internal domain, exact six-field canonical payload, immutable scope, raw64 P-256 signature and symmetric120-second integer timestamp skew.
- Public transport, run authentication, actual factors, deadlines, transaction/CAS/replay, retirement, normal login, DPoP qualification and family guards remain separate required work. Repeated identical proof acceptance is not repeated permission for effects.
- The UTC clock is caller-supplied; tests use fixed synthetic time and keys.
- Use bounded ROOT subprocess180seconds with disk512MiB guard, PYTHONDONTWRITEBYTECODE=1, -B, -p no:cacheprovider, unique /private/tmp basetemp, max2 processes. No manual cleanup.
- No complete-feature, Phase1, home-readiness or ETA claim from this component.

## Design and source preflight

The approved three-factor authority and connected implementation spec remain unchanged.
ROOT fully read authority, adopted design and all four design inputs. Main draft's852–1043 pure proof section fully read; independent review confirmed it separates without SQL or public reachability.
This new plan, not the full unaccepted6334-line transaction draft, is the complete execution unit.
Already isolated branch feat/live-cloud-production-composition; preserve unrelated dirty files.
Existing shared DPoP pure key parser and canonicalizer are reused without modification.
Minor defensive refinements over the draft: validate on-curve key at scope construction;
map hostile bounded-JSON parse failures to PermissionError; validate integer range before freshness.
The new tests use real signatures, not mocked verification. No fixture requests any database.

## Task1: finite RED/GREEN and review

**Consumes:** canonical_mapping_bytes, parse_bounded_json_value, ContractParseError;
existing canonicalize_p256_jwk_json and _public_key_from_canonical_jwk.
**Produces:** OwnerLockoutProofScope, RecoveryRequestProof, finish_proof_payload,
OwnerLockoutFinishProofVerifier.require_finish exactly as complete source below.

- [x] Create only the following test file. Lazy import occurs inside test bodies so absent module is behavioral missing-feature FAIL, not collection error.
- [x] Run the full exact new test module RED; expected missing owner_lockout_proof module. Preserve output. Existing dependency/environment failures are not target RED.
- [x] Add complete production body below only after observed RED.
- [x] Run the exact new test module GREEN once, plus unchanged tests/security/test_loopback_dpop.py after ROOT source preflight. Any unexpected failure is diagnosed, not relaxed.
- [x] Ruff check and format both new files, strict mypy on the production module using existing dependency configuration. Formatting-only deltas verified and any behavioral edits requalified.
- [x] Independent source review of both files for spec compliance and quality; resolve material findings, rerun affected finite cases.
- [x] Record exact terminal evidence and hashes. No commit. Mark only this component complete, never connected lockout.

## Complete test file

```python
from __future__ import annotations

import base64
import importlib
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from tuntun_contracts.base import canonical_mapping_bytes

_DOMAIN = b"tuntun.owner-lockout.finish-proof.v1\x00"
_NOW = datetime(2026, 9, 24, tzinfo=UTC)


def _implementation():
    # Keep missing-module RED as a test failure, not a collection/setup error.
    return importlib.import_module("tuntun_core.services.auth.owner_lockout_proof")


def _public(key):
    numbers = key.public_key().public_numbers()

    def encoded(value):
        return base64.urlsafe_b64encode(value.to_bytes(32, "big")).rstrip(b"=").decode("ascii")

    return canonical_mapping_bytes(
        {"crv": "P-256", "kty": "EC", "x": encoded(numbers.x), "y": encoded(numbers.y)}
    )


def _signed(module, key, payload, domain=_DOMAIN):
    r, s = decode_dss_signature(key.sign(domain + payload, ec.ECDSA(hashes.SHA256())))
    return module.RecoveryRequestProof(payload, r.to_bytes(32, "big") + s.to_bytes(32, "big"))


def _case():
    module = _implementation()
    key = ec.derive_private_key(73, ec.SECP256R1())
    scope = module.OwnerLockoutProofScope(UUID(int=37), bytes(range(32)), _public(key))
    payload = module.finish_proof_payload(scope, int(_NOW.timestamp()))
    return module, key, scope, _signed(module, key, payload)


def test_exact_internal_finish_proof_is_idempotent_signed_intent():
    module, _, scope, proof = _case()
    before = (scope, proof)
    verifier = module.OwnerLockoutFinishProofVerifier()
    assert verifier.require_finish(scope, proof, now=_NOW) is None
    assert verifier.require_finish(scope, proof, now=_NOW) is None
    assert (scope, proof) == before


@pytest.mark.parametrize("changed", ["run", "commitment", "key", "signature"])
def test_finish_proof_cannot_cross_authenticated_scope(changed):
    module, _, scope, proof = _case()
    if changed == "run":
        scope = replace(scope, run_id=UUID(int=38))
    elif changed == "commitment":
        scope = replace(scope, immutable_finish_commitment=bytes(reversed(range(32))))
    elif changed == "key":
        scope = replace(scope, recovery_public_jwk=_public(ec.derive_private_key(74, ec.SECP256R1())))
    else:
        proof = replace(proof, signature=bytes(64))
    with pytest.raises(PermissionError):
        module.OwnerLockoutFinishProofVerifier().require_finish(scope, proof, now=_NOW)


@pytest.mark.parametrize("skew", [-121, -120, 120, 121])
def test_finish_proof_freshness_matches_existing_signed_intent_window(skew):
    module, key, scope, _ = _case()
    proof = _signed(module, key, module.finish_proof_payload(scope, int(_NOW.timestamp()) + skew))
    verifier = module.OwnerLockoutFinishProofVerifier()
    if abs(skew) > 120:
        with pytest.raises(PermissionError, match="proof_expired"):
            verifier.require_finish(scope, proof, now=_NOW)
    else:
        assert verifier.require_finish(scope, proof, now=_NOW) is None


@pytest.mark.parametrize(
    "changed",
    ["action", "version", "run", "commitment", "key", "extra", "space", "duplicate", "order"],
)
def test_even_validly_signed_payload_must_be_exact_canonical_finish_intent(changed):
    module, key, scope, proof = _case()
    body = json.loads(proof.payload)
    if changed == "action":
        body["action"] = "cancel"
    elif changed == "version":
        body["schema_version"] = "tuntun.owner-lockout.finish-proof.v2"
    elif changed == "run":
        body["run_id"] = str(UUID(int=38))
    elif changed == "commitment":
        body["finish_commitment_sha256"] = "f" * 64
    elif changed == "key":
        body["recovery_key_sha256"] = "f" * 64
    elif changed == "extra":
        body["approved"] = True
    payload = canonical_mapping_bytes(body)
    if changed == "space":
        payload += b" "
    elif changed == "duplicate":
        payload = b'{"action":"finish",' + payload[1:]
    elif changed == "order":
        payload = json.dumps(dict(reversed(list(body.items()))), separators=(",", ":")).encode()
    with pytest.raises(PermissionError):
        module.OwnerLockoutFinishProofVerifier().require_finish(
            scope, _signed(module, key, payload), now=_NOW
        )


@pytest.mark.parametrize("domain", [b"", b"tuntun.owner-lockout.cancel-proof.v1\x00"])
def test_signature_must_use_finish_domain(domain):
    module, key, scope, proof = _case()
    with pytest.raises(PermissionError, match="proof_signature_invalid"):
        module.OwnerLockoutFinishProofVerifier().require_finish(
            scope, _signed(module, key, proof.payload, domain), now=_NOW
        )


@pytest.mark.parametrize(
    "payload",
    [
        b"not-json",
        b"\xff",
        b"[]",
        b'{"issued_at":true}',
        b'{"issued_at":1.5}',
        b'{"issued_at":-1}',
        b'{"issued_at":253402300800}',
        b'{"issued_at":NaN}',
        b'{"nested":[[[]]]}',
    ],
)
def test_hostile_payloads_deny(payload):
    module, key, scope, _ = _case()
    with pytest.raises(PermissionError):
        module.OwnerLockoutFinishProofVerifier().require_finish(
            scope, _signed(module, key, payload), now=_NOW
        )


@pytest.mark.parametrize("value", [True, 1.0, "1", -1, 253402300800])
def test_payload_builder_requires_exact_bounded_integer_time(value):
    module, _, scope, _ = _case()
    with pytest.raises((TypeError, ValueError)):
        module.finish_proof_payload(scope, value)


@pytest.mark.parametrize("value", [0, 253402300799])
def test_payload_builder_accepts_time_range_endpoints(value):
    module, _, scope, _ = _case()
    assert json.loads(module.finish_proof_payload(scope, value))["issued_at"] == value


@pytest.mark.parametrize("value", [_NOW.replace(tzinfo=None), _NOW.astimezone(timezone(timedelta(hours=1)))])
def test_verifier_requires_utc_time(value):
    module, _, scope, proof = _case()
    with pytest.raises(ValueError, match="utc_time_required"):
        module.OwnerLockoutFinishProofVerifier().require_finish(scope, proof, now=value)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("run_id", UUID(int=0)),
        ("run_id", str(UUID(int=37))),
        ("immutable_finish_commitment", bytes(31)),
        ("immutable_finish_commitment", bytearray(32)),
        ("recovery_public_jwk", b"{}"),
    ],
)
def test_scope_rejects_invalid_internal_inputs(field, value):
    _, _, scope, _ = _case()
    with pytest.raises(ValueError):
        replace(scope, **{field: value})


@pytest.mark.parametrize("changed", ["space", "private", "off_curve"])
def test_scope_requires_canonical_public_on_curve_key(changed):
    _, _, scope, _ = _case()
    body = json.loads(scope.recovery_public_jwk)
    if changed == "private":
        body["d"] = "A" * 43
    elif changed == "off_curve":
        body["x"] = "A" * 43
        body["y"] = "A" * 43
    value = canonical_mapping_bytes(body)
    if changed == "space":
        value += b" "
    with pytest.raises(ValueError):
        replace(scope, recovery_public_jwk=value)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("payload", b""),
        ("payload", bytes(2049)),
        ("payload", bytearray(b"{}")),
        ("signature", bytes(63)),
        ("signature", bytearray(64)),
    ],
    ids=["payload-empty", "payload-too-large", "payload-mutable", "signature-short", "signature-mutable"],
)
def test_proof_envelope_requires_exact_bounded_bytes(field, value):
    _, _, _, proof = _case()
    with pytest.raises(ValueError):
        replace(proof, **{field: value})


@pytest.mark.parametrize("changed", ["scope", "proof"])
def test_verifier_does_not_accept_duck_typed_authority(changed):
    module, _, scope, proof = _case()
    with pytest.raises(TypeError, match="exact_proof_required"):
        module.OwnerLockoutFinishProofVerifier().require_finish(
            object() if changed == "scope" else scope,
            object() if changed == "proof" else proof,
            now=_NOW,
        )
```

## Complete production file (apply after RED)

```python
"""Internal finish-intent proof; never an owner session or recovery-factor grant."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from tuntun_contracts.base import (
    ContractParseError,
    canonical_mapping_bytes,
    parse_bounded_json_value,
)
from tuntun_core.services.auth.dpop import (
    _public_key_from_canonical_jwk,
    canonicalize_p256_jwk_json,
)

_DOMAIN = b"tuntun.owner-lockout.finish-proof.v1\x00"
_MAX_PROOF_SKEW_SECONDS = 120
_MAX_ISSUED_AT = 253402300799


@dataclass(frozen=True, slots=True)
class OwnerLockoutProofScope:
    """Trusted caller supplies the authenticated immutable run commitment."""

    run_id: UUID
    immutable_finish_commitment: bytes
    recovery_public_jwk: bytes

    def __post_init__(self) -> None:
        if type(self.run_id) is not UUID or self.run_id.int == 0:
            raise ValueError("owner_lockout_run_id_invalid")
        if (
            type(self.immutable_finish_commitment) is not bytes
            or len(self.immutable_finish_commitment) != 32
        ):
            raise ValueError("owner_lockout_finish_commitment_invalid")
        if canonicalize_p256_jwk_json(self.recovery_public_jwk) != self.recovery_public_jwk:
            raise ValueError("owner_lockout_proof_key_noncanonical")
        _public_key_from_canonical_jwk(self.recovery_public_jwk)


@dataclass(frozen=True, slots=True)
class RecoveryRequestProof:
    payload: bytes
    signature: bytes

    def __post_init__(self) -> None:
        if type(self.payload) is not bytes or not 1 <= len(self.payload) <= 2048:
            raise ValueError("owner_lockout_proof_payload_invalid")
        if type(self.signature) is not bytes or len(self.signature) != 64:
            raise ValueError("owner_lockout_proof_signature_invalid")


def finish_proof_payload(scope: OwnerLockoutProofScope, issued_at: int) -> bytes:
    if type(scope) is not OwnerLockoutProofScope or type(issued_at) is not int:
        raise TypeError("owner_lockout_exact_proof_scope_required")
    if not 0 <= issued_at <= _MAX_ISSUED_AT:
        raise ValueError("owner_lockout_proof_time_invalid")
    return canonical_mapping_bytes(
        {
            "schema_version": "tuntun.owner-lockout.finish-proof.v1",
            "action": "finish",
            "run_id": str(scope.run_id),
            "finish_commitment_sha256": scope.immutable_finish_commitment.hex(),
            "recovery_key_sha256": hashlib.sha256(scope.recovery_public_jwk).hexdigest(),
            "issued_at": issued_at,
        }
    )


class OwnerLockoutFinishProofVerifier:
    """Verify signed intent only; the final writer must independently authorize it."""

    def require_finish(
        self, scope: OwnerLockoutProofScope, proof: RecoveryRequestProof, *, now: datetime
    ) -> None:
        if type(scope) is not OwnerLockoutProofScope or type(proof) is not RecoveryRequestProof:
            raise TypeError("owner_lockout_exact_proof_required")
        if (
            type(now) is not datetime
            or now.tzinfo is None
            or now.utcoffset() != UTC.utcoffset(now)
        ):
            raise ValueError("owner_lockout_utc_time_required")
        try:
            body = parse_bounded_json_value(
                proof.payload,
                max_bytes=2048,
                max_depth=2,
                max_containers=2,
                max_structure_tokens=64,
            )
        except ContractParseError as error:
            raise PermissionError("owner_lockout_proof_invalid") from error
        if type(body) is not dict:
            raise PermissionError("owner_lockout_proof_invalid")
        issued_at = body.get("issued_at")
        if type(issued_at) is not int:
            raise PermissionError("owner_lockout_proof_invalid")
        if not 0 <= issued_at <= _MAX_ISSUED_AT:
            raise PermissionError("owner_lockout_proof_invalid")
        if abs(int(now.timestamp()) - issued_at) > _MAX_PROOF_SKEW_SECONDS:
            raise PermissionError("owner_lockout_proof_expired")
        if proof.payload != finish_proof_payload(scope, issued_at):
            raise PermissionError("owner_lockout_proof_scope_mismatch")
        key = _public_key_from_canonical_jwk(scope.recovery_public_jwk)
        r = int.from_bytes(proof.signature[:32], "big")
        s = int.from_bytes(proof.signature[32:], "big")
        try:
            key.verify(
                encode_dss_signature(r, s),
                _DOMAIN + proof.payload,
                ec.ECDSA(hashes.SHA256()),
            )
        except InvalidSignature as error:
            raise PermissionError("owner_lockout_proof_signature_invalid") from error
```

## Exact commands inside ROOT's existing bounded wrapper

```sh
.venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider --basetemp="$tuntun_task_tmp" tests/unit/auth/test_owner_lockout_proof.py
.venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider --basetemp="$tuntun_task_tmp" tests/unit/auth/test_owner_lockout_proof.py tests/security/test_loopback_dpop.py
.venv/bin/ruff check --no-cache apps/core/src/tuntun_core/services/auth/owner_lockout_proof.py tests/unit/auth/test_owner_lockout_proof.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/auth/owner_lockout_proof.py tests/unit/auth/test_owner_lockout_proof.py
```

ROOT self-review: no undefined new interfaces; two files and pure dependencies only;
full approved effectful recovery remains outside this staging unit; every production
validation family has finite positive/negative coverage, not a claim of full branch coverage. No new major decision.
