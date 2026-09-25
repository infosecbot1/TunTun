# Profile lifecycle browser backend compatibility diagnosis

Date: 2026-09-21

Scope: read-only diagnosis of the eight failures in
`tests/security/test_export_download_cleanup.py`. No production or test source was
changed. One focused reproduction was run against
`test_profile_export_token_for_deleted_target_is_terminalized_by_profile_delete`.

## Outcome

The failures are fixture drift, not a defect in export-result cleanup or profile
deletion. All eight tests stop during setup before any result publication,
download, deletion, crash recovery, target-liveness, or binding assertion runs.

The smallest correct repair is to make the child setup in these eight security
tests explicitly use the existing, clearly labelled pre-boundary child-row fixture
`_insert_child_lifecycle_memory_fixture_sql`. Keep the owner row in
`test_memory_export_token_for_deleted_child_target_is_terminalized_by_profile_delete`
on `_seed_deleted_profile_memory`, which continues to exercise the supported adult
`SqlMemoryRepository.create` path.

This is intentionally a historical/legacy cleanup fixture, not a fabricated
current child approval. An action-backed current child record would be the wrong
scenario here: the affected helper asks for `MemoryAudience.SUBJECT_PRIVATE`, while
the production child proposal boundary deliberately accepts only
`GUARDIAN_CHILD` or `HOUSEHOLD_ALL`.

## Reproduction and trace

Command:

```text
.venv/bin/pytest tests/security/test_export_download_cleanup.py::test_profile_export_token_for_deleted_target_is_terminalized_by_profile_delete -q --tb=long
```

Result: `1 failed, 1 warning in 0.68s`.

The exact trace is:

```text
test_export_download_cleanup.py:596
  -> _seed_deleted_profile_memory (test_export_delete.py:1687)
  -> _create_lifecycle_memory (test_export_delete.py:1081)
  -> SqlMemoryRepository.create (memory_repository.py:586)
  -> _require_non_child_subject (memory_repository.py:575, then :307)
  -> PermissionError("child memory mutation requires action-backed approval")
```

The guard is correct. `SqlMemoryRepository.create` now calls
`_require_non_child_subject` before insertion
(`apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py:565-587`), and
that guard rejects active K2/N1 subjects at lines 296-307. The failing security
tests all seed a K2 child first and then transitively invoke the adult public
writer through `_seed_deleted_profile_memory`.

The compatibility migration was incomplete at a transitive call boundary. The
earlier child-authority compatibility audit enumerated direct child calls in
`test_export_delete.py` and converted the four read/export cases, but it did not
enumerate `test_export_download_cleanup.py` importing and calling the shared
`_seed_deleted_profile_memory` helper. Consequently the direct cases use the new
legacy fixture while these eight imported-helper cases still take the now-closed
public child writer.

## Why the legacy-row fixture is the correct model

1. The shared seed helper requests `SUBJECT_PRIVATE` at
   `tests/integration/data_lifecycle/test_export_delete.py:1681-1693`.
2. Production child proposal admission rejects `SUBJECT_PRIVATE`; it permits only
   `GUARDIAN_CHILD` and `HOUSEHOLD_ALL` at
   `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:459-466`.
3. The repository already contains the purpose-built helper
   `_insert_child_lifecycle_memory_fixture_sql` at
   `tests/integration/data_lifecycle/test_export_delete.py:1104-1165`, documented
   as: “Seed pre-boundary child data for export tests; not an approval path.”
4. These tests exercise deletion and download-token compatibility for data that
   may predate the action-backed child writer. Profile deletion must still erase
   those rows, and result cleanup must still bind a memory ID to its stored child
   subject.
5. The action-result store needs only the stored memory row's `subject_id` for
   this behavior. `_memory_record_subject_profile_id` reads `memory_records` at
   `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py:947-962`;
   publish/consume/reconciliation derive and compare the target through
   `_action_result_target_profile_id(_from_result)` at lines 965-989 and
   1041-1063. These paths do not claim or verify a current child approval.
6. A full action-backed fixture would necessarily change the audience and add
   consent, proposal, grant, authority, receipt, audit, and prepared-mutation
   inventory. That would broaden and alter the deletion/crash scenarios without
   strengthening the assertions under test.

The current action-backed patterns remain the right reference for tests that do
claim successful present-day child approval:

- The core writer pattern stages a child proposal and action, consumes a bound
  grant through the real coordinator/provider, and writes record authority in
  `tests/integration/memory/test_child_memory_decisions.py:56-210`.
- The full real-WebAuthn pattern is
  `tests/integration/storage/test_owner_memory_mutations.py:78-188,302-336,352-423`.
- Production creates the authenticated record authority and writes the record and
  authority in one decision transaction at
  `apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py:343-417`.

Those patterns should not be substituted into these cleanup cases because they
cannot produce the deliberately historical `SUBJECT_PRIVATE` child row.

## Proposed repair

File scope: **only** `tests/security/test_export_download_cleanup.py`.

- Import `MemoryAudience` and
  `_insert_child_lifecycle_memory_fixture_sql`.
- At each of the eight affected test setups, replace the child call to
  `await _seed_deleted_profile_memory(...)` with the explicitly named synchronous
  legacy fixture:

  ```python
  child_memory = _insert_child_lifecycle_memory_fixture_sql(
      lifecycle_database,
      household_id=household_id,
      subject_id=child_id,
      audience=MemoryAudience.SUBJECT_PRIVATE,
  )
  ```

- In the four profile-result cases, the return value can be ignored. In the four
  memory-result cases, use `child_memory.memory_id`.
- Preserve the adult owner call at current lines 1296-1300:
  `await _seed_deleted_profile_memory(... profile_id=owner_id)`. This keeps an
  adult public-writer compatibility check in the mixed live/deleted-target case.
- Add a short call-site comment such as “historical pre-action-boundary child row;
  deletion/download cleanup must still handle it.” Do not describe the row as an
  approved current child memory.

Affected tests:

1. `test_profile_export_token_for_deleted_target_is_terminalized_by_profile_delete`
2. `test_profile_export_stream_rechecks_deleted_child_target_after_consumption`
3. `test_production_action_result_download_consumer_rechecks_deleted_child_target`
4. `test_startup_reconciliation_terminalizes_deleted_target_export_after_tombstone_crash`
5. `test_memory_export_token_for_deleted_child_target_is_terminalized_by_profile_delete`
6. `test_memory_export_stream_rechecks_deleted_child_target_after_consumption`
7. `test_startup_reconciliation_cancels_deleted_target_memory_export_after_crash`
8. `test_memory_export_publish_rejects_mismatched_memory_profile_binding`

An alternative one-helper change inside `_seed_deleted_profile_memory` was
considered and rejected. Automatically branching on profile class would hide the
legacy/current distinction at call sites, retain an unnecessary async facade over
raw fixture setup, and make future child uses look like supported public writes.
Explicit calls are safer despite touching the eight setups.

## Assertion preservation

- Profile-export cleanup cases still include a child-owned memory row for deletion
  cascade coverage, while their actual assertions remain result-token
  terminalization and stream revalidation.
- Memory-export cleanup cases still bind the exact `memory_id` to the stored child
  `subject_id`, which is the data used by action-result target derivation.
- The mismatch case still supplies `profile_id=owner_id` against a memory row owned
  by `child_id`, so `publish_once` reaches the intended terminal/cancelled result.
- The live owner-memory branch still uses the public adult repository and remains
  available after child deletion.

## Risks and verification

Risks are narrow:

- The legacy fixture deliberately has no `memory_record_child_authorities` row.
  That is correct for pre-boundary cleanup. If a future test needs recall,
  profile-export body authorization, or proof of current approval, it must use the
  action-backed fixture instead.
- Do not change the child audience to make an action-backed fixture fit; that
  silently changes the historical private-row scenario.
- Do not change production authorization, add an allow-child flag, construct
  `_ChildMemoryWriteProof`, or insert authority rows by hand.

After approval, verify in this order:

1. Rerun the focused reproduced node.
2. Run the eight exact nodes above as one selection.
3. Run
   `tests/integration/data_lifecycle/test_export_delete.py::test_sql_profile_deletion_cascade_closes_seeded_inventory_without_resurrection`
   to confirm the adult `_seed_deleted_profile_memory` path remains unchanged.
4. If those pass, rerun the root's four-module backend compatibility command.

The only observed warning was the inherited LangGraph
`LangChainPendingDeprecationWarning`; it is unrelated.

## Implementation evidence

Status: **GREEN / FROZEN FOR INDEPENDENT REVIEW**

The approved fixture correction was applied only to
`tests/security/test_export_download_cleanup.py`:

- imported `MemoryAudience` and the existing explicitly named
  `_insert_child_lifecycle_memory_fixture_sql`;
- changed exactly eight K2 setup sites to seed historical
  `SUBJECT_PRIVATE` rows through that fixture;
- preserved every existing security assertion;
- preserved the live owner-memory call through async
  `_seed_deleted_profile_memory` and therefore through the public adult
  `SqlMemoryRepository.create` path;
- made no shared-helper or production change and did not fabricate record
  authority or current child approval.

The pre-change RED was established by the focused reproduction above:

```text
1 failed, 1 warning in 0.68s
PermissionError: child memory mutation requires action-backed approval
```

Focused original GREEN:

```text
.venv/bin/pytest tests/security/test_export_download_cleanup.py::test_profile_export_token_for_deleted_target_is_terminalized_by_profile_delete -q --tb=short
1 passed, 1 warning in 15.69s
```

All eight repaired nodes:

```text
.venv/bin/pytest \
  tests/security/test_export_download_cleanup.py::test_profile_export_token_for_deleted_target_is_terminalized_by_profile_delete \
  tests/security/test_export_download_cleanup.py::test_profile_export_stream_rechecks_deleted_child_target_after_consumption \
  tests/security/test_export_download_cleanup.py::test_production_action_result_download_consumer_rechecks_deleted_child_target \
  tests/security/test_export_download_cleanup.py::test_startup_reconciliation_terminalizes_deleted_target_export_after_tombstone_crash \
  tests/security/test_export_download_cleanup.py::test_memory_export_token_for_deleted_child_target_is_terminalized_by_profile_delete \
  tests/security/test_export_download_cleanup.py::test_memory_export_stream_rechecks_deleted_child_target_after_consumption \
  tests/security/test_export_download_cleanup.py::test_startup_reconciliation_cancels_deleted_target_memory_export_after_crash \
  tests/security/test_export_download_cleanup.py::test_memory_export_publish_rejects_mismatched_memory_profile_binding \
  -q --tb=short
8 passed, 3 warnings in 14.52s
```

The two additional warnings are Python 3.12 `multiprocessing` fork deprecation
warnings from the two intentional crash-boundary cases; they are unrelated to the
fixture correction.

Named adult-path preservation case:

```text
.venv/bin/pytest tests/integration/data_lifecycle/test_export_delete.py::test_sql_profile_deletion_cascade_closes_seeded_inventory_without_resurrection -q --tb=short
1 passed, 1 warning in 1.54s
```

Complete root compatibility command:

```text
.venv/bin/pytest tests/integration/api/test_owner_profile_routes.py tests/security/test_downloads.py tests/security/test_export_download_cleanup.py tests/contract/test_owner_api_openapi.py -q --tb=short
120 passed, 3 warnings in 96.55s (0:01:36)
```

This closes the prior `112 passed, 8 failed` result with the same 120 collected
tests and no remaining failure.

Scoped static and diff checks:

```text
.venv/bin/ruff check tests/security/test_export_download_cleanup.py
All checks passed!

.venv/bin/ruff format --check tests/security/test_export_download_cleanup.py
1 file already formatted

git diff --check -- tests/security/test_export_download_cleanup.py
exit 0, no output

git diff --stat -- tests/security/test_export_download_cleanup.py
tests/security/test_export_download_cleanup.py | 58 +++++++++++++++++---------
1 file changed, 38 insertions(+), 20 deletions(-)
```

Frozen changed-file hash:

```text
5dc2a87c43b13a7f4d43ad804dd10f78e415e67aa76b5bfcd6c7e36bcbe95933  tests/security/test_export_download_cleanup.py
```

The diagnosis/evidence note is ignored task metadata; the sole source-tree change
reported by scoped status is the intended security fixture file. No Git write,
install, listener, network, credential, provider, installed database, or real
system action was performed.
