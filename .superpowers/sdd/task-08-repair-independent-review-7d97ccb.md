# Task 08 Repair Independent Review: 7d97ccb

Target: `7d97ccb27abdd4b221ba4d5ef9505e4bafc3b51c`
Base / prior rejected review commit: `0379aae8e1198a6b96c6ac6992165ba9d0066ceb`
Branch: `feat/phase1-reachy-production-commissioning`
Review date: 2026-09-07

Verdict: APPROVED

## Scope reviewed

- Authoritative Phase 1 Reachy execution plan and anchor/spec excerpts for Task 08 commissioning, WSS/TLS, runtime compatibility, and Task 11 firewall/deployment gates.
- `docs/operations/reachy-commissioning.md` for the production ceremony requirements: actual non-root SSH principal, exact target runtime evidence, key-only pinned-host access, physical one-time code, numeric same-L2 endpoint, Mac-owned CA/server leaf, Reachy-generated client TLS/signing keys, independent X25519/HKDF HMAC derivation, current Core activation, secure time, and firewall/recommissioning constraints.
- Prior rejected review `.superpowers/sdd/task-08-followup-independent-review-c3f7d398.md`.
- Complete repair diff `0379aae..7d97ccb` and the built edge artifacts.

## Findings

### P0

None.

### P1

None.

### P2

None.

## Evidence

### Prior P1: Core/private issuer code in the edge package

Resolved.

- The production edge bootstrap no longer imports or constructs synthetic Core issuer or synthetic Reachy generator classes. `build_production_commissioning()` now returns only the port type annotation and fail-closes with `ReachyLocalCeremonyError("unsafe Reachy local ceremony")` before any filesystem/Core/private-material wiring: `apps/edge/src/tuntun_edge/bootstrap/commissioning.py:48` and `apps/edge/src/tuntun_edge/bootstrap/commissioning.py:75`.
- The old edge-package Core private DTO/issuer surface is absent from production package sources: `rg "SyntheticCoreCommissioningIssuer|PreparedCoreMaterialV1|server_private_key_handle|SyntheticCoreIssuerLifecycleV1" apps/edge/src packages/contracts/src` returned no matches.
- The old synthetic Core machinery was moved to `tests/fixtures/reachy_synthetic_core_issuer.py`, and the strengthened tests keep using it only from test fixtures.
- The edge commissioning model now exposes `CorePublicCommissioningMaterialV1`, whose fields include only public Core endpoint/trust/agreement metadata and no `server_private_key_handle`: `apps/edge/src/tuntun_edge/transport/commissioning.py:702`.
- Reachy-side private material generation remains on Reachy: client TLS key, device signing key, X25519 agreement key, and frame HMAC root are generated/derived locally and persisted only through the owner-only key store: `apps/edge/src/tuntun_edge/transport/commissioning.py:926` through `apps/edge/src/tuntun_edge/transport/commissioning.py:1003`.
- Issued client material validation rejects embedded `PRIVATE` or `SYMMETRIC` material and requires certificate-only PEM framing: `apps/edge/src/tuntun_edge/transport/commissioning.py:756`.

### Prior P1: second edge console script

Resolved.

- `apps/edge/pyproject.toml` registers only `tuntun-edge = "tuntun_edge.cli.main:main"` under `[project.scripts]`.
- The former separate `tuntun-reachy-local-ceremony-probe` console script is gone.
- The fail-closed probe is reachable only through the sole dispatcher as `tuntun-edge reachy local-ceremony-probe collect --schema tuntun.reachy-local-ceremony.v1`, returning `70` for the accepted probe shape and `65` for unexpected extra/path-bearing args: `apps/edge/src/tuntun_edge/cli/main.py:44` through `apps/edge/src/tuntun_edge/cli/main.py:54`.
- The built wheel's `entry_points.txt` contains exactly:

```text
[console_scripts]
tuntun-edge = tuntun_edge.cli.main:main
```

### Package/installable artifact boundary

Resolved for the previously rejected unsafe surface.

- Manual build-smoke produced:

```text
/private/tmp/reachy-edge-review.RoSwIX/tuntun_edge-0.1.0.dev0-py3-none-any.whl
/private/tmp/reachy-edge-review.RoSwIX/tuntun_edge-0.1.0.dev0.tar.gz
```

- Manual wheel/sdist inspection confirmed:

```text
wheel-tag-py3-none-any True
console-scripts {'tuntun-edge': 'tuntun_edge.cli.main:main'}
forbidden-hits []
wheel-test-fixtures []
sdist-test-fixture-count 0
```

- The new artifact guard scans both edge wheel and edge sdist text members, installs/extracts the wheel, verifies production imports resolve from that installed artifact, denies forbidden Core/private issuer symbols by `hasattr`, and denies direct `from tuntun_edge.transport(.commissioning) import <forbidden>` imports: `tests/security/test_reachy_local_ceremony.py:398` through `tests/security/test_reachy_local_ceremony.py:460`.

### Security/privacy and edge cases

- No literal private keys, household secrets, symmetric HMAC roots, or Mac private material were found in the built artifact.
- The HMAC root is not accepted from Core as serialized material; `ReachyPrivateMaterialGenerator.generate()` derives it with X25519 exchange plus HKDF over ceremony-bound context: `apps/edge/src/tuntun_edge/transport/commissioning.py:941` through `apps/edge/src/tuntun_edge/transport/commissioning.py:958`.
- Client certificate installation rechecks the persisted generated private key/CSR/signing/HMAC material before storing the issued certificate, and rejects key mismatch: `apps/edge/src/tuntun_edge/transport/commissioning.py:1020` through `apps/edge/src/tuntun_edge/transport/commissioning.py:1115`.
- Cleanup journal paths remain in place for generated Reachy artifacts before private material writes and for reconciliation/discard paths.
- `SyntheticReachyPrivateMaterialGenerator` and `_SyntheticLocalPhysicalProofIssuer` are still present inside `tuntun_edge.transport.commissioning` for tests, but they are hidden from `tuntun_edge.transport` package exports and are not wired by production bootstrap. Because they do not mint Core CA/server private material and the production composition remains fail-closed, I do not consider their continued non-exported presence an actionable blocker for this specific repair.

## Verification

Completed:

```text
PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src ../phase1-production-passkeys/.venv/bin/python -m pytest -q tests/security/test_reachy_local_ceremony.py::test_edge_distributions_ship_no_core_private_issuer_surface tests/security/test_reachy_local_ceremony.py::test_edge_wheel_registers_only_the_tuntun_edge_dispatcher tests/security/test_reachy_local_ceremony.py::test_local_ceremony_probe_is_reached_only_through_edge_dispatcher
3 passed, 1 warning in 101.59s (0:01:41)
```

```text
PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src ../phase1-production-passkeys/.venv/bin/python -m pytest -q tests/security/test_reachy_local_ceremony.py tests/security/test_reachy_ceremony_hardening.py tests/security/test_reachy_endpoint_commissioning.py tests/hardware/test_reachy_hardware_capabilities.py tests/unit/edge/test_reachy_capabilities.py tests/security/test_reachy_secure_time.py tests/integration/cli/test_reachy_commands.py tests/unit/edge/test_edge_cli_commissioning.py
431 passed, 1 skipped, 2 warnings in 592.51s (0:09:52)
```

```text
PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src ../phase1-production-passkeys/.venv/bin/python -m ruff check apps/edge/src/tuntun_edge/bootstrap/commissioning.py apps/edge/src/tuntun_edge/cli/main.py apps/edge/src/tuntun_edge/cli/reachy_local_ceremony_probe.py apps/edge/src/tuntun_edge/transport/commissioning.py apps/edge/src/tuntun_edge/transport/__init__.py tests/fixtures/reachy_commissioning_bootstrap.py tests/fixtures/reachy_synthetic_core_issuer.py tests/security/test_reachy_ceremony_hardening.py tests/security/test_reachy_endpoint_commissioning.py tests/security/test_reachy_local_ceremony.py tests/unit/edge/test_edge_cli_commissioning.py
All checks passed!
```

```text
PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src ../phase1-production-passkeys/.venv/bin/python -m ruff format --check apps/edge/src/tuntun_edge/bootstrap/commissioning.py apps/edge/src/tuntun_edge/cli/main.py apps/edge/src/tuntun_edge/cli/reachy_local_ceremony_probe.py apps/edge/src/tuntun_edge/transport/commissioning.py apps/edge/src/tuntun_edge/transport/__init__.py tests/fixtures/reachy_commissioning_bootstrap.py tests/fixtures/reachy_synthetic_core_issuer.py tests/security/test_reachy_ceremony_hardening.py tests/security/test_reachy_endpoint_commissioning.py tests/security/test_reachy_local_ceremony.py tests/unit/edge/test_edge_cli_commissioning.py
11 files already formatted
```

```text
PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src ../phase1-production-passkeys/.venv/bin/python -m mypy --strict apps/edge/src/tuntun_edge/bootstrap/commissioning.py apps/edge/src/tuntun_edge/cli/main.py apps/edge/src/tuntun_edge/cli/reachy_local_ceremony_probe.py apps/edge/src/tuntun_edge/transport/commissioning.py apps/edge/src/tuntun_edge/transport/__init__.py
Success: no issues found in 5 source files
```

```text
UV_CACHE_DIR=/private/tmp/reachy-review-uv-cache /opt/homebrew/bin/uv build --package tuntun-edge --out-dir /private/tmp/reachy-edge-review.RoSwIX
exit 0
```

```text
git diff --check 0379aae..HEAD
passed
```

Broad relevant suite result:

```text
PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src ../phase1-production-passkeys/.venv/bin/python -m pytest -q tests/contract/reachy tests/integration/reachy tests/security/test_reachy_pairing.py tests/security/test_reachy_replay.py tests/security/test_reachy_tls.py
5 failed, 440 passed, 2 warnings in 423.51s (0:07:03)
```

The 5 failures are not attributed to this repair. They are test-harness failures that occur while constructing test-only Ed25519 fake classes before product code is exercised, because the installed `cryptography` ABC now requires `__deepcopy__`:

- `tests/contract/reachy/test_control_protocol.py::test_sign_envelope_reconstructs_trusted_private_key_before_signing`
- `tests/contract/reachy/test_control_protocol.py::test_sign_envelope_rejects_malformed_private_key_raw_export`
- `tests/contract/reachy/test_control_protocol.py::test_verify_reconstructs_trusted_public_key_before_verifying`
- `tests/contract/reachy/test_control_protocol.py::test_verify_rejects_malformed_public_key_raw_export`
- `tests/contract/reachy/test_foundation_reachy_port.py::test_core_session_snapshots_outbound_signer_from_raw_private_bytes_at_construction`

Evidence for non-attribution: `git diff --name-only 0379aae..HEAD -- packages/contracts/src/tuntun_contracts/reachy_control.py apps/core/src/tuntun_core/adapters/reachy/session.py tests/contract/reachy/test_control_protocol.py tests/contract/reachy/test_foundation_reachy_port.py` returned no files, and the tracebacks fail at fake-class instantiation with `TypeError: Can't instantiate abstract class ... without an implementation for abstract method '__deepcopy__'`.

Warnings observed:

- `LangChainPendingDeprecationWarning` from `langgraph.checkpoint.serde.jsonplus`.
- `DeprecationWarning: 'audioop' is deprecated and slated for removal in Python 3.13` from `apps/edge/src/tuntun_edge/audio/converter.py:4`.

## Residual deployment readiness constraints

Approval of this repair is not physical-production readiness. The production commissioning composition still intentionally fails closed until the real Mac/Core-owned issuer and live Reachy hardware collectors exist and are accepted. Before a physical commissioning claim, the project still needs delivered-hardware evidence for the exact non-root SSH principal/interpreter/runtime inventory, physical one-time code, same-L2 numeric endpoint/peer-MAC, owner-only persistence, current Core activation, secure-time gate, Task 11 firewall/neighbor binding, and recommission/revocation behavior after endpoint or credential drift.
