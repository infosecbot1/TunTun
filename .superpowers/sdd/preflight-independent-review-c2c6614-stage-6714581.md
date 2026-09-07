# Independent review: Phase-1 production preflight candidate c2c6614 and stage 6714581

Date: 2026-09-07

Reviewed worktrees:

- Candidate: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-task1-preflight`
- Stage: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-preflight-stage-c2c6614`

Exact revisions:

- Candidate: `c2c66147d8cde4aacc64c547bdabc6f6b4a703be`
- Stage: `6714581396ce1070d6a7e543a71d97dfbd97a56e`

## Verdict

REJECTED for candidate `c2c6614` and stage `6714581`.

The prior security P1s that motivated the repair series appear substantively closed in code and in focused tests: the clean-bootstrap path no longer trusts a process-local/keychain target signer, binds the native CTAP2 sampler to the enrolled owner credential, issues a fresh one-use target-proof challenge before command execution, enforces one 45s CTAP2 transaction deadline through INIT/CBOR/KEEPALIVE, and executes trusted commands from descriptor-held prepared commands rather than rereading mutable paths.

However, I found release/check-gate failures in the reviewed revisions. Those are blocking for a production-preflight approval even though they are not the old cryptographic P1s.

## Findings

### P0

None found.

### P1

1. **The owner OpenAPI contract/generator gate is stale in the combined stage.**

   Evidence:

   - `tests/contract/test_owner_api_openapi.py` fails two contract tests. The generated document equals `OWNER_API_V1_ROUTES`, but the frozen assertions still require 59 operations while the current route registry has 61.
   - The failing assertions are `tests/contract/test_owner_api_openapi.py:77` and `tests/contract/test_owner_api_openapi.py:94`.
   - A locked admin-client regeneration with `openapi-typescript 7.9.1` differs from the checked-in `apps/admin/src/api/generated/admin-v1.ts`. The checked-in client has no `BootstrapAuthorizationRecord`; the regenerated client adds `tuntun_contracts.bootstrap_authorization.BootstrapAuthorizationRecord` at generated line 3843.
   - `packages/contracts/openapi/admin-v1.yaml` is modified in the stage diff, so the missing generated client update is in the integration surface being reviewed.

   Impact:

   - `make test-contract` / the owner OpenAPI contract suite cannot pass as-is.
   - `scripts/generate_openapi_client.sh` would also fail its final `git diff --exit-code` because the admin generated client is stale.

2. **The core wheel smoke release check is stale after the beta version bump.**

   Evidence:

   - `make core-wheel-smoke` builds the beta packages but exits non-zero from an embedded `AssertionError`.
   - `apps/core/pyproject.toml` now declares `version = "0.1.0-beta.1"` and `tuntun-contracts==0.1.0-beta.1`; `packages/contracts/pyproject.toml` also declares `0.1.0-beta.1`; `apps/core/src/tuntun_core/__init__.py` reports `0.1.0-beta.1`.
   - The built core wheel metadata normalizes this as `Version: 0.1.0b1` and `Requires-Dist: tuntun-contracts==0.1.0-beta.1`.
   - `Makefile:90` still asserts `"tuntun-contracts==0.1.0.dev0"`, `version("tuntun-contracts") == "0.1.0.dev0"`, and CLI `version` output `"0.1.0.dev0\n"`.

   Impact:

   - The canonical core package-content smoke in `make check` cannot pass for the reviewed candidate/stage.
   - A release reviewer cannot distinguish a true package-content regression from a stale smoke without manual diagnosis.

### P2

1. **Global format check has unrelated repository drift.**

   Evidence:

   - `ruff check .` passes globally.
   - `ruff format --check .` reports 48 files that would be reformatted, including files outside the preflight candidate surface.
   - A scoped format check over the 36 changed preflight/contract/generator Python files passes.

   Impact:

   - Not a preflight security blocker, but a top-level `format`/`check` story remains noisy.

2. **Fresh `pnpm install --frozen-lockfile` exits non-zero under pnpm's ignored-build-script policy.**

   Evidence:

   - The lockfile install downloaded and linked all packages, then exited with `ERR_PNPM_IGNORED_BUILDS` for `esbuild@0.25.12`.
   - I did not commit pnpm's attempted `allowBuilds` placeholder edit.
   - Direct Node-side checks still passed with the bundled Node path: TypeScript, ESLint, Vitest, and Vite build.

   Impact:

   - Fresh bootstrap/CI ergonomics are brittle until the project records an explicit esbuild build-policy decision.

3. **Native CTAP2 proxy cleanup is mostly fixed but not total on pre-spawn native failure paths.**

   Evidence:

   - Normal Python CLI handoff reaps the native CTAP2 proxy in `native_bootstrap_cli.py:94-95`.
   - `tuntun_open_ctap2_hid_transport()` cleans up the child if `tuntun_clear_cloexec()` fails (`native/preflight-bootstrap/main.c:2086-2089`).
   - After `external_credential_fd` is opened, native failures while rendering fd/proxy-pid arguments return `70` without calling `tuntun_terminate_ctap2_proxy_bounded()` (`native/preflight-bootstrap/main.c:3747-3769`). The final successful path delegates cleanup to Python.

   Impact:

   - This is not an execution-bypass issue, but it can leave a short-lived orphan proxy on rare native argument-formatting failure paths.

## Prior P1 closure review

### Enrolled owner credential binding

Closed in the reviewed code.

- Native opens `${geteuid home}/.tuntun/bootstrap-owner-credential-v1.json` through the owner-kit file validator (`native/preflight-bootstrap/main.c:1639-1667`).
- Python parses the enrolled credential strictly from the inherited fd, including schema, owner credential ID, target ID, owner public key, target public key, CTAP2 credential ID, sign-count floor, UV requirement, and validity window (`apps/core/src/tuntun_core/deploy/native_bootstrap.py:1195-1281`).
- `_NativeCTAP2ExternalOwnerAuthority.open_bound_credential()` rejects mismatched owner credential ID, target ID, owner public key, target public key, or validity interval before creating the sampler (`native_bootstrap.py:1296-1324`).
- Focused tests cover rejecting absent/stale/substituted records and forged kits before any CTAP2 request.

### Absolute 45s CTAP2 deadline across INIT/CBOR/KEEPALIVE

Closed at the Python CTAP2 transaction boundary.

- `_CTAP2HIDTransport.cbor()` creates one transaction deadline and passes it through optional INIT plus CBOR (`native_bootstrap.py:291-300`).
- `_call()`, `_send()`, and `_receive()` preserve the same deadline (`native_bootstrap.py:305-404`), and KEEPALIVE packets are skipped without resetting that deadline (`native_bootstrap.py:379-380`).
- `test_ctap2_hid_transport_bounds_keepalive_transaction` covers deadline exhaustion while KEEPALIVE continues.

Residual note: the Darwin C proxy still uses a five-second per-report read timeout (`native/preflight-bootstrap/main.c:1927-1942`). That does not extend the Python 45s transaction deadline, but real-token compatibility should be proven in the physical gate.

### Cryptographic target proof before execution

Closed in code and focused tests.

- Clean bootstrap opens the bound external sampler, loads owner presence, issues a fresh target-proof challenge, verifies the target sample, and only then constructs the verifier and runs preflight commands (`bootstrap_preflight.py:863-915`).
- Challenge binding includes authorization record hash, candidate commit/tree/manifest hashes, source-policy hash, runtime manifest/tar hashes, owner credential ID, owner-presence receipt hash, target ID, target public-key hash, one-use nonce, and random nonce (`bootstrap_preflight.py:312-378`).
- Challenge consumption is one-use and fail-closed (`bootstrap_preflight.py:388-408`).
- CTAP2 sample verification checks WebAuthn type/origin/challenge/RP hash, user presence, optional user verification, sign-count advancement, P-256 public key, and ECDSA signature over authenticator data plus client-data hash (`bootstrap_preflight.py:130-252`).
- Native C verifies signed owner authorization and owner presence/target-proof material before opening CTAP2 and spawning Python (`native/preflight-bootstrap/main.c:2160-2628`).
- Focused tests cover forged owner authorization, missing/bogus target proof, replayed target assertion, wrong target key, and "commands must not run" before external proof succeeds.

### Descriptor-held prepared command boundary / no path reread TOCTOU

Substantively closed.

- Native descriptor handoff requires native launcher path+fd, manifest fd, owner-kit fds, enrolled credential fd, runtime root/manifest/source-policy/runtime-python fds, and closes them when the context exits (`native_bootstrap.py:1435-1523`).
- Runtime closure capture opens paths with `O_NOFOLLOW`, validates named-vs-opened identity, validates expected kind/mode/size/digest, and revalidates retained fds (`trusted_commands.py:123-218`).
- `TrustedCommandRegistry.open()` captures the runtime closure and checks platform, fixed executable inventory, source-policy digest, runtime manifest, and expected execution closure (`trusted_commands.py:493-538`).
- `TrustedCommandRegistry.prepare()` opens retained executable handles and creates a `PreparedCommand`; `CommandRunner.run()` executes the prepared command through `native_spawn.spawn_verified()` with a closed env and timeout (`trusted_commands.py:569-626`).
- Linux execution uses retained descriptor semantics; Darwin uses the native spawn bridge with suspended-process CodeDirectory/vnode checks before SIGCONT, covered by descriptor-stability tests.

### Conflict resolution preserving production WebAuthn and controlled-search fixtures/contracts

Partially closed.

- Conflict resolution preserved `0010_production_webauthn.py`, native preflight package artifacts, `release_preflight.json`, `search.json`, and the expected release-preflight/search fixture groups.
- Tests passed for production WebAuthn persistence/ceremony and controlled-search workflow preservation.
- The remaining OpenAPI route-count/client-generation failures above are integration-stage contract freshness failures and are the reason this review is rejected.

## Verification evidence

Environment/setup:

- `uname -a` -> `Darwin SGWL-OLM-057969 25.6.0 ... RELEASE_ARM64_T6030 arm64`.
- `git rev-parse HEAD` in stage -> `6714581396ce1070d6a7e543a71d97dfbd97a56e`.
- `git -C ...phase1-task1-preflight rev-parse HEAD` -> `c2c66147d8cde4aacc64c547bdabc6f6b4a703be`.
- `git status --short --branch` was clean before writing this report in both candidate and stage worktrees.
- Python dependencies: `env UV_CACHE_DIR=/private/tmp/tuntun-preflight-review-uv-cache /opt/homebrew/bin/uv sync --all-packages --frozen` succeeded after sandbox DNS escalation.
- Node dependencies: `pnpm install --frozen-lockfile --store-dir /private/tmp/tuntun-preflight-review-pnpm-store` linked packages but exited `ERR_PNPM_IGNORED_BUILDS` for `esbuild@0.25.12`; direct Node checks below were run with bundled Node on PATH.

Focused and combined tests:

- `.venv/bin/pytest tests/unit/deploy/test_native_bootstrap.py -q --tb=short` -> `63 passed, 1 warning in 241.11s`.
- `.venv/bin/pytest tests/integration/deploy/test_clean_bootstrap_preflight.py -q --tb=short` -> `35 passed, 1 warning in 23.62s`.
- `.venv/bin/pytest tests/unit/deploy/test_trusted_commands.py tests/integration/deploy/test_descriptor_stable_spawn.py tests/integration/deploy/test_preflight_runtime_build.py -q --tb=short` -> `30 passed, 1 skipped, 1 warning in 1005.62s`.
- `.venv/bin/pytest tests/contract/test_preflight_runtime_contract.py tests/contract/test_bootstrap_authorization_contract.py tests/contract/test_host_approval_contract.py tests/contract/test_v1_fixtures.py tests/contract/test_v1_types_and_ports.py tests/contract/test_contract_generators.py -q --tb=short` -> `267 passed, 3 skipped, 1 warning in 740.45s`.
- `.venv/bin/pytest tests/unit/test_package_smoke.py tests/unit/test_cli.py tests/security/test_listener_allowlist.py tests/security/test_webauthn_ceremony.py tests/integration/storage/test_webauthn_persistence.py tests/integration/storage/test_production_owner_passkeys.py tests/contract/search/test_search_contracts.py tests/integration/search/test_controlled_search_workflow_composition.py tests/unit/search/test_mode_policy.py tests/unit/search/test_route_adapter_authorization.py -q --tb=short` -> `115 passed, 1 warning in 319.06s`.
- `.venv/bin/pytest tests/unit/deploy/test_host_approval.py tests/unit/deploy/test_preflight.py tests/contract/test_strict_models.py -q --tb=short` -> `57 passed, 1 warning in 1.67s`.
- `.venv/bin/pytest tests/contract/test_owner_api_openapi.py -q --tb=short` -> `2 failed, 8 passed, 1 warning in 33.31s`; failures are the stale `59` route-count assertions.

Python lint/type/generators:

- `.venv/bin/ruff check .` -> `All checks passed!`
- `.venv/bin/ruff format --check .` -> failed; `48 files would be reformatted, 727 files already formatted`.
- Scoped preflight format: `.venv/bin/ruff format --check` over the 36 changed preflight/contract/generator Python files -> `36 files already formatted`.
- `.venv/bin/mypy apps/core/src apps/edge/src packages/contracts/src packages/testing/src` -> `Success: no issues found in 340 source files`.
- `.venv/bin/python scripts/generate_contract_fixtures.py --check` -> exit 0.
- `.venv/bin/python scripts/generate_schemas.py --check` -> exit 0.
- `.venv/bin/python scripts/generate_openapi.py --check` -> exit 0.

Admin/Node checks:

- `apps/admin/node_modules/.bin/openapi-typescript packages/contracts/openapi/admin-v1.yaml -o /private/tmp/tuntun-admin-v1-review.ts` -> generated successfully; `cmp /private/tmp/tuntun-admin-v1-review.ts apps/admin/src/api/generated/admin-v1.ts` differs at line 3843 / char 132940.
- `node_modules/.bin/tsc --noEmit` from `apps/admin` -> exit 0.
- `apps/admin/node_modules/.bin/eslint --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin tests/e2e tests/ui --max-warnings 0` -> exit 0.
- `node_modules/.bin/vitest run ../../tests/unit/admin` from `apps/admin` -> `5 passed`, `66 tests passed`.
- `node_modules/.bin/vite build` from `apps/admin` -> build succeeded.
- `.venv/bin/python scripts/verify_private_data.py apps/admin/dist` -> `private-data scan: PASS`.

Native/package checks:

- `cc -DTUNTUN_NATIVE_BOOTSTRAP_CLOSED_STATIC_CRYPTO=1 -Wall -Wextra -Werror -fsyntax-only native/preflight-bootstrap/main.c` -> exit 0.
- `cc -DTUNTUN_PREFLIGHT_BRIDGE_LIBRARY=1 -Wall -Wextra -Werror -fsyntax-only native/preflight-spawn/preflight_spawn.c` -> exit 0.
- `cc -O2 -g0 -Wall -Wextra -Werror -DTUNTUN_NATIVE_BOOTSTRAP_CLOSED_STATIC_CRYPTO=1 native/preflight-bootstrap/main.c /opt/homebrew/opt/openssl@3/lib/libcrypto.a -framework CoreFoundation -framework IOKit -o /private/tmp/tuntun-preflight-bootstrap-review-c2c6614` -> exit 0.
- `cc -DTUNTUN_PREFLIGHT_BRIDGE_LIBRARY=1 -Wall -Wextra -Werror -dynamiclib native/preflight-spawn/preflight_spawn.c -o /private/tmp/tuntun-preflight-spawn-review-c2c6614.so` -> exit 0.
- `cc -arch x86_64 ... -fsyntax-only` for both native C files -> exit 0.
- `shasum -a 256` parity:
  - `native/preflight-bootstrap/main.c` and packaged `_preflight_artifacts/native/preflight-bootstrap/main.c`: `f6060b07fd096bab9cc5db101ae2a44a3d040ba3d9d6a4e342e3a18c66325073`.
  - `native/preflight-spawn/preflight_spawn.c` and packaged `_preflight_artifacts/native/preflight-spawn/preflight_spawn.c`: `9c384d8d1934d6ba76f309bc724ccdbeb47be152ffa91cfa70b1c36b5cd29467`.
  - `security/phase1-preflight-source-policy-v1.json` and packaged `_preflight_artifacts/security/phase1-preflight-source-policy-v1.json`: `80c59cbf80b8451c5ba1ebf0ffd8ab580ccd12ec9f117ff164b131d805992d17`.
- `.venv/bin/python -m json.tool security/phase1-preflight-source-policy-v1.json` -> exit 0.
- `make privacy-atomic-build-deps` -> succeeded after sandbox DNS escalation; installed `setuptools==80.9.0` and `wheel==0.45.1`.
- `make privacy-atomic-wheel-smoke` -> succeeded, producing `tuntun_privacy_atomic-0.1.0.dev0-cp312-cp312-macosx_11_0_arm64.whl` and reporting `lock_free: true`.
- `uv build --package tuntun-core --out-dir /private/tmp/tuntun-core-review-dist-c2c6614` -> built `tuntun_core-0.1.0b1.tar.gz` and `tuntun_core-0.1.0b1-py3-none-any.whl`.
- `unzip -l /private/tmp/tuntun-core-review-dist-c2c6614/tuntun_core-0.1.0b1-py3-none-any.whl` confirms inclusion of:
  - `tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c`
  - `tuntun_core/_preflight_artifacts/native/preflight-spawn/preflight_spawn.c`
  - `tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json`
- `make core-wheel-smoke` -> failed with `AssertionError` because `Makefile:90` still asserts `0.1.0.dev0` while the candidate/stage packages are `0.1.0-beta.1` / wheel-normalized `0.1.0b1`.

Diff/history checks:

- `git log --oneline --decorate --graph --max-count=16` confirms stage `6714581` sits on report commits over merge `2c5dbea`, whose parents are candidate `c2c6614` and owner-console integration `a9c1c98`.
- `git diff --check a9c1c98..6714581` -> exit 0.
- `git diff --check c2c6614..6714581` -> exit 0.
- The merge conflict files preserve both release-preflight and controlled-search groups/artifacts:
  - `apps/core/pyproject.toml`
  - `scripts/contract_fixture_builders.py`
  - `scripts/generate_contract_fixtures.py`
  - `tests/contract/test_v1_fixtures.py`
  - `tests/contract/test_v1_types_and_ports.py`

## Residual physical gates

I did not run a real production FIDO/CTAP2 ceremony. Local evidence:

- Host is macOS arm64 (`Darwin ... arm64`), not Intel.
- Filtered IOHID inventory checks produced no FIDO/U2F/Yubi/usage-page-61904 matches:
  - `ioreg -r -c IOHIDDevice -l | grep -Ei 'FIDO|U2F|Yubi|Security Key|F1D0'` -> no matches.
  - `ioreg -r -c IOHIDDevice -l | grep -E 'DeviceUsagePage" = 61904|PrimaryUsagePage" = 61904'` -> no matches.

Remaining gates before production approval:

- Real enrolled-owner credential file plus real FIDO/CTAP2 authenticator run on macOS arm64.
- Real macOS Intel runtime execution; this review only performed x86_64 syntax-only native C checks.
- Linux runtime execution/execveat proof on a Linux host, if Linux remains in the production support matrix.

