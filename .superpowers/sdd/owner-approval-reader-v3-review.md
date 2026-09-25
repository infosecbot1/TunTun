# Owner approval reader — v3 author-only independent review

Date: 2026-09-22

Immutable review basis:

- accepted `owner-approval-reader-implementation-brief.md`, SHA-256
  `790931b7f6b98634b56fe56fef6e140f2181731ef07d9e31e2e5157f4ac3c33b`;
- final v3 section of `owner-approval-reader-report.md`, SHA-256
  `b2fa4ac8d3c7b17b70f78844c71b60af228a574319b4564031471d13148d2797`;
- `owner-approval-reader-v2-independent-review.md`, SHA-256
  `356751d783d9c672b7d6290549445ce947992a4daa6b5faa1e436a6b6cc60beb`;
- `owner-approval-reader-test-authoring-v3-delta.diff`, SHA-256
  `6fb80e9803c1eb5b01806e8129bb8da39a2ae477f503ed01c3178671e1423108`;
- exact v3 before-copies, storage SHA-256
  `bcc6f4286ce4e6cf3a3bd550aad0694811f4a591a0bb4886c4e449269006c3b6`
  and HTTP SHA-256
  `f0bdc04a7490ab2cdafcbf2b42578034354bce114e167c9e6e885265ece1b0bf`.

This was a source-only review. I did not import, collect, run pytest, execute SQL,
run mypy, use Git/network, or edit either frozen test module.

## Verdicts

- **Spec compliance: Needs fixes.** All six bounded v2 oracle findings are resolved
  in the immutable v3 packet, but a newly exposed HTTP fixture signature mismatch
  prevents the HTTP module from reaching those test bodies.
- **Test-source quality: Needs fixes.** The six v3 corrections are discriminating
  and locally coherent; the shared HTTP fixture remains non-callable against the
  unchanged authentication service.
- **Runtime/acceptance: Unverified.** Production reader source is absent and no
  connected reader RED/GREEN or Task 6 acceptance is established by this review.
  Root separately reports a fixture preflight failure at handle `69087`, terminal
  `ff855d`; this review relies on static source for the finding below, not on a test
  run performed here.

## V3 six-fix reconciliation

1. **Logical pagination traversal — resolved.** Storage traversal now decodes each
   emitted handle into `(created_at, namespace, request_id.bytes, version)`, compares
   the exact sequence to the canonical full page, proves logical uniqueness, and
   authenticates each cursor boundary (`test_owner_approval_views.py:314-326`,
   `:366-413`).
2. **Already-done cleanup failures — resolved.** `_finish_pending_tasks` now joins
   all owned unhandled tasks, including already-complete ones, while call sites mark
   only deliberately consumed outcomes. The focused helper covers an early failure,
   multiple cleanup failures attached to a primary, and an explicitly consumed
   cancellation (`test_owner_approval_views.py:138-209`; representative protected
   gates at `:823-865`, `:946-971`, `:1005-1026`, and `:1307-1341`).
3. **Version grammar without schema bypass — resolved.** The test requires the real
   schema to reject version 2, verifies the proposal/authority/evidence snapshot is
   unchanged, separately exercises invalid key/token grammar, and proves the
   original version-1 handle remains resolvable
   (`test_owner_approval_views.py:728-787`).
4. **Consent equality discrimination — resolved.** The test keeps the genuine
   signed 365-day receipt, installs a real-credential-backed current session, stages
   a fresh request one minute before expiry, proves every live request and session
   boundary is later, then moves time to exact consent expiry only after the actual
   UoW exit (`test_owner_approval_views.py:868-971`).
5. **HTTP handle session binding — resolved.** Both new and legacy handles are issued
   and resolved with `runtime.context`; the distinct harness context is retained for
   its actual mutation flow (`test_owner_approval_http.py:765-799`).
6. **Reader-specific rollback attribution — resolved as a future runtime oracle.**
   The import-safe empty-source case stays separate. The deferred test identifies
   the concrete reader binding and the exact UoW entered while `OwnerReadPorts`
   dispatch is active, then requires zero reader commits, one rollback, completed
   exit, no reader writes, and separately observed route commits
   (`test_owner_approval_http.py:450-598`).

## Findings

### Critical

None.

### Important

1. **The shared HTTP fixtures pass a bearer token to a principal-only API.** Both
   `_runtime` and `_child_runtime` call
   `owner.auth.sessions.require_current_loopback_principal(token)`
   (`tests/integration/test_owner_approval_http.py:221` and `:310`). The unchanged
   service signature accepts `AdminSessionPrincipal`, immediately wraps that value
   in `OwnerRequestContext`, and never parses a token
   (`apps/core/src/tuntun_core/services/auth/owner_passkeys.py:345-358`). Therefore
   fixture construction fails before yielding a runtime, so the HTTP tests cannot
   establish their intended current `503` or future `200` behavior. Obtain/pass the
   actual authenticated principal through the existing compatible boundary; do not
   weaken token or session binding.

### Minor

None.

## Runtime qualifications

- The six source corrections above are approved only as test-oracle design; their
  fixture compatibility, SQL constraints, exception shapes, cancellation cleanup,
  and performance remain execution questions.
- The root-reported HTTP fixture failure is consistent with the exact static type
  and call-shape mismatch. A corrected immutable delta requires rereview before any
  HTTP RED/GREEN can count.
- The absent reader production, composition changes, existing-test migrations, and
  full twelve-path gate are outside this author-only review. Static Ruff evidence
  does not establish collection or component acceptance.
