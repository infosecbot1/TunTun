# Task 08 production commissioning implementation report

Status: DONE_WITH_CONCERNS — production Reachy private-material boundary implemented;
unsafe two-sided edge/Core commissioning corrected to fail closed until a real Mac/Core
owner-side exchange and live local hardware collectors exist.

## Checkpoint 1: Reachy-owned production private material

Implemented `ReachyPrivateMaterialGenerator` as a runtime-exported production type that is
independent of the synthetic generator. It now:

- generates a real Ed25519 client TLS key and signed CSR;
- generates a distinct real Ed25519 device-frame signing key;
- performs ephemeral X25519 agreement against the Core public key;
- derives the 32-byte per-generation frame-HMAC root with SHA-256 HKDF over a canonical
  commissioning context;
- persists only the three Reachy-owned private values in owner-only artifact stores;
- returns only CSR/public agreement/public signing material and commitments;
- binds an issued certificate back to the persisted TLS private key and the original CSR;
- rejects forged public bundles before certificate installation; and
- retains the durable cleanup journal/restart cleanup behavior for unpublished material.

Red command:

```sh
env PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src ../phase1-production-passkeys/.venv/bin/python -m pytest -q tests/security/test_reachy_endpoint_commissioning.py::test_production_reachy_generator_uses_real_ed25519_x25519_and_hkdf
```

Red result: collection failed because `ReachyPrivateMaterialGenerator` did not exist.

Subsequent red gates also proved the package export was absent and a forged CSR/certificate
bundle was initially accepted by the first implementation. Both were fixed before this
checkpoint.

Green verification:

```text
264 passed, 1 warning in 43.24s
```

Command:

```sh
env PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src ../phase1-production-passkeys/.venv/bin/python -m pytest -q tests/security/test_reachy_endpoint_commissioning.py tests/security/test_reachy_ceremony_hardening.py tests/security/test_reachy_local_ceremony.py
```

Static verification:

```text
ruff: All checks passed!
mypy --strict: Success: no issues found in 2 source files
git diff --check: passed
```

## Remaining Task 08 work

- concrete Mac/Core issuer with real household CA, IP-SAN server leaf, client certificate,
  X25519/HKDF peer derivation, durable staged activation, and revocation;
- concrete fixed-path/fixed-argv local ceremony probes for pinned host key, physical code,
  key-only SSH, account/runtime inventory, scratch venv, route/L2, and host topology;
- production composition that never imports or constructs synthetic helpers;
- process restart/recommission/revocation integration proof using the concrete types;
- explicit delivered-hardware acceptance and SDK pinning on the Reachy Mini.

No physical-hardware readiness claim is made by this checkpoint.

## Checkpoint 2: corrected owner/edge boundary and shipped fail-closed probe

The attempted in-process/fixed-local Core bridge was rejected on review because it still
generated Core/CA/server/HMAC material from the Reachy edge package and could self-mint
hardware assurance. The corrective implementation intentionally fails production closed
instead of approving that topology:

- `build_production_commissioning()` now raises the sealed `ReachyLocalCeremonyError`
  before constructing repositories, stores, generators, issuers, operator publishers, or
  synthetic collaborators.
- Edge production roots no longer target the Mac/Core operator projection path under
  `/private/var`; the Reachy-side constants are local `/var/lib/tuntun/reachy/...` paths.
- The edge package ships `tuntun-reachy-local-ceremony-probe`, but the probe only accepts
  the fixed `collect --schema tuntun.reachy-local-ceremony.v1` argv and returns exit 70
  until live TTY/SSH/DHCP/route/runtime/local-presence collectors are implemented. It does
  not reread owner-authored descriptor files and call that hardware success.
- The rejected edge-side Core bridge entry point was removed from the edge package.
- Negative tests assert the edge package does not export/ship a concrete Core issuer or
  Core bridge private-material surface, including Core household CA/private-state handles.
- The projection write-failure/reconciliation bug is neutralized in this checkpoint by
  keeping production activation unreachable; there is no active production generation that
  can be stranded without a Mac-owned accepted operator projection.

Red command, replayed against temporary HEAD worktree `/private/tmp/reachy-task08-red-vMD4Ix`
with only the new tests applied:

```sh
env PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-production-passkeys/.venv/bin/python -m pytest -q tests/security/test_reachy_local_ceremony.py::test_production_composition_has_fixed_paths_and_no_parameters tests/security/test_reachy_local_ceremony.py::test_edge_package_ships_no_core_issuer_or_core_bridge_private_material_surface tests/security/test_reachy_local_ceremony.py::test_shipped_local_ceremony_probe_fails_closed_without_live_hardware_collectors tests/security/test_reachy_ceremony_hardening.py::test_production_edge_roots_do_not_target_mac_operator_projection_path tests/security/test_reachy_ceremony_hardening.py::test_production_builder_fails_closed_before_filesystem_or_synthetic_wiring
```

Red result:

```text
4 failed, 1 passed, 1 warning in 11.66s
```

The red failures were the expected Mac `/private/var` production operator root, missing
shipped probe entry point, and generic `RuntimeError` fail-closed path.

Green targeted command:

```sh
env PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src ../phase1-production-passkeys/.venv/bin/python -m pytest -q tests/security/test_reachy_local_ceremony.py::test_production_composition_has_fixed_paths_and_no_parameters tests/security/test_reachy_local_ceremony.py::test_edge_package_ships_no_core_issuer_or_core_bridge_private_material_surface tests/security/test_reachy_local_ceremony.py::test_shipped_local_ceremony_probe_fails_closed_without_live_hardware_collectors tests/security/test_reachy_ceremony_hardening.py::test_production_edge_roots_do_not_target_mac_operator_projection_path tests/security/test_reachy_ceremony_hardening.py::test_production_builder_fails_closed_before_filesystem_or_synthetic_wiring
```

Green targeted result:

```text
5 passed, 1 warning in 4.98s
```

Focused local ceremony/hardening command:

```sh
env PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src ../phase1-production-passkeys/.venv/bin/python -m pytest -q tests/security/test_reachy_local_ceremony.py tests/security/test_reachy_ceremony_hardening.py
```

Focused local ceremony/hardening result:

```text
85 passed, 1 warning in 222.46s (0:03:42)
```

Full focused Task-08 command, rerun after formatting:

```sh
env PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src ../phase1-production-passkeys/.venv/bin/python -m pytest -q tests/security/test_reachy_local_ceremony.py tests/security/test_reachy_ceremony_hardening.py tests/security/test_reachy_endpoint_commissioning.py tests/hardware/test_reachy_hardware_capabilities.py tests/unit/edge/test_reachy_capabilities.py tests/security/test_reachy_secure_time.py tests/integration/cli/test_reachy_commands.py tests/unit/edge/test_edge_cli_commissioning.py
```

Full focused Task-08 result:

```text
430 passed, 1 skipped, 2 warnings in 199.73s (0:03:19)
```

Static verification:

```sh
git diff --check
```

```text
passed
```

```sh
env PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src ../phase1-production-passkeys/.venv/bin/python -m ruff check apps/edge/src/tuntun_edge/bootstrap/commissioning.py apps/edge/src/tuntun_edge/cli/reachy_local_ceremony_probe.py tests/security/test_reachy_local_ceremony.py tests/security/test_reachy_ceremony_hardening.py
```

```text
All checks passed!
```

```sh
env PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src ../phase1-production-passkeys/.venv/bin/python -m ruff format --check apps/edge/src/tuntun_edge/bootstrap/commissioning.py apps/edge/src/tuntun_edge/cli/reachy_local_ceremony_probe.py tests/security/test_reachy_local_ceremony.py tests/security/test_reachy_ceremony_hardening.py
```

```text
4 files already formatted
```

```sh
env PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src ../phase1-production-passkeys/.venv/bin/python -m mypy --strict apps/edge/src/tuntun_edge/bootstrap/commissioning.py apps/edge/src/tuntun_edge/cli/reachy_local_ceremony_probe.py
```

```text
Success: no issues found in 2 source files
```

Focused package-boundary scan:

```sh
rg -n "class CoreCommissioningIssuer\(|FixedCoreCommissioningBridge|reachy_core_commissioning_bridge|tuntun-reachy-core-commissioning-bridge|CORE_HOUSEHOLD_CA_KEY_ID|core-household-ca-key|\"core-issuer-state\.v1\"" apps/edge/src/tuntun_edge/transport/commissioning.py apps/edge/pyproject.toml apps/edge/src/tuntun_edge/cli
```

```text
exit 1; no matches
```

Drift-check note:

```sh
env PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src ../phase1-production-passkeys/.venv/bin/python scripts/check_import_boundaries.py --root . --all
env PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src ../phase1-production-passkeys/.venv/bin/python scripts/check_import_boundaries.py --root apps/edge --all
```

Both import-boundary invocations were interrupted after several minutes with exit 130 while
still in frozen file inventory/revalidation. No pass is claimed from those commands; the
explicit package-boundary pytest and focused `rg` scan above are the relevant completed
guards for this checkpoint.

## Residual real-hardware gate

This checkpoint does not make production Reachy physically ready. The remaining production
activation gate is deliberate and fail-closed:

- implement an authenticated Reachy-edge-to-Mac/Core commissioning exchange in which the
  Mac/Core side owns and retains CA/server/core-X25519/HMAC/operator-projection private
  state;
- implement live local hardware collectors for pinned host key, key-only SSH account,
  local TTY/local-presence, DHCP reservation, route/L2/topology, runtime/wheel closure,
  and physical code evidence;
- bind hardware assurance to one-use owner-side request authority instead of any bridge or
  caller being able to mint it;
- make Mac/Core operator projection publication part of a durable owner-side transaction
  with restart/recommission/revocation reconciliation; and
- rerun on delivered Reachy hardware before claiming physical readiness.

No README files were touched. No production readiness is claimed from fakes.
