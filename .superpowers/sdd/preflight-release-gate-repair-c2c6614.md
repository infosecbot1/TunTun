# Phase 1 production preflight repair evidence — c2c6614 stage

Date: 2026-09-07
Branch: `integration/phase1-preflight-stage-c2c6614`
Rejected candidate reviewed in: `.superpowers/sdd/preflight-independent-review-c2c6614-stage-6714581.md`

## Repairs

- Fixed stale owner OpenAPI release-gate expectations by updating the frozen owner route/operation cardinality from 59 to 61 and adding a regression assertion that the generated admin client includes the release preflight `BootstrapAuthorizationRecord` schema.
- Regenerated `apps/admin/src/api/generated/admin-v1.ts` from `packages/contracts/openapi/admin-v1.yaml`, restoring missing generated schemas including `tuntun_contracts.bootstrap_authorization.BootstrapAuthorizationRecord`.
- Fixed stale `core-wheel-smoke` assertions to track current beta package metadata:
  - `tuntun-contracts==0.1.0-beta.1` requirement
  - installed metadata version `0.1.0b1`
  - CLI `version` output `0.1.0-beta.1`
- Extended `core-wheel-smoke` to assert the packaged SQLCipher migration head is current:
  - `0010_production_webauthn.py`
  - alembic head `0010_production_webauthn`
  - `webauthn_credentials` table presence
- Closed the native CTAP2 pre-spawn cleanup gap by closing the external credential transport fd and boundedly terminating the proxy on the two post-open argument-rendering failures before Python handoff.
- Updated the canonical source policy native bootstrap hash and mirrored the native/source-policy artifacts into the packaged core artifacts.

## TDD red checks

- `pytest tests/contract/test_owner_api_openapi.py -q --tb=short` initially failed stale `59` cardinality assertions against the current 61-route surface.
- New `test_generated_admin_client_includes_release_preflight_authorization_schema` failed before client regeneration because `BootstrapAuthorizationRecord` was absent from the generated TypeScript client.
- New `test_core_wheel_smoke_assertions_track_beta_package_metadata` failed while `Makefile` still asserted `0.1.0.dev0`.
- New `test_core_wheel_smoke_assertions_track_packaged_migration_head` failed while `Makefile` still asserted the `0009_lifecycle_action_results` head.
- New `test_native_bootstrap_source_cleans_ctap2_proxy_after_post_open_argument_failures` failed before native cleanup was added to both post-open error exits.

## Green verification

- `pytest tests/contract/test_owner_api_openapi.py tests/contract/test_preflight_runtime_contract.py tests/contract/test_bootstrap_authorization_contract.py tests/contract/test_host_approval_contract.py tests/contract/test_v1_fixtures.py tests/contract/test_v1_types_and_ports.py tests/contract/test_contract_generators.py -q --tb=short` — `278 passed, 3 skipped, 1 warning in 1462.99s`.
- `pytest tests/integration/deploy/test_clean_bootstrap_preflight.py tests/integration/deploy/test_preflight_runtime_build.py tests/integration/deploy/test_descriptor_stable_spawn.py tests/unit/deploy/test_trusted_commands.py tests/unit/deploy/test_preflight.py tests/security/test_listener_allowlist.py tests/security/test_webauthn_ceremony.py tests/integration/storage/test_webauthn_persistence.py tests/integration/storage/test_production_owner_passkeys.py -q --tb=short` — `124 passed, 1 skipped, 1 warning in 3112.60s`.
- `pytest tests/unit/test_package_smoke.py -q --tb=short` — `6 passed, 1 warning in 2.01s`.
- `pytest tests/unit/deploy/test_native_bootstrap.py -q --tb=short` — `64 passed, 1 warning in 170.04s`.
- `make core-wheel-smoke` — passed after network-enabled dependency resolution; installed `tuntun-contracts==0.1.0b1` and `tuntun-core==0.1.0b1`.
- `python scripts/generate_openapi.py --check` — passed.
- `python scripts/generate_contract_fixtures.py --check` — passed.
- `python scripts/generate_schemas.py --check` — passed.
- `openapi-typescript packages/contracts/openapi/admin-v1.yaml -o /private/tmp/tuntun-admin-v1-repair-final.ts` plus `cmp /private/tmp/tuntun-admin-v1-repair-final.ts apps/admin/src/api/generated/admin-v1.ts` — passed.
- `ruff format --check tests/contract/test_owner_api_openapi.py tests/unit/test_package_smoke.py tests/unit/deploy/test_native_bootstrap.py` — passed.
- `ruff check .` — passed.
- `mypy apps/core/src apps/edge/src packages/contracts/src packages/testing/src` — passed.
- Admin client gates:
  - `tsc --noEmit` — passed.
  - `eslint --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin tests/e2e tests/ui --max-warnings 0` — passed.
  - `vitest run ../../tests/unit/admin` — `5 passed`, `66 tests passed`.
  - `vite build` — passed.
  - `python scripts/verify_private_data.py apps/admin/dist` — `private-data scan: PASS`.
- Native/static gates:
  - `cc -DTUNTUN_NATIVE_BOOTSTRAP_CLOSED_STATIC_CRYPTO=1 -Wall -Wextra -Werror -fsyntax-only native/preflight-bootstrap/main.c` — passed.
  - `cc -DTUNTUN_PREFLIGHT_BRIDGE_LIBRARY=1 -Wall -Wextra -Werror -fsyntax-only native/preflight-spawn/preflight_spawn.c` — passed.
  - Native bootstrap linked with OpenSSL static crypto on local macOS arm64 — passed.
  - Source and packaged native bootstrap hashes match: `20438ab6d3977ffa4bb81cadb36812bdf71e35df1f65e558c4f3ca69b95137f1`.
  - Source and packaged source-policy hashes match: `84931e33a645cce2f94917a341278b6487ead6c60f953e8073afcca1d45e0630`.
  - `PreflightSourcePolicyV1` canonical parse/round-trip of `security/phase1-preflight-source-policy-v1.json` — passed.
- `git diff --check` — passed.

## Residuals not repaired

- Global format debt remains out of scope: `ruff format --check .` still fails on unrelated files with `47 files would be reformatted, 728 files already formatted`.
- The pnpm ignored-builds policy residual from the independent review was not changed. A fresh `pnpm install --frozen-lockfile` recheck was stopped because pnpm prompted to remove and reinstall existing module directories; no dependency-policy workaround was committed.
- Physical/device matrix checks remain unexecuted here: real FIDO/CTAP2 hardware, Intel macOS runtime, and Linux runtime.
- No README files were touched; no push or merge was performed.
