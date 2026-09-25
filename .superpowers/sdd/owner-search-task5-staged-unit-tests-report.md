# Owner Search Task 5 staged frontend unit tests

Status: DRAFT ONLY. The patch has not been promoted or executed and is not Task 5 RED, GREEN, release, or acceptance evidence.

## Frozen base and artifact hashes

SHA-256 values recorded from the actual files in the checkout at draft time:

- `apps/admin/src/app.test.tsx`: `c3a8b431e33cab6661dab43fc5833f8ead79d6e85b869749f4e26b7f4dd6a80c`
- `apps/admin/src/i18n.test.ts`: `f8143d2108f6aeca1370ccfe356beb2c0b103c84923e88e51c8533447c66a8a9`
- `.superpowers/sdd/owner-search-task5-staged-unit-tests.patch`: `b8070c3eb8844749fd499045407fead34def40db364c23c686876d47ea325ed5`

Only this report and the staged patch were authored. The two actual test files and all production files remain unmodified by this preparation task.

## Draft coverage

The patch targets only `apps/admin/src/app.test.tsx` and `apps/admin/src/i18n.test.ts` and would:

- replace the existing synthetic device search fixture with an explicit, independently authored 24-row matrix covering all twelve closed route IDs in English and Hindi;
- give every route case an incorrect server label, assert the exact catalogue label is rendered, assert the poisoned label is absent, click the real `App` result, and assert the exact `#/<target>` hash, including `#/home`;
- render the decomposed mixed-script profile label `शालिनी e\u0301 🌻` through the real `App` in both locales, compare both text and encoded bytes, reject NFC substitution, and assert the exact `#/people-identity` owner-record target;
- render two equal profile labels with distinct `result_id` values, assert both are visible, and use a transition-bounded, explicitly call-through `console.error` spy to reject any recognized React duplicate/missing-key diagnostic without depending on a production key shape;
- assert exact pending and empty copy through the real `App` in both locales, scoped to the result container named by the searchbox's `aria-controls`, and independently reject English or Hindi device-search claims;
- assert the two direct i18n keys have exact corpus-neutral English/Hindi values, matching key parity, and no device-search claim.

The expected route-label matrix is literal test data and is not imported from or derived from the production `routes` catalogue.

## Assumptions and review notes

- Promotion is valid only if both actual test-file SHA-256 values still match the frozen hashes above. Any mismatch requires manual rebase and review; do not blindly apply the patch.
- The production implementation is expected to keep the current `App`/`AdminClient` fixture boundary, `OwnerSearchView` shape, closed route IDs, and `route`/`owner_record` result kinds.
- The identity witness begins immediately before the single repeated-result transition. Its `console.error` spy explicitly calls through, recognizes React duplicate and missing-key diagnostics without matching a concrete production key, and restores in `finally`. It makes no cross-query DOM-retention or exact key-value claim and does not inspect source or export a private component.
- Current production behavior is expected to fail the localized route labels, duplicate-key diagnostic, and new pending/empty copy assertions. This expectation is not execution evidence.
- E2E, browser, accessibility, backend, device, and production-source changes are outside this artifact.

## Promotion instructions

1. From the checkout root, recompute SHA-256 for the two actual test files and compare them exactly with this report.
2. Review `.superpowers/sdd/owner-search-task5-staged-unit-tests.patch`, then feed its complete `*** Begin Patch` payload to `apply_patch` from the checkout root.
3. Confirm that only `apps/admin/src/app.test.tsx` and `apps/admin/src/i18n.test.ts` changed.
4. Run the separately authorized Task 5 Step 2 Vitest RED command only after promotion. Continue with later production implementation and GREEN/static/browser gates only under their own authorization.

## Execution ledger

- Patch application to actual tests: **NOT RUN**
- Vitest RED: **NOT RUN**
- Vitest GREEN: **NOT RUN**
- TypeScript: **NOT RUN**
- ESLint: **NOT RUN**
- Vite build: **NOT RUN**
- Browser/Playwright/accessibility: **NOT RUN**
- Backend/runtime/import/collection: **NOT RUN**
- Git/network/install/listener/device/credential actions: **NOT RUN**

No Task 5 acceptance claim is made.

## Correction and source-check findings

- Independent-review I1 is corrected: the prior composite-key substring filter is gone. The bounded interval now rejects React duplicate/same-key and missing/unique-key diagnostics, with explicit call-through and `finally` restoration.
- Independent-review I2 is corrected: every literal route matrix case asserts that `window.location.hash` equals `#/${target}` after the result click, so the already-selected Home heading cannot satisfy the `home` cases without navigation. The profile record cases likewise assert `#/people-identity`.
- Source inspection confirmed `selectRouteById` writes `#/<closed-route>` with `history.pushState` before updating route state, and confirmed the current repeated-label implementation collision. No production source was edited.
- Rechecked source SHA-256: `apps/admin/src/app.test.tsx` `c3a8b431e33cab6661dab43fc5833f8ead79d6e85b869749f4e26b7f4dd6a80c`; `apps/admin/src/i18n.test.ts` `f8143d2108f6aeca1370ccfe356beb2c0b103c84923e88e51c8533447c66a8a9`; `apps/admin/src/app.tsx` `d07b85fe18a94ff4bcb7abebac2479e3328abff75fcfb41c301bbcb1a4bf9a22`; `apps/admin/src/i18n.ts` `a892ea6bd9413f87bc9d74b032cc724f22938b87da315060d961b49c98e9f19d`.
- Reviewed inputs SHA-256: staging brief `5e37e683aded31bb908299c7e3c7be77de49cc2a67faf71a1a3591ec8ae6e2b5`; independent review `52cc1ecc84ace01bdaffc3c9b555d60a43a59de5033931213bc993589a9d9876`.
- The patch remains unpromoted. Patch application, Vitest, typecheck, lint, build, browser/accessibility, and all other runtime gates remain **NOT RUN**.
