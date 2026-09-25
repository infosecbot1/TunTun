# Browser download review repairs

Read browser-download-brief.md and browser-download-report.md as binding context.
Independent review found two Important requirement violations in the current delta.
Root verified both against the request/header handoff and accepted the findings.
No user design conflict: these are existing requirements4 and6.

## Findings

1. client.ts logout around1116 interprets absence from downloadControllersWithHeaders
   as unknown/ambiguous nonce. The set is populated only after successful metadata
   validation around1214. A503 with a valid fresh DPoP nonce can be parsing a hanging
   error body after the raw transport has already rotated auth. Logout then clears
   usable auth and never attempts remote logout. Reproduce with a synthetic503 JSON
   Response whose body waits indefinitely; confirm the fresh nonce was accepted,
   invoke logout, and require a second authenticated POST using that fresh nonce,
   prompt body cancellation, no artifact publication, and eventual auth clearing.
   Track transport/header/nonce certainty separately from successful artifact
   admission, including the asynchronous handoff. Preserve fail-closed cancellation
   for genuinely unknown transport outcomes and existing single-download admission.

2. client.ts downloadHeadersOnce around1279-1294 can complete metadata validation
   after its outer abort waiter rejected, mark accepted=true and skip cleanup. The
   outer function never receives its response, so it cannot cancel it either.
   Reproduce by scheduling clear() in a microtask when Content-Disposition is read
   from a valid synthetic Response. Existing behavior rejects the download but leaves
   cancel count0/bodyUsed=false. Maintain unambiguous response cleanup ownership
   throughout header/metadata handoff; late accepted results must still be cancelled.
   Assert exactly one underlying source cancellation, no returned artifact, unlocked
   body, no leaked timers/listeners, and continued fail-closed auth after clear.

## Implementation and reporting

- Own only apps/admin/src/api/client.ts, tests/unit/admin/client.test.ts and (if
  actually needed) client-types.ts. Higher-level client task is reviewed/frozen.
- TDD: each new regression must fail for the review finding before fixing it.
- Re-run covering low-level suite, full admin suite, TypeScript and scoped ESLint.
  Admin cwd: node_modules/.bin/vitest run ../../tests/unit/admin/client.test.ts;
  node_modules/.bin/vitest run. Root: apps/admin/node_modules/.bin/tsc --noEmit
  -p apps/admin/tsconfig.json. No dependencies/real networks/services or commits.
- Append RED/GREEN commands/output, exact changes and self-review to
  browser-download-report.md. No wholesale architecture rewrite, retry protocol or
  public API expansion is needed. Ask if ownership/semantics remain unclear.
- Return concise status, final counts, and report path. Parent will generate a new
  diff packet, send it to the same independent reviewer, and re-verify acceptance.
