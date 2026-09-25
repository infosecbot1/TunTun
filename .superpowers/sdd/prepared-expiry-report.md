# Prepared-expiry Task 1 implementation report

## Scope

Implemented the bounded C12 repository and service slice only. No commits, staging,
schema migration, container edits, network access, real secrets, external services,
hardware, or Keychain access were used. SQLCipher coverage uses the existing migrated
temporary-database fixture and synthetic keys.

The brief's two same-basename test paths conflict under this repository's non-package
pytest layout. With root approval, the unit test was moved from
`tests/unit/auth/test_prepared_expiry.py` to
`tests/unit/auth/test_prepared_expiry_service.py`; the required integration path remains
unchanged.

## TDD evidence

### Service RED

Command:

```text
.venv/bin/pytest -q tests/unit/auth/test_prepared_expiry.py
```

Result: collection failed with one expected `ModuleNotFoundError` for the absent
`tuntun_core.services.auth.prepared_expiry` module. No service production code existed.

### Service GREEN

Command after implementing the structural service protocols and reconciler:

```text
.venv/bin/pytest -q tests/unit/auth/test_prepared_expiry.py
```

Result: `16 passed, 1 warning`. The warning is the existing LangGraph pending-deprecation
warning. The file was subsequently renamed as described above without changing coverage.

### SQLCipher repository RED

Command:

```text
.venv/bin/pytest -q tests/integration/storage/test_prepared_expiry.py
```

Result: `5 failed, 1 warning`; every failure was the expected `AttributeError` for the
absent `SqlPreparedMutationRepository.expire_stale_in_uow` method after real migrated rows
had been created successfully.

### SQLCipher repository GREEN

The same command passed `5 passed, 1 warning` after the repository implementation. After
self-review added explicit linked-claim, linked-receipt, retained-grant, and partial-state
repair cases, the fresh result was `8 passed, 1 warning`.

## Final verification evidence

```text
.venv/bin/pytest -q tests/unit/auth/test_prepared_expiry_service.py \
  tests/integration/storage/test_prepared_expiry.py \
  tests/unit/auth/test_prepared_expiry_lifecycle.py
```

Result: `37 passed, 1 warning in 3.11s`.

```text
.venv/bin/pytest -q tests/integration/storage/test_owner_action_sessions.py \
  tests/integration/storage/test_owner_profile_mutations.py \
  tests/integration/storage/test_owner_profile_results.py
```

Result: `56 passed, 1 warning in 55.41s`.

```text
.venv/bin/ruff check \
  apps/core/src/tuntun_core/services/auth/prepared_expiry.py \
  apps/core/src/tuntun_core/services/auth/persistence.py \
  apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py \
  tests/unit/auth/test_prepared_expiry_service.py \
  tests/integration/storage/test_prepared_expiry.py
```

Result: `All checks passed!`.

```text
.venv/bin/mypy \
  apps/core/src/tuntun_core/services/auth/prepared_expiry.py \
  apps/core/src/tuntun_core/services/auth/persistence.py \
  apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py
```

Result: `Success: no issues found in 3 source files`.

A larger mixed command reached `59 passed` before an unrelated existing
`test_production_model_timer_proposal_executes_with_shared_parameter_key` failure caused
by a foreign-key reference to `admin_sessions_rebuild`. It did not touch the Task 1 paths;
root owns the broader lifecycle/migration verification and independently reported 24
cleanup selection tests plus 172 adjacent tests passing.

## Changed files

- `apps/core/src/tuntun_core/services/auth/persistence.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py`
- `apps/core/src/tuntun_core/services/auth/prepared_expiry.py`
- `tests/integration/storage/test_prepared_expiry.py`
- `tests/unit/auth/test_prepared_expiry_service.py`
- `.superpowers/sdd/prepared-expiry-report.md`

## Self-review

- Time is sampled only after entering the locked async UoW. The repository requires an
  exact aware UTC `datetime`; the batch limit is an exact integer from 1 through 1000.
- Selection is deterministic by prepared expiry then ID. Fully tombstoned paired rows are
  excluded, so they do not consume future limits. Partial open/expired and nonzero-key
  shapes are repaired idempotently.
- The adapter selects stale open/expired admin-origin pairs, validates the entire selected
  batch before the first write, and checks exact admin-session/idempotency ownership,
  pending/expired proposal status, null execution fields, and absence of all linked claim
  and receipt rows.
- Every prepared and proposal write has an ownership predicate and requires exactly one
  matched row. Invariant conflicts use the single content-free
  `prepared_expiry_reconciliation_failed` error.
- Both wrapped DEKs and both statuses change in the caller-owned transaction. The
  repository never commits. An injected failure on the second paired write rolls back the
  first write through the same UoW.
- `external_pending`, `executed`, nonexpired, and other-origin rows remain byte-for-byte
  unchanged. Authentication grants, claims, receipts, ciphertexts, nonces, root-key IDs,
  commitments, identifiers, and timestamps are retained. An eligible preparation's
  unconsumed grant remains unconsumed after cleanup, while execution lookup fails closed.
- The service does not import SQLCipher adapters, does not close the caller-owned factory,
  propagates cancellation and reconciliation failures, drains full batches before ready,
  and lets the stop event interrupt its periodic wait.

## Limits and retention boundary

This is logical cryptographic erasure of the two current wrapped-DEK fields plus terminal
status transitions. It does not physically purge prior SQLite pages, WAL pages, backups,
or copied files. It intentionally retains proposal/audit metadata and all grant/claim/
receipt evidence. It does not implement owner transport, browser, CLI, schema migration,
or the remaining Phase 1 work. Production container and runtime lifecycle integration are
owned and reported by root.
