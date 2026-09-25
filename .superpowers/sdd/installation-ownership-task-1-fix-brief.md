# Ownership foundation review corrections

Execute only after ROOT dispatches this fix and transfers runtime. Existing workdir:
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

Read original task brief and independent review report. This correction supersedes
the frozen plan only for the small durability/compatibility defects listed below.
User delegated small design changes. No new authority or product policy is adopted.

## Scope

Edit only:

- `apps/core/src/tuntun_core/deploy/ownership_store.py`
- `tests/unit/deploy/test_ownership_store.py`
- `tests/integration/storage/test_migrations.py`
- Append fix report to `.superpowers/sdd/installation-ownership-task-1-report.md`.

Beforeimages for this fix are under installation-ownership-task-1-fix-before.
Original task-wide beforeimages remain the independent review baseline. No Git
write/commit, installs/downloads/sync/uv run, native auth, Keychain, installed data,
clocks/settings, network/listeners, browser, provider, robot/VPN or unrelated edits.
Use apply_patch. Existing .venv only; one runtime owner, explicit terminal handback.

## Required corrections

1. Persist the ownership-continuity directory entry in its containing directory
   before acknowledging any record or fence. `ensure_private_directory(root)`
   does not fsync its containing directory. Use the existing trusted directory
   APIs and positive fd/path revalidation. Require an already-existing trusted
   database.parent before creating its ownership-continuity child; do not silently
   create an un-fsynced ancestor chain. Hold/open its descriptor long enough to
   fsync the actual containing directory. Repeated lock acquisition must also
   heal a prior failed directory-publication attempt before acknowledgements.
   Preserve lock ordering and cleanup-primary-error behavior.
2. A failed directory fsync after record link can leave a valid permanent record.
   Same-context retries must not acknowledge durability merely because bytes match.
   Add the required directory durability barrier both when `publish` sees an
   identical existing record and before `require_fenced` returns a valid fence.
   The marker stays immutable/permanent on failure. Do not delete or replace it.
3. Restore the existing migration graph assertion that
   `0023_search_status_lifecycle` has parent `0022_owner_approval_evidence`, keeping
   the added 0024→0023 assertion and all older edges.

## TDD

Before implementation, add deterministic tests to the real store test file and
run RED. Use temporary paths only, real descriptor/file operations, and narrowly
patch `os.fsync` while preserving the original callable:

- Verify a successful first fence syncs the containing database directory, not
  merely the new ownership-continuity child. Capture fstat fd identities so the
  assertion checks the actual containing directory.
- Inject failure on the containing directory fsync: no successful lease/fence
  acknowledgement and no record publication. Removing the failure allows retry.
- Inject failure on ownership-continuity directory fsync after successful file
  link. A valid closed.json remains; repeated `fence` and `require_fenced` in the
  same locked context still fail while the barrier fails. After restoring fsync,
  retry acknowledges the original immutable operation, not a new operation.
- Repeat the post-link failure/retry pattern for an identical positive record
  passed to `publish`; matching bytes alone must not bypass the failed barrier.

Ensure fault injection starts after acquiring the initial lock where necessary,
so it reaches publication, not unrelated acquisition. Preserve exact primary
exception identity; no mocked success receipts, sleeps or production reset helper.

Run covering new tests RED then GREEN; run the complete store + SQL projection +
storage migration tests and Ruff check/format on these three changed Python paths.
Run strict mypy with the original brief's source-aware environment on the store.
Use `-p no:cacheprovider` for pytest (host disk pressure previously reported).
Record complete commands, exits, relevant output and session IDs. At final report
all runtime must be terminal. Do not mark task accepted; ROOT fresh gates and
independent re-review remain.
