# Owner Search Task 5 corrected staged unit tests — independent source review

Date: 2026-09-22

This is an independent, source-only review of the corrected unexecuted frontend
unit-test patch. It is not a review of the Task 5 implementation and is not RED,
GREEN, release, browser, accessibility, or full Task 5 acceptance evidence.

## Verdict

**Spec Compliance: NEEDS FIXES for the bounded staged-test artifact.**

**Quality: NEEDS FIXES for the bounded staged-test artifact.**

Open findings: **Critical 0 / Important 2 / Minor 0**.

The corrected artifact closes the two concrete findings in
`owner-search-task5-staged-root-review.md`, but two remaining assertions can pass
without proving the behavior named by the test/brief. Correct these before
promotion to the actual test files.

## Important findings

### I1 — Repeated-label key witness recognizes only the current composite key

The fixture correctly supplies equal labels with distinct result IDs
(`owner-search-task5-staged-unit-tests.patch:160-180`) and renders both distinct
buttons (`:197-203`). However, the diagnostic filter requires the warning to
contain exactly `owner_record-people-identity-${repeatedLabel}` (`:205-210`). That
string is the current production key shape at `apps/admin/src/app.tsx:1189-1196`,
not a general witness that repeated labels receive distinct identity.

For example, an incorrect future implementation using `key={result.label}`, a
constant key, or no key would still violate the stable-identity contract but would
not produce a same-key diagnostic containing that exact composite string. The
test would therefore pass despite its name, “uses distinct result IDs as React
keys” (`owner-search-task5-staged-unit-tests.patch:160`), and despite the brief's
requirement for a bounded React-key identity witness
(`owner-search-task5-staging-brief.md:21-22`).

Action: bound the spy to calls made by the repeated-result transition and reject
any React duplicate/missing-key diagnostic in that interval, rather than requiring
the current implementation's exact key text. Alternatively, use a bounded rerender
that does not change the query or pass through the loading/unmount boundary and
that discriminates the two result IDs. Continue calling through and restoring the
spy so unrelated console output remains visible.

### I2 — The two `home` matrix rows do not prove their click target

The matrix includes English and Hindi `home` rows
(`owner-search-task5-staged-unit-tests.patch:45-46`), but every matrix case renders
`App` without first selecting a different route (`:88-98`). With the test harness
resetting history to `/` after each case (`apps/admin/src/app.test.tsx:34-47`), App
starts on `home` (`apps/admin/src/app.tsx:287`), and its `Home` heading is already
present (`apps/admin/src/app.tsx:1497-1509`). The only post-click navigation oracle
is that same heading (`owner-search-task5-staged-unit-tests.patch:108-110`). Thus a
no-op or absent result click passes both `home` rows.

This leaves two of the claimed 24 cases short of the brief's requirement to assert
route clicks use the returned closed target
(`owner-search-task5-staging-brief.md:47-57`) and makes the author report's “every
route case ... assert navigation reaches the returned closed target” statement
overbroad (`owner-search-task5-staged-unit-tests-report.md:19-20`).

Action: after every route-result click, assert the exact closed target observable,
for example that `window.location.hash` equals the interpolated `#/${target}` hash;
or arrange the `home` cases to start from a different closed route before asserting
the Home heading.

## Confirmed corrections and positive evidence

- The patch is a complete `apply_patch` payload and targets only
  `apps/admin/src/app.test.tsx` and `apps/admin/src/i18n.test.ts`
  (`owner-search-task5-staged-unit-tests.patch:1-2,267-310`).
- The literal 24-row table covers each of the twelve closed route IDs in both
  locales and matches the independent table in the brief byte-for-byte
  (`owner-search-task5-staged-unit-tests.patch:44-69`;
  `owner-search-task5-staging-brief.md:172-187`). It is not imported from or
  derived from the production `routes` catalogue. Each row supplies a poisoned
  server label and checks the localized button plus poison absence (`:75-110`).
- The mixed-script profile fixture uses the exact decomposed label
  `शालिनी e\u0301 🌻`, checks text and encoded bytes, rejects NFC substitution,
  and verifies the distinct `people-identity` record target in both locales
  (`owner-search-task5-staged-unit-tests.patch:114-158`).
- The earlier invalid cross-query DOM-retention witness is gone. The corrected
  repeated-label case is limited to one render, calls through to `console.error`,
  restores the spy, and catches the current production composite-label collision
  (`owner-search-task5-staged-unit-tests.patch:160-213`). I1 above is limited to
  making that diagnostic oracle implementation-independent enough for the stated
  identity claim.
- The pending/empty cases now obtain the search-results container from the
  searchbox's `aria-controls`, fetch the current replacement node by ID, verify its
  `status` role, and assert exact English/Hindi copy (`:215-263`). This correctly
  avoids the independent connection-status node at `apps/admin/src/app.tsx:850-852`
  and follows the actual search linkage/status nodes at
  `apps/admin/src/app.tsx:1101-1116,1153-1178`.
- The direct i18n test asserts exact corpus-neutral values for both keys and both
  locales, checks the expected key set, and rejects the English/Hindi device term
  (`owner-search-task5-staged-unit-tests.patch:274-307`).
- The actual `app.test.tsx` and `i18n.test.ts` bytes still match the two frozen base
  hashes recorded in the author report; the patch and corrected report hashes also
  match that packet.

## Reviewed hashes

- Staging brief:
  `5e37e683aded31bb908299c7e3c7be77de49cc2a67faf71a1a3591ec8ae6e2b5`
- Prior root source review:
  `2f87b3a15eac4be0eefc7fa2ec1f616dc377b876b13b48ae94d3b77fa49ab2fe`
- Corrected author report:
  `c8375ff2e888007b514fc4e4112174c386d1e384ec1b3557512a825178db6bc8`
- Complete corrected patch:
  `e123f857f69113050d9f3cbdc48690179e57a1cb07e107d544252c7b0e6281c1`
- Actual `apps/admin/src/app.test.tsx` base:
  `c3a8b431e33cab6661dab43fc5833f8ead79d6e85b869749f4e26b7f4dd6a80c`
- Actual `apps/admin/src/i18n.test.ts` base:
  `f8143d2108f6aeca1370ccfe356beb2c0b103c84923e88e51c8533447c66a8a9`
- Named production UI source inspected for fixture/oracle compatibility,
  `apps/admin/src/app.tsx`:
  `d07b85fe18a94ff4bcb7abebac2479e3328abff75fcfb41c301bbcb1a4bf9a22`
- Named locale source inspected for exact corpus values, `apps/admin/src/i18n.ts`:
  `a892ea6bd9413f87bc9d74b032cc724f22938b87da315060d961b49c98e9f19d`

## Limitations and execution ledger

- The complete 310-line patch was read once as a single artifact. Only the named
  UI, locale, test-helper, and installed React diagnostic sources needed to assess
  the concrete fixture/oracle risks were inspected outside it.
- Patch application, Node, Vitest, DOM/runtime execution, import/collection,
  TypeScript, ESLint, formatting, build, SQL, Python, browser, accessibility,
  listener, network, install, Git, live service, device, and credential actions
  were **NOT RUN**.
- No runtime RED or GREEN was observed. Syntax, type validity, actual diagnostic
  emission, assertion outcomes, and promoted-patch behavior remain unverified.
- No actual app, test, config, package, dependency, implementation, staged patch,
  author report, or Task 5 production file was edited. This independent review is
  the sole write.

## Assessment

**Not yet recommended for bounded source-only promotion.** Correct I1 and I2 in the
artifact-only scope, refresh the patch/report hashes, and re-review against the same
exact base bytes. This verdict makes no claim about the Task 5 implementation or
full Task 5 acceptance.

This report's own SHA-256 is supplied at handoff rather than embedded because
embedding it would change the reviewed artifact.
