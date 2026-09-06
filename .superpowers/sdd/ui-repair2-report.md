# Phase 1 owner UI repair 2 report

Date: 2026-09-06
Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/chat-p1-ui`
Branch: `feat/chat-p1-ui`
Rejected base: `c8db934`
Final commit: recorded in the handoff response after commit

## Status

DONE_WITH_CONCERNS.

All seven UI/API review blockers from `.superpowers/sdd/ui-final-review-c8db934.md` have scoped repairs and executable regression coverage. I did not implement the separately coordinated production `ProductionContainer` / `OwnerApiApplication` mutation-SSE-LAN composition lane, and I did not change passkey-list read wiring.

## Repair summary

1. Exact generated DTO validation:
   - Profile lists now validate the generated `profiles` shape rather than a generic `items` fiction.
   - Nested read routes validate their exact generated collection fields before projection.
2. Canonical JSON and public login cap:
   - Shared bounded JSON parsing now enforces canonical RFC8785/JCS-equivalent byte form, duplicate-key rejection, UTF-8/Unicode validation, depth/container/token bounds, and safe numeric constraints.
   - Public login JSON streams through the byte cap before buffering and cancels on overrun.
3. Privacy-effect truth:
   - Added the spec-registered independent `shared_display_projection` effect at source DTO/schema/OpenAPI/generated-client/UI/i18n layers.
   - Missing/unverified effects fail closed instead of being synthesized from coarse flags.
4. LAN HTTPS origin admission:
   - LAN mode now admits only exact RFC1918 private unicast HTTPS origins with explicit port.
   - It rejects link-local, loopback, multicast, reserved/public, raw-IP misuse via hostnames, single-label, `.local`, mDNS-like, and HTTP origins while preserving strict loopback proof semantics.
5. Capability truth / production composition boundary:
   - Added source DTO/OpenAPI/client/backend read surfaces for `/api/v1/capabilities` and bounded server-filtered `/api/v1/search`.
   - Current composition truthfully fails closed for mutation paths, event-stream paths, feature manifest, and LAN HTTPS unless authoritative production seams expose them.
   - UI hides or disables SSE, mutation, LAN, and feature-manifest controls from authoritative capabilities rather than claiming unavailable production controls.
6. Authenticated global shell affordances:
   - Shell now exposes environment, route/breadcrumb, feature-manifest/staleness action, session state, route origin, attention count, persistent shield, keyboard-accessible search, contextual help, and Hindi/English labels.
7. Accessibility/localization/reference-state matrix:
   - Added executable coverage for dialog focus trap/restore, keyboard flow, 320px/200% zoom, light/dark, forced colors/high contrast, reduced motion, mixed English/Hindi script, all axe severities, and reference route states.
   - Reference states are committed as a privacy-safe text snapshot (`reference-owner-route-states-chromium-darwin.txt`), not binary PNG baselines.

## RED evidence

- Generated DTO validation:
  - `pnpm --filter @tuntun/admin exec vitest run src/api/owner-console-client.test.ts --testNamePattern "generated profile list|malformed nested generated list"`
  - RED: valid `profiles` DTO was rejected as `profiles response is invalid`; malformed nested generated DTO was not route-specifically rejected.
- Canonical JSON:
  - `pnpm --filter @tuntun/admin exec vitest run ../../tests/unit/admin/bounded-event-stream.test.ts --testNamePattern "UTF-16"`
  - RED: canonical JCS UTF-16 code-unit object-name ordering failed on `{"z":1,"ä":2}`.
- Public login streaming cap:
  - `pnpm --filter @tuntun/admin exec vitest run src/api/owner-console-client.test.ts --testNamePattern "public login JSON"`
  - RED: oversized public login body was buffered instead of cancelled at the byte cap.
- LAN RFC1918 admission:
  - `pnpm --filter @tuntun/admin exec vitest run ../../tests/unit/admin/client.test.ts --testNamePattern "RFC1918"`
  - RED: link-local `169.254/16` was incorrectly admitted.
- Privacy effect contract:
  - `UV_CACHE_DIR=/private/tmp/tuntun-ui-repair-uv-cache uv run pytest tests/contract/test_owner_operational_dtos.py -k spec_registered`
  - RED: `shared_display_projection` was rejected by `PrivacyView`.
- Capability/search contract and backend read composition:
  - `UV_CACHE_DIR=/private/tmp/tuntun-ui-repair-uv-cache uv run pytest tests/contract/test_owner_admin_dtos.py -k capabilities_and_search`
  - RED: `/api/v1/capabilities` was absent from the source route contract.
  - `UV_CACHE_DIR=/private/tmp/tuntun-ui-repair-uv-cache uv run pytest tests/integration/api/test_owner_app_composition.py -k fail_closed_capabilities`
  - RED: owner app returned 404 for `/api/v1/capabilities`.
- UI fail-closed capabilities/search:
  - `pnpm --filter @tuntun/admin exec vitest run src/app.test.tsx --testNamePattern "capabilities do not expose|server search results"`
  - RED: the UI still subscribed to SSE without event-stream capability and search remained route-local instead of server-filtered.
- Dialog focus trap:
  - `pnpm --filter @tuntun/admin exec vitest run src/app.test.tsx --testNamePattern "moves focus into dialogs"`
  - RED: Tab escaped the prepared-action dialog instead of looping.
- Reference state privacy compatibility:
  - Initial binary `toHaveScreenshot` approach passed functionally but failed the private-data scanner because committed `.png` files are forbidden.
  - Replacement text snapshot RED: `pnpm --filter @tuntun/admin exec playwright test e2e/admin-a11y-localization.spec.ts --project=chromium --grep "captures reference route states"` failed because the new expected text snapshot was missing.

## GREEN evidence

- Focused regression slices:
  - DTO/client/capability/search/LAN/canonical JSON focused Vitest/Pytest slices all reran green after the minimal fixes.
  - Text reference-state Playwright test reran green after snapshot update: `1 passed`.
- Full admin Vitest:
  - `pnpm --filter @tuntun/admin test`
  - Result: `8 passed`, `101 passed`.
- Typecheck:
  - `pnpm --filter @tuntun/admin typecheck`
  - Result: passed.
- Lint:
  - `pnpm --filter @tuntun/admin lint`
  - Result: passed with `--max-warnings 0`; rerun after the final E2E text-snapshot edit also passed.
- Production build:
  - `pnpm --filter @tuntun/admin build`
  - Result: typecheck passed and Vite production build succeeded.
- Backend contract/integration slice touched by this work:
  - `UV_CACHE_DIR=/private/tmp/tuntun-ui-repair-uv-cache uv run pytest tests/contract/test_owner_admin_dtos.py tests/contract/test_owner_api_contract.py tests/contract/test_owner_operational_dtos.py tests/integration/api/test_owner_app_composition.py -q`
  - Result: `138 passed`, `1 warning`.
- OpenAI fixture hygiene required by scanner:
  - `UV_CACHE_DIR=/private/tmp/tuntun-ui-repair-uv-cache uv run pytest tests/contract/openai/test_task6_request_capture.py -q`
  - Result: `45 passed`, `1 warning`.
- OpenAPI/generator drift:
  - `UV_CACHE_DIR=/private/tmp/tuntun-ui-repair-uv-cache uv run python scripts/generate_openapi.py --check`
  - Result: exit 0.
  - `pnpm --filter @tuntun/admin generate:openapi`
  - Result: regenerated `apps/admin/src/api/generated/admin-v1.ts` from `packages/contracts/openapi/admin-v1.yaml`.
- Playwright browser environment:
  - Inspected local cache mismatch: installed package expected Chromium/headless-shell `1187`; cache initially had unrelated `1223`.
  - Installed the matching Chromium revision with `pnpm --filter @tuntun/admin exec playwright install chromium`.
- Playwright a11y/localization matrix:
  - `pnpm --filter @tuntun/admin exec playwright test e2e/admin-a11y-localization.spec.ts --project=chromium`
  - Result after final text-snapshot design: `35 passed`.
- Built artifact private-data scan:
  - `UV_CACHE_DIR=/private/tmp/tuntun-ui-repair-uv-cache uv run python scripts/verify_private_data.py apps/admin/dist`
  - Result: `private-data scan: PASS`.
- Candidate temp-copy private-data scan:
  - Staged candidate inventory copied to `/private/tmp/tuntun-ui-repair2-final.vD2jCS/repo`, initialized as a temporary Git repo, and scanned with source-relative metadata.
  - `UV_CACHE_DIR=/private/tmp/tuntun-ui-repair-uv-cache uv run python scripts/verify_private_data.py /private/tmp/tuntun-ui-repair2-final.vD2jCS/repo`
  - Result: `private-data scan: PASS`.

## Remaining concerns / non-blocking notes

- `UV_CACHE_DIR=/private/tmp/tuntun-ui-repair-uv-cache uv run python scripts/verify_private_data.py .` against the original worktree returned `git-inventory-timeout`. The final candidate was therefore scanned through an exact tracked/unignored temp-copy Git inventory, which passed.
- A broader all-file Chromium Playwright run was started after the blocker-specific matrix passed; it reached `7/45` green and was interrupted by the parent instruction to finalize and not redo already-green broad suites. No failure was observed before interruption.
- Ignored PNG files remain locally under the Playwright snapshot directory from the earlier binary-baseline attempt, but they are not staged or committed. The committed reference snapshot is text-only.
- Production mutation, SSE, feature-manifest, and LAN controls intentionally remain hidden/fail-closed unless the authoritative production composition advertises them. This lane did not implement that separate backend composition.
- Passkey-list read wiring was not changed.

## Self-review

- Diff scope excludes `apps/core/src/tuntun_core/bootstrap/container.py` and `apps/core/src/tuntun_core/api/owner_app.py`.
- `JSON.parse` is centralized through bounded canonical parsing for response/event projection paths.
- Privacy effect contract changes were made at source DTO/schema/OpenAPI and regenerated into the TypeScript client; generated output was not hand-edited in isolation.
- Search is server-filtered through `/api/v1/search`, not route-only client filtering.
- Capability truth is authoritative and fail-closed for unavailable/unverified effects and controls.
