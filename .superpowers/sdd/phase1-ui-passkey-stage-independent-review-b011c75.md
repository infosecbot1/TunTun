# Independent review: Phase 1 UI + production passkey staging candidate

Date: 2026-09-07T05:39:48+08:00
Reviewer: Codex sub-agent `/root/ui_combined_independent_review_55x`
Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-ui-passkey-stage`
Branch: `integration/phase1-ui-passkey-stage`
Reviewed HEAD: `b011c7516fcf17d63783ab022fb1c657db0bd6fb`
Reviewed range: `f3bbfdbc1d22ca54cde2f0da4c5acc97f27320d3..b011c7516fcf17d63783ab022fb1c657db0bd6fb`

## Verdict

APPROVED for the combined Phase 1 UI + production passkey staging candidate on the current owner-approved Darwin arm64 Phase 1 host scope.

I found no P0/P1 issues in the reviewed range. The previously reported UI P1s are resolved, the passkey/API composition remains fail-closed where uncomposed, the admin client and generated OpenAPI surface are in sync, and the cryptography 49 compatibility fix is covered by focused contract tests.

Scope note: this approval does **not** approve moving the release to the household Intel Mac. The repository still explicitly keeps that Intel qualification pending: `docs/operations/sqlcipher-compatibility.md:7`, `docs/operations/sqlcipher-compatibility.md:41`, and `docs/operations/sqlcipher-compatibility.md:43` say the complete SQLCipher/WebAuthn runtime must still be built and exercised on the target Intel Mac. `README.md:51` and `README.md:63` frame Intel macOS as mandatory distribution evidence, while the active Phase 1 household-validation host is Darwin arm64. I therefore treated Intel release as outside this staging verdict, not as a candidate blocker.

## Materials reviewed

- Repo instructions: no `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.agents`, or `.codex` instruction file was present in the target worktree.
- Prior review reports:
  - `.superpowers/sdd/ui-repair-final-review-3fe064a.md`
  - `.superpowers/sdd/ui-repair2-report.md`
  - `.superpowers/sdd/phase1-passkey-independent-review-1fe67e1.md`
- Complete diff from `feat/phase1-integration` at `f3bbfdb` through `b011c75`; `git merge-base HEAD feat/phase1-integration` resolved to `f3bbfdbc1d22ca54cde2f0da4c5acc97f27320d3`.
- Current Web Interface Guidelines were consulted from `https://raw.githubusercontent.com/vercel-labs/web-interface-guidelines/main/command.md` for accessibility and UI polish checks.

## Blocking findings

None.

## Key review results

### Latest UI fixes

The two blocking issues from `.superpowers/sdd/ui-repair-final-review-3fe064a.md` are fixed and covered by browser tests.

- The Phase 1 management browser test now asserts the canonical seven privacy-effect labels instead of the older three-label subset: `tests/e2e/phase1-management.spec.ts:100` through `tests/e2e/phase1-management.spec.ts:106` cover Conversation capture, Tuntun Home dispatch, Camera outcomes, Room media display, Private AI/desktop/robot, Remote plugin, and Shared display projection.
- The deterministic reference snapshot path now waits for Core evidence before capture: `tests/e2e/admin-a11y-localization.spec.ts:271` checks `Core evidence loaded`, and the committed snapshot records that state at `tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt:9`.
- The focused browser rerun passed all 38 tests, including the reference snapshot, Phase 1 management privacy-safe routes, 320px/200% zoom coverage, reduced-motion permutations, and the privacy-access route.

### Passkey integration and API/client compatibility

The combined branch wires the composed passkey read surface into both the backend and admin UI without widening the uncomposed mutation/SSE/LAN surfaces.

- Backend read composition includes `/api/v1/credentials/passkeys` in `_COMPOSED_READ_PATHS`: `apps/core/src/tuntun_core/api/routes/owner_reads.py:93` and `apps/core/src/tuntun_core/api/routes/owner_reads.py:100`.
- Backend capabilities stay truthful/fail-closed for the current production composition: `mutation_paths == []`, `event_stream_paths == []`, `lan_https_available is False`, `owner_search_available is True`, and `feature_manifest_available is False` are asserted in `tests/integration/api/test_owner_app_composition.py:827` through `tests/integration/api/test_owner_app_composition.py:831`.
- Admin management reads include passkeys at `apps/admin/src/api/owner-console-client.ts:84` and map the read into app state at `apps/admin/src/app.tsx:86`.
- Passkey inventory is rendered as an owner-safe management section at `apps/admin/src/app.tsx:2031`, with empty-state copy at `apps/admin/src/app.tsx:2035`, capability labels at `apps/admin/src/app.tsx:2044`, and elided credential identifiers at `apps/admin/src/app.tsx:2048`.
- The admin client validates passkey list shape and item shape at `apps/admin/src/api/owner-console-client.ts:1289`, `apps/admin/src/api/owner-console-client.ts:1291`, and `apps/admin/src/api/owner-console-client.ts:1316`.
- Admin passkey login uses the browser credential API at `apps/admin/src/api/owner-console-client.ts:475`, and tests assert token material stays out of `localStorage` and `sessionStorage`: `apps/admin/src/api/owner-console-client.test.ts:214`, `apps/admin/src/api/owner-console-client.test.ts:215`, plus browser smoke coverage in `tests/e2e/admin-auth.spec.ts:11` and `tests/e2e/admin-auth.spec.ts:21`.
- Generated OpenAPI remained in sync after regenerating `apps/admin/src/api/generated/admin-v1.ts`; `git diff --exit-code -- apps/admin/src/api/generated/admin-v1.ts packages/contracts/openapi/admin-v1.yaml` produced no diff.

### Privacy-copy correctness

The audited English privacy copy now distinguishes independent Core-reported privacy effects, and the browser route confirms those planes independently. Hindi automated regression evidence is present and appropriately scoped.

- Canonical privacy effects include `shared_display_projection` in the operational DTO registry: `apps/core/src/tuntun_core/api/operational_dtos.py:59` through `apps/core/src/tuntun_core/api/operational_dtos.py:66`.
- The DTO validator rejects incomplete or reordered effect registries: `apps/core/src/tuntun_core/api/operational_dtos.py:254`.
- Hindi regression documentation states the automated evidence and its limit plainly: `docs/evidence/admin-hindi-localization-regression.md:8` covers the known legacy Hinglish-token rejection, and `docs/evidence/admin-hindi-localization-regression.md:10` says this is not a professional translator signoff.
- The source test rejects known legacy Hinglish tokens in the audited subset at `apps/admin/src/i18n.test.ts:101` through `apps/admin/src/i18n.test.ts:108`.

No blocking privacy-copy issue remains for staging. A professional Hindi content signoff remains a non-blocking release-process note unless the release claim itself says professional review has already happened.

### Deterministic browser snapshots and accessibility

The admin UI passes the current focused a11y/localization matrix after installing the missing local Playwright Chromium browser.

- Matrix coverage passed for English/Hindi, light/dark, wide/narrow 320px at 200% zoom, active/no-op states, and reduced/no-preference motion.
- The prepared-action dialog focus trap/restoration test passed.
- The mixed English/Hindi 320px/200% zoom owner-search reachability test passed.
- The reference route snapshot test passed and writes no private data.
- Static review found appropriate landmarks, a skip link, live-status messaging, semantic route links/buttons, labeled form controls, reduced-motion CSS, focus-visible styling, forced-colors handling, and no `transition: all`.

### Cryptography 49 compatibility fix

The `b011c75` compatibility commit is correct and tested.

- Edge dependency policy is now `cryptography>=49,<50`: `apps/edge/pyproject.toml:6`, mirrored in `tests/ci/test_workflow_policy.py:321`.
- The Reachy forging/mutable Ed25519 test keys now provide `__deepcopy__`, matching cryptography 49 behavior: `tests/contract/reachy/test_control_protocol.py:91`, `tests/contract/reachy/test_control_protocol.py:118`, and `tests/contract/reachy/test_foundation_reachy_port.py:123`.
- `docs/operations/sqlcipher-compatibility.md:39` through `docs/operations/sqlcipher-compatibility.md:44` correctly separates the historical SQLCipher probe from the current WebAuthn runtime dependency on `webauthn==3.0.0` and `cryptography>=49,<50`.
- Focused Reachy and workflow-policy tests passed inside the 311-test backend gate.

## Verification evidence

Environment setup notes:

- Initial admin Vitest invocation found `node_modules` missing (`vitest: command not found`). I installed the locked workspace dependencies with `pnpm install --frozen-lockfile --store-dir /private/tmp/phase1-ui-passkey-review-pnpm-store`.
- Initial backend `uv` run needed network for missing wheels and was rerun with network access. The rerun installed workspace packages, including `cryptography 49.0.0` and `webauthn 3.0.0`.
- Initial Playwright run failed before app launch because Chromium headless shell was not installed at `/Users/smishra9/Library/Caches/ms-playwright/chromium_headless_shell-1187/chrome-mac/headless_shell`. I installed Chromium with `pnpm --filter @tuntun/admin exec playwright install chromium`, then reran the exact suite successfully. I do not count the missing-browser failure as product evidence.

Passing checks:

- `git diff --check f3bbfdb..HEAD` — PASS.
- `git show --check --format=short HEAD` — PASS.
- `pnpm --filter @tuntun/admin test -- src/admin-root.test.tsx src/app.test.tsx src/i18n.test.ts src/api/owner-console-client.test.ts ../../tests/unit/admin/bounded-event-stream.test.ts ../../tests/unit/admin/client.test.ts ../../tests/unit/admin/status-events.test.ts` — PASS, 112 tests.
- `uv --cache-dir /private/tmp/phase1-ui-passkey-review-uv-cache run --all-packages --all-extras pytest tests/contract/test_owner_admin_dtos.py tests/contract/test_owner_api_contract.py tests/contract/test_owner_operational_dtos.py tests/integration/api/test_owner_app_composition.py tests/ci/test_workflow_policy.py tests/contract/reachy/test_control_protocol.py tests/contract/reachy/test_foundation_reachy_port.py -q` — PASS, 311 tests, 1 unrelated LangChain deprecation warning.
- `uv --cache-dir /private/tmp/phase1-ui-passkey-review-uv-cache run --all-packages --all-extras pytest tests/security/test_webauthn_ceremony.py tests/integration/api/test_owner_auth_routes.py tests/integration/storage/test_webauthn_persistence.py tests/integration/storage/test_production_owner_passkeys.py -q` — PASS, 54 tests, 1 unrelated LangChain deprecation warning.
- `uv --cache-dir /private/tmp/phase1-ui-passkey-review-uv-cache run --all-packages --all-extras python scripts/generate_openapi.py --check` — PASS.
- `uv --cache-dir /private/tmp/phase1-ui-passkey-review-uv-cache run --all-packages --all-extras ruff check apps/core/src/tuntun_core/api/operational_dtos.py apps/core/src/tuntun_core/api/owner_admin_dtos.py apps/core/src/tuntun_core/api/owner_reads.py apps/core/src/tuntun_core/api/routes/owner_reads.py tests/contract/test_owner_admin_dtos.py tests/contract/test_owner_operational_dtos.py tests/integration/api/test_owner_app_composition.py tests/ci/test_workflow_policy.py tests/contract/reachy/test_control_protocol.py tests/contract/reachy/test_foundation_reachy_port.py` — PASS.
- `uv --cache-dir /private/tmp/phase1-ui-passkey-review-uv-cache run --all-packages --all-extras mypy apps/core/src/tuntun_core/api/operational_dtos.py apps/core/src/tuntun_core/api/owner_admin_dtos.py apps/core/src/tuntun_core/api/owner_reads.py apps/core/src/tuntun_core/api/routes/owner_reads.py` — PASS.
- `pnpm --filter @tuntun/admin typecheck` — PASS.
- `pnpm --filter @tuntun/admin lint` — PASS.
- `pnpm --filter @tuntun/admin build` — PASS.
- `pnpm --filter @tuntun/admin run generate:openapi` followed by `git diff --exit-code -- apps/admin/src/api/generated/admin-v1.ts packages/contracts/openapi/admin-v1.yaml` — PASS, no generated-client drift.
- `uv --cache-dir /private/tmp/phase1-ui-passkey-review-uv-cache run --all-packages --all-extras python scripts/verify_private_data.py apps/admin/dist` — PASS.
- `node -e` WebCrypto spot-check for non-extractable P-256 private key plus exportable public JWK — PASS (`publicKey.extractable === true`, `privateKey.extractable === false`, `export ok`).
- `pnpm --filter @tuntun/admin exec playwright test e2e/admin-a11y-localization.spec.ts e2e/privacy-access.spec.ts e2e/phase1-management.spec.ts --project=chromium` — PASS after installing local Chromium, 38 tests.
- `pnpm --filter @tuntun/admin exec playwright test e2e/admin-auth.spec.ts --project=chromium` — PASS, 1 test.

The repeated `pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable` line appeared in shell output but did not affect test execution.

## Non-blocking notes

- Intel Mac release qualification remains pending by design and is not approved by this report.
- Professional Hindi signoff remains pending before claiming professional translation/review; the current automated regression evidence is correctly scoped.
- Minor Web Interface Guidelines polish remains: the search, hard-limit, and restore-confirmation inputs are labeled but do not consistently include `name`/`autocomplete` metadata (`apps/admin/src/app.tsx:874`, `apps/admin/src/app.tsx:1705`, `apps/admin/src/app.tsx:2224`), and pending strings still use `...` instead of a single ellipsis character in `apps/admin/src/i18n.ts:203`, `apps/admin/src/i18n.ts:244`, `apps/admin/src/i18n.ts:493`, and `apps/admin/src/i18n.ts:534`. These are P3 polish issues, not staging blockers.

## Hygiene

- I made no implementation edits.
- I did not modify README, push, merge, or stage unrelated files.
- Before adding this report, `git status --short --branch --ignored=no` was clean on `integration/phase1-ui-passkey-stage`.
