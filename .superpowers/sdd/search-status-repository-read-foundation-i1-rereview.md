# Search Status repository read foundation — I1 source rereview

2026-09-23. **I1 closed at source level. Critical 0, Important 0, Minor 0.**
The bounded correction is accepted by this source-only rereview. Final runtime
acceptance remains pending; the corrected full persistence run failed and its
affected regression has not been completed. This is not full Task 3 acceptance.

## Exact scope and independent checks

Reread the complete correction-only patch, all four new test cases, the materializing
read helpers and every read/direct-write callsite, plus the implementation report's
I1 appendix. The original review contract and source-only restrictions remain in
force. No Python, imports, tests, SQL, Node, process discovery, external action,
Git write, implementation edit or subagent was used. Only this rereview artifact
was written, using apply_patch.

Independently verified SHA-256:

| Artifact | SHA-256 |
| --- | --- |
| corrected repository | `7fe5e1a8644e2ce393f7d847ce23e2bd7f342d1877ced892f90d4005d41fed73` |
| corrected persistence tests | `3f698e839e640da98ae62983cc34a02f61c7a54551a56bbc7b64c84c5887143b` |
| correction-only patch | `5585d4fb55e82446eb98627ace1f29f6fe43efa10d8e3271a513afd7f280aa56` |
| original-dirty-before/full patch | `84cc965dde48121200dbe1a607c0de448942e1f3c57b260e36566e4b762ae021` |
| reviewed-v1 source before-image | `78134f4dfd9531679eed9630324f9fd33acd3d14d8e3a8054e3445465639fe7c` |
| reviewed-v1 test before-image | `2a57305e4924db03290afd44adcf05d67c2bb4d2d936f164591af3fbcde7ab1c` |
| latest author report read | `9d6285a82c335a87e92234f490a95c42b40afc05c3165350e6423a55ad3da1e7` |

Fresh `diff`/`cmp` checks independently confirmed both the correction-only patch
against the preserved reviewed-v1 before-images and the complete scoped patch
against the original prepared test/new module. Both comparisons exited 0. The
author report was appended after the earlier hash supplied in dispatch; source,
tests and patches still match the assigned frozen values.

## I1 closure and test authenticity

`apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py:134–169`
now places execution and the relevant result consumption in the same
`SQLAlchemyError` handler. `_read_one` protects `fetchone`; `_read_many` protects
`fetchall`; `_read_mapping` protects `mappings().first`; `_read_mappings` protects
`mappings().all`. Each returns materialized row data instead of exposing a live
result to later unprotected fetching. Each translates failure to exactly
`SearchStatusSourceUnavailable('accounting_unavailable')` with `from None`.

Every prior repository read consumer now calls the appropriate helper, including
coverage, fresh-install emptiness checks, both prefix streams, reverse/index and
household inventories, current/pointer selection, source lookup and receipt-key
presence. SQL text, parameters, ordering, limits, cursor advancement and source
validation semantics are unchanged. All three installer mutation calls remain
direct at lines 278, 322 and 358. The correction does not catch their failures or
alter original-UoW transaction ownership. No public API, producer, verifier,
migration, ownership or dependency change is present.

The new test-only delegating result at
`tests/integration/search/test_search_status_persistence.py:2082` operates after
the actual UoW's execute succeeds and consumes the original result before raising
a synthetic `OperationalError`. This is a narrow negative read-fault injection;
it does not fabricate accounting or replace the original connection/transaction.

The three read cases at line 2122 cover mapped coverage `all`, exact route
`fetchone`, and selected mapped index `first`. They require the exact closed
reason/text, null explicit cause, the expected execute/fetch event sequence and
an unchanged persisted snapshot. They use the existing authentic installed-source
fixture, not forged positive financial or new-operation rows.

The installer case at line 2173 uses the genuine pre-upgrade reserve/route/call/
settlement/receipt producer chain. Before the receipt-page `fetchall` failure it
asserts a real tentative index row, incomplete coverage, the original bounded
256-row query and empty initial receipt cursor. The failure escapes the callback
and original caller UoW; afterward the test requires the entire pre-install
snapshot and zero index rows. Existing route/receipt page-write-trigger tests
and their raw `DatabaseError` expectations are unchanged. All four helper result
consumption shapes therefore have focused negative source coverage.

No additional Critical, Important or Minor source defect was identified in this
correction. The previous I1 report remains an accurate record of the reviewed-v1
defect; this report closes it for the corrected source hashes above.

## Runtime evidence and outstanding gate

The following results are **author/root-reported**, not independently run or
observed by this source-only reviewer:

- Focused correction RED handle 5742: four raw deferred-fetch OperationalError
  failures. GREEN handle 18064: four passed, 58 deselected, 3.12 seconds. The
  reported failure mode matches the independently inspected old/new boundaries.
- Corrected Ruff, format and source-aware mypy passed according to the author.
- Full corrected persistence handle 84891: terminal exit 1, 5 failed, 13 passed,
  44 setup errors in 17.33 seconds. Shown traces report unchanged SQLCipher setup
  `BEGIN IMMEDIATE` disk I/O errors. The author explicitly notes truncated traces;
  this review does not attribute every failure to the same cause.
- The author reported 100% shared-volume usage and 114 MiB available after that
  run; root later reported 2.7 GiB free. Capacity evidence is consistent with an
  environmental failure but does not prove a sole cause, a repaired environment,
  or a successful test gate. No deletion was performed by this reviewer.
- Earlier 58/126 author gates and root's 184-case combined gate belong to the
  reviewed-v1 source, not this corrected full regression result.

The latest author appendix records all its handles terminal and explicitly
returns runtime to root. No corrected 62-case full persistence pass or corrected
126-case affected regression pass is claimed here. Those fresh successful gates
remain necessary before runtime acceptance; subsequent new failure evidence may
require further source review. No source change is requested solely on the basis
of the reported capacity condition.

Positive actual new-operation producer proof remains deferred under the accepted
staging contract. Real permits/start/CAS/source writers, original-UoW acknowledgements,
removal/recovery owners, Gate B, composition and consumer integration remain required.
Closing I1 does not fabricate or waive that evidence, activate production installation,
or establish full Task 3, home readiness or Phase 1 completion.
