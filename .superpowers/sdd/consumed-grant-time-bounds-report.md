# Consumed grant time-bounds repair report

## Result

Implemented the narrow persisted-auth repair in the assigned local-auth files. A consumed
authentication grant is now accepted only when its persisted timestamps satisfy:

- `issued_at < expires_at`
- `issued_at <= consumed_at < expires_at` when `consumed_at` is present

An unconsumed grant is also rejected with `auth_grant_not_yet_valid` when first-time
consumption is attempted before `issued_at`. Recovery of a grant that was consumed inside
the issuance window remains valid after the current wall clock passes `expires_at`.

## Root cause and data-flow evidence

`LocalAuthenticationService._load_grant()` selected `expires_at` and `consumed_at` but not
`issued_at`. `_grant_from_row()` parsed `consumed_at` without comparing it to the grant's
issuance window. Consequently, both consumed-context readers could return an authenticated
context for an impossible persisted consumption time:

- `require_consumed_context_in_uow()` -> `_load_grant()` -> `_grant_from_row()`
- `require_consumed_self_delete_context_after_revocation_in_uow()` -> `_load_grant()` ->
  `_grant_from_row()`

Recovery grants use the same `_load_grant()` and parser before recovery-specific integrity
and authority checks. The only other `_grant_from_row()` caller is the already-verified
challenge path; its query already selected `issued_at`.

## Changes

- Added `issued_at` to `_GrantState` and to `_load_grant()`'s projection.
- Parsed the three grant timestamps once in `_grant_from_row()` and rejected invalid
  issuance/consumption bounds with the content-free `auth_grant_time_bounds_invalid`
  `PermissionError`.
- Rejected ordinary consumption when the current clock is before `grant.issued_at`.
- Added real SQLCipher integration coverage for persisted `consumed_at` before issuance,
  exactly at expiry, after expiry, invalid `issued_at == expires_at`, and ordinary
  consumption before issuance.
- Kept the existing successful recovery-after-current-expiry regression in the focused
  verification set.

No assurance, HMAC, recovery-binding, or authority-generation semantics were changed.
No invariant conflict was found.

## TDD evidence

RED, impossible persisted consumption timestamps:

```text
UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run --offline --no-sync pytest \
  tests/integration/identity/test_local_authentication.py \
  -k 'consumed_grant_context_rejects_consumption_outside_issuance_window' -q
3 failed, 53 deselected
```

The three failures were the expected `Failed: DID NOT RAISE PermissionError` for before
issuance, exactly at expiry, and after expiry.

RED, ordinary consumption before issuance:

```text
... pytest tests/integration/identity/test_local_authentication.py \
  -k 'consume_rejects_grant_before_issuance' -q
1 failed, 56 deselected
```

The failure was the expected `Failed: DID NOT RAISE PermissionError`.

RED, invalid persisted issuance window:

```text
... pytest tests/integration/identity/test_local_authentication.py \
  -k 'rejects_invalid_persisted_grant_issuance_window' -q
1 failed, 57 deselected
```

Before the parser-window check, the call raised `auth_grant_not_yet_valid` instead of the
expected persisted-state validation error.

GREEN, focused boundary and valid-expired-recovery set:

```text
... pytest tests/integration/identity/test_local_authentication.py \
  -k 'rejects_invalid_persisted_grant_issuance_window or \
      consume_rejects_grant_before_issuance or \
      consumed_grant_context_rejects_consumption_outside_issuance_window or \
      consumed_grant_context_can_be_recovered_after_grant_expiry' -q
6 passed, 52 deselected
```

## Broader verification

```text
... pytest tests/integration/identity/test_local_authentication.py -q
58 passed, 1 warning in 38.46s

... pytest tests/security/test_recovery.py -q
21 passed, 1 warning in 20.79s

... ruff check apps/core/src/tuntun_core/services/auth/local.py \
  tests/integration/identity/test_local_authentication.py
All checks passed!

... ruff format --check apps/core/src/tuntun_core/services/auth/local.py \
  tests/integration/identity/test_local_authentication.py
2 files already formatted

... mypy --strict apps/core/src/tuntun_core/services/auth/local.py
Success: no issues found in 1 source file

git diff --check -- apps/core/src/tuntun_core/services/auth/local.py \
  tests/integration/identity/test_local_authentication.py
exit 0, no output
```

The pytest warning is the pre-existing LangGraph pending-deprecation warning for
`allowed_objects`; it is unrelated to this change.

## Scope and repository state

Changed only the assigned implementation and focused integration test, plus this report:

- `apps/core/src/tuntun_core/services/auth/local.py`
- `tests/integration/identity/test_local_authentication.py`
- `.superpowers/sdd/consumed-grant-time-bounds-report.md`

The shared worktree already contained numerous unrelated modifications. They were preserved.
No files were staged or committed, and no network, services, hardware, Keychain, secrets, or
external databases were used.
