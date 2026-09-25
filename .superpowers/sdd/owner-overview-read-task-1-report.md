# Owner Overview read Task 1 report

Date: 2026-09-21

## Scope and result

Created only the authorized Task 1 implementation and integration-test paths:

- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_snapshots.py`
- `tests/integration/storage/test_owner_overview_snapshots.py`

The selector is metadata-only and bounded. It returns a worker-safe primitive
`OverviewSnapshotData`; `overview_snapshot_from_data` reconstructs and revalidates the exact
frozen `OverviewSnapshot`/`OverviewSubject` values outside `AsyncUnitOfWork.run_sync`.

Covered behavior includes subject 0/1/16/17 boundaries, foreign and zero-UUID subjects,
metadata corruption, open/external/terminal preparations, exact expiry, old revoked sessions,
128/129 public pending bounds, 129 elapsed opens, the 4096/4097 inspection boundary, actual
writer chronology, broken operation bindings/states, actual claim transitions, and the real
post-dispatch/prepared-finalization interval.

## TDD evidence

Initial command:

```text
.venv/bin/pytest tests/integration/storage/test_owner_overview_snapshots.py -q
```

The first harness attempt failed because the newly created module had not yet declared the
existing suite's asyncio mark (`async def functions are not natively supported`, exit 1,
terminal handle `f58251`). After adding only `pytestmark = pytest.mark.asyncio`, the same real
SQLCipher-backed test reached `select_owner_overview` and failed at the intentional callable
seam:

```text
NotImplementedError: owner Overview snapshot is not implemented
1 failed, 1 warning, exit 1
```

The initial exact-dataclass return then exposed a real worker boundary failure:

```text
_RejectedDeferredResult: unit-of-work operations must return a synchronous data value
1 failed, 1 warning, exit 1, terminal handle 1eaa8b
```

Root verified that `ProfileClass` is outside the repository-facade enum allowlist and approved
the primitive transfer plus strict reconstruction correction used by existing snapshot readers.
The first worker-transfer GREEN was:

```text
2 passed, 1 warning, exit 0, terminal handle 1eaa8b successor run
```

Two source-grounded defects were subsequently captured RED before correction:

1. `c67a2e`: actual `dispose_subject_revoked` plus the actual profile-deletion inventory
   transition produced `external_pending + cancelled_subject_revoked + expired proposal`; the
   selector incorrectly raised `owner_overview_external_completion_invalid`.
2. `eb4ee2`: after a real succeeded claim/executed proposal, both referenced receipt IDs were
   corrupted to a real receipt owned by another proposal while the original proposal retained
   another receipt. `has_any_receipt` incorrectly allowed the graph (`DID NOT RAISE`).

The narrow GREENs were:

```text
.venv/bin/pytest tests/integration/storage/test_owner_overview_snapshots.py -k 'external_pending' -q
5 passed, 12 deselected, 1 warning, exit 0, terminal handle 667c8b

.venv/bin/pytest 'tests/integration/storage/test_owner_overview_snapshots.py::test_external_pending_is_retained_after_preparation_expiry[executed]' -q
1 passed, 1 warning, exit 0, terminal handle 36176a
```

The five external graphs cover succeeded/executed, cancelled/pending,
cancelled/expired, settled/pending, and settled/expired. Expired variants call the real
`_close_profile_deletion_inventories` transition; all claim changes use the production claim
repository. Succeeded receipt coherence now requires an exact receipt whose `id` and
`proposal_id` match the executed proposal.

## Final verification

Required combined storage gate:

```text
.venv/bin/pytest tests/integration/storage/test_owner_overview_snapshots.py tests/integration/storage/test_prepared_expiry.py -q
45 passed, 1 warning in 44.32s, exit 0
terminal handles: 84631 -> eec278
```

The warning is inherited from `langgraph/checkpoint/base`:
`LangChainPendingDeprecationWarning` for the future `allowed_objects` default.

Statics:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_snapshots.py tests/integration/storage/test_owner_overview_snapshots.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_snapshots.py tests/integration/storage/test_owner_overview_snapshots.py
2 files already formatted

.venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_snapshots.py
Success: no issues found in 1 source file
```

Statics/hash terminal handle: `e07339`, exit 0. Mypy emitted only the existing pyproject note
that `LocalAuthentication`, `Quartz`, and `Security` module sections are unused.

## Final hashes and freeze

```text
639b0469097b49fd340d56de279fc8c0b7da9cf46685dae023a3dc31c64d1a4f  apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_snapshots.py
e6f9019af278eecb20b7fd30039f19730afee43413ac7fed8a7cf774b67fc31d  tests/integration/storage/test_owner_overview_snapshots.py
```

Both files are frozen at these hashes. No test or command handle remains live.

## Self-review and concerns

- SQL selects only explicit metadata columns; no label, draft, commitment, wrapped-key, or
  ciphertext column is selected. A query-observation assertion and decryption trap cover this.
- The actual `MutationCoordinator.prepare` and actual `ActionProposalService.stage_in_uow`
  chronology test advances the injected clock immediately before staging and proves
  `prepared.created_at < proposal.created_at`, shorter prepared expiry, live count, and exact
  prepared-expiry exclusion.
- Fully terminal preparations are excluded by SQL. Elapsed open rows remain inspected and
  validated but are not counted. External pending remains counted after expiry and through
  legitimate claim/proposal terminal intervals.
- An `open` preparation whose proposal was independently invalidated remains a contradictory
  graph and fails unavailable; Task 1 does not silently reinterpret or reconcile it.
- No remaining known implementation defect. Task 2 must consume the primitive transfer and call
  `overview_snapshot_from_data` after `run_sync`, as separately coordinated.

No Git operation, install, network, browser, listener, live database, credential, provider,
robot, VPN, or process-discovery action was performed.

## Independent review v1 corrections (I1/I2)

Only `tests/integration/storage/test_owner_overview_snapshots.py` changed. Production remained
frozen at its accepted hash throughout. The added selector-level private-SQL witnesses cover:

- a successful zero-subject snapshot;
- missing proposal and missing admin-session LEFT JOIN targets reaching fail-closed validation;
- a fully linked foreign-household operation being excluded;
- a deliberately corrupted target/foreign household disagreement reaching fail-closed
  validation (the protective trigger is dropped only inside a transaction that is always rolled
  back); and
- an actual production `ActionMutationCoordinator` dispatch through the synthetic Reachy
  provider, deterministically paused after its durable succeeded claim/executed proposal and
  before owner `MutationCoordinator._finalize_external`. At that boundary the actual selector
  reports one pending operation and no expiry boundary. The gate is then released and the owned
  task joined; the external factory closes in a nested `finally` even if joining fails.

The first I1 fixture run exposed the expected immutability protection rather than a selector
failure:

```text
.venv/bin/pytest tests/integration/storage/test_owner_overview_snapshots.py -k 'zero_subject_scope or dangling_operation_join or fully_linked_foreign' -q
3 passed, 1 failed, 37 deselected, 1 inherited warning, exit 1
failure: IntegrityError: action proposal session binding is immutable
terminal handle: 49225d
```

The test was corrected to perform the synthetic corruption inside a rolled-back transaction;
the rerun was `4 passed, 37 deselected, 1 warning`, exit 0, terminal `6b2b14`.

The first I2 run reached the real synthetic provider but exposed a fixture-generation mismatch:
the reused provider asserted its standalone fixture generation `7`, while the metadata fixture's
real owner generation is `1` (`1 failed`, exit 1, terminal `554936`). The test now scopes that
synthetic observer expectation to the actual persisted owner generation with `monkeypatch`; no
production behavior changed. Its focused rerun was `1 passed, 41 deselected, 1 warning`, exit 0,
terminal `2b3f36`.

Final focused verification after all edits:

```text
.venv/bin/pytest tests/integration/storage/test_owner_overview_snapshots.py -k 'zero_subject_scope or dangling_operation_join or fully_linked_foreign or actual_external_dispatch_counts_before_owner_finalization' -q
5 passed, 37 deselected, 1 warning in 14.01s, exit 0
terminal handle: 1f7c37
```

The warning remains the inherited `LangChainPendingDeprecationWarning` for the future
`allowed_objects` default. Root's already completed combined four-module gate remains
`162 passed, 1 inherited warning`, exit 0, terminals `24114 -> 6050fa`; it was not duplicated.

Final scoped statics:

```text
.venv/bin/ruff check tests/integration/storage/test_owner_overview_snapshots.py
All checks passed!

.venv/bin/ruff format --check tests/integration/storage/test_owner_overview_snapshots.py
1 file already formatted
```

Statics and hash terminal: `c34842`, exit 0.

Final frozen hashes:

```text
639b0469097b49fd340d56de279fc8c0b7da9cf46685dae023a3dc31c64d1a4f  apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_snapshots.py
8624f9e7b3ca6b33633c5b3ecb0d49b495bc99a47c12b57d94fb9a770c71b409  tests/integration/storage/test_owner_overview_snapshots.py
```

No command or owned task remains live. No production, shared fixture, Task 2/3, Git, install,
network, browser, listener, live database, credential, provider, robot, VPN, or process-discovery
action was performed. No known concern remains within I1/I2 scope.

## Review follow-up: corruption restoration proof

Root identified that SQLCipher is opened with `isolation_level=None`, so SQLAlchemy's logical
`connection.begin()` did not necessarily establish a database transaction for the synthetic
DDL/DML corruption. Restoration assertions were added before changing the fixture. The concern
was reproduced exactly:

```text
.venv/bin/pytest tests/integration/storage/test_owner_overview_snapshots.py -k 'dangling_operation_join or fully_linked_foreign' -q
3 failed, 39 deselected, 1 inherited warning, exit 1
terminal handle: b4b5b2
```

Both deleted parent rows remained absent, and the foreign proposal retained the corrupted target
household after `transaction.rollback()`. The fixture now uses explicit SQL
`BEGIN IMMEDIATE`/`ROLLBACK`. It retains post-cleanup assertions that the proposal/session parent
row exists, the proposal has its original foreign household, the exact original protective
trigger SQL is restored, and `PRAGMA foreign_keys` is `1`.

Final affected verification and statics:

```text
.venv/bin/pytest tests/integration/storage/test_owner_overview_snapshots.py -k 'dangling_operation_join or fully_linked_foreign' -q
3 passed, 39 deselected, 1 warning in 2.66s
.venv/bin/ruff check tests/integration/storage/test_owner_overview_snapshots.py
All checks passed!
.venv/bin/ruff format --check tests/integration/storage/test_owner_overview_snapshots.py
1 file already formatted
exit 0, terminal handle: 2163d3
```

Updated frozen hashes:

```text
639b0469097b49fd340d56de279fc8c0b7da9cf46685dae023a3dc31c64d1a4f  apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_snapshots.py
8c4339a6a922c9988e955019c3bc30bedd94b45b31bf4b2c4154ad8b1b4a3676  tests/integration/storage/test_owner_overview_snapshots.py
```

Production remained unchanged. No command or owned task remains live, and no concern remains in
this bounded fixture-restoration scope.
