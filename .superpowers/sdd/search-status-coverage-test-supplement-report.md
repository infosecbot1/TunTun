# Search-status coverage-integrity test supplement — source preparation

2026-09-23. Prepared source only; NOT RUN and NOT COLLECTED. This is neither a
PASS nor a RED result. The repository module remains absent. These additions
remain quarantined with the existing persistence-test module until root releases
the real repository implementation and its runtime gate. The accounting
implementer retains the sole runtime slot.

## Scope and preservation

Only these three owned files were written, all through apply_patch:

- `tests/integration/search/test_search_status_persistence.py`: append-only
  supplement, 455 added lines, zero removed or changed original lines;
  original 1,098 lines remain the exact prefix of the final 1,553-line module.
- `.superpowers/sdd/search-status-coverage-test-supplement-before.py`: exact
  1,098-line before-image, captured before editing using apply_patch.
- This report.

The entire original test module, accepted repository-blueprint sections 3–6,
schema-integration naming correction, and actual migration
`0023_search_status_lifecycle.py` were read. The accepted migration revision is
`0023_search_status_lifecycle`, with `0022_owner_approval_evidence` as predecessor;
no migration or existing fixture was edited. All existing helpers and tests are
preserved. The test-first skill informed the assertions, but the explicit
source-only assignment defers its runtime phase; no failing-test claim is made.

## Prepared coverage

Seven new test functions describe eight cases because damaged-receipt coverage
has two parameters. By source inspection only, the module now contains 18 test
functions describing 21 cases (13 original plus 8 prepared). No collection was
performed to establish those counts.

1. Reopen the synthetic database after completed installation, run startup
   validation again, and require the complete marker, all four status tables,
   and source rows to remain unchanged. Confirm the selected route/receipt
   through primitive fields.
2. Delete an installed route's genuine source, then require complete-marker
   validation to fail without deleting its existing index or resetting coverage.
3. Swap the turn mappings of two genuine installed routes while retaining the
   route/source counts. Require typed rejection and unchanged damaged state;
   counting alone cannot authenticate the mapping.
4. Retain one of two genuine installed index rows and deliberately corrupt the
   marker to incomplete with null installation counts. Require rejection of the
   committed partial index without clearing, resuming, or rebuilding it.
5. Create a real receipt through the existing producer, move it away from its
   route's exact-turn lookup, and independently exercise a malformed payload at
   an unused canonical receipt key and an intact payload at a noncanonical key.
   Intact route/accounting sources cannot hide either receipt-prefix candidate.
   Require a closed typed failure and rollback to the full pre-install snapshot.
6. Remove only the index pointer to an actual receipt and select that household.
   Require a closed typed failure, unchanged persisted state, and no INSERT,
   UPDATE, DELETE, or REPLACE statements during the read. This also detects
   attempted repair that the existing read helper's rollback would otherwise
   conceal.
7. Produce 257 genuine route/accounting/receipt chains. A test trigger aborts
   the next first receipt-pointer update after 256 pointers have been attached,
   exercising rollback after receipt page one. Require the full pre-install
   snapshot and incomplete/zero-index state after failure. Remove only that test
   trigger and retry; reuse the existing bounded keyset assertions for separate
   route and receipt streams, require both initial empty cursors and both exact
   256th-key cursors, verify complete installation counts of 257/257, every exact
   route-to-receipt pointer, and the selected latest genuine receipt.

All positive accounting, route, and receipt sources come from the unchanged
`_create_legacy_sources` producer chain. There are no invented positive ledger,
reservation, call, route, receipt, or index fixtures. Direct writes are deliberate
corruption or test fault injection against the synthetic fixture only. Snapshot
queries materialize primitive tuples inside run_sync. Query-shape assertions
reuse only the accepted explicit 256-row binary keyset protocol; the read trace
asserts absence of writes, without depending on private repository query shape.
Where prose does not fix one reason for a corruption path, the new helper
requires exactly one member of the accepted closed typed-error reason set.

## Source-only checks and exact hashes

Before mutation, `cmp` established equality of the original module and captured
before-image. After mutation, `head -n 1098` piped to `cmp` established that every
original byte remains the final module's prefix. Read-only source inspection,
line counts, diff inspection, filesystem existence checks, and SHA-256 hashing
were the only checks. The source absence check still reports no
`apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py`.

SHA-256:

- Exact before-image and original module:
  `00f544fd51a65ae056a9667879fd6aca995ea57ec5ca3d806ab1bec333142993`
- Final test module:
  `0f1c4bd8b50c5949cc2474291b3c0a4471555fcce42e5c78ad61da9f1fddea5a`
- Exact unified delta, generated with
  `diff -u --label before --label after` on the before-image and final module:
  `3d586d829c7fd6b5de732b9614402e5a18d5f3fbc0f62499b35f0be55a1c880f`
- Exact appended payload, `tail -n +1099` of the final module:
  `93edfa13bd5da874b130a09af4487dd309a05aaa129cd381d5caeaa3598d116b`

No Python, SQL, Node, application runtime, imports, pytest collection or tests,
lint, Git commands, installs, network, live data, production edits, or child agents
were used. SQL visible in the tests is unexecuted source text.

## Deferred runtime integration concern

Root reported a concrete marshalling concern from accounting implementation:
AsyncUnitOfWork's facade detaches eligible caller frozen dataclasses into owned
`_SynchronousDataRecord` values and rejects records with `__post_init__` methods.
The existing `_select` returns SearchStatusEvidence through run_sync, while
existing `_expected_evidence` assertions construct the original dataclass and
nested legacy keys. Their direct equality/exact-type assumptions may fail at the
adapter boundary before the intended repository behavior is observed. The
owned-record construction was inspected in `repository_facade.py`; this is a
source concern, not an observed failure of these tests.

Existing helpers and assertions were deliberately preserved. New selected-source
assertions use primitive known fields rather than direct dataclass equality;
new snapshot results are primitive tuples. Root must resolve actual adapter
marshalling when the repository exists, retaining exact synchronous evidence
validation inside run_sync where required. Do not weaken UoW/facade guarantees,
invent a different status authority, or count an import/marshalling failure as
behavioral RED. The receipt pagination trigger and genuine producer fixtures
also await that runtime gate.

This supplement prepares the next repository work only. It does not implement
repository persistence, production writer integration, recovery, Gate B audits,
owner readers/UI, or full Phase 1.
