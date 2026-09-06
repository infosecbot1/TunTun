# Task 08 production commissioning implementation report

Status: IN PROGRESS — production Reachy private-material boundary implemented; production
core issuer and live local ceremony composition remain open.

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
