# Independent UI repair final review for 3fe064ab1f152f0d53412ff00c4b36c5a8c34d69

Verdict: NOT APPROVED

Reviewed worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/chat-p1-ui`

Reviewed commit: `3fe064ab1f152f0d53412ff00c4b36c5a8c34d69` (`fix(admin): close owner console final review gaps`)

Parent reviewed against: `aacb87f3ce0d2a314b204d0fb4e540ddce0d5ef9`

I read the Phase 1 UI/UX requirements, Phase 1 controlled-web-execution plan, prior UI review, and staging/repair report as routing context only. I independently reviewed the exact commit diff and reran focused static/backend/frontend/browser/private-data validations.

## Blocking findings

### P1: Focused browser E2E is not green because `phase1-management.spec.ts` still asserts legacy privacy-plane labels

The repaired UI now renders the canonical seven privacy-effect labels in the privacy-access route, but the committed Phase 1 management browser test still expects the previous coarse labels.

Evidence:

- Isolated focused rerun failed:
  - Command: `PLAYWRIGHT_BROWSERS_PATH=/private/tmp/ui-repair-final-playwright-browsers TMPDIR=/private/tmp pnpm --filter @tuntun/admin exec playwright test e2e/phase1-management.spec.ts --project=chromium`
  - Result: `1 failed, 1 passed`
  - Failure: `getByText('Microphone capture')` timed out at `tests/e2e/phase1-management.spec.ts:99`.
- The failing expectations are at `tests/e2e/phase1-management.spec.ts:98-101`:
  - `Microphone capture`
  - `Cloud egress`
  - `Remote sessions`
- The actual browser accessibility snapshot for that failure shows the current page renders:
  - `Conversation capture`
  - `Tuntun Home dispatch`
  - `Camera outcomes`
  - `Room media display`
  - `Private AI, desktop, robot`
  - `Remote plugin`
  - `Shared display projection`
  - plus `Remote sessions`
  - Artifact: `apps/admin/test-results/e2e-phase1-management-rema-6d112-ivacy-safe-and-storage-free-chromium/error-context.md`
- The production UI code intentionally maps canonical effects in `apps/admin/src/app.tsx:2498-2524`, with English labels in `apps/admin/src/i18n.ts:208-214`.
- The client-side validator requires the exact ordered canonical registry in `apps/admin/src/api/owner-console-client.ts:1874-1885`, and the backend DTO requires the same canonical registry in `apps/core/src/tuntun_core/api/operational_dtos.py:253-255`.

Impact:

The target commit is not deployment-ready because a committed focused Phase 1 browser regression suite fails on the reviewed tree. The production behavior may be directionally correct, but the release gate is internally inconsistent and cannot be used as a trustworthy proof.

Action:

Update `tests/e2e/phase1-management.spec.ts` to assert the canonical seven privacy effects, or restore a compatibility display if the old coarse labels are still required by product. Then rerun at least:

`PLAYWRIGHT_BROWSERS_PATH=/private/tmp/ui-repair-final-playwright-browsers TMPDIR=/private/tmp pnpm --filter @tuntun/admin exec playwright test e2e/admin-a11y-localization.spec.ts e2e/privacy-access.spec.ts e2e/phase1-management.spec.ts --project=chromium`

### P1: The combined focused browser gate also exposed timing-sensitive reference-state output

The combined focused browser command failed two tests. The deterministic blocker above reproduces in isolation. The reference-state snapshot failure did not reproduce in isolation, which points to a timing-sensitive test/snapshot rather than a stable UI assertion.

Evidence:

- Combined command failed:
  - Command: `PLAYWRIGHT_BROWSERS_PATH=/private/tmp/ui-repair-final-playwright-browsers TMPDIR=/private/tmp pnpm --filter @tuntun/admin exec playwright test e2e/admin-a11y-localization.spec.ts e2e/privacy-access.spec.ts e2e/phase1-management.spec.ts --project=chromium`
  - Result: `2 failed, 36 passed`
- Snapshot failure:
  - Test: `tests/e2e/admin-a11y-localization.spec.ts:230`
  - Assertion: `toMatchSnapshot("reference-owner-route-states.txt")` at `tests/e2e/admin-a11y-localization.spec.ts:307`.
  - Expected committed snapshot line `tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt:9` contains `Core not connected`.
  - Actual artifact `apps/admin/test-results/e2e-admin-a11y-localizatio-c7e7d-states-without-private-data-chromium/reference-owner-route-states-actual.txt` contains `Core evidence loaded` for the same default state.
- The test captures the default reference state immediately after the owner heading becomes visible at `tests/e2e/admin-a11y-localization.spec.ts:268-271`.
- The app initializes the status notice from the initial snapshot at `apps/admin/src/app.tsx:256-259`, then asynchronously flips to `Core evidence loaded` when the overview read succeeds at `apps/admin/src/app.tsx:345-355`.
- Isolated rerun passed:
  - Command: `PLAYWRIGHT_BROWSERS_PATH=/private/tmp/ui-repair-final-playwright-browsers TMPDIR=/private/tmp pnpm --filter @tuntun/admin exec playwright test e2e/admin-a11y-localization.spec.ts --project=chromium --grep "captures reference route states"`
  - Result: `1 passed`

Impact:

The browser proof remains nondeterministic under the full focused gate. Even if the UI behavior is acceptable, the committed reference-state test needs to wait for a deterministic status or snapshot the actual intended state.

Action:

Make the reference-state test explicitly wait for the intended status text before capturing, or update the snapshot and assertions to the intended post-login Core-evidence state. Rerun the combined focused browser command above.

## Additional release-readiness note

### P2: Hindi privacy/access copy still needs explicit localization signoff

The Phase 1 content requirement says the first console ships professionally reviewed English and Hindi interface strings, allows Hinglish only for Reachy conversation/user-entered labels/search, and preserves only technical identifiers/model names/SKUs/hashes/error codes unchanged (`docs/superpowers/specs/2026-08-27-tuntun-six-phase-ui-ux-design.md:576-581`).

The reviewed UI still contains user-facing privacy/access Hindi strings that mix Hindi with English nouns outside obvious identifiers, for example:

- `apps/admin/src/i18n.ts:483-484`: `स्वतंत्र रिकॉर्डर जारी रह सकता है`, `retention नीति के अंतर्गत जारी`
- `apps/admin/src/i18n.ts:493-499`: `बातचीत capture`, `Tuntun Home dispatch`, `कैमरा outcomes`, `कमरा media display`, `निजी AI, desktop, robot`, `Remote plugin`, `Shared display projection`

The new accessibility/localization E2E matrix verifies reachability, headings, axe, contrast/media permutations, zoom, and mixed-script layout, but it does not prove professional Hindi copy equivalence. If these English terms are intended fixed product/technical tokens, document that decision in the content source; otherwise replace them with reviewed Hindi explanations before release.

## Areas independently checked with no additional blocking finding

- Security/transport boundaries:
  - Loopback still requires `Authorization` plus `DPoP` and no CSRF; LAN HTTPS requires CSRF and forbids Authorization/DPoP in `apps/admin/src/api/client.ts:1513-1518`.
  - LAN browser fetch uses `credentials: "include"` with no-store/no-referrer and redirect errors in `apps/admin/src/api/client.ts:1379-1394`.
  - LAN origin admission is strict HTTPS, explicit port, no credentials, exact origin, and RFC1918 numeric host only in `apps/admin/src/api/client.ts:1542-1579`.
- Canonical JSON and safe integer handling:
  - Browser canonical JSON rejects non-safe integers before canonicalization at `apps/admin/src/api/bounded-json.ts:68-75`.
  - It enforces byte/depth/container/token bounds and canonical byte equality at `apps/admin/src/api/bounded-json.ts:97-170`.
  - Generated-client response parsing uses strict UTF-8 and canonical JSON before schema projection in `apps/admin/src/api/client.ts:2345-2360`.
  - Budget/overview route validators require safe integers in `apps/admin/src/api/owner-console-client.ts:1249-1254` and `apps/admin/src/api/owner-console-client.ts:1279-1284`.
- Passkey inventory:
  - Passkeys are included in generated read paths at `apps/admin/src/api/owner-console-client.ts:84-98`, read via `/api/v1/credentials/passkeys` at `apps/admin/src/api/owner-console-client.ts:627-628`, validated with exact keys/capability/factor/UUID checks at `apps/admin/src/api/owner-console-client.ts:1286-1332`, and rendered in the privacy-access UI at `apps/admin/src/app.tsx:2030-2068`.
- Step-up and phishing boundary:
  - Confirmation, PIN, passkey, and recovery-required paths are separated in `apps/admin/src/api/owner-console-client.ts:389-459`.
  - The UI dialog labels recovery as local-only, gives PIN its own input, focuses the correct element, traps Tab, supports Escape, and uses a modal dialog role in `apps/admin/src/app.tsx:1027-1079` and `apps/admin/src/app.tsx:2369-2460`.
- Status SSE freshness:
  - SSE reconnect resumes with `Last-Event-ID`, canonical-parses each payload, requires event ID/payload ID agreement, de-duplicates replay, and marks stale/unavailable streams in `apps/admin/src/api/owner-console-client.ts:516-586`.
- Global shell and route context:
  - Environment, route, session, route origin, attention count, shield status, feature-manifest action, search, and help are rendered in `apps/admin/src/app.tsx:811-890`.
  - Route origin labels localhost vs paired LAN vs unverified origin in `apps/admin/src/app.tsx:1010-1020`.
- Focus/accessibility static check:
  - Static grep over the admin TSX/CSS found no `div`/`span` click handlers, no viewport scaling lockouts, and focus-visible styles for route/search/action/login/language controls in `apps/admin/src/styles/global.css:201-215`.

## Validation log

Passed:

- `git show --check --format=short 3fe064ab1f152f0d53412ff00c4b36c5a8c34d69` -> exit 0.
- `pnpm --filter @tuntun/admin test -- src/admin-root.test.tsx src/app.test.tsx src/i18n.test.ts src/api/owner-console-client.test.ts ../../tests/unit/admin/bounded-event-stream.test.ts ../../tests/unit/admin/client.test.ts ../../tests/unit/admin/status-events.test.ts` -> 8 files passed, 105 tests passed.
- `UV_CACHE_DIR=/private/tmp/ui-repair-final-review-uv-cache TMPDIR=/private/tmp uv run pytest tests/contract/test_owner_admin_dtos.py tests/contract/test_owner_api_contract.py tests/contract/test_owner_operational_dtos.py tests/integration/api/test_owner_app_composition.py -q` -> 139 passed, 1 warning.
- `UV_CACHE_DIR=/private/tmp/ui-repair-final-review-uv-cache TMPDIR=/private/tmp uv run python scripts/generate_openapi.py --check` -> exit 0.
- `TMPDIR=/private/tmp sh scripts/generate_openapi_client.sh` -> exit 0; regenerated `apps/admin/src/api/generated/admin-v1.ts`.
- `git diff --exit-code` after generation/build -> exit 0.
- `TMPDIR=/private/tmp pnpm --filter @tuntun/admin typecheck` -> exit 0.
- `TMPDIR=/private/tmp pnpm --filter @tuntun/admin lint` -> exit 0.
- `UV_CACHE_DIR=/private/tmp/ui-repair-final-review-uv-cache TMPDIR=/private/tmp uv run ruff check apps/core/src/tuntun_core/api/operational_dtos.py tests/contract/test_owner_operational_dtos.py tests/integration/api/test_owner_app_composition.py` -> `All checks passed!`
- `TMPDIR=/private/tmp pnpm --filter @tuntun/admin build` -> exit 0; Vite built 37 modules.
- `UV_CACHE_DIR=/private/tmp/ui-repair-final-review-uv-cache TMPDIR=/private/tmp uv run python scripts/verify_private_data.py apps/admin/dist` -> `private-data scan: PASS`.
- Temp-copy delta private-data scan of all 16 changed files -> `private-data scan: PASS`.
- `PLAYWRIGHT_BROWSERS_PATH=/private/tmp/ui-repair-final-playwright-browsers TMPDIR=/private/tmp pnpm --filter @tuntun/admin exec playwright test e2e/admin-a11y-localization.spec.ts --project=chromium --grep "captures reference route states"` -> 1 passed.

Failed:

- `TMPDIR=/private/tmp pnpm --filter @tuntun/admin exec playwright test e2e/admin-a11y-localization.spec.ts e2e/privacy-access.spec.ts e2e/phase1-management.spec.ts --project=chromium`
  - Initial sandboxed attempt failed because the Playwright web server could not bind `127.0.0.1:4173` (`EPERM`).
- `TMPDIR=/private/tmp pnpm --filter @tuntun/admin exec playwright test e2e/admin-a11y-localization.spec.ts e2e/privacy-access.spec.ts e2e/phase1-management.spec.ts --project=chromium` with sandbox escalation
  - Failed because the default Playwright cache was missing Chromium headless shell revision `1187`.
- `PLAYWRIGHT_BROWSERS_PATH=/private/tmp/ui-repair-final-playwright-browsers TMPDIR=/private/tmp pnpm --filter @tuntun/admin exec playwright test e2e/admin-a11y-localization.spec.ts e2e/privacy-access.spec.ts e2e/phase1-management.spec.ts --project=chromium`
  - After installing Chromium to `/private/tmp/ui-repair-final-playwright-browsers`, the suite ran and failed with `2 failed, 36 passed`.
- `PLAYWRIGHT_BROWSERS_PATH=/private/tmp/ui-repair-final-playwright-browsers TMPDIR=/private/tmp pnpm --filter @tuntun/admin exec playwright test e2e/phase1-management.spec.ts --project=chromium`
  - Reproduced the privacy-access label failure with `1 failed, 1 passed`.

## Final review decision

The target commit materially improves the owner console boundaries, generated-schema usage, canonical JSON handling, passkey inventory, LAN-origin handling, status-stream freshness, and modal accessibility. However, the reviewed tree still fails the focused browser deployment gate and has a timing-sensitive reference-state proof. I cannot approve it until the committed E2E expectations/snapshot are made deterministic and rerun successfully.
