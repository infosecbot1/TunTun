# Shared commissioning public contracts

2026-09-23. Adopted minor internal design under the user's delegated authority.
This is the first prerequisite of the remaining Mac-owned commissioning producer
and authenticated exchange, not a substitute for that production integration.

## Context and destination

The current Edge commissioning service and private-material generator exchange
five public Pydantic models declared inside the Edge implementation module. A
Core issuer cannot import that module without crossing the application boundary.
The accepted architecture already requires Mac-local CA/server/agreement/HMAC
state, Reachy-local private device material, and public-only exchange.

The subsequent complete producer must use the dual-local, pinned-SSH broker
path documented in `.superpowers/sdd/post-timer-commissioning-authority-map.md`:
Mac current-owner action plus one-use local presence, independent real Edge-local
physical ceremony, exact evidence/request/generation binding, durable staging,
Edge publication and idempotent Core activation. The Edge local-console checks
remain mandatory. No production builder is enabled by this prerequisite.

## Alternatives and decision

1. Duplicate models in Core: rejected because validation and wire semantics can
   drift, and exact runtime type identity is lost.
2. Import Edge models in Core: rejected because it crosses the established
   package boundary and imports robot-side key and ceremony implementation.
3. Move the existing public models into contracts and reexport the identical
   objects from Edge: selected. Existing real consumers immediately use the
   shared definitions; wire schema and semantics remain unchanged.

## Exact scope

Create `packages/contracts/src/tuntun_contracts/reachy_commissioning.py` containing:

- `ReachyCommissioningRequestV1`;
- `ReachyCoreEndpointV1`;
- `GeneratedReachyMaterialV1`;
- `CorePublicCommissioningMaterialV1`;
- `IssuedClientMaterialV1`.

Move the exact existing common field aliases/constants and the canonical RFC1918,
unicast-MAC and endpoint-key-ID validation helpers needed by these models. Reuse
those same definitions from Edge where its legacy/state/artifact models need
them, preserving the existing Edge import names. Do not widen accepted values,
change error strings, add fields, change schema versions, or normalize inputs
differently. The `KeyId` compatibility alias may remain Edge-local.

Modify only `apps/edge/src/tuntun_edge/transport/commissioning.py` to import and
reexport the shared objects, remove the replaced definitions, and leave its
private generator, local/synthetic proof capabilities, assurance, artifact maps,
legacy/state DTOs, protocols, service, stores and lifecycle unchanged. Imports
should explicitly preserve public reexports where the linter requires aliases.
No new Core issuer, key storage, socket, command or authority is claimed here.

Create `tests/contract/reachy/test_commissioning_public_contracts.py` for the
package and wire invariants below. No dependency, lock, installed state, Git
state, existing broad regression or other production file may change.

## Required proof

1. First run a new test through the existing Edge import asserting that all five
   classes are owned by `tuntun_contracts.reachy_commissioning`. It must fail as
   an ordinary assertion on current source, not during collection/import.
2. After the move, both import paths resolve to the same class objects, including
   the types used by the actual Edge service/generator protocol boundaries.
3. Freeze the current JSON schema SHA-256 values captured before edits by root
   command88ec59. Canonicalize with `json.dumps(schema, sort_keys=True,
   separators=(",", ":")).encode()`:

   - request: `a6c00c4ad8599d39229dae1c6e35fd9c9d5ab8c2039270c89013ce7d5b15ac8c`;
   - endpoint: `993805a7f2025350f5deaf67b4d7ff4f76003a7c0cd7ef0d12a9a33d9f913838`;
   - generated: `59446b51808f84ae51f6ca354ee6e51bbaf9b0fe3992719cc638a378d5a09a0c`;
   - Core public: `105856d904148f19b3ac50bd4ba304d740841ce2e2d24b06470c676244d73fca`;
   - issued: `1b3fd7cb79229638660c13195213c1d4958304e3189de542ba0a04478cacc155`.

4. Verify strict canonical public round trips and rejection of extra private
   fields, private PEM/CSR content, mixed generations, duplicate keys, special-use
   or noncanonical addresses, wrong SAN, invalid MAC and noncanonical public keys.
5. A contracts-only import must not load Core or Edge, and the shared module must
   not contain private key generation, file/socket/OS access, proof/assurance or
   local artifact/state/issuer classes. Do not move any private DTO into contracts.
6. The actual existing security commissioning, local-ceremony, CLI, pairing and
   relevant contract tests continue to pass. The production Edge builder must
   still fail closed and the local-console gate must remain unchanged.
7. Scoped Ruff, formatting and strict mypy pass; independent source review and
   fresh root verification precede acceptance. Preserve inherited diagnostics.

## Execution boundaries

Root remains the sole Python/test/static runtime owner until an explicit transfer.
Use only the existing `.venv`, synthetic fixture keys and temporary test paths.
No installation, dependency resolution, external network, actual SSH/listener,
Reachy/VPN, provider, native capture, installed credentials or Git writes.
Record before/final source identity and terminal command results. Do not infer
whole Phase 1, complete commissioning, or home-play readiness from this change.

## Self-review

The five model names, destination module and three changed paths are exact. The
schema baseline predates edits. This preserves current accepted validation and
requires a behavioral assertion failure before the move. The complete producer,
owner exchange, physical collectors and attended qualification remain required;
none is renamed into this prerequisite's acceptance claim.
