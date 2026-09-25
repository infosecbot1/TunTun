# Overview operation lifecycle — independent proposal review

Verdict: **ACCEPT the six complete replacements / seven cases for ROOT application and verification.** No concrete source-level specification or quality blocker found. **The remaining two definitions / six cases are design-only and are not approved for application by this review.** No whole-thirteen readiness or runtime-success claim follows.

Reviewed complete proposal `overview-operation-lifecycle-proposal.md`, SHA-256 `c7204a659ef9c574d47d1f43cfee177e379b1b177a48406efd329e2628e75add`, against current snapshot source `9959977bb5d341b9a65127fee5d4568e01ebb77fb5ed4831bc7e6f423feb5354`. Fresh read-only pin check 7a00aa confirms both. Source-only shell/JavaScript review; no Python/import/static/test/native/Git operation or source edit performed.

## Specification review: six ready definitions

| Definition | Cases | Preserved behavior |
| --- | ---: | --- |
| `test_open_preparation_counts_until_exact_expiry` | 1 | One seed commit; both current/exact-expiry selector calls in one read original; rollback; count 1→0 and boundary expiry→None |
| `test_terminal_preparation_is_excluded` | 1 | Seed commit; actual stale expiry at exact boundary/limit 10 returns exactly 1; separate commit; selector read/rollback yields 0 |
| `test_old_revoked_session_operation_remains_visible` | 1 | Seed commit; exact session ID/timestamp UPDATE in its own commit; later read/rollback still counts 1 |
| `test_pending_operation_public_bound` | 2 | Original `[128, 129]` matrix and one full seed transaction; 128 accepted, 129 raises matching `pending_limit`; explicit read rollback |
| `test_elapsed_open_rows_are_validated_but_not_counted` | 1 | All 129 originals seeded in one transaction; observation now+five minutes, no clock replacement; count 0 and next boundary None |
| `test_internal_inspection_boundary_is_4096_not_public_pending_bound` | 1 | One genuine seed plus 4095 clones yields 4096 expired open rows and count 0; separately committed extra clone yields 4097 and `inspection_limit`; both read rollbacks retained |

Independent JavaScript comparisons against the original six definitions find all **11 original assertion expressions**, all `pytest.raises` arguments, all SELECT/UPDATE/INSERT/PRAGMA `exec_driver_sql` calls, all `_prepared_pair` arguments, and all `select_owner_overview` arguments unchanged after layout normalization. Original explicit async commit/rollback counts remain equal per definition. The former separate sync committed windows become separate `commit=True` canonical originals; they are not merged with seed/read transactions.

For the inspection test, the entire clone construction core—from `proposal_row = dict(...)` through the final executemany—is equal after whitespace/trailing-call-comma normalization (1,474 normalized characters). It retains both full-row reads, both `table_xinfo` generated-column filters (`row[6] == 0`), insertion column order, three UUID calls per pair, exact proposal/preparation bindings, list-of-tuples batches, and both SQL statements. Calls remain 4095 then 1, with the first boundary read between the two commits. No cap, truncation, alternate fixture denial, early permission failure or reconstruction-only oracle replaces the actual selector.

## Quality and custody review

- Each replacement uses the existing accepted metadata alias and one explicit `lockout_case[identity_base]` mark. No imports, shared helpers, global alias switches, engines/factories or lifetime owners are added. Unchanged `_prepared_pair` retains the actual signed/encrypted synthetic data and real repository writers.
- Every seed original receives the real descriptor bound to that exact original. This is the previously approved narrow attachment, not late factory registration, a proxy UOW or a fake repository. The accepted metadata fixture already supplies the real same-factory/session/clock prerequisites; no extra family qualification is inferred.
- Each definition has exactly one `_canonical_await` exercise. Nested `_canonical_sql` and local async `clone_rows` do not spawn their own tracked tasks. The actual original stays owned by that exercise through all awaits; `owner_original` and existing settlement prove close/release. No test-local `aclose`, engine access, raw handle or cleanup flag is introduced.
- Clone/revocation callbacks return `None`. Rows/mappings, mutable batch lists and cursors remain inside the synchronous worker callback; selector returns remain the existing detached data. No native-affine result escapes.
- Actual `UnitOfWork.exec_driver_sql` (unit_of_work.py:164) directly forwards its parameter object to SQLAlchemy. Its annotation is narrower than list executemany, but it performs no runtime coercion/rejection. The callback parameter is explicitly `Any`. The installed SQLAlchemy source at engine/base.py:1732–1735 explicitly supports a list of tuple/dictionary parameter sets. The proposed batch is therefore source-supported; this conclusion is not a runtime test.
- The existing `_canonical_await` ten-second body limit and `_settle_worker` ten-second terminal wait remain unchanged. All 128/129 seeds and the 4095-row clone transaction retain their original full cost. The seven cases need ROOT's genuine execution under those limits; no source assertion promises timing success. A timeout must remain a real result, not justify downsampling, bulk-boundary changes, deadline expansion or fake release.

## Remaining two / six: design assessment only

The stated blockers are real. `_claim_factory` creates another accounting factory and September-4 clock, while accepted metadata uses the same retained factory with September-5 clock. `_confirmed_grant` hardcodes its response timestamp to its legacy `_NOW`. Reusing actual accepted authentication plus exact original claim/receipt authenticators is a plausible same-owner composition direction, but needs a complete reviewed implementation and explicit same-clock timing treatment. All five terminal graphs, actual confirmed start/verify/consume and claim authority, profile-deletion closure, empty legacy-event history, second preparation/receipt and mismatch rejection must remain. This review does not approve a synthetic grant, claim or receipt substitute, or claim those five cases are ready.

The actual chronology coordinator calls its supplied `.open()` internally (mutations.py:263), so attaching a facade to a prior seed original cannot supply that later original. The proposed wrapper around real `AtomicMutationScope` is a distinct test composition requiring exact implementation review. Source inspection confirms the coordinator's current `_UowFactoryPort` requires `open`; real scope activation/clearing and task/factory checks must remain delegated. Retaining `require_active_uow` delegation is sensible but not itself evidence that the wrapper is complete or authorized. Its eventual code must prove actual original ownership/terminal behavior, source issuance, one-second stage advance, both strict chronology inequalities and the exact pending expiry transition. No acceptance of that unimplemented singleton is given here.

## Application boundary

Only the six complete named definitions are accepted; preserve ROOT's already migrated corruption definitions, all malformed projection originals until separately approved, legacy fixture aliases and remaining helpers/imports. Obtain whole-file preservation checks and actual finite seven-case terminal evidence after coherent application. No missing-helper RED is appropriate. No broader goal, legacy-fixture retirement, installed-state or full-search/GateB acceptance is implied.
