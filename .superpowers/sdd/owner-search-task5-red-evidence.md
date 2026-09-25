# Owner Search Task 5 frontend RED evidence

Date: 2026-09-22

This evidence records the required installed-Vitest RED before any Task 5 production
or E2E source change. The independently reviewed two-test patch was promoted first,
after all five frozen source bases and artifact hashes matched the accepted review.

## Exact command and terminal handle

Working directory:
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin`

```text
node ../../node_modules/vitest/vitest.mjs run src/app.test.tsx src/i18n.test.ts
```

Unified execution session: `4211`; output chunks: `c7dbad`, `6c3c11`; exit code:
`1`.

## Preserved outcome

```text
Test Files  2 failed (2)
Tests       28 failed | 114 passed (142)
Duration    34.33s
```

The complete raw output, including rendered DOM diagnostics, remains in the named
terminal session output. It was approximately 442,551 tokens and the tool display
truncated its middle while retaining both the initial and terminal summaries.

Representative expected behavior failures preserved in that output:

```text
src/i18n.test.ts > admin i18n catalog > provides exact corpus-neutral owner-search state copy with locale parity
en.shell.searchEmpty: expected 'No owner records or devices matched.' to be 'No matches found.'

src/app.test.tsx > App > localizes the 'home' route result in 'en' and follows its closed target
Unable to find role="button" and name "Home"

src/app.test.tsx > App > emits no React duplicate or missing-key diagnostics for repeated labels
Encountered two children with the same key, `owner_record-people-identity-Exact repeated profile`.

src/app.test.tsx:1956
Expected: "मालिक कंसोल में खोज की जा रही है…"
Received: "मालिक रिकॉर्ड और डिवाइस खोजे जा रहे हैं..."
```

The failures demonstrate the intended missing behavior: route results trusted the
poisoned server label, list identity used display data rather than `result_id`, and
pending/empty copy claimed devices were searched. Existing assertions otherwise
remained green. This is RED evidence only, not GREEN, browser/a11y, Task 5, Search,
Phase 1, or home-readiness acceptance.
