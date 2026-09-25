# Task 4 report: authorized private SQL backup reader

## Result

Implemented the rollback-only owner backup list source in:

- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_views.py`
- `tests/integration/storage/test_owner_backup_views.py`

No bootstrap, migration, generated API, provider, file, key-provider, or catalog-writer files were
changed by this task. No commit or staging operation was performed.

## TDD evidence

### RED 1: feature boundary

Command:

```text
.venv/bin/pytest -q tests/integration/storage/test_owner_backup_views.py
```

Observed output before adding the modules:

```text
FAILED tests/integration/storage/test_owner_backup_views.py::test_owner_backup_reader_feature_exists
AssertionError: assert None is not None
1 failed, 1 warning in 0.36s
```

### GREEN 1: feature boundary

The two empty modules were added, then the same command produced:

```text
1 passed, 1 warning in 0.16s
```

### RED 2: reader contract

The full integration contract was added before reader implementation. The same command then failed
during collection with:

```text
ImportError: cannot import name 'SqlOwnerBackupReader' from
'tuntun_core.adapters.sqlcipher.owner_backup_views'
1 warning, 1 error in 0.30s
```

### GREEN 2: reader contract

After implementing the scoped snapshot worker and authorized reader, the focused command produced:

```text
38 passed, 1 warning in 12.07s
```

The tests use the migrated private synthetic SQLCipher database, the production async UoW factory,
the current owner authority, and actual `SqlManagedBackupCatalog` state transitions. They cover all
six stored lifecycle states, incomplete failed creation, unverified restore-running state, exact
bands/hash exposure, strict malformed-source rejection, unrelated-household isolation, authority
denial before selection, exact post-deletion label preservation, malformed lookahead rejection, and
tied-timestamp 101-row traversal. Pagination assertions open every randomized handle back to its
UUID before checking page disjointness.

## Final verification

Command:

```text
.venv/bin/pytest -q tests/integration/storage/test_owner_backup_views.py tests/integration/storage/test_owner_metadata_views.py tests/unit/api/test_owner_backup_tokens.py tests/contract/test_owner_backup_list_dtos.py
```

Output:

```text
200 passed, 1 warning in 40.57s
```

The warning is the inherited `LangChainPendingDeprecationWarning` from
`langgraph/checkpoint/base/__init__.py`.

Command:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_views.py tests/integration/storage/test_owner_backup_views.py && .venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_views.py
```

Output:

```text
All checks passed!
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
Success: no issues found in 2 source files
```

## Self-review

- The worker issues one household-scoped nine-column query, fetches exactly 101, validates the
  lookahead row, and returns only immutable primitive nine-tuples.
- First and later pages use descending `(created_at, backup_id)` keyset ordering; the cursor is
  sealed from the final returned row only when a sentinel exists.
- Current authority runs inside the same rollback-only UoW before cursor opening and selection.
- Manifest parsing is bounded, rejects duplicates/nesting/extra fields, validates canonical UUID,
  lowercase archive/hash values, duplicate columns, integer bounds, and chunk arithmetic.
- The page never reads path, recipient, verified timestamp, restore identifiers, archives, files,
  providers, or key stores, and it never commits.
- Stored state and integrity are preserved. Only persisted verified integrity exposes the persisted
  manifest hash. Expiry remains `None`; no lifecycle state or timestamp is fabricated.
- Malformed same-household evidence maps to the content-free `owner_backup_unavailable` error;
  malformed unrelated-household evidence is not selected or parsed.

## Concern resolved during implementation

The original brief requested `max_structure_tokens=9` for the exact five-field manifest. The shared
bounded parser initializes the counter at one, then counts five colons and four commas, so the exact
object requires 10. A valid writer-produced manifest demonstrably failed at 9. The parent confirmed
using 10 as the source-evidenced correction and is updating the governing documents. Tests prove the
exact five-field object is accepted while duplicate, nested, extra-field, and oversized documents
are rejected.

No remaining Task 4 concern is known.
