# Task4 token-only parallel preflight

**Decision:** the new pure token codec and self-contained unit module can be implemented independently after corrected Task2A is accepted/frozen. Its normal pytest invocation is NOT independent: the root conftest loads the changing production graph. Use the isolated command below during Task2C, or wait for its source freeze. No tests/import execution occurred in this preflight.

## Exact safe ownership

- NEW `apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_tokens.py`
- NEW `tests/unit/api/test_owner_approval_tokens.py`

Both paths were absent at inspection. Do not edit/import the planned resolver compatibility test or `memory_approval_locators.py` in this parallel slice. Resolver integration and its production fixtures remain a separate later gate. No package-init edits needed.

## Stable inputs and APIs

- `OwnerRequestContext` from `tuntun_core.api.owner_auth:165`: exact frozen/slotted dataclass containing exact `AdminSessionPrincipal`, current loopback-only mode, LAN generation None. Module imports FastAPI/Starlette, contract policy and DTO-only `auth_dtos`/`dtos`, not validator/proposals/local_memory/bootstrap.
- `ApprovalFilter` from `tuntun_core.api.owner_admin_dtos:137`: nullable state/kind/risk; limit1..100 default50; nullable cursor. Bind state/kind/risk/limit, excluding cursor itself. Its imports are DTO/contract/profile-model dependencies, not the changing staging graph. Display Task1 is accepted/frozen per root; no fresh DTO change required.
- `ApprovalRequestKey` from corrected/frozen `services.actions.approval_evidence`: action|memory, exact UUID (zero valid), current exact version1. Importing this module also imports the stable assurance/rule/identity-runtime graph, not just that dataclass. Narrow source inspection of its service imports found no validator/proposals/local_memory/bootstrap dependency; Task2C must preserve its freeze.
- Standard library plus existing `cryptography` AESGCM/HKDF/hashes, `canonical_mapping_bytes`, optional existing storage-time helpers are sufficient. Do not import an existing test helper module, production composition, validator or SQL repository just to construct token fixtures.
- Constructor from adopted plan line123: `OwnerApprovalTokenCipher(source_root: bytes, *, source_key_id: str, household_id: UUID)`. Match analogous cipher's exact32-byte root, canonical key ID and exact household validation.
- Frozen/slotted exact `ApprovalHandleTarget(key, target_id: UUID|None, pending_at_issuance: bool, expires_at: datetime)` and `ApprovalCursorTarget(created_at: datetime, key, expires_at: datetime)`.
- Methods: `seal_request(context, target)->str`; `open_request(context, token, *, now: datetime)->ApprovalHandleTarget`; `seal_cursor(context, filters, target)->str`; `open_cursor(context, filters, token, *, now: datetime)->ApprovalCursorTarget`.
- Existing plan fixes handle prefix `appr_r1_`, format/namespace/flags/requestUUID/targetUUID/version/uint64-microsecond-expiry layout:51 plaintext bytes,79 nonce+ciphertext/tag bytes,106 base64url chars,114 total. Target-present flag distinguishes absent bytes from real zero UUID. Cursor prefix `aprc_r1_`, fixed namespace ordering and independent AEAD purpose/filter binding; public cursor bound512. No new query/DTO.

## Analogue inspected, not edited/imported at runtime

`adapters/sqlcipher/owner_memory_tokens.py:1–100,283–330` is directly usable as a source pattern: AESGCM/HKDF domain-separated keys, strict source material, exact context/principal revalidation and canonical AAD binding household/owner/session/generations/access mode/LAN None/purpose/key ID. Its own imports remain stable and DTO-only. Read its pattern; implement approval-specific layout/purposes/expiry instead of importing private helpers. Existing memory tokens need no changes.

`tests/unit/api/test_owner_memory_tokens.py:1–75` demonstrates direct synthetic `AdminSessionPrincipal` construction, fixed clocks/UUIDs/material and real crypto assertions without DB fixtures. New tests should be self-contained in the same style, with direct import after a TDD seam exists and no active-test-module import.

## Concrete default-pytest obstacle and isolated gate

`tests/conftest.py:24` registers `pytest_plugins=("tests.identity_support",)`. That plugin imports `tuntun_core.bootstrap.container` at44. Container imports `bootstrap.action_memory` at103; Task2C explicitly changes that module and its validator/proposal/local-memory graph. Merely avoiding database fixture use does NOT avoid these collection imports.

There is no tests/unit or tests/unit/api conftest in the inspected file list. Root pytest configuration adds only strict markers/config (no required custom fixture/plugin for a synchronous crypto unit module). For the authorized isolated slice use:

```sh
.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_tokens.py -q --tb=short
```

This intentionally omits the unrelated global fixture graph; all codec tests must use only pytest built-ins/local fixtures. It is not a replacement for the later ordinary Task4 integration gate. Ruff/format on the two new files and strict mypy on the new codec can likewise run without executing production composition. No speculative plugin/package changes, subprocess import probes, or dependency installation are needed.

If root does not authorize the isolated no-conftest gate, authoring the two files remains disjoint but execution must wait until Task2C production sources freeze. Do not run the plan's full Task4 locator/storage gate during Task2C edits. Real resolver compatibility, current guardian/consent checks and installation stay unverified by this token-only slice.

Read-only dependency check only; no source/test modifications, runtime imports, tests, Git, network, database or credential access.
