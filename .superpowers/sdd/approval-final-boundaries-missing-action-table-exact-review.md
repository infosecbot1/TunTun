# Missing action table — exact SPEC / QUALITY review

Reviewed exact proposal `d9741c4d059b57bdee22bc17a9ba9bee4516b864621948ba754ca905f3c976bd` and revised design `d6b435d81c9c3283350f57ee9b3df0d700a433a8bcc376efa1602115f666b6b0` against the frozen `a58bd6b1…` target and existing custody/SQL helpers.

**Verdict: request one narrow control-flow correction before exact acceptance.** The prior restoration-admission and schema-state findings are addressed; no shared lifecycle or authority change is needed.

## Blocking finding

After setup successfully renames the table, the request's `monkeypatch.context()` entry, two `setattr` calls and context exit are outside the `try/except` that captures operation failure. An exception there exits `exercise` before the restoration call. Thus the exact implementation does not provide its promised restoration evaluation after every post-damage failure.

Protect the entire post-damage instrumentation/request interval so restoration is evaluated exactly once through the existing gate even if instrumentation setup/teardown fails. Preserve any already-caught request error when a later controller/patch error occurs, rather than silently overwriting it. Alternatively install instrumentation before damage, but its lifetime still must enclose a restoration-protected controller. Keep all work on the same canonical task; do not add a worker, retry, emergency connection or relaxed observation gate. Add explicit instrumentation-entry/setattr/exit fault model cases, including exit failure after an unexpected O.

## Otherwise accepted

- `_canonical_sql` retains `owner_original`'s unchanged observation gate before allocation. Blocked admission becomes R with zero restoration original/SQL; there is no bypass or sticky-error clearing.
- Both exact ALTER statements, real public mutation request, genuine consent/preparation, same-task recorded ownership delegation, forbidden family path and complete rollback-state equality are preserved. Native callback returns are only detached booleans/tuples.
- Setup failure suppresses the public request. State-aware restoration handles exactly damaged-only and original-only states, rejects ambiguous states and requires successful committed/released helper return. Unverified restoration is no longer conflated with proven damaged schema.
- The reducer preserves S or unexpected O identity, selects R over expected O, and identity-deduplicates R in both custody lists. Unexpected request return cannot be accepted. State equality runs only on the successful expected-denial/restoration path. No imports or neighboring definitions change.

## Model precision

The proposed source-extracted model is appropriate, subject to the corrected whole controller. For the sticky-error admission case, inject the sticky error after the initial clean baseline/setup at the restoration boundary; a sticky error present before exercise would fail the initial snapshot instead and would not exercise restoration. Include both ambiguous schema states and distinguish callback-local observations from committed/released restoration. Synthetic cancellation coverage must remain explicitly synthetic; no model execution was performed in this review.

## Revised exact proposal — blocker resolved

Fully reread and rehashed amended proposal `8154afcf1ff718432aaa64dff9fdeb361043b4fea3674532fa7ad16c5df8eafe`. The outer catch now covers instrumentation context entry, both patches, request and context exit, followed by exactly one gated restoration call. Unexpected O retains identity if context exit also fails, with an opaque secondary note. Expected O plus a context failure instead selects the context failure; the separate interval-error flag prevents even a coincidentally matching PermissionError from being accepted as the expected operation. Existing `_cleanup_note` suppresses note-attachment failures, so that diagnostic step does not create another restoration bypass.

The normal branch, schema callbacks, actual delegation/custody witness, original ALTER statements, full state oracle, restoration-admission gate and R retention remain intact. Required instrumentation fault model cases were added. The earlier sticky-error placement and ambiguous-state model clarifications still apply.

**Final SPEC: ACCEPT. QUALITY: ACCEPT** for this exact singleton proposal. No remaining blocking finding. Source-extracted model verification, applied-diff/static review and bounded native tests remain subsequent gates; this is not a runtime result or broader migration approval.
