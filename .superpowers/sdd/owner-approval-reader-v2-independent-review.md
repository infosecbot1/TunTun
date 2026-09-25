# Owner approval reader — v2 independent reconciliation

Date: 2026-09-22

Immutable inputs reviewed:

- accepted `owner-approval-reader-implementation-brief.md`;
- the v2 section of `owner-approval-reader-report.md`;
- `owner-approval-reader-test-authoring-v2-delta.diff`, SHA-256
  `42ace057abf285426af3a26009c73b6565581f5eb46adb02e1143c141e1c241d`;
- the two v2 before-copies, SHA-256 `4fbbe8fbc386a2475fd418d1d089a3a0b1d6221632743802aee6d668bb450bd7`
  and `f805828dbbe27eaae641c122dff8a8e6571dfdd2d4b81296f7bdba8edace5621`;
- the v1 independent review, SHA-256
  `53675feb807536de7256e2da7c57dce5d4411b572bbfdc728958d2fc7869600f`;
- `owner-approval-reader-v2-root-review.md`, SHA-256
  `d936b6c06506d3e169fd39f819b9cbb6e1ae72aff272bc60f7d39d969a62fc9b`.

This was a static reconciliation only. No import, collection, pytest, SQL execution,
mypy, Git, network, source edit, or test edit was performed.

## Verdicts

- **Spec compliance: Needs fixes.** The root's six remaining corrections are all
  supported by the immutable v2 source.
- **Test-source quality: Needs fixes.** Several v2 additions are well structured,
  but six bounded oracles remain incomplete, non-discriminating, or contrary to
  the fixture constraints.
- **Runtime/acceptance: Unverified.** Ruff evidence is static only; no connected
  `503` RED, future `200` GREEN, SQL behavior, cleanup execution, or full Task 6
  acceptance can be inferred.

## V1 finding reconciliation

1. **Installed key identity — resolved.** The HTTP fixture creates one explicit
   bundle/provider, patches the real container builder to install that provider,
   and passes the identical bundle into owner composition
   (`test_owner_approval_http.py:176-205`).
2. **Immutable request-evidence corruption — resolved as a callable fixture
   shape.** Both cases now use legal delete/reinsert instead of the migrated
   no-update trigger (`test_owner_approval_views.py:872-889`,
   `test_owner_approval_http.py:789-810`). Both selected rows are still pending and
   have no event rows, so the schema's request-to-event delete cascade does not
   broaden either corruption setup.
3. **Randomized-token pagination — partially resolved.** HTTP now decodes every
   traversed handle and compares the exact logical sequence. Storage decodes the
   full page and cursor boundaries, but still uses opaque ciphertext for traversal
   uniqueness; Important finding 1 remains.
4. **Storage matrix omissions — partially resolved.** V2 adds nullable historical
   review, time-separated consumption/retry/closure, source-backed count and signed
   metadata assertions, filters, session substitution, stage-2 damage, candidate
   and cumulative-support limits, worker failures, and separate idle/absolute
   movement. The version, consent-boundary, and async-cleanup cases remain invalid
   or incomplete as findings 2-4 describe.
5. **HTTP matrix omissions — partially resolved.** V2 adds complete decoded HTTP
   traversal, state/risk filters, enrollment creation, distinct times, and legal
   corruption. The new-handle resolver context and SQL trace attribution remain
   invalid as findings 5-6 describe.
6. **Async cleanup suppression — not resolved.** The helper improves secondary
   error reporting only for tasks that are still pending; it silently omits
   unconsumed already-done failures.

## Findings

### Critical

None.

### Important

1. **Storage traversal still uses randomized ciphertext as its uniqueness oracle.**
   The full page is decoded into canonical logical keys at
   `test_owner_approval_views.py:262-274`, and each emitted cursor is decoded at
   lines 319-337, but the traversal accumulator at lines 317-338 stores only
   `approval_id`. Because every seal uses a fresh nonce, duplicate logical rows can
   receive distinct strings and satisfy `len(set(seen))`. Decode each traversed
   item and compare the complete sequence with `ordered`, including logical
   uniqueness and every cursor boundary.

2. **Async cleanup still loses early task failures.** `_finish_pending_tasks` at
   `test_owner_approval_views.py:133-157` filters out every already-done task before
   gathering outcomes. If a reader/contender fails before its awaited gate, the
   parent can time out and cleanup will discard the actual failure. Join all owned
   outcomes that were not deliberately consumed, track expected handled failures,
   and test early failure, secondary cleanup failure, and expected cancellation.

3. **The proposal-version stale-handle case violates the no-bypass boundary.**
   `test_owner_approval_views.py:648-668` disables foreign keys and CHECK
   constraints to force version 2, even though current request and token grammar is
   exactly version 1. Assert that the real schema rejects the forbidden change and
   leaves the relational snapshot unchanged; retain invalid-version key/token
   rejection as separate negative grammar evidence. Do not manufacture a
   successful version-2 database state.

4. **The consent equality case is not consent-discriminating.** At
   `test_owner_approval_views.py:751-779`, the clock jumps to the real child-consent
   receipt expiry, which production sets 365 days after grant. The fixture's idle
   and absolute session limits are 15 minutes and 8 hours, and its pending request
   expires earlier still. The expected `PermissionError` can therefore occur
   without evaluating consent equality. Arrange a genuine near-expiry signed
   receipt with a fresh authenticated session and pending request, and prove every
   other publication boundary is strictly later.

5. **The HTTP positive resolves a handle under the wrong session context.** The
   HTTP GET issues `new_handle` for `runtime.context`, whose login creates a distinct
   admin session (`test_owner_approval_http.py:303-328`, `:684-688`). Lines 694-699
   resolve both new and legacy handles using `harness.context`. The token AAD binds
   `admin_session_id`, so the new-handle positive should fail authentication.
   Resolve each handle with its actual issuing context, or issue both under one
   explicitly shared valid context; do not weaken session binding.

6. **The HTTP SQL trace cannot attribute commit/rollback ownership to the reader.**
   `test_owner_approval_http.py:450-510` globally counts every
   `AsyncUnitOfWork.commit`/`rollback` during the signed route, then labels any
   commit as route auth and any rollback as reader cleanup. A committing reader plus
   an unrelated rollback can pass. Add a deferred reader-aware observation that
   identifies the actual reader UoW/call and proves zero reader commits, one explicit
   reader rollback, actual exit, and no reader writes, separately from nonce/auth
   persistence.

### Minor

None.

## Root-claim reconciliation

All six source-backed claims in `owner-approval-reader-v2-root-review.md` are
supported by the immutable v2 inputs and the narrowly checked dependencies:

- request tokens use fresh randomized nonces, so opaque storage uniqueness is not
  logical uniqueness;
- `_finish_pending_tasks` excludes already-done tasks;
- the version test explicitly disables foreign keys and CHECK constraints;
- child durable-memory consent expires after 365 days, later than the fixture's
  session and pending-request boundaries;
- request-token AAD includes the exact admin session ID, while the HTTP and harness
  contexts are distinct;
- the HTTP trace counters have no UoW/call identity and therefore cannot prove
  reader-specific rollback-only behavior.

No concrete unsupported claim was found in the root v2 review. Its statements that
installed-key identity, legal delete/reinsert fixture shape, HTTP logical traversal,
and source-backed count-vocabulary separation are resolved are also supported as
static source observations only.

## Unverified

- Import and fixture compatibility, runtime cost of the 4,096-producer support
  setup, exact exception messages, trigger/FK behavior, and cleanup outcomes remain
  runtime questions.
- The proposed reader source, composition changes, nine existing-test migrations,
  and final twelve-path gate are outside this draft reconciliation.
- Static Ruff success does not establish collection, callable RED/GREEN, SQL
  semantics, or component acceptance.
