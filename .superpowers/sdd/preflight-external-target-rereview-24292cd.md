# Preflight External Target Rereview - 24292cd

Candidate reviewed: `24292cda016ee541616bdc280df578a5bec85b47`

Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-task1-preflight`

Verdict: NOT APPROVED

## Summary

The P1 Keychain-held bootstrap target private-key defect is repaired in the narrow sense: the bootstrap-specific Keychain private/public service constants and `_MacOSBootstrapTargetSigner` are gone, and the new code rejects a legacy `bootstrap_target_keychain_signer` container. I did not find a remaining production read of `tuntun.bootstrap.target-private-key` or `tuntun.bootstrap.target-public-key` in the clean-bootstrap authority path.

The repair is still not approvable because the registered native production clean-bootstrap path now has no concrete external target credential implementation. `native_bootstrap_cli.main()` calls `open_production_external_owner_authority()` with no container; that default returns `_UnavailableExternalBootstrapCredentialStore` and `_UnavailableExternalBootstrapTargetCredentialOpener`, so a valid-shaped owner trust cannot ever open a target sampler. The test suite proves fail-closed behavior and synthetic injected-container behavior, but it does not prove production can open authorization-bound external hardware/CTAP2/WebAuthn target sampling.

Integration is also not currently clean: `git merge-tree --write-tree feat/phase1-integration HEAD` exits 1 with fixture-registry conflicts.

## Blocking Findings

### P1 - Registered clean bootstrap has no deployable external target credential opener

Requirement checked:

- `.superpowers/sdd/task-1-brief.md:42` / `docs/superpowers/plans/2026-08-27-tuntun-phase1-release-execution.md:83`: clean bootstrap consumes a fresh proof from an authorization-bound target-held P-256 key, with no Tuntun Keychain item.
- `.superpowers/sdd/task-1-brief.md:328` / plan line 369: the external hardware target credential private key never enters the kit or a Mac Keychain.
- `.superpowers/sdd/task-1-brief.md:1239` / plan line 1280: the native-launched production entry constructs the exact external-hardware sampler internally.

Evidence:

- `apps/core/src/tuntun_core/deploy/native_bootstrap_cli.py:56` constructs production authority with `open_production_external_owner_authority()` and no container.
- `apps/core/src/tuntun_core/deploy/native_bootstrap.py:723-730` defines `_UnavailableExternalBootstrapCredentialStore` and `_UnavailableExternalBootstrapTargetCredentialOpener`; both only raise `RuntimeError("trusted bootstrap unavailable")`.
- `apps/core/src/tuntun_core/deploy/native_bootstrap.py:829-834` wires those unavailable implementations whenever `container is None`, which is the registered native CLI path.
- `apps/core/src/tuntun_core/deploy/native_bootstrap.py:835-845` accepts a container-supplied `external_bootstrap_owner_credential_store` and `external_bootstrap_target_credential_opener`, but the registered native handoff has no way to provide that container.
- `apps/core/src/tuntun_core/deploy/bootstrap_preflight.py:396-410` type-checks only that the authority returns `ExternalHardwareBootstrapTargetKeySampler`; the concrete default authority never can.
- The direct probe printed:

```text
_ProductionExternalOwnerAuthority _UnavailableExternalBootstrapCredentialStore _UnavailableExternalBootstrapTargetCredentialOpener
RuntimeError trusted bootstrap unavailable
```

Impact:

This is secure fail-closed, but not an integrable production clean-bootstrap implementation. A valid native-verified candidate and owner kit will still exit through the content-free failure path because the only default target credential opener is unavailable. Tests that pass through a synthetic injected container or `test_only_verified_candidate_context()` do not establish production external hardware sampling.

Required repair:

Add the concrete production external target credential opener/sampler that the native CLI can construct without Keychain private-key authority, or intentionally narrow the Task 1 spec. Add a production-path test that invokes the registered native handoff and proves a valid external target credential can satisfy clean bootstrap while Keychain target-private-key material remains unusable.

### P1 - Branch is not directly integrable into `feat/phase1-integration`

Evidence:

`git merge-tree --write-tree feat/phase1-integration HEAD` exited 1 with conflicts in:

- `scripts/contract_fixture_builders.py`
- `scripts/generate_contract_fixtures.py`
- `tests/contract/test_v1_fixtures.py`

Impact:

The candidate cannot be merged as-is into the integration branch without conflict resolution. This matches the earlier fixture-registry conflict surface, but it remains an integration blocker.

## Positive Confirmations

- Keychain-held clean-bootstrap target private-key authority was removed from production code. `rg` found no `BOOTSTRAP_TARGET_PRIVATE_SERVICE`, `BOOTSTRAP_TARGET_PUBLIC_SERVICE`, `tuntun.bootstrap.target-private-key`, or `tuntun.bootstrap.target-public-key` hits under app/native clean-bootstrap scope; only the legacy test fixture name and the rejection guard remain.
- The new rejection test covers the old Keychain target signer seam at `tests/unit/deploy/test_native_bootstrap.py:386-396`.
- Signed release-manifest verification is still present natively at `native/preflight-bootstrap/main.c:1050-1141`.
- Native candidate artifact verification still binds manifest, launcher, source policy, runtime manifest, runtime tar, runtime Python digest, and Darwin Python cdhash before materialization at `native/preflight-bootstrap/main.c:2275-2421`.
- Native runtime materialization still rejects unsafe tar forms, checks root-owned/non-writable paths, and fsyncs the parent at `native/preflight-bootstrap/main.c:2630-2920`.
- Darwin initial Python handoff still uses suspended spawn and verifies retained path plus CodeDirectory hash before `SIGCONT` at `native/preflight-bootstrap/main.c:2162-2224`.
- Installed preflight expanded checks are wired in `apps/core/src/tuntun_core/deploy/preflight.py:490-637`.
- `TrustedCommandRegistry` still validates platform inventory, source policy, runtime manifest binding, exact closure, opaque prepared commands, and closed command env at `apps/core/src/tuntun_core/deploy/trusted_commands.py:497-625`.

## Verification Run

- `git rev-parse HEAD`: `24292cda016ee541616bdc280df578a5bec85b47`
- `git status --short`: clean before report creation.
- `git diff --check b14a78e..24292cd`: passed.
- `git diff --check 4a9af98..HEAD`: passed.
- `.venv/bin/ruff check ...`: `All checks passed!`
- `.venv/bin/mypy ...`: `Success: no issues found in 13 source files`
- `cc -DTUNTUN_NATIVE_BOOTSTRAP_CLOSED_STATIC_CRYPTO=1 -Wall -Wextra -Werror -fsyntax-only native/preflight-bootstrap/main.c`: passed.
- `cc -DTUNTUN_PREFLIGHT_BRIDGE_LIBRARY=1 -Wall -Wextra -Werror -fsyntax-only native/preflight-spawn/preflight_spawn.c`: passed.
- `.venv/bin/python scripts/generate_contract_fixtures.py --check`: passed.
- `.venv/bin/python scripts/generate_schemas.py --check`: passed.
- `.venv/bin/python -m json.tool security/phase1-preflight-source-policy-v1.json`: passed.
- Source/package parity hashes matched:
  - native bootstrap source/copy: `a4ff9cb50348d3ecb4747b567619757291c27ed498fba58befb4983ee5a748e4`
  - native spawn source/copy: `9c384d8d1934d6ba76f309bc724ccdbeb47be152ffa91cfa70b1c36b5cd29467`
  - source-policy source/copy: `e5c81fe04674006a23fe997c81ecd87fd89e5b9f13943101603761553dd0ba35`
- Focused pytest:

```text
.venv/bin/pytest tests/contract/test_bootstrap_authorization_contract.py tests/contract/test_host_approval_contract.py tests/contract/test_preflight_runtime_contract.py tests/integration/deploy/test_clean_bootstrap_preflight.py tests/integration/deploy/test_descriptor_stable_spawn.py tests/integration/deploy/test_preflight_runtime_build.py tests/unit/deploy/test_host_approval.py tests/unit/deploy/test_trusted_commands.py tests/unit/deploy/test_preflight.py tests/unit/deploy/test_native_bootstrap.py tests/security/test_listener_allowlist.py -q
175 passed, 1 skipped, 1 warning in 1221.75s (0:20:21)
```

- CLI smoke:

```text
.venv/bin/pytest tests/unit/test_cli.py -q
6 passed, 1 warning in 4.30s
```

Warnings were the existing `LangChainPendingDeprecationWarning` from `langgraph.checkpoint.base`.

## Review Limits

Local dynamic execution was Darwin arm64. Linux and Darwin x86_64 were reviewed through source, platform-conditioned tests, and manifest/policy checks, not live platform execution. The production release signer private key and a real external CTAP2/WebAuthn target credential were not available in-repo; the absence of the production opener is the reason for the blocking verdict.
