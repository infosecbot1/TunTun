# Task 1 Preflight Final Rereview — b14a78e

Candidate reviewed: `b14a78e0ef2bdded87f7ca93f95345b029a9fd39`

Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-task1-preflight`

## Verdict

Not approved for integration yet.

The final repair substantially hardens the Task-1 path and appears to resolve the prior unsigned-release-manifest, mutable-runtime, Darwin initial-Python CodeDirectory, and installed-preflight coverage gaps. I did not find Qwen/search contamination, source/package drift, or a new ordering bypass in the focused review range.

However, one production authority mismatch remains: the clean-bootstrap target proof is still backed by macOS Keychain-resident bootstrap target private-key material. The normative Task-1 interface requires an authorization-bound target-held P-256 key / external hardware target credential whose private key never enters the kit or a Mac Keychain, and it also says the clean bootstrap path requires no Tuntun Keychain item. That mismatch is concrete enough to block approval unless the intended architecture is explicitly narrowed.

## Normative references read

- `.superpowers/sdd/task-1-brief.md`
- `docs/superpowers/plans/2026-08-27-tuntun-phase1-release-execution.md`
- Prior review/repair reports:
  - `.superpowers/sdd/preflight-final-review-f5e8f2e.md`
  - `.superpowers/sdd/task-1-rereview-8e4f144.md`
  - `.superpowers/sdd/task-1-repair4-final-review.md`
  - `.superpowers/sdd/task-1-repair7-report.md`

Key requirements checked:

- Clean bootstrap consumes only signed candidate manifest, prior owner-present authorization, separately pinned owner public key, fresh proof from authorization-bound target-held P-256 key, secure time, and fixed system executables; no Tuntun managed root, Keychain item, installed manifest/CLI/LaunchAgent/database/CA/backup/`tuntunctl` (`.superpowers/sdd/task-1-brief.md:42`; `docs/superpowers/plans/2026-08-27-tuntun-phase1-release-execution.md:83`).
- External target credential is purpose-separated hardware material; its private key must never enter the kit or a Mac Keychain (`.superpowers/sdd/task-1-brief.md:328`; `docs/superpowers/plans/2026-08-27-tuntun-phase1-release-execution.md:369`).
- Darwin retained-descriptor spawn must use suspended `posix_spawn`, verify child CodeDirectory hash and vnode identity before `SIGCONT`, and never let replacement bytes execute first (`.superpowers/sdd/task-1-brief.md:47`, `.superpowers/sdd/task-1-brief.md:1055`; `docs/superpowers/plans/2026-08-27-tuntun-phase1-release-execution.md:88`, `docs/superpowers/plans/2026-08-27-tuntun-phase1-release-execution.md:1096`).
- The external clean-install entry is the signed native executable; before Python starts it verifies signed candidate artifacts, materializes a root-owned non-writable runtime, establishes descriptor context, and `production_clean_bootstrap_preflight` constructs the exact external-hardware sampler internally (`.superpowers/sdd/task-1-brief.md:1239`; `docs/superpowers/plans/2026-08-27-tuntun-phase1-release-execution.md:1280`).

## Findings

### P1 — Clean bootstrap target proof is still macOS-Keychain backed, not external target-held credential backed

The repaired production clean-bootstrap authority validates owner/target bindings more rigorously and samples before host-command execution, but the target signer still sources the target private key from macOS Keychain:

- `apps/core/src/tuntun_core/deploy/native_bootstrap.py:40-44` defines bootstrap-specific Keychain service names, including `tuntun.bootstrap.target-private-key` and `tuntun.bootstrap.target-public-key`.
- `apps/core/src/tuntun_core/deploy/native_bootstrap.py:809-850` implements `_MacOSBootstrapTargetSigner`; `public_key_der()` reads `BOOTSTRAP_TARGET_PUBLIC_SERVICE`, while `sign()` reads `BOOTSTRAP_TARGET_PRIVATE_SERVICE` and loads a PEM P-256 private key before returning an ECDSA signature.
- `apps/core/src/tuntun_core/deploy/native_bootstrap.py:922-939` makes that signer the default production clean-bootstrap authority when no test container is supplied by instantiating `MacOSKeychainSecretProvider()` and wiring `_MacOSBootstrapTargetSigner(provider)`.
- `apps/core/src/tuntun_core/adapters/keychain/macos.py:54-93` confirms this provider is the production macOS Keychain backend and reads stored secrets through `get_password`.
- `tests/unit/deploy/test_native_bootstrap.py:329-352` codifies the current seam as `bootstrap_target_keychain_signer`, then opens the production authority and samples from that signer.

This contradicts the Task-1 authority model as written:

- `.superpowers/sdd/task-1-brief.md:42` says clean bootstrap requires no Tuntun Keychain item and consumes a fresh proof from the authorization-bound target-held P-256 key.
- `.superpowers/sdd/task-1-brief.md:328` says the fixture ceremony challenges a purpose-separated external hardware target credential and the private key never enters the kit or a Mac Keychain.
- `.superpowers/sdd/task-1-brief.md:1239` says `production_clean_bootstrap_preflight` constructs the exact external-hardware sampler internally and validates that the sampled credential ID is the one signed into the owner kit.

Impact:

- A clean host must already contain Tuntun bootstrap Keychain material to satisfy production clean bootstrap, which violates the “no Tuntun Keychain item” clean-host boundary.
- The private target key is host-readable secret material rather than an external hardware/CTAP2 target credential. That weakens the stated replay/swap resistance because possession or migration of the Keychain secret can satisfy the fresh target proof without demonstrating possession of the external target credential.
- The repair fixed the previous ordering defect: `_verify_external_target_key_sample()` now runs in `production_clean_bootstrap_preflight` before `BootstrapAuthorizationVerifier`/`run_clean_bootstrap_preflight` (`apps/core/src/tuntun_core/deploy/bootstrap_preflight.py:599-636`). The remaining issue is the authority root/key residence, not the call ordering.

Required repair:

- Replace the default production bootstrap target signer with a concrete external hardware/WebAuthn/CTAP2 target-credential opener/sampler whose private key never enters macOS Keychain or the bootstrap kit.
- Keep macOS Keychain authority for installed/commissioned host records only, or explicitly amend the normative spec if bootstrap-scoped Keychain target keys are intended.
- Add a production-path test that fails if `open_production_external_owner_authority()` can satisfy clean bootstrap by reading `tuntun.bootstrap.target-private-key` from `MacOSKeychainSecretProvider`.

## Positive confirmations

- Signed release manifest is implemented in both layers. Python uses `RELEASE_MANIFEST_SIGNATURE_DOMAIN`, key id, pinned public-key digest, canonical envelope comparison, and Ed25519 verification (`apps/core/src/tuntun_core/deploy/native_bootstrap.py:35-39`, `apps/core/src/tuntun_core/deploy/native_bootstrap.py:435-474`). Native C performs the same envelope checks, pinned digest check, and Ed25519 verification before accepting the payload (`native/preflight-bootstrap/main.c:1050-1141`).
- Candidate artifacts are descriptor-opened and verified natively before Python starts. `tuntun_verify_candidate_artifacts` rejects unsigned/mismatched candidate, policy, runtime tar, runtime manifest, and Darwin Python cdhash gaps (`native/preflight-bootstrap/main.c:2275-2422`).
- Native Darwin initial materialized Python now uses suspended spawn and checks both descriptor/path identity and CodeDirectory hash before `SIGCONT` (`native/preflight-bootstrap/main.c:2175-2225`).
- Native runtime materialization rejects hostile tar forms, duplicate/missing entries, non-root ownership, writable modes, symlinks/hardlinks/devices, and verifies the manifest inventory after extraction (`native/preflight-bootstrap/main.c:2760-2840`, `native/preflight-bootstrap/main.c:2842-2921`).
- `NativeBootstrapContext.command_runner()` no longer accepts a production injected runner without materialized runtime descriptors; it opens `TrustedCommandRegistry` through descriptor-held runtime/source-policy artifacts (`apps/core/src/tuntun_core/deploy/native_bootstrap.py:189-216`, `apps/core/src/tuntun_core/deploy/native_bootstrap.py:952-979`).
- `TrustedCommandRegistry.open()` verifies current platform, fixed command inventory, source-policy digest, runtime manifest binding, and exact execution closure before producing opaque `PreparedCommand`; `prepare()` routes `tuntunctl` through retained materialized Python and Darwin through the native spawn bridge (`apps/core/src/tuntun_core/deploy/trusted_commands.py:497-600`).
- Installed preflight now includes the expanded initialized-host checks and candidate/runtime identity material rather than just host-only probes (`apps/core/src/tuntun_core/deploy/preflight.py:490-637`).
- Source/package parity checks matched:
  - Native bootstrap source and packaged copy: `a4ff9cb50348d3ecb4747b567619757291c27ed498fba58befb4983ee5a748e4`
  - Native spawn bridge source and packaged copy: `9c384d8d1934d6ba76f309bc724ccdbeb47be152ffa91cfa70b1c36b5cd29467`
  - Source-policy source and packaged copy: `e5c81fe04674006a23fe997c81ecd87fd89e5b9f13943101603761553dd0ba35`
- Qwen/search contamination check:
  - `git diff --name-only -G 'Qwen|qwen|search|SEARCH|Search|Brave|Tavily|SERP|serp|google|bing' f5e8f2e..HEAD -- apps packages scripts security native tests docs .github` returned no files.
  - The broader full-range scan found only benign existing/report/schema/builder hits: the repair report itself, provider-readiness text in preflight, generated schema content, and a local variable named `search` in `scripts/build_preflight_runtime.py`.

## Focused verification run

I intentionally did not run a broad repository pytest. Focused commands run:

- `git diff --check 4a9af98..HEAD` — passed.
- `.venv/bin/ruff check apps/core/src/tuntun_core/deploy apps/core/src/tuntun_core/cli/commands/doctor.py apps/core/src/tuntun_core/cli/main.py apps/core/src/tuntun_core/cli/__main__.py packages/contracts/src/tuntun_contracts/bootstrap_authorization.py packages/contracts/src/tuntun_contracts/host_approval.py packages/contracts/src/tuntun_contracts/preflight_runtime.py scripts/build_preflight_runtime.py tests/contract/test_bootstrap_authorization_contract.py tests/contract/test_host_approval_contract.py tests/contract/test_preflight_runtime_contract.py tests/unit/deploy/test_host_approval.py tests/unit/deploy/test_preflight.py tests/unit/deploy/test_trusted_commands.py tests/unit/deploy/test_native_bootstrap.py tests/integration/deploy/test_clean_bootstrap_preflight.py tests/integration/deploy/test_descriptor_stable_spawn.py tests/integration/deploy/test_preflight_runtime_build.py tests/security/test_listener_allowlist.py` — passed: `All checks passed!`.
- `.venv/bin/mypy apps/core/src/tuntun_core/deploy packages/contracts/src/tuntun_contracts/bootstrap_authorization.py packages/contracts/src/tuntun_contracts/host_approval.py packages/contracts/src/tuntun_contracts/preflight_runtime.py scripts/build_preflight_runtime.py` — passed: `Success: no issues found in 13 source files`.
- `cc -DTUNTUN_NATIVE_BOOTSTRAP_CLOSED_STATIC_CRYPTO=1 -Wall -Wextra -Werror -fsyntax-only native/preflight-bootstrap/main.c` — passed.
- `cc -DTUNTUN_PREFLIGHT_BRIDGE_LIBRARY=1 -Wall -Wextra -Werror -fsyntax-only native/preflight-spawn/preflight_spawn.c` — passed.
- Focused pytest set:
  - `tests/contract/test_bootstrap_authorization_contract.py`
  - `tests/contract/test_host_approval_contract.py`
  - `tests/contract/test_preflight_runtime_contract.py`
  - `tests/integration/deploy/test_clean_bootstrap_preflight.py`
  - `tests/integration/deploy/test_preflight_runtime_build.py`
  - `tests/integration/deploy/test_descriptor_stable_spawn.py`
  - `tests/unit/test_cli.py`
  - `tests/unit/deploy/test_host_approval.py`
  - `tests/unit/deploy/test_trusted_commands.py`
  - `tests/unit/deploy/test_preflight.py`
  - `tests/unit/deploy/test_native_bootstrap.py`
  - `tests/security/test_listener_allowlist.py`
  - Result: `180 passed, 1 skipped, 1 warning in 595.49s (0:09:55)`.
  - Warning: existing `LangChainPendingDeprecationWarning` from `langgraph.checkpoint.base`.
- `.venv/bin/python scripts/generate_contract_fixtures.py --check` — passed.
- `.venv/bin/python scripts/generate_schemas.py --check` — passed.
- `.venv/bin/python -m json.tool security/phase1-preflight-source-policy-v1.json` — passed.
- Source/package parity `shasum -a 256` checks — passed with matching source/package hashes listed above.

## Integration compatibility

`git merge-tree --write-tree feat/phase1-integration HEAD` still fails with the same fixture-registry conflicts reported by the repair report:

- `scripts/contract_fixture_builders.py`
- `scripts/generate_contract_fixtures.py`
- `tests/contract/test_v1_fixtures.py`

That is not a newly introduced conflict in this rereview, but it remains an integration blocker to resolve during merge preparation.

## Residual risks / limits of this review

- The production release-manifest signer private key is intentionally outside the repository; I verified pinned-key/signature verification code paths, not the external release ceremony.
- No live CTAP2/WebAuthn/external hardware credential path exists in the repaired production code path I reviewed; the current production target signer is Keychain-backed per the P1 finding.
- Local dynamic execution covered Darwin arm64 plus focused unit/integration coverage. Linux and Intel macOS behavior was reviewed through source/static/platform-conditioned tests, not live platform execution in this worktree.
- Native materialization creates a root-owned `/tmp/tuntun-preflight-runtime.*` tree; I did not find cleanup in the native launcher path. Because the tree is outside managed roots and non-writable, this is operational debris rather than a trust-boundary finding, but it should be considered before production rollout.
