# Owner Search Task 5 corrected staged unit tests — independent source review

Date: 2026-09-22

This is an independent, source-only review of the corrected, unexecuted frontend
unit-test patch. It is a gate for promotion of the bounded two-test-file payload,
not a review of the Task 5 implementation and not RED, GREEN, browser,
accessibility, release, full Task 5, Search, Phase 1, or home-readiness acceptance.

## Spec Compliance

- ✅ **Spec compliant for bounded source-only promotion.** The complete patch targets
  only `apps/admin/src/app.test.tsx` and `apps/admin/src/i18n.test.ts`
  (`owner-search-task5-staged-unit-tests.patch:1-2,280-323`). Its literal table
  independently covers the exact twelve route IDs in both locales and matches the
  brief's English/Hindi labels (`:44-69`; `owner-search-task5-staging-brief.md:172-187`).
  Every row supplies a poisoned server label, checks the exact visible catalogue
  label, rejects the poison, clicks the result, and asserts the exact returned
  closed-target hash, including `home` (`owner-search-task5-staged-unit-tests.patch:71-113`).
- ✅ The mixed-script owner-record cases preserve `शालिनी e\u0301 🌻` through both
  locales, compare encoded bytes, reject NFC substitution, and prove the exact
  `#/people-identity` target (`owner-search-task5-staged-unit-tests.patch:115-160`).
  The repeated-label case supplies distinct `result_id` values, proves both results
  render, and bounds a call-through/restored `console.error` spy to the result
  transition (`:162-226`). The matcher now rejects general duplicate/same-key and
  missing/unique-key React diagnostics rather than the current production key text
  (`:196-225`), closing prior I1.
- ✅ Pending and empty states are exercised through the real `App` in English and
  Hindi, scoped through the searchbox's `aria-controls`, checked for the exact
  corpus-neutral copy, and checked against device claims (`owner-search-task5-staged-unit-tests.patch:228-277`).
  Direct locale tests assert both exact keys and both exact values, key presence,
  and absence of device claims (`:287-320`).
- ⚠️ **Cannot verify from source-only review:** patch application, syntax/type
  validity, Vitest collection, actual RED failures, React diagnostic emission,
  assertion outcomes, later GREEN/static/build gates, and the held browser/a11y gate.
  The patch and report correctly label every such action **NOT RUN**
  (`owner-search-task5-staged-unit-tests-report.md:43-55`). Promotion must retain
  those limitations and use the exact authorized commands later.

## Strengths

- The correction for prior I2 uses the strongest common click oracle: exact hash
  equality after every route click (`owner-search-task5-staged-unit-tests.patch:108-111`).
  The focused source check confirms the production selection path writes exactly
  `#/${nextRoute}` before updating state (`apps/admin/src/app.tsx:766-771`), so the
  already-selected Home heading can no longer make the Home rows pass after a no-op.
- The identity witness is narrow and implementation-independent within the intended
  runtime role. The spy begins immediately before the single search transition,
  preserves console visibility by calling the original function, captures the
  standard duplicate/missing-key diagnostic families, and restores in `finally`
  (`owner-search-task5-staged-unit-tests.patch:196-225`). It does not inspect source,
  assert a concrete key string, or rely on cross-query DOM retention.
- The DOM-state oracles match the current public fixture surface: `App` accepts a
  locale prop (`apps/admin/src/app.tsx:160,251-279`), the search input controls the
  named result container (`apps/admin/src/app.tsx:1101-1116`), and loading/empty/list
  states use that same container (`apps/admin/src/app.tsx:1123-1201`). The existing
  test harness already imports the required helpers/types and defines `deferred`
  (`apps/admin/src/app.test.tsx:1-24,86-94`); the locale test already imports
  `messages` and `Locale` (`apps/admin/src/i18n.test.ts:1-13`).
- The patch replaces only the obsolete synthetic device fixture at
  `apps/admin/src/app.test.tsx:1736-1775` and retains a small contextual insertion
  before the next test. It adds no production hooks, exports, parallel route map, or
  unrelated fixture changes.

## Issues

Open findings: **Critical 0 / Important 0 / Minor 0**.

### Critical (Must Fix)

None.

### Important (Should Fix)

None. Prior I1 and I2 are closed by
`owner-search-task5-staged-unit-tests.patch:196-225` and `:108-111`, respectively.

### Minor (Nice to Have)

None.

## Focused checks outside the patch

- **Fixture/support risk:** because both patch hunks omit imports/helpers, checked
  only `apps/admin/src/app.test.tsx:1-24,86-94,1736-1777` and
  `apps/admin/src/i18n.test.ts:1-13,207-212`; the required symbols and exact
  replacement/insertion anchors exist.
- **Navigation-oracle risk:** checked only `apps/admin/src/app.tsx:168-180,766-771`
  and its route headings at `:1509,1544,1690,1834,1929,2074,2331,2433,2604,2799,2874,3135`;
  the literal route set and exact hash/heading observables agree with the test table.
- **Search-state/key-diagnostic risk:** checked only
  `apps/admin/src/app.tsx:1101-1201`; the controlled result-container states and the
  current repeated-label collision are the behavior the staged tests exercise.
- **Result-ID/API-fixture risk:** checked the frontend validator at
  `apps/admin/src/api/owner-console-client.ts:2612-2628` and the route producer at
  `apps/core/src/tuntun_core/services/owner_search.py:189`. The staged values satisfy
  the frontend's opaque-string contract; the tests do not parse or derive behavior
  from an ID's internal shape, while the exact decomposed-profile case uses the
  brief-mandated production-style ID (`owner-search-task5-staged-unit-tests.patch:121-130`).

## Frozen bytes and artifact hashes

The five actual Task 5 frontend files match the frozen manifest exactly and remain
unchanged:

- `apps/admin/src/app.tsx`:
  `d07b85fe18a94ff4bcb7abebac2479e3328abff75fcfb41c301bbcb1a4bf9a22`
- `apps/admin/src/app.test.tsx`:
  `c3a8b431e33cab6661dab43fc5833f8ead79d6e85b869749f4e26b7f4dd6a80c`
- `apps/admin/src/i18n.ts`:
  `a892ea6bd9413f87bc9d74b032cc724f22938b87da315060d961b49c98e9f19d`
- `apps/admin/src/i18n.test.ts`:
  `f8143d2108f6aeca1370ccfe356beb2c0b103c84923e88e51c8533447c66a8a9`
- `tests/e2e/admin-a11y-localization.spec.ts`:
  `d6284c5ef96e0b77c71b97af66e9f815eb5d601bbb1c2a6e25cd4e7e0c7398f4`

Reviewed artifact hashes:

- Staging brief: `5e37e683aded31bb908299c7e3c7be77de49cc2a67faf71a1a3591ec8ae6e2b5`
- Corrected implementer report: `6fb5972d4e97a1aea4536df8e023b3b57009589327c828a6a825d0b90bec6061`
- Complete corrected patch: `b8070c3eb8844749fd499045407fead34def40db364c23c686876d47ea325ed5`
- Prior independent review: `52cc1ecc84ace01bdaffc3c9b555d60a43a59de5033931213bc993589a9d9876`
- Frozen baseline manifest: `cef9fe9e0de8351bb62e88978cba2b7d6b7c74ca324467ba872c72eed7559ad5`

## Limitations and execution ledger

- The complete 323-line patch was read once as a single artifact. Outside it, only
  the concrete fixture/support, navigation, DOM/key-oracle, and result-ID/API risks
  named above were inspected.
- Patch application, Node, Vitest, DOM/runtime execution, import/collection,
  TypeScript, ESLint, formatting, static analysis, build, SQL, Python, browser,
  accessibility, listener, network, install, Git, live service, device, and
  credential actions were **NOT RUN**.
- No RED or GREEN evidence was observed. Runtime diagnostic timing, collection,
  assertion results, and promoted behavior remain unverified until authorized.
- No actual app, test, E2E, config, package, dependency, production, staged-patch,
  implementer-report, or prior-review file was edited. This review is the sole write.

## Assessment

**Task quality: Approved for bounded source-only promotion.**

**Reasoning:** The corrected patch satisfies the staged Step 1 requirements and
closes both prior Important findings without broadening scope. Promotion remains
conditional on the frozen base hashes and must be followed by separately authorized
RED/runtime review; this verdict makes no claim about implementation or full Task 5,
Search, Phase 1, browser/a11y, or release acceptance.
