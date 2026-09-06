# Phase 1 owner UI repair 2 report

Date: 2026-09-06
Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/chat-p1-ui`
Branch: `feat/chat-p1-ui`
Base before repair: `5a4e67c`
Commit range: `5a4e67c..HEAD` after this repair commit

## Status

DONE_WITH_CONCERNS.

The seven fresh owner-UI review blockers were repaired in this lane. The separately noted backend owner_app composition/tooling integration conflicts were not attempted.

## Repairs

1. LAN HTTPS owner sessions now use `Secure`-cookie transport semantics: exact approved private-LAN HTTPS origins, `credentials: "include"`, CSRF header, no Authorization/DPoP, while loopback remains exact localhost HTTP with proof signing, opaque loopback token, fresh DPoP nonce, and `credentials: "omit"`.
2. Step-up handling now supports generated PIN assurance via `/api/v1/auth/step-up/pin`. Recovery assurance is no longer presented as a generic completable browser modal; it renders a distinct local-presence/recovery unavailable ceremony and fails closed in the client API.
3. Status SSE now reconnects with a bounded nonzero production policy, sends `Last-Event-ID`, requires canonical event payloads, validates event ID consistency, deduplicates replayed IDs, and preserves stale-sequence failure behavior.
4. Login/public JSON, authenticated read JSON, mutation responses, and status-event JSON all route through the bounded canonical JCS parser before route-specific runtime validation/projection. Duplicate keys, noncanonical bytes, unsafe numbers, invalid Unicode, excessive depth/container/token counts, and extra route fields are rejected.
5. Privacy UI now consumes independent `privacy_effects` statuses from the runtime DTO/OpenAPI/generated client rather than synthesizing camera/mic/cloud/retention/recorder state from coarse flags. Missing effects fail closed as unavailable/unverified.
6. The authenticated shell now carries required global context affordances: environment, route/breadcrumb, feature-manifest/freshness action, session state, route origin, attention count, persistent shield state, keyboard-accessible route search, and contextual help.
7. Accessibility/localization coverage was expanded for dialog focus trap/restore, keyboard flow, 320px/200% zoom, light/dark, forced colors/high contrast, reduced motion, English/Hindi mixed script, all axe severities, and reference route states.

## RED evidence captured before production edits

- `pnpm --filter @tuntun/admin exec vitest run src/api/owner-console-client.test.ts src/app.test.tsx`
  - New client tests failed because LAN HTTPS sessions were rejected as invalid loopback sessions, PIN step-up threw `step-up factor is unavailable`, SSE reconnect omitted `Last-Event-ID`, and noncanonical read JSON resolved instead of rejecting.
  - New App tests failed because recovery rendered the generic prepared-action modal, global shell context/search/help was absent, privacy rows were synthesized from coarse flags, and dialog focus restore was not implemented.
- `env UV_CACHE_DIR=/private/tmp/tuntun-ui-repair2-uv-cache uv run --all-packages --group dev pytest tests/contract/test_owner_operational_dtos.py::test_privacy_view_requires_independent_effect_statuses -q`
  - Failed because `PrivacyView` rejected `privacy_effects` as an extra field.
- Full admin Vitest later exposed an older loopback transport policy unit that still assumed forged browser credentials would be silently overwritten; it was updated to assert fail-closed credential rejection plus fixed fetch policy for valid loopback requests.
- Typecheck later exposed missing generated `privacy_effects` fixtures and insufficient discriminated narrowing for LAN/loopback session fields; those were fixed without weakening runtime validation.

## GREEN evidence

- Focused UI/client repairs:
  - `pnpm --filter @tuntun/admin exec vitest run src/api/owner-console-client.test.ts src/app.test.tsx`
  - Result: 2 files passed, 28 tests passed.
- Full admin Vitest:
  - `pnpm --filter @tuntun/admin test`
  - Result: 8 files passed, 92 tests passed.
- Lint:
  - `pnpm --filter @tuntun/admin lint`
  - Result: passed with `--max-warnings 0`.
- Typecheck:
  - `pnpm --filter @tuntun/admin typecheck`
  - Result: passed.
- Production build:
  - `pnpm --filter @tuntun/admin build`
  - Result: typecheck passed and Vite production build succeeded.
- OpenAPI/source DTO generation:
  - `env UV_CACHE_DIR=/private/tmp/tuntun-ui-repair2-uv-cache uv run --all-packages --group dev python scripts/generate_openapi.py --check`
  - Result: passed.
  - `pnpm --filter @tuntun/admin generate:openapi`
  - Result: regenerated `apps/admin/src/api/generated/admin-v1.ts` from `packages/contracts/openapi/admin-v1.yaml`.
- Python contract/OpenAPI/generator tests:
  - `env UV_CACHE_DIR=/private/tmp/tuntun-ui-repair2-uv-cache uv run --all-packages --group dev pytest tests/contract/test_owner_operational_dtos.py tests/contract/test_owner_api_contract.py tests/contract/test_owner_api_dto_registry.py tests/contract/test_owner_api_openapi.py tests/contract/test_contract_generators.py -q`
  - Result: 152 passed, 3 skipped, 1 warning.
- Diff hygiene:
  - `git diff --check`
  - Result: passed.
- Private-data scan:
  - `python3 scripts/scan_private_data.py --paths <changed files>`
  - Result: `private-data: INCOMPLETE` due to repo-root `git-inventory-timeout`.
  - Follow-up temp-copy scan using the same verifier classifiers outside the git worktree:
    `python3 -c "import scripts.verify_private_data as v; v.GIT_TIMEOUT_SECONDS = 60.0; raise SystemExit(v.main())" <temp-copy-of-changed-files>`
  - Result: `private-data scan: PASS`.

## Playwright matrix result

- Initial sandboxed run:
  - `pnpm --filter @tuntun/admin e2e -- ../../tests/e2e/admin-a11y-localization.spec.ts --project=chromium`
  - Blocked by sandbox local-port bind: `listen EPERM: operation not permitted 127.0.0.1:4173`.
- Approved/local-port rerun with correct testDir-relative file:
  - `pnpm e2e e2e/admin-a11y-localization.spec.ts --project=chromium`
  - Playwright found all 9 matrix tests, started the web server, then all browser launches failed before UI assertions because the matching Playwright browser executable is missing:
    `/Users/smishra9/Library/Caches/ms-playwright/chromium_headless_shell-1187/chrome-mac/headless_shell`.
  - Playwright suggested `pnpm exec playwright install`.

The Playwright tests were not weakened or skipped; they remain in the suite and are blocked by missing local browser cache for the installed Playwright revision.

## Self-review notes

- `JSON.parse` remains only inside the bounded canonical parser and internal serialization/base64 helpers, not on response projection paths.
- Route links now keep real `href="#/route"` URLs while preventing delayed anchor default navigation and updating React route/hash synchronously.
- Privacy effect contract changes were made at the source DTO/schema, OpenAPI was regenerated, and the TypeScript generated client was regenerated; generated output was not hand-edited in isolation.
- No backend owner_app composition changes were made in this lane.
