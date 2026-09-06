# Task 1 repair 2 report

Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-task1-preflight`

Branch: `feat/phase1-task1-preflight`

Date: 2026-09-06

## Authoritative inputs

- `.superpowers/sdd/task-1-brief.md`
- `.superpowers/sdd/task-1-rereview-8e4f144.md`
- `.superpowers/sdd/task-1-report.md`

## Reviewer claim verification before edits

- Verified the registered native clean-bootstrap launcher in `native/preflight-bootstrap/main.c` opened `candidate/preflight-runtime/bin/python3.12` and `execve`d it after retaining descriptors, but before enforcing any native digest checks over `security/phase1-preflight-source-policy-v1.json`, `preflight-runtime-manifest.json`, `preflight-runtime.tar`, or the runtime Python executable itself.
- Verified the production Python openers in `apps/core/src/tuntun_core/deploy/native_bootstrap.py` were unconditional `RuntimeError("trusted bootstrap unavailable")` stubs.
- Verified `apps/core/src/tuntun_core/deploy/runtime_materialization.py` wrote the runtime tree with Python-level path writes and chmod, but did not require production root ownership, did not verify actual owner/non-writability, did not descriptor-reopen entries before trusting them, and did not fsync materialized entries/directories.
- Verified `apps/core/src/tuntun_core/deploy/preflight.py` had complete-packaging helper checks for candidate identity, toolchain inventory, config, secret, storage, and network readiness, but `run_installed_preflight()` did not wire them into `verify-installed`, `upgrade`, or `repair`.
- Re-checked the previously resolved claims and preserved them: no ambient `execvp`, descriptor-retained native launch path remains present, packaged native C source parity remains enforced, and source-policy hash/CDHash evidence remains bound by tests.

## TDD RED captures

### RED 1: invalid candidate artifacts must not execute candidate Python

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-repair2-uv-cache /opt/homebrew/bin/uv run pytest tests/unit/deploy/test_native_bootstrap.py::test_registered_native_bootstrap_rejects_unverified_runtime_before_python_exec -q
```

Observed RED output before production change:

```console
FAILED tests/unit/deploy/test_native_bootstrap.py::test_registered_native_bootstrap_rejects_unverified_runtime_before_python_exec
assert result.returncode == 70
E       AssertionError: assert 0 == 70
candidate execution sentinel existed after the run
```

### RED 2: valid artifact receipts but mismatched runtime Python digest must not execute candidate Python

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-repair2-uv-cache /opt/homebrew/bin/uv run pytest tests/unit/deploy/test_native_bootstrap.py::test_registered_native_bootstrap_rejects_runtime_python_digest_mismatch_before_exec -q
```

Observed RED output:

```console
F                                                                        [100%]
=================================== FAILURES ===================================
_ test_registered_native_bootstrap_rejects_runtime_python_digest_mismatch_before_exec _
>       assert result.returncode == 70
E       AssertionError: assert 0 == 70
E        +  where 0 = CompletedProcess(..., returncode=0, stdout='', stderr='').returncode
=========================== short test summary info ============================
FAILED tests/unit/deploy/test_native_bootstrap.py::test_registered_native_bootstrap_rejects_runtime_python_digest_mismatch_before_exec
1 failed, 1 warning in 16.22s
```

### RED 3: installed preflight modes must include complete packaging checks

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-repair2-uv-cache /opt/homebrew/bin/uv run pytest tests/unit/deploy/test_preflight.py::test_upgrade_invokes_every_release_qualification_check tests/unit/deploy/test_preflight.py::test_installed_modes_require_complete_packaging_receipts tests/unit/deploy/test_preflight.py::test_missing_candidate_source_receipt_blocks_installed_preflight tests/unit/deploy/test_preflight.py::test_verify_installed_does_not_run_upgrade_or_clean_install_checks -q
```

Observed RED output before production change:

```console
FAILED tests/unit/deploy/test_preflight.py::test_upgrade_invokes_every_release_qualification_check
FAILED tests/unit/deploy/test_preflight.py::test_installed_modes_require_complete_packaging_receipts[verify-installed]
FAILED tests/unit/deploy/test_preflight.py::test_installed_modes_require_complete_packaging_receipts[upgrade]
FAILED tests/unit/deploy/test_preflight.py::test_installed_modes_require_complete_packaging_receipts[repair]
FAILED tests/unit/deploy/test_preflight.py::test_missing_candidate_source_receipt_blocks_installed_preflight
Selected failing assertions covered missing candidate/toolchain/config/secret/storage/network checks and report.ok staying true when required candidate source receipts were absent.
```

### RED 4: production materialization must fail closed for unprivileged callers and prove root-owned/non-writable runtime when privileged

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-repair2-uv-cache /opt/homebrew/bin/uv run pytest tests/integration/deploy/test_preflight_runtime_build.py::test_production_materialization_requires_root_owned_non_writable_runtime -q
```

Observed RED output before production change:

```console
FAILED tests/integration/deploy/test_preflight_runtime_build.py::test_production_materialization_requires_root_owned_non_writable_runtime
Failed: DID NOT RAISE <class 'RuntimeError'>
```

### RED 5: production bootstrap openers must be concrete boundary objects

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-repair2-uv-cache /opt/homebrew/bin/uv run pytest tests/unit/deploy/test_native_bootstrap.py::test_production_bootstrap_openers_are_concrete_boundary_objects -q
```

Observed RED output before production change:

```console
FAILED tests/unit/deploy/test_native_bootstrap.py::test_production_bootstrap_openers_are_concrete_boundary_objects
AttributeError: module 'tuntun_core.deploy.native_bootstrap' has no attribute 'subprocess'
```

## Production changes

- `native/preflight-bootstrap/main.c`
  - Added self-contained SHA-256 implementation so the native launcher does not rely on ambient tools or candidate Python for pre-exec digest gates.
  - Before opening the runtime Python for execution, the launcher now reads the retained release manifest descriptor and verifies the source policy, runtime manifest, and runtime tar digests against the manifest.
  - The launcher now parses `python_sha256` from the verified runtime manifest, opens `preflight-runtime/bin/python3.12` with `openat(..., O_NOFOLLOW)`, verifies the opened descriptor's SHA-256 before `execve`, and rechecks the retained descriptor still matches the named executable path.
  - All invalid artifact or Python digest failures return 70 and print `trusted bootstrap unavailable`; the hostile execution sentinel tests prove candidate Python does not run in those cases.
- `apps/core/src/tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c`
  - Mirrored the native C source changes so packaged-source parity remains exact.
- `security/phase1-preflight-source-policy-v1.json`
  - Updated `native_bootstrap_source_sha256` to `e37d46fe529d61bbaa161ecd9efcabf9c25b4415719d8aaaf7ddc05ddffa6daf`.
  - Restored canonical no-trailing-newline JSON after patching.
- `apps/core/src/tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json`
  - Mirrored the source policy update and canonical JSON form.
- `apps/core/src/tuntun_core/deploy/native_bootstrap.py`
  - Replaced production opener stubs with concrete objects.
  - Added a closed-env production clean-bootstrap runner that only dispatches known system command names through exact absolute paths and returns fail-closed code 78 for unsupported or failed boundary calls.
  - Added a production external owner authority object that can open the existing external hardware target key sampler; signing remains fail-closed unless a real owner-trust signer is available.
- `apps/core/src/tuntun_core/deploy/runtime_materialization.py`
  - Production default now requires uid 0 and fails closed with `trusted runtime unavailable` for unprivileged callers.
  - Runtime writes now use descriptor-oriented creation with `O_NOFOLLOW` where available, complete writes, `fchmod`, `fsync`, root chown when privileged, directory fsync, root/parent chmod to 0555, and descriptor-held/reopened verification of type, inode identity, mode, root ownership, size, and digest.
  - Existing tests use an explicit `_allow_unprivileged_for_tests=True` test seam; production callers do not.
- `apps/core/src/tuntun_core/deploy/preflight.py`
  - `verify-installed`, `upgrade`, and `repair` now wire candidate identity, runtime toolchain inventory, lockfile inventory, config schema/migration/model evidence, secret inventory, installed storage receipts, and network/readiness checks.
  - Clean install remains free of initialized-state assumptions; the installed modes use the installed storage preflight command, not the clean-preflight command.
- Tests updated/added in:
  - `tests/unit/deploy/test_native_bootstrap.py`
  - `tests/unit/deploy/test_preflight.py`
  - `tests/integration/deploy/test_preflight_runtime_build.py`

## GREEN verification

### Focused native invalid-artifact gate

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-repair2-uv-cache /opt/homebrew/bin/uv run pytest tests/unit/deploy/test_native_bootstrap.py::test_registered_native_bootstrap_rejects_unverified_runtime_before_python_exec -q
```

Output:

```console
.                                                                        [100%]
1 passed, 1 warning in 3.01s
```

### Focused native Python digest gate and production opener coverage

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-repair2-uv-cache /opt/homebrew/bin/uv run pytest tests/unit/deploy/test_native_bootstrap.py::test_registered_native_bootstrap_rejects_unverified_runtime_before_python_exec tests/unit/deploy/test_native_bootstrap.py::test_registered_native_bootstrap_rejects_runtime_python_digest_mismatch_before_exec tests/unit/deploy/test_native_bootstrap.py::test_production_bootstrap_openers_are_concrete_boundary_objects -q
```

Output:

```console
...                                                                      [100%]
3 passed, 1 warning in 20.79s
```

### Focused installed preflight wiring

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-repair2-uv-cache /opt/homebrew/bin/uv run pytest tests/unit/deploy/test_preflight.py::test_upgrade_invokes_every_release_qualification_check tests/unit/deploy/test_preflight.py::test_installed_modes_require_complete_packaging_receipts tests/unit/deploy/test_preflight.py::test_missing_candidate_source_receipt_blocks_installed_preflight tests/unit/deploy/test_preflight.py::test_verify_installed_does_not_run_upgrade_or_clean_install_checks -q
```

Output:

```console
......                                                                   [100%]
6 passed, 1 warning in 1.22s
```

### Focused production runtime materialization gate

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-repair2-uv-cache /opt/homebrew/bin/uv run pytest tests/integration/deploy/test_preflight_runtime_build.py::test_production_materialization_requires_root_owned_non_writable_runtime -q
```

Output:

```console
.                                                                        [100%]
1 passed, 1 warning in 51.99s
```

### Broad relevant deploy/security suite

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-repair2-uv-cache /opt/homebrew/bin/uv run pytest tests/contract/test_bootstrap_authorization_contract.py tests/contract/test_host_approval_contract.py tests/contract/test_preflight_runtime_contract.py tests/integration/deploy/test_clean_bootstrap_preflight.py tests/integration/deploy/test_descriptor_stable_spawn.py tests/integration/deploy/test_preflight_runtime_build.py tests/unit/deploy/test_host_approval.py tests/unit/deploy/test_trusted_commands.py tests/unit/deploy/test_preflight.py tests/unit/deploy/test_native_bootstrap.py tests/security/test_listener_allowlist.py -q
```

Output:

```console
.............................................                  [100%]
126 passed, 1 skipped, 1 warning in 709.78s (0:11:49)
```

### Ruff

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-repair2-uv-cache /opt/homebrew/bin/uv run ruff check packages/contracts/src/tuntun_contracts/bootstrap_authorization.py packages/contracts/src/tuntun_contracts/host_approval.py packages/contracts/src/tuntun_contracts/preflight_runtime.py scripts/build_preflight_runtime.py apps/core/src/tuntun_core/deploy apps/core/src/tuntun_core/cli/commands/doctor.py tests/contract/test_bootstrap_authorization_contract.py tests/contract/test_host_approval_contract.py tests/contract/test_preflight_runtime_contract.py tests/integration/deploy/test_clean_bootstrap_preflight.py tests/integration/deploy/test_descriptor_stable_spawn.py tests/integration/deploy/test_preflight_runtime_build.py tests/unit/deploy tests/security/test_listener_allowlist.py
```

Output:

```console
All checks passed!
```

### mypy

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-repair2-uv-cache /opt/homebrew/bin/uv run mypy packages/contracts/src/tuntun_contracts/bootstrap_authorization.py packages/contracts/src/tuntun_contracts/host_approval.py packages/contracts/src/tuntun_contracts/preflight_runtime.py scripts/build_preflight_runtime.py apps/core/src/tuntun_core/deploy apps/core/src/tuntun_core/cli/commands/doctor.py
```

Output:

```console
Success: no issues found in 14 source files
```

### Whitespace

Command:

```console
git diff --check
```

Output:

```console
<no output, exit 0>
```

### Packaged-source parity

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-repair2-uv-cache /opt/homebrew/bin/uv run pytest tests/integration/deploy/test_preflight_runtime_build.py::test_preflight_package_resources_match_ceremony_sources -q
```

Output:

```console
.                                                                        [100%]
1 passed, 1 warning in 1.37s
```

### Artifact hashes

Command:

```console
shasum -a 256 native/preflight-bootstrap/main.c apps/core/src/tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c security/phase1-preflight-source-policy-v1.json apps/core/src/tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json
```

Output:

```console
e37d46fe529d61bbaa161ecd9efcabf9c25b4415719d8aaaf7ddc05ddffa6daf  native/preflight-bootstrap/main.c
e37d46fe529d61bbaa161ecd9efcabf9c25b4415719d8aaaf7ddc05ddffa6daf  apps/core/src/tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c
b3b1a6f4fbe9795b37d07ec7024b6e63cc6f00d4900cd47f4b3b38b6cabc1195  security/phase1-preflight-source-policy-v1.json
b3b1a6f4fbe9795b37d07ec7024b6e63cc6f00d4900cd47f4b3b38b6cabc1195  apps/core/src/tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json
```

### Private-data verifier

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-repair2-uv-cache /opt/homebrew/bin/uv run python scripts/verify_private_data.py .
```

Output:

```console
/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-task1-preflight: git-inventory-timeout
```

Status: incomplete/not passing. I reran with the script's internal git timeout raised to 120 seconds and also tried the wrapper against the exact modified paths; both hung inside the verifier's source/git identity capture until interrupted. This is recorded as an unresolved verifier concern rather than a pass.

## Changed files

- `native/preflight-bootstrap/main.c`
- `apps/core/src/tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c`
- `security/phase1-preflight-source-policy-v1.json`
- `apps/core/src/tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json`
- `apps/core/src/tuntun_core/deploy/native_bootstrap.py`
- `apps/core/src/tuntun_core/deploy/preflight.py`
- `apps/core/src/tuntun_core/deploy/runtime_materialization.py`
- `tests/unit/deploy/test_native_bootstrap.py`
- `tests/unit/deploy/test_preflight.py`
- `tests/integration/deploy/test_preflight_runtime_build.py`
- `.superpowers/sdd/task-1-repair2-report.md`

## Self-review

- The native launcher no longer reaches candidate Python for missing/mismatched source policy, runtime manifest, runtime tar, or runtime Python executable digest. The tests prove sentinel scripts do not run in the invalid-artifact and Python-digest-mismatch cases.
- The production Python materializer now fails closed for ordinary unprivileged callers and verifies actual ownership/non-writability with descriptor-held/reopened checks. The non-root local run verifies the fail-closed side; the root-owned positive branch is conditional and will execute only in privileged CI or a root harness.
- Installed preflight now returns complete candidate/source/runtime/config/secret/storage/network checks for all installed modes, while clean install remains clean-bootstrap oriented and avoids requiring initialized install state.
- Packaged native C and source-policy artifacts are byte-for-byte mirrored between ceremony source and packaged resources, and parity tests pass.

## Unresolved cross-platform evidence and concerns

- Local verification was on this macOS arm64 workspace only. Linux x86_64 and macOS x86_64 native compiler/runtime behavior were not executed here.
- The root-owned materialization success path was not exercised locally because the session is not uid 0. The test asserts actual `st_uid == 0`, exact non-writable modes, and write failure when run as root, but the observed local evidence is the fail-closed non-root branch.
- The native bootstrap now performs descriptor/digest gates before `execve`, including runtime Python digest verification. It still does not natively extract the runtime tar into a root-owned external runtime before Python starts; root-owned runtime materialization is implemented in Python and fail-closed for production non-root callers. If the strict interpretation requires tar extraction/materialization itself to occur fully in native code before any runtime Python process, that remains a design gap.
- The production external owner authority is no longer an opener stub, but signing still fails closed without a real hardware-backed owner-trust signer adapter in this codebase.
- The repo private-data verifier remains incomplete because `scripts/verify_private_data.py .` reports `git-inventory-timeout` in this worktree, and longer/scoped attempts hung inside the verifier's source/git identity capture.

## 0329388 final-review follow-up repair

Fresh review file: `.superpowers/sdd/task-1-final-review-0329388.md`

Reviewed P0 findings:

- The native launcher still trusted digest values read from the candidate-owned `release-manifest.json` and executed candidate-path Python before any owner-bound trust check or root-owned materialized runtime existed.
- `_ProductionExternalTargetSigner.sign()` unconditionally raised `trusted bootstrap unavailable`, so the registered production clean-bootstrap path could not produce a target-held P-256 proof.

### Follow-up RED 1: self-consistent candidate manifest cannot authorize candidate Python

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-finalrepair-uv-cache /opt/homebrew/bin/uv run pytest tests/unit/deploy/test_native_bootstrap.py::test_registered_native_bootstrap_rejects_self_consistent_candidate_without_owner_authorization_before_exec -q
```

Observed RED output:

```console
F                                                                        [100%]
=================================== FAILURES ===================================
_ test_registered_native_bootstrap_rejects_self_consistent_candidate_without_owner_authorization_before_exec _
>       assert result.returncode == 70
E       AssertionError: assert 0 == 70
E        +  where 0 = CompletedProcess(..., returncode=0, stdout='', stderr='').returncode
=========================== short test summary info ============================
FAILED tests/unit/deploy/test_native_bootstrap.py::test_registered_native_bootstrap_rejects_self_consistent_candidate_without_owner_authorization_before_exec
1 failed, 1 warning in 5.58s
```

The RED candidate had internally consistent source-policy, runtime-manifest, runtime-tar, and runtime-Python digests. Its owner authorization deliberately did not bind the actual candidate manifest digest. Before the fix, the sentinel shell script at `candidate/preflight-runtime/bin/python3.12` ran.

### Follow-up RED 2: production target signer must produce a real bound proof

Command:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-finalrepair-uv-cache /opt/homebrew/bin/uv run pytest tests/unit/deploy/test_native_bootstrap.py::test_production_bootstrap_target_signer_uses_bound_keychain_private_key -q
```

Observed RED output:

```console
F                                                                        [100%]
=================================== FAILURES ===================================
___ test_production_bootstrap_target_signer_uses_bound_keychain_private_key ____
>       sample = sampler.sample(b"r" * 32)
E       RuntimeError: trusted bootstrap unavailable
=========================== short test summary info ============================
FAILED tests/unit/deploy/test_native_bootstrap.py::test_production_bootstrap_target_signer_uses_bound_keychain_private_key
1 failed, 1 warning in 0.88s
```

### Follow-up production changes

- `native/preflight-bootstrap/main.c`
  - Added native owner-kit file opening that requires a nofollow regular file, owner uid, one link, exact 0600 mode, and bounded size before descriptor handoff.
  - Added native authorization-binding validation before runtime materialization: the launcher now hashes the retained candidate manifest descriptor and requires the owner authorization payload to name the same candidate manifest, source-policy, runtime-manifest, and runtime-tar digests and to carry the bootstrap purpose, external-owner credential, and canonical signature field.
  - Added native runtime id and `python_executable_path` extraction from the verified runtime manifest.
  - Added privileged runtime materialization before Python: the launcher now requires uid 0, creates a fresh `/tmp/tuntun-preflight-runtime.*` parent, extracts the retained/digest-verified tar with fixed `/usr/bin/tar` under closed env, sets root ownership and non-writable modes on the runtime root/bin/Python path, fsyncs directories, reopens the materialized Python path, verifies root ownership/non-writability/digest, and executes only that materialized path.
  - The launcher no longer builds `execve()` from `argv[1]/preflight-runtime/bin/python3.12`; candidate-path Python is not executed.
- `apps/core/src/tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c`
  - Mirrored the native C source changes for packaged-source parity.
- `apps/core/src/tuntun_core/deploy/native_bootstrap.py`
  - `_ProductionExternalTargetSigner.sign()` now reads the target private key from the dedicated keychain service/account `tuntun.local-presence.target-private-key/tuntun.local-presence.target-signing.v1`, loads a P-256 private key, verifies its public DER exactly matches the owner-trust `target_public_key_der`, and returns an ECDSA-SHA256 signature over the sampler payload.
  - Fail-closed behavior is preserved for wrong payload type, missing provider/getter, missing or non-bytes key material, non-P-256 keys, parse failures, and private/public key mismatch.
- `security/phase1-preflight-source-policy-v1.json`
  - Updated `native_bootstrap_source_sha256` to `6ede8a2621b09ad50ec85bcffd4fee181257559724e672ad7b99edaf8726ba34`.
- `apps/core/src/tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json`
  - Mirrored the source policy update and canonical no-trailing-newline form.
- `tests/unit/deploy/test_native_bootstrap.py`
  - Added the self-consistent hostile candidate regression.
  - Added the deployable production signer proof regression.

### Follow-up GREEN verification

Focused self-consistent hostile-candidate regression:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-finalrepair-uv-cache /opt/homebrew/bin/uv run pytest tests/unit/deploy/test_native_bootstrap.py::test_registered_native_bootstrap_rejects_self_consistent_unauthorized_candidate_before_exec -q
.                                                                        [100%]
1 passed, 1 warning in 4.49s
```

Focused production signer regression:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-finalrepair-uv-cache /opt/homebrew/bin/uv run pytest tests/unit/deploy/test_native_bootstrap.py::test_production_bootstrap_target_signer_uses_bound_keychain_private_key -q
.                                                                        [100%]
1 passed, 1 warning in 2.68s
```

Native bootstrap unit file:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-finalrepair-uv-cache /opt/homebrew/bin/uv run pytest tests/unit/deploy/test_native_bootstrap.py -q
...............                                                          [100%]
15 passed, 1 warning in 10.38s
```

Focused native + clean-bootstrap integration:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-finalrepair-uv-cache /opt/homebrew/bin/uv run pytest tests/unit/deploy/test_native_bootstrap.py tests/integration/deploy/test_clean_bootstrap_preflight.py -q
.................................                                        [100%]
33 passed, 1 warning in 9.74s
```

Broad deploy/security suite:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-finalrepair-uv-cache /opt/homebrew/bin/uv run pytest tests/contract/test_bootstrap_authorization_contract.py tests/contract/test_host_approval_contract.py tests/contract/test_preflight_runtime_contract.py tests/integration/deploy/test_clean_bootstrap_preflight.py tests/integration/deploy/test_descriptor_stable_spawn.py tests/integration/deploy/test_preflight_runtime_build.py tests/unit/deploy/test_host_approval.py tests/unit/deploy/test_trusted_commands.py tests/unit/deploy/test_preflight.py tests/unit/deploy/test_native_bootstrap.py tests/security/test_listener_allowlist.py -q
.................................................                [100%]
128 passed, 1 skipped, 1 warning in 327.68s (0:05:27)
```

Ruff:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-finalrepair-uv-cache /opt/homebrew/bin/uv run ruff check packages/contracts/src/tuntun_contracts/bootstrap_authorization.py packages/contracts/src/tuntun_contracts/host_approval.py packages/contracts/src/tuntun_contracts/preflight_runtime.py scripts/build_preflight_runtime.py apps/core/src/tuntun_core/deploy apps/core/src/tuntun_core/cli/commands/doctor.py tests/contract/test_bootstrap_authorization_contract.py tests/contract/test_host_approval_contract.py tests/contract/test_preflight_runtime_contract.py tests/integration/deploy/test_clean_bootstrap_preflight.py tests/integration/deploy/test_descriptor_stable_spawn.py tests/integration/deploy/test_preflight_runtime_build.py tests/unit/deploy tests/security/test_listener_allowlist.py
All checks passed!
```

mypy:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-finalrepair-uv-cache /opt/homebrew/bin/uv run mypy packages/contracts/src/tuntun_contracts/bootstrap_authorization.py packages/contracts/src/tuntun_contracts/host_approval.py packages/contracts/src/tuntun_contracts/preflight_runtime.py scripts/build_preflight_runtime.py apps/core/src/tuntun_core/deploy apps/core/src/tuntun_core/cli/commands/doctor.py
Success: no issues found in 14 source files
```

Packaged-source parity:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-finalrepair-uv-cache /opt/homebrew/bin/uv run pytest tests/integration/deploy/test_preflight_runtime_build.py::test_preflight_package_resources_match_ceremony_sources -q
.                                                                        [100%]
1 passed, 1 warning in 0.80s
```

Whitespace and artifact hashes:

```console
git diff --check
<no output, exit 0>

shasum -a 256 native/preflight-bootstrap/main.c apps/core/src/tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c security/phase1-preflight-source-policy-v1.json apps/core/src/tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json
6ede8a2621b09ad50ec85bcffd4fee181257559724e672ad7b99edaf8726ba34  native/preflight-bootstrap/main.c
6ede8a2621b09ad50ec85bcffd4fee181257559724e672ad7b99edaf8726ba34  apps/core/src/tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c
254453c8659994ef4b2c3c11ad85fb1b04087291c2c2196c2bb6f6d3980686de  security/phase1-preflight-source-policy-v1.json
254453c8659994ef4b2c3c11ad85fb1b04087291c2c2196c2bb6f6d3980686de  apps/core/src/tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json
```

Private-data verifier:

```console
UV_CACHE_DIR=/private/tmp/tuntun-task1-finalrepair-uv-cache /opt/homebrew/bin/uv run python scripts/verify_private_data.py .
/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-task1-preflight: git-inventory-timeout
```

Status: still incomplete/not passing for private-data verification due the repo git-inventory timeout.

### Follow-up self-review and residuals

- The self-consistent hostile candidate regression now passes: candidate-owned release-manifest digest values alone no longer authorize candidate Python.
- The native launcher now verifies owner authorization field bindings before Python and executes the materialized runtime path rather than the candidate runtime path.
- The production target proof signer is deployable against the existing dedicated keychain service/account and is covered by a real ECDSA verification in the test.
- Residual: native C still does not perform full Ed25519 owner-signature verification or fresh P-256 target proof verification itself. Those cryptographic checks still happen in the Python verifier, but that Python now starts from the native-materialized root-owned runtime path rather than from the candidate path.
- Residual: local non-root tests prove fail-closed/no-candidate-exec behavior; they do not exercise the uid-0 native tar extraction success path end to end.
- Residual: `/usr/bin/tar` is used as the fixed native materialization extractor. The launcher runs it under closed env and with the retained digest-verified tar descriptor, then reopens/verifies materialized Python, but it does not independently parse and verify every tar inventory entry in C.
- Residual: cross-platform native launcher behavior was not executed on Linux x86_64 or macOS x86_64 in this local run.
- Residual: private-data verifier remains blocked by `git-inventory-timeout`.
