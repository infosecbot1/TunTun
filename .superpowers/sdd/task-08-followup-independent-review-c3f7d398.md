# Task 08 Follow-Up Independent Review: c3f7d398

Target: `c3f7d3981027a0dfe16097ea170e6394134b0adf`
Base: `1df79ee`
Branch: `feat/phase1-reachy-production-commissioning`

Verdict: REJECTED

## Findings

### P0

None.

### P1

1. Edge package still ships importable Core/private-material issuer code.

   The requested follow-up needs unsafe Reachy-side Core/CA/private issuer paths to be absent from the edge package, not merely unreachable through `build_production_commissioning()`. The built wheel still contains `tuntun_edge/transport/commissioning.py` with Core prepared-material DTOs and synthetic Core issuer state/private-server-key machinery: `PreparedCoreMaterialV1` includes `household_ca_sha256`, `server_private_key_handle`, and `core_hmac_agreement_public_key_b64` at `apps/edge/src/tuntun_edge/transport/commissioning.py:714`; `SyntheticCoreCommissioningIssuer` starts at `apps/edge/src/tuntun_edge/transport/commissioning.py:1638` and its `begin_generation()` generates an Ed25519 server private key, synthetic household-CA/server-leaf digests, a Core HMAC agreement public key, and writes the server private bytes through the supplied state store at `apps/edge/src/tuntun_edge/transport/commissioning.py:1665`.

   I built the wheel and verified the same symbols/strings in installed bytes:

   - `tuntun_edge/transport/commissioning.py:1638: class SyntheticCoreCommissioningIssuer`
   - `tuntun_edge/transport/commissioning.py:730: server_private_key_handle`
   - `tuntun_edge/transport/commissioning.py:836: "tuntun.synthetic-core-issuer-lifecycle.v1"`
   - `tuntun_edge/transport/commissioning.py:1665: server_private_key = Ed25519PrivateKey.generate()`
   - `tuntun_edge/transport/commissioning.py:1698: state_store.write(server_private_key_handle, server_private)`

   I also imported both symbols directly from the built wheel with source `apps/edge/src` removed from `PYTHONPATH`:

   ```text
   tuntun_edge.transport.commissioning SyntheticCoreCommissioningIssuer
   tuntun_edge.transport.commissioning PreparedCoreMaterialV1
   ```

   The fail-closed production builder is good, but this does not satisfy the package-boundary requirement that the Reachy-side installable artifact not ship Core/CA/private issuer paths. Move the synthetic Core issuer/test-only prepared-material machinery out of the installable edge package, or otherwise exclude it from edge artifacts and add a wheel/sdist guard that fails on these exact symbols.

2. Edge wheel registers a second console script outside the Task 08 dispatcher.

   Task 08 says the edge package has the sole registered dispatcher `tuntun-edge = tuntun_edge.cli.main:main` and that later tasks extend this one dispatcher rather than registering another executable. The release Task 3 plan repeats that Task 08 owns the sole edge console script and no second edge entry point is allowed. This target adds a second installed entry point in `apps/edge/pyproject.toml:15`:

   ```text
   tuntun-reachy-local-ceremony-probe = tuntun_edge.cli.reachy_local_ceremony_probe:main
   ```

   The built wheel confirms both scripts are installed:

   ```text
   [console_scripts]
   tuntun-edge = tuntun_edge.cli.main:main
   tuntun-reachy-local-ceremony-probe = tuntun_edge.cli.reachy_local_ceremony_probe:main
   ```

   The probe itself is fixed-argv and fail-closed, which is the right safety posture, but registering it as a separate console script violates the explicit package interface. It should either live under the existing `tuntun-edge` dispatcher or remain unregistered until a separately reviewed packaging contract allows it.

### P2

1. The new negative package test is too narrow to catch the shipped boundary violation.

   `tests/security/test_reachy_local_ceremony.py:288` reads source files and checks for the removed bridge script, `CoreCommissioningIssuer` without the `Synthetic` prefix, `CORE_HOUSEHOLD_CA_KEY_ID`, `core-household-ca-key`, and `"core-issuer-state.v1"`. It misses the actual still-shipped names and strings: `SyntheticCoreCommissioningIssuer`, `PreparedCoreMaterialV1`, `server_private_key_handle`, `"synthetic-core-issuer-state.v1"`, `"tuntun.synthetic-core-issuer-lifecycle.v1"`, and server-private-key generation. It also does not inspect the wheel/sdist, so it passed while the installed artifact still exposed the unsafe surface.

   This test should be converted or supplemented with an installed-byte guard over both wheel and sdist contents, plus a direct import denial from the built wheel.

## Positive Checks

- Production builder fails closed before construction: `build_production_commissioning()` raises `ReachyLocalCeremonyError("unsafe Reachy local ceremony")` at `apps/edge/src/tuntun_edge/bootstrap/commissioning.py:191`.
- Production roots no longer target the Mac operator projection under `/private/var`; they now point to Reachy-local `/var/lib/tuntun/reachy/...` roots.
- The interactive CLI surface has no argv parameters for commissioning/recommissioning and maps path/secret/remote/non-TTY failures to generic exit `70`.
- The new local ceremony probe accepts exactly `collect --schema tuntun.reachy-local-ceremony.v1`, returns `70` for that command, and returns `64` for extra/reordered/path-bearing argv.
- No literal private keys, household secrets, or Mac private material files were found in the built artifact. The blocker is shipped importable Core/private-material code, not checked-in secret bytes.

## Verification

Completed:

```text
/usr/bin/env PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src ../phase1-production-passkeys/.venv/bin/python -m pytest -q tests/security/test_reachy_local_ceremony.py::test_production_composition_has_fixed_paths_and_no_parameters tests/security/test_reachy_local_ceremony.py::test_edge_package_ships_no_core_issuer_or_core_bridge_private_material_surface tests/security/test_reachy_local_ceremony.py::test_shipped_local_ceremony_probe_fails_closed_without_live_hardware_collectors tests/security/test_reachy_ceremony_hardening.py::test_production_edge_roots_do_not_target_mac_operator_projection_path tests/security/test_reachy_ceremony_hardening.py::test_production_builder_fails_closed_before_filesystem_or_synthetic_wiring
5 passed, 1 warning in 4.58s
```

```text
/usr/bin/env PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src ../phase1-production-passkeys/.venv/bin/python -m pytest -q tests/security/test_reachy_local_ceremony.py tests/security/test_reachy_ceremony_hardening.py tests/security/test_reachy_endpoint_commissioning.py tests/hardware/test_reachy_hardware_capabilities.py tests/unit/edge/test_reachy_capabilities.py tests/security/test_reachy_secure_time.py tests/integration/cli/test_reachy_commands.py tests/unit/edge/test_edge_cli_commissioning.py
430 passed, 1 skipped, 2 warnings in 318.37s (0:05:18)
```

```text
/usr/bin/env PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src ../phase1-production-passkeys/.venv/bin/python -m ruff check apps/edge/src/tuntun_edge/bootstrap/commissioning.py apps/edge/src/tuntun_edge/cli/reachy_local_ceremony_probe.py tests/security/test_reachy_local_ceremony.py tests/security/test_reachy_ceremony_hardening.py
All checks passed!
```

```text
/usr/bin/env PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src ../phase1-production-passkeys/.venv/bin/python -m ruff format --check apps/edge/src/tuntun_edge/bootstrap/commissioning.py apps/edge/src/tuntun_edge/cli/reachy_local_ceremony_probe.py tests/security/test_reachy_local_ceremony.py tests/security/test_reachy_ceremony_hardening.py
4 files already formatted
```

```text
/usr/bin/env PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src ../phase1-production-passkeys/.venv/bin/python -m mypy --strict apps/edge/src/tuntun_edge/bootstrap/commissioning.py apps/edge/src/tuntun_edge/cli/reachy_local_ceremony_probe.py
Success: no issues found in 2 source files
```

```text
git diff --check 1df79ee..c3f7d3981027a0dfe16097ea170e6394134b0adf
passed
```

Package checks:

```text
/usr/bin/env UV_CACHE_DIR=/private/tmp/reachy-uv-cache /opt/homebrew/bin/uv build --package tuntun-edge --out-dir /private/tmp/reachy-edge-wheel-review
Successfully built /private/tmp/reachy-edge-wheel-review/tuntun_edge-0.1.0.dev0.tar.gz
Successfully built /private/tmp/reachy-edge-wheel-review/tuntun_edge-0.1.0.dev0-py3-none-any.whl
```

```text
Wheel-Version: 1.0
Generator: hatchling 1.32.0
Root-Is-Purelib: true
Tag: py3-none-any
```

```text
from built wheel: SyntheticCoreCommissioningIssuer and PreparedCoreMaterialV1 import successfully
```

Not completed:

- I did not run the real delivered-hardware command with `TUNTUN_ALLOW_REACHY_HARDWARE=1`; the relevant hardware-gated test remained skipped in the local suite.
- I did not run the full repository test suite because the focused Task-08, CLI, security, hardware-skip, static, and package-content checks were sufficient for this review verdict.
- `.superpowers/sdd/task-8-brief.md` was requested but is absent in this target worktree; `.superpowers/sdd/task-08-brief.md` is present and was reviewed.

## Residual Physical Commissioning Work

This target must not be treated as physically commissionable. The remaining work before any production readiness claim is:

- implement a Mac/Core-owned issuer and exchange where the Mac retains household CA, server-leaf private key, Core X25519/HKDF state, and operator-projection authority;
- implement live local hardware collectors for actual non-root SSH account, key-only pinned-host session, local TTY/local presence, physical one-time code, DHCP reservation, direct same-L2 route/peer-MAC, single-homed topology, runtime/wheel closure, SDK/daemon versions, and offline scratch-venv import;
- make accepted Mac/Core operator projection publication part of a durable owner-side transaction with restart, recommission, revocation, and stale-acceptance reconciliation;
- run the explicit delivered Reachy hardware gate and publish only sanitized accepted capability/operator evidence for the exact generation;
- keep signed-core secure-time mandatory unless the delivered RTC passes the unplugged cold-boot/drift gate;
- apply the Task 11 endpoint-bound firewall/neighbor policy and reprove it after reboot, DHCP renewal, interface drift, address change, or recommissioning;
- pin the observed Reachy SDK/runtime facts only from accepted hardware evidence.
