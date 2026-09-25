# Task 1 brief — Core time issuer health revalidation

This single-task brief reproduces the complete adopted task and constraints below.

## Root execution handoff amendment

On dispatch, the named implementer becomes sole writer of the two source/test files and sole owner of ALL Python/test/static runtime until explicit all-terminal handback. Root is source-only during that interval. References below to root executing Steps 1–5 mean the delegated implementer; Step 6 independent review and root fresh final verification remain root responsibilities. Do not commit. No Git writes or installation. Use apply_patch for edits and report.

Run the focused 19-case RED and GREEN; then one combined covering gate with the new module, all six explicit WSS nodes, the FULL 47-case tests/security/test_reachy_secure_time.py, and the three explicit Core time contract nodes. Expected combined unique count: 75. Do not run the complete WSS module because it includes real listeners.

Write full report to .superpowers/sdd/time-issuer-health-task-1-report.md: exact commands, terminal IDs/exit codes, RED failure reasons, GREEN/static results, files/hashes, self-review and concerns. Poll any actual live handle to terminal; never restart a quiet job. Return all source/runtime ownership explicitly with no live handles. Preserve inherited warnings; no suppressions/configuration weakening.

**Goal:** Prevent Core time proofs from using clock health invalidated during asynchronous sequence reservation.

**Architecture:** Keep the existing issuer and ports. After reservation and its existing endpoint check, observe authority health again, check the endpoint again, and require an exact positive integer generation equal to the original captured integer before sampling UTC or signing.

**Tech Stack:** Existing Python 3.12 `.venv`, pytest/pytest-asyncio, cryptography Ed25519, Ruff and strict mypy.

## Global Constraints

Adopted specification: `docs/superpowers/specs/2026-09-23-core-time-issuer-health-revalidation-design.md`.

Only existing .venv and private synthetic tests are authorized. No Git write,
install/download/dependency resolution, network/listener/SSH, native/installed clock
execution, installed DB/credentials/Keychain, provider/Reachy/VPN action. Root owns
all runtime until explicit handoff. Edits via apply_patch; preserve other user work.

These constraints override skill defaults concerning commits, installations and execution delegation. This document is plan-only; its author runs no Python, tests, statics or runtime. Root performs execution and records raw terminal identities. Do not commit. Independent review is read-only and follows root's coordination authority.

Modify only `apps/core/src/tuntun_core/adapters/reachy/time_issuer.py`; create only
`tests/unit/reachy/test_core_time_issuer_health.py`. Keep existing integration tests
and shared DTO extraction untouched. Current tests for endpoint changes across
authority/reservation awaits and exact datetime types remain covering regressions.

No new clock-health threshold, native adapter, installed clock observation,
certificate validity/backdating selection, schema or public constructor change.
This repairs the observed async seam; it does not claim an implemented native
synchronized-clock authority or complete temporal admission proof.

Full commissioning and Phase1 remain incomplete. Preserve inherited warnings unsuppressed; no noqa, type-ignore additions or configuration relaxations.

---

### Task 1: Revalidate clock authority across sequence reservation

**Files:**

- Create: `tests/unit/reachy/test_core_time_issuer_health.py` — typed synthetic ports exercising the real issuer and real Ed25519 signatures.
- Modify: `apps/core/src/tuntun_core/adapters/reachy/time_issuer.py` — insert a second observation in `CoreTimeProofIssuer.issue`, immediately after the endpoint recheck following reservation.
- Cover without editing: explicit existing issuer/time-bootstrap, Edge secure-time security and Core time contract tests listed below.

**Interfaces:**

- Consumes `CoreTimeAuthority.require_synchronized_no_step() -> AuthorityHealth`, whose `generation` is checked at runtime; `CoreTimeSequenceStore.reserve_next(endpoint_generation: int, authority_health_generation: int, client_certificate_sha256: str, signing_key_id: str) -> int`; unchanged endpoint, clock and Ed25519 signer ports.
- Produces unchanged `CoreTimeProofIssuer.issue(nonce: bytes, *, client_certificate_sha256: str) -> CoreTimeProofV1`. New mismatch denial is `PermissionError("secure_time_authority_generation_changed")`; malformed second generations retain `ValueError("secure_time_authority_generation_invalid")`. Authority exceptions, including cancellation, propagate unchanged.
- Reservation always uses the original captured integer. Failed post-reservation checks consume that reservation; there is no retry, rollback or reuse.

- [ ] **Step 1: Root records the source identity and creates the complete regression file using apply_patch.**

Run all commands from this exact worktree:

```bash
cd /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition
shasum -a 256 apps/core/src/tuntun_core/adapters/reachy/time_issuer.py
git diff -- apps/core/src/tuntun_core/adapters/reachy/time_issuer.py
```

Expected preimage SHA-256: `3fb1538f29ecbda1e2c93961da8a3bfb89561287d9a4e68f52704c0f7ef8d4f9`; source diff empty. If different, inspect the change before applying this plan; never overwrite it. Root has already recorded the real synthetic RED twice: two failures/two controls and then two failures/six passing tests including the four existing issuer regressions.

Create `tests/unit/reachy/test_core_time_issuer_health.py` with exactly this complete content:

```python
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
        hashlib.sha256(
            signer.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        ).hexdigest()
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
```

Each fault happens within a synthetic async port after `await asyncio.sleep(0)`. This provides a deterministic scheduling boundary without wall-clock delays or concurrent mutation races. Runtime-malformed generations are represented through an explicit cast at the test boundary, not a production API change. All failure cases stop before UTC sampling; healthy proofs use real signature verification.

- [ ] **Step 2: Root runs the new regression file RED before production edits.**

```bash
.venv/bin/python -m pytest -q tests/unit/reachy/test_core_time_issuer_health.py
```

Expected before repair: 18 failures, 1 pass. The initially unhealthy control passes. Fault tests fail because no expected rejection/cancellation occurs; the healthy test fails because it observes only two health calls rather than four. Verify these are behavioral failures, not collection/import/configuration failures; record actual output and command identity. The two previously reproduced denial cases must remain independently demonstrable.

- [ ] **Step 3: Apply the minimal production insertion.**

Using apply_patch, replace exactly this adjacent pair after sequence validation:

```python
        self._require_unchanged_endpoint()
        core_utc = self._normalize_utc(self._clock.now())
```

with:

```python
        self._require_unchanged_endpoint()
        current_health = await self._authority.require_synchronized_no_step()
        self._require_unchanged_endpoint()
        current_authority_generation = self._positive_int(
            getattr(current_health, "generation", None),
            "secure_time_authority_generation_invalid",
        )
        if current_authority_generation != authority_generation:
            raise PermissionError("secure_time_authority_generation_changed")
        core_utc = self._normalize_utc(self._clock.now())
```

Leave every other source line unchanged. In particular, do not compare against `health.generation` after the await: that object may be mutable. Do not catch authority exceptions, sample the clock early, change reservation keys, reuse a sequence, retry issuance or introduce new constructor dependencies.

- [ ] **Step 4: Root runs focused GREEN and the audited non-network covering tests.**

```bash
.venv/bin/python -m pytest -q tests/unit/reachy/test_core_time_issuer_health.py
.venv/bin/python -m pytest -q \
  tests/integration/reachy/test_wss_lifecycle.py::test_time_issuer_signs_current_endpoint_cert_bound_nonce_once_per_sequence \
  tests/integration/reachy/test_wss_lifecycle.py::test_time_issuer_rejects_endpoint_mutation_across_authority_await \
  tests/integration/reachy/test_wss_lifecycle.py::test_time_issuer_rejects_endpoint_mutation_across_sequence_await \
  tests/integration/reachy/test_wss_lifecycle.py::test_time_issuer_requires_exact_aware_datetime \
  tests/integration/reachy/test_wss_lifecycle.py::test_server_time_bootstrap_one_proof_then_close_without_dispatch \
  tests/integration/reachy/test_wss_lifecycle.py::test_server_time_bootstrap_success_close_is_bounded
.venv/bin/python -m pytest -q \
  tests/security/test_reachy_secure_time.py::test_lost_clock_bootstraps_signed_core_time_before_strict_mtls \
  tests/security/test_reachy_secure_time.py::test_time_rollback_forward_or_binding_failure_never_reaches_app_mtls \
  tests/security/test_reachy_secure_time.py::test_cancellation_preserves_cancelled_error_and_never_marks_ready \
  tests/contract/test_v1_types_and_ports.py::test_core_time_contracts_require_canonical_nonce_and_signature_bytes \
  tests/contract/test_v1_types_and_ports.py::test_core_time_proof_signing_payload_is_the_canonical_unsigned_mapping \
  tests/contract/test_v1_types_and_ports.py::test_core_time_proof_requires_utc_offset_zero_and_publishes_runtime_metadata
```

Expected: 19 passed, then 6 passed, then 24 passed, with inherited warnings left visible. These are expected counts from source enumeration; root must record actual output rather than claim execution from this document.

Source audit supporting the selection:

- Existing issuer nodes at lifecycle lines 1899–2076 use in-memory endpoint/authority/sequence/clock objects and cryptography signing only. The two time-bootstrap nodes at 2080–2214 call `ReachyWssServer.accept` on `ServerSocket`/`HangingCloseServerSocket` fakes with an injected certificate verifier and session factory; they do not call `start` or bind sockets.
- Do not run the complete `test_wss_lifecycle.py`: its `test_websockets_dependency_pin_for_live_wss` and `test_reachy_client_run_retries_live_websockets_invalid_message_eof_without_tls_signal` call real `ws_server.serve` and `ws_client.connect`, violating the standing listener hold.
- Selected security tests use `SecureTimeCase` and its fake system clock, monotonic clock, bootstrap channel, route/neighbor verifier, leaf verifier, strict TLS probe and firewall. Persistent secure-time state is private `tmp_path` data, not installed storage. The failure node contains 19 parameter cases; the other two contribute one each. No native clock, network or hardware operation is invoked by those test bodies.
- Selected contract nodes construct and validate DTOs and canonical payloads entirely in memory. `tests/security/conftest.py`, `tests/contract/conftest.py`, root conftest and the identity-support plugin have no autouse fixtures; these selected nodes request no installed-service fixture. Wider test files are not implicitly authorized by this selection.

- [ ] **Step 5: Root checks scoped style, format and strict types without weakening configuration.**

```bash
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/reachy/time_issuer.py tests/unit/reachy/test_core_time_issuer_health.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/reachy/time_issuer.py tests/unit/reachy/test_core_time_issuer_health.py
env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --strict --follow-imports=silent apps/core/src/tuntun_core/adapters/reachy/time_issuer.py tests/unit/reachy/test_core_time_issuer_health.py
```

Expected: Ruff all checks passed; both files already formatted; mypy success for both source files. Root fixes any scoped issue with apply_patch (format-only mechanical adjustment is allowed) and repeats affected checks. Preserve inherited failures outside scope as evidence; do not install packages, suppress diagnostics or relax config to obtain green.

- [ ] **Step 6: Obtain independent review, then root performs fresh final verification.**

Reviewer checks the exact production diff and complete new file against every adopted requirement: original integer capture, second await, endpoint recheck immediately afterward, exact-positive-integer validation, mismatch error, denial/cancellation identity, no early clock/signing, no sequence reuse, real signatures, unchanged existing guards and no out-of-scope edits. Root owns runtime; the reviewer does not run tests or mutate files.

After resolving review findings, root reruns Step 4 and Step 5 once against the final source, recording command identifiers, actual counts/warnings and SHA-256 identities:

```bash
shasum -a 256 apps/core/src/tuntun_core/adapters/reachy/time_issuer.py tests/unit/reachy/test_core_time_issuer_health.py
git diff --check -- apps/core/src/tuntun_core/adapters/reachy/time_issuer.py tests/unit/reachy/test_core_time_issuer_health.py
git diff -- apps/core/src/tuntun_core/adapters/reachy/time_issuer.py
git status --short -- apps/core/src/tuntun_core/adapters/reachy/time_issuer.py tests/unit/reachy/test_core_time_issuer_health.py
```

Expected: whitespace check succeeds; production diff contains only the inserted observation/check; the new regression file is present. Preserve unrelated existing work. No Git write follows. Report the repaired seam and verification evidence while retaining the explicit limits: synthetic verification does not commission native authority, installed time, Reachy transport or Phase1.

## Plan self-review

Root scope amendment: additionally run the complete existing
`tests/security/test_reachy_secure_time.py` in final covering verification; root
source-audited and actually baselined all47cases (86034/7ad0ad:47passed,2inherited
warnings). This exact module is authorized synthetic/temp-file coverage, not a
wider test-suite authorization. The6WSS nodes and3contract nodes remain unchanged.
Root baseline source strict mypy cbbadf passed with the scoped import setting above;
retain inherited unused-macOS-config note rather than altering dependencies/config.

The single task covers each adopted case: unhealthy after reservation; new health object with changed generation; mutation of the first returned object; malformed second generation including bool and int subclass; each endpoint field drifting during the second await; second-check cancellation identity; repeated healthy proof verification; initial denial; and failed-reservation gap recovery. Existing issuer guards and exact datetime behavior remain exercised by the explicit integration nodes. Full test code and exact production insertion are included. No production edit or runtime execution is performed during plan authoring.

