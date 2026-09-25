# Task 2 report: profile lifecycle panel and browser artifact handoff

Status: `DONE_WITH_CONCERNS`

## Scope and baseline

- Worked only in the seven Task 2 source/test paths and this report.
- Preserved the root-provided `captured280paths` dirty baseline and all parallel Task 1/root changes.
- Did not perform Git writes, installs/downloads, listeners, browser sessions, live service/robot/provider/database/Keychain work, or deployment.
- Used the published Task 1 boundary exactly: `profilePage(cursor)`, scoped `downloadOneTime(token, {signal})`, and the exact profile export/delete result guards.

## Delivered behavior

- Exposes the exact `ProfileLifecycleClient`, `ProfileLifecyclePanelProps`, and `ProfileLifecyclePanel` boundary from the plan.
- Owns a dedicated export/delete operation identity, synchronous duplicate lock, prepared passkey review, grant-release marker, exact-result publication, cancellation semantics, and late-result suppression.
- Rejects direct results without this operation's prepared passkey callback and release boundary, and rejects weaker assurance.
- Uses byte-for-byte label confirmation with combining characters, spaces, and Hindi preserved.
- Implements cursor-only First/Back/Next paging with a 32-entry previous-cursor bound, selection invalidation, unavailable-versus-empty rendering, same-facade session fencing, and a one-time initial page seed.
- The initial page seed is not reintroduced after parent cache removal, invalidation-signal replacement, executed-delete refresh, or React Strict Mode effect replay.
- Redeems each export token once with a scoped signal, wipes stale/late byte buffers, and never puts the token in the DOM, storage, history, or logs.
- The artifact helper accepts exactly 1..2,097,152 bytes with `profile-export.ttbk` and `application/octet-stream`, creates one Blob URL, wipes mutable copies, expires at 60 seconds, and revokes idempotently on expiry/cancel/invalidation/post-click task.
- Browser handoff says “Download requested — check your browser.” and never claims the file was saved.
- Adds matching English/Hindi copy and narrowly scoped styles using only the existing palette, typography, radii, focus treatment, mobile breakpoint, reduced-motion policy, and forced-color behavior.

## TDD evidence

Meaningful RED runs before production behavior:

1. `node node_modules/vitest/vitest.mjs run src/profile-download.test.ts`
   - Exit 1: `Failed to resolve import "./profile-download"`.
2. `node node_modules/vitest/vitest.mjs run src/i18n.test.ts`
   - Exit 1: expected `profiles.heading`, received `undefined`.
3. `node node_modules/vitest/vitest.mjs run src/profile-lifecycle.test.tsx`
   - Exit 1: `Failed to resolve import "./profile-lifecycle"`.
4. `node node_modules/vitest/vitest.mjs run src/profile-download.test.ts --reporter=dot`
   - Exit 1: post-click path retained two timers; expected one.
5. `node node_modules/vitest/vitest.mjs run src/profile-lifecycle.test.tsx -t "consumes the initial seed once" --reporter=dot`
   - Exit 1: parent seed removal caused two page reads; expected one.
6. `node node_modules/vitest/vitest.mjs run src/profile-lifecycle.test.tsx -t "Strict Mode replay" --reporter=dot`
   - Exit 1: Strict Mode replay caused one unintended page read; expected zero.

Focused GREEN evidence included:

- Artifact helper: 12/12 tests passed after clearing the prior lifetime timer before the post-click task.
- Lifecycle panel: 20/20 tests passed, including exact sequence, direct-result rejection, weaker assurance, exact labels, cursor bound, stale session/abort, passkey/download freshness loss, pre/post-grant cancellation, unmount/late-byte cleanup, privacy ready-link revocation, keyboard focus, deleted-opener fallback, one-time seed, and Strict Mode replay.
- i18n: 5/5 tests passed with catalog parity and explicit English/Hindi lifecycle assertions.

## Final verification

All commands ran from `apps/admin` using direct existing dependency entry points.

### Required covering command

`node node_modules/vitest/vitest.mjs run src/profile-lifecycle.test.tsx src/profile-download.test.ts src/i18n.test.ts`

- Exit 0.
- 3 test files passed.
- 37 tests passed, 0 failed.

### TypeScript

`node node_modules/typescript/bin/tsc --noEmit`

- Exit 0, no output.

### Scoped ESLint

`node node_modules/eslint/bin/eslint.js --config eslint.config.js src/profile-lifecycle.tsx src/profile-lifecycle.test.tsx src/profile-download.ts src/profile-download.test.ts src/i18n.ts src/i18n.test.ts --max-warnings 0`

- Exit 0, no output.

### Diff hygiene

`git diff --check -- apps/admin/src/profile-lifecycle.tsx apps/admin/src/profile-lifecycle.test.tsx apps/admin/src/profile-download.ts apps/admin/src/profile-download.test.ts apps/admin/src/i18n.ts apps/admin/src/i18n.test.ts apps/admin/src/styles/global.css`

- Exit 0, no output.

## Owned file hashes

| Path | SHA-256 |
| --- | --- |
| `apps/admin/src/profile-lifecycle.tsx` | `f586ec1417191ecf237acb5e37784a491c1ae98ffcec65317c68c88fa7e841e7` |
| `apps/admin/src/profile-lifecycle.test.tsx` | `50f5d4dc616d0e290c3fba50fb953d8658571a48feb89f72ae97d0d107793f38` |
| `apps/admin/src/profile-download.ts` | `2e2273191186fe8112f4a1a8d9d04deb8263623fde895c3d5328bc5c4156c064` |
| `apps/admin/src/profile-download.test.ts` | `fe155ca554ca837915d9bc2943600ec3ebf5b74cc009c151e1b1d20e1dee8e2f` |
| `apps/admin/src/i18n.ts` | `0e7f987bea30f5d5e19c4b6fa18e1728101c3bd9f2c40c34f8fa9f248db8949d` |
| `apps/admin/src/i18n.test.ts` | `9cf43eb1bbc73154b3b497e4f404833ad849f2b37ed3d9efed421803ca747569` |
| `apps/admin/src/styles/global.css` | `be4dfd87eedbbdb1bce26dd1512425b6909fdc9167252e68f0f3999754711b71` |

Original modified-file hashes recorded before edits:

- `i18n.ts`: `2762d93118a856b6ac37bdb142631fc701bfb1e615f759ac6a8254c3c9309fcc`
- `i18n.test.ts`: `ce90c7312e57170bb8b60fac0f0ba19eed30e52221f513c36b1a26fb8b9efd89`
- `styles/global.css`: `b6d26c863b44fd8afdff2aa9f75c63bf8e7427b1d1d32e8cca934e4c6a7afd61`

## Concerns and limits

- Evidence is offline Vitest/jsdom and static TypeScript/ESLint only. No real browser, installed console, physical passkey, network, or saved-to-disk claim is made.
- App/cache composition and authentic synthetic-transport integration are root-owned Task 3 responsibilities; the panel callback and one-time seed behavior are implemented for that boundary.
- Visual rendered acceptance at 320px, forced colors, and actual browser focus/download behavior remain required outside this no-browser task boundary.

## Review v1 repair wave (2026-09-21)

Status: `DONE_WITH_CONCERNS`

All four Important findings in `profile-lifecycle-browser-task-2-review-v1.md` were reproduced and repaired without changing the published props/client contract or the one-time initial-page seed behavior:

- The prepared gate remains owned while passkey verification is unresolved, so cancellation/invalidation rejects the prepared callback promise promptly; a later factor completion cannot revive the operation.
- Ready handoff is bound to the exact client, revision, generation, kind, and resource, and synchronously rechecks authority before the anchor click. Stale capability/freshness revokes the resource and performs no handoff.
- Same-generation authority loss at mutation-result and artifact-download boundaries now closes the modal, clears busy state, reports the correct post-grant uncertainty/delivery status, and wipes late bytes. Generation-mismatched completions still leave a newer operation untouched.
- Focus is assigned on every stage transition: exact-label input at confirmation, primary action at review/ready, and Cancel during preparing/verifying/executing. The existing Tab/Shift+Tab trap and Escape cancellation now operate on an actually focused control throughout.
- Delete and export completion callbacks are followed by an identity and authority recheck before any success UI, refresh, or download publication. A callback-triggered invalidation therefore cannot publish stale success.

### Review-focused RED

Command from `apps/admin`:

`node node_modules/vitest/vitest.mjs run src/profile-lifecycle.test.tsx -t "rejects the prepared promise|revokes ready export|settles the current|does not publish delete completion|keeps actual focus" --reporter=verbose`

- Exit 1.
- 7 failed, 20 skipped.
- Observed failures matched the review: the prepared promise stayed pending after cancellation; stale ready export still clicked; capability removal did not revoke; current stale delete/download left busy state true; callback invalidation still published deletion success; and preparing did not focus Cancel.

### Review-focused GREEN

The same command after the repair:

- Exit 0.
- 7 passed, 20 skipped.

An additional preservation regression was then added and passed on its first run:

`node node_modules/vitest/vitest.mjs run src/profile-lifecycle.test.tsx -t "obsolete delete" --reporter=verbose`

- Exit 0.
- 1 passed, 27 skipped.
- It proves a late completion from a cancelled delete cannot close or overwrite a newer export confirmation and cannot invoke the mutation-complete callback.

### Expanded covering verification

`node node_modules/vitest/vitest.mjs run src/profile-lifecycle.test.tsx src/profile-download.test.ts src/i18n.test.ts`

- Exit 0.
- 3 test files passed.
- 45 tests passed, 0 failed: lifecycle 28, artifact helper 12, i18n 5.

`node node_modules/typescript/bin/tsc --noEmit`

- Exit 0, no output.

`node node_modules/eslint/bin/eslint.js --config eslint.config.js src/profile-lifecycle.tsx src/profile-lifecycle.test.tsx src/profile-download.ts src/profile-download.test.ts src/i18n.ts src/i18n.test.ts --max-warnings 0`

- The first post-repair run correctly stopped on one `react-hooks/exhaustive-deps` warning for the stage-focus effect.
- The effect was changed to depend on and read only the derived operation stage.
- Final exit 0, no output.

`git diff --check -- apps/admin/src/profile-lifecycle.tsx apps/admin/src/profile-lifecycle.test.tsx apps/admin/src/profile-download.ts apps/admin/src/profile-download.test.ts apps/admin/src/i18n.ts apps/admin/src/i18n.test.ts apps/admin/src/styles/global.css`

- Exit 0, no output.

### Review-wave owned file hashes

| Path | SHA-256 |
| --- | --- |
| `apps/admin/src/profile-lifecycle.tsx` | `76ef5aa61266ca739f124527b16383665f63f70df276e51a148b06508a73053d` |
| `apps/admin/src/profile-lifecycle.test.tsx` | `2bd6f8829d2cb1d7d458c697ab32ea7d81a2fff61be0a7f3b571902a6a561b62` |
| `apps/admin/src/profile-download.ts` | `2e2273191186fe8112f4a1a8d9d04deb8263623fde895c3d5328bc5c4156c064` |
| `apps/admin/src/profile-download.test.ts` | `fe155ca554ca837915d9bc2943600ec3ebf5b74cc009c151e1b1d20e1dee8e2f` |
| `apps/admin/src/i18n.ts` | `0e7f987bea30f5d5e19c4b6fa18e1728101c3bd9f2c40c34f8fa9f248db8949d` |
| `apps/admin/src/i18n.test.ts` | `9cf43eb1bbc73154b3b497e4f404833ad849f2b37ed3d9efed421803ca747569` |
| `apps/admin/src/styles/global.css` | `be4dfd87eedbbdb1bce26dd1512425b6909fdc9167252e68f0f3999754711b71` |

The earlier no-browser/no-real-system limits still apply. There are no known remaining in-scope lifecycle correctness concerns after this repair wave.
