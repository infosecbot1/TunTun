# Persisted consumed-grant time validation

The owner download gate must recover a genuinely consumed grant from the database,
not accept impossible persisted timestamps. Existing local.py _load_grant omits
issued_at and _grant_from_row parses consumed_at without requiring it to fall in the
issuance window. Scope is this narrow persisted-auth invariant, not a new auth path.

Own only apps/core/src/tuntun_core/services/auth/local.py and focused tests in
tests/integration/identity/test_local_authentication.py (or a small new sibling).
Root/result-gate agent do not edit these files. Preserve all other dirty changes.
No commits/staging, hardware, Keychain, services, network, real secrets or databases.

Use TDD. Add a real SQLCipher consumed grant regression first, proving rejection of
consumed_at before issued_at, exactly expires_at, and after expires_at. Keep the valid
consumed-context recovery AFTER the grant's current expiry working: authorization
was consumed in-window, so current wall expiry is not itself grounds to reject replay.

Include issued_at in every _grant_from_row caller's SELECT. Require issued_at < expires_at
and when consumed_at is nonnull, issued_at <= consumed_at < expires_at. If _GrantState
needs issued_at for ordinary consumption, reject attempted consumption before issuance
as well; do not change assurance/HMAC/recovery semantics. Return existing-style
content-free validation/PermissionError, no private row/secret echo. Check same parser
is used by consumed self-delete and recovery-grant reads so invalid stored state cannot
take an alternate path. Gate agent separately compares consumed_at with current time
and receipt time.

Run focused RED/GREEN, local authentication and recovery regressions proportionate to
the change, Ruff check/format, strict mypy local.py, and diff check. Record exact evidence
and report any invariant conflict to .superpowers/sdd/consumed-grant-time-bounds-report.md.
