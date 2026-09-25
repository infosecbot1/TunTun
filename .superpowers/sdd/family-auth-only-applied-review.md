# Auth-only migration applied review

2026-09-25. Independent source-only review of the complete 440-line
`family-builder-auth-only-delta.md`, applied helper, three migrated files, and
constructor unit test. No Python, imports, tests, native operations, Git, or
network were run. This is not evidence that 44 native tests pass.

## Verdict

No concrete blocker or unintended caller substitution found in the reviewed
auth-only slice.

- `tests/identity_support.py:181` constructs the real
  `LocalAuthenticationService` with the same raw factory, binding verifier,
  parameter verifier, receipt secret keys, and action-binding keys used by the
  production identity composition. The cast preserves identity, and the helper
  verifies it with `require_uow_factory`. Passing the supplied clock directly
  preserves authentication's `now()` behavior; the former runtime clock's
  `now()` only delegated. There is no factory allocation, clock read, facade
  registration, family writer, guard, or fallback authority in this helper.
- Read-only expression counts match the proposal: 40 in local authentication,
  two in security recovery, and two in action repository tests. The peer call
  explicitly retains `uow_factory_peer`; the KDF test still builds two separate
  factories over one engine and closes both. The confirmed-timer and custom
  native grant helpers use their original factory variables.
- The accounting-factory composition remains in place. Only the now-unused
  guard locals in selected callers have underscore-prefixed names; no stale
  reference to those old names remains in the three files. Recovery's separate
  presence/recovery factories and action/receipt/claim facade registration
  remain intact.
- Local authentication retains exactly one full-builder call and its import,
  inside `test_subject_revocation_closes_local_auth_authorities`
  (`test_local_authentication.py:3621`). Its non-underscored accounting guard,
  real transactional revocation handler invocation, and durable assertions
  remain. It still lacks the newly required installation authority and is
  deliberately an outstanding accepted-fixture migration—not covered or made
  green by this change. The other two files have no full-builder calls/imports.
- The new constructor unit test matches the complete proposed block. Its two
  distinct unopened factory sentinels and unread clock prove only constructor
  non-allocation and factory binding/rejection. It does not supply an auth
  result, family qualification, or simulated native cleanup.

## Verification boundary

The existing custom native grant helper and other legacy native fixtures were
not executed or newly authorized by this review. Authenticating through the
real local-auth service is not genuine family-writer/WebAuthn acceptance.
The narrow migration does not complete the remaining full-builder caller or
positive-family-fixture migrations. Runtime/type/lint outcomes, if any, must be
reported separately from ROOT's actual results.
