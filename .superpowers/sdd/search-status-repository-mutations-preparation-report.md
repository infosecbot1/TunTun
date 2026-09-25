# Search status repository mutation acceptance preparation

Status: **DONE_WITH_CONCERNS — UNEXECUTED**. This is source-only test preparation,
not an observed behavioral RED, acceptance run, production implementation, or
Task 3 completion. No runtime handback is needed: this worker was never granted
runtime ownership.

## Files and provenance

Only these new files were authored, using apply_patch:

- `tests/integration/search/test_search_status_mutations.py` — 753 lines;
  SHA-256 `b1f4265dd0a313d46341bf67903909202492a2f262e1af27440c2f1d5ec7b73f`.
- `.superpowers/sdd/search-status-repository-mutations-preparation-report.md` —
  this report.

The target test file was absent before preparation. Accepted inputs matched:

| Input | Verified SHA-256 |
| --- | --- |
| Repository foundation | `7fe5e1a8644e2ce393f7d847ce23e2bd7f342d1877ced892f90d4005d41fed73` |
| Repository blueprint | `b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10` |
| Private bridge contract | `ae4caf2b74c78d1baea2657fee4daedba2202651b0f0905ace6ebac91677952f` |

The repository hash was checked again after authorship and remains unchanged.
Production, existing tests, the root-owned brief, and other workers' artifacts
were not edited.

## Exact composition and authority assumptions

The required future constructor is used without a compatibility fallback:

```python
SqlSearchStatusRepository(
    budget_evidence=budget_evidence,
    clock=clock,
    status=bridge._worker_facet(),
)
```

The accepted repository currently has no `status` constructor keyword and no
`start_in_uow` or `transition_in_uow`. Those callable boundaries must be supplied
by the later authorized implementation lane before these tests can establish
behavioral REDs. Constructor/import/method/fixture/collection errors never count
as the intended failures.

Tests call the exact start and transition signatures in the preparation brief.
The repository must claim its worker facet and record its real candidate;
tests never call `claim`, `require_claim`, or `_record_candidate`, never import
or construct `_Candidate`, and never set cursor/slot fields. `_cursor` only reads
the actual acknowledged slot for assertions. `_SourceIds()` is the permitted
empty source shape for these source-less events, never fabricated financial or
terminal proof.

Each owner is created inside the executing test task using actual
PrivacyOperationTracker admission, SessionAdmission, `_OperationHandoff.begin`,
and `_SearchStatusBridge`. Positive UUIDs/admitted time come from the sole real
start permit. Start mismatches and comparison-only key substitutions are
negative inputs only. Test-owned keys are reconstructed from primitive returned
UUID/sequence tuples; custom keys, evidence dataclasses, permits, and outcomes
never cross `run_sync`'s result boundary.

Each mutation binds the genuine original entered AsyncUnitOfWork in that task.
Commit and exit precede the final owner acknowledgment. Successful writes must
leave the acknowledged cursor unchanged before both commit and exit, and only
the repository-produced candidate may advance it afterward. Forced rollback
raises after the genuine repository callback and before commit; retry preserves
the same permit and immutable arguments.

Tiny route/citation dependencies have no external resources and are never used
to assert successful cleanup. Teardown releases the real test body lifetime
only; it never calls handoff.finish or a completion method. No terminal or
replacement authority follows from fixture teardown.

The scratch SQLCipher fixture migrates to actual head, creates a private 0700
directory, and uses the real factory. Its cleanup removes only its known scratch
database files when eventually executed. The shared existing budget fixture is
used with a local `route_clock` fixture. No legacy financial chain or another
test module's internals are imported. The mismatched worker test uses a second
genuinely migrated database/factory to avoid nesting the original factory's
serialized transaction lock.

## Prepared coverage

There are 18 test functions and 46 parameter-expanded cases by source count;
this is not collection output.

| Cases | Assertions and actual boundary |
| --- | --- |
| Start before installation | Actual repository rejects incomplete coverage; watermark/current/index and every scratch data table are unchanged, cursor absent. |
| Fresh admitted start | Actual empty installer commits first; one sequence at 1, exact current pointer and immutable admission tuple, revision 0, starting, false validation/cleanup, no source/index pointers. All non-status tables remain unchanged. Real selection returns the exact evidence shape with every source field null. Next actual permit captures key/revision 0. |
| Start rollback/retry | Real original transaction rolls back the successful tentative start; complete inventory restored, cursor unavailable, same exact permit retry allocates 1, not 2. No second token is minted. |
| Five immutable start mismatches | Household, operation UUID, turn, context-session, and admitted_at each differ from the actual permit; repository rejection leaves all tables and cursor unchanged. |
| Copied start permit | Real original is bound to the genuine token; a copy is presented to the real repository and must fail before its first write. |
| Wrong worker transaction | Real bound original A and real worker B expose distinct transaction IDs. B cannot allocate in its migrated database; both complete inventories stay unchanged. |
| Second actual owner, starting/deciding | An independently admitted owner/bridge for the same household reaches real start with its own valid permit. Persisted active predecessor rejects replacement with SearchStatusWriteConflict. First tuple/watermark/source set remains exact. |
| Empty watermark at 9/int64 maximum | Mechanical setup creates only the valid household metadata shape with a null pointer. Actual start produces sequence 10 or rejects exhaustion with no writes. This proves allocation arithmetic, not authorized deletion. |
| Decision entered | Real starting to deciding transition returns revision 1, updates exact SQL time/phase, preserves all other tables, and advances cursor only after original commit/exit acknowledgment. Next actual refresh permit captures revision 1. |
| Starting/deciding equal refresh | Same phase/validation/source facts, exactly one revision increase and expected trusted time; every other table remains unchanged. |
| Twelve invalid request combinations | Genuine issued decision/refresh permits reach the real repository; generic reserved/first_pass/validating/answered/rejected/starting targets, wrong decision validation, changed refresh phase/validation, and unsupported no_web/failed/interrupted targets reject atomically. |
| Two deciding refresh violations | After an actual committed deciding transition, refresh into starting or validation=true rejects without changing any data or cursor. |
| Captured event mismatch | A genuine decision permit cannot perform a starting refresh by changing the event argument. |
| Six unavailable owner events | Source-dependent first-pass/validation and no-web/failure/interruption/close events reject at actual body permit issuance from starting. Explicitly no repository CAS is claimed for these cases. |
| Four captured CAS mismatches | Wrong household/operation/sequence/revision with a genuine current permit is rejected by the repository with SearchStatusWriteConflict and exact unchanged inventories. These test input-versus-permit/persisted identity enforcement, not a forced zero-row race. |
| Stale earlier mutation token | After actual decision commit/ack, the next legitimate permit binds the original; presenting consumed earlier token to the repository rejects at worker identity before CAS. Original captured revisions stay 0 and 1. |
| Transition rollback/retry/task identity | Real tentative decision rolls back SQL and cursor; wrong task cannot retry. After real owner authorizes retry, another task cannot bind a genuine entered original. Same owner/token succeeds exactly once; retry after commit rejects with unchanged data. |
| Two backward-clock boundaries | Actual FakeClock start value moves before admission, or before the last actual transition while still after admission. Repository rejects without changes. No transaction/source authority is mocked. |

The shared rejection helper checks full, deterministic scratch data snapshots
inside the worker immediately before and after the caught rejection, then again
after original exit/rollback. This intentionally requires **pre-write rejection**
for these invalid caller/ownership/clock/coverage/predecessor cases, stronger than
merely proving the enclosing transaction later rolls back. Forced rollback cases
separately prove the legitimate tentative allocation/CAS rolls back atomically.

Positive selection checks `total_changes()` before and after the actual reader,
commits that observer transaction, and compares the complete data inventory.
Observation cannot perform settings/source backfill hidden by reader rollback.

## Static self-review and limitations

Only source reads/searches, SHA-256, line counting, and read-only diff whitespace
inspection ran. `git diff --no-index --check /dev/null <new test file>` printed no
whitespace diagnostics; its exit 1 denotes the new-file difference. A line-width
source scan reported no lines exceeding 100 characters. No Python, pytest,
imports, collection, Ruff, mypy, SQL, migration, app/runtime, install, network,
external access, Git mutation, or child agent was invoked.

The test driven development and subagent development instructions were applied
within the explicit source-only delegated release. The brief's no-runtime,
no-children, and no-commit restrictions govern; no test execution, nested
delegation, or commit was inferred from generic skill workflow guidance.

Static review caught and fixed the missing `route_clock` dependency, a nested
factory transaction-lock hazard, and a confounded wrong-task bind assertion
(the final bind test occurs after the genuine owner has authorized retry).
Further syntax/type/fixture compatibility and behavioral correctness remain
unverified. Private read-only cursor shape is an intentional accepted-contract
coupling, and concurrently changing bridge implementation must satisfy that
contract rather than be treated as expected behavior.

No race directly forces a persisted CAS zero-row result after successful worker
claim: that would require an independently authorized competing lifecycle writer
or an explicit negative corruption fixture beyond this preparation. The input
CAS tests and stale-token tests must not be described as that race coverage.
Actual predecessor and watermark constraints do exercise persisted repository
guards when later executed.

## Remaining mandatory source-dependent coverage

Full Task 3 still requires actual BudgetGuard allowed/denied reservation plus
atomic bind, route issuance/index bind, successful accounting/validation,
immutable receipt/terminal bind, real finish/completion and replacement,
legacy/current/profile removal through authorized owners, retained UUID/replay
cases, close/claim/cancellation races, recovery pagination/startup ownership,
mandatory workflow/bootstrap composition, and owner/API/UI integration.
True-to-false validation, terminal refresh, start replay after replacement or
deletion, source replay/recreation, and source-dependent clock ordering need
those genuine producers. No fake terminal fixture was added to claim them.
No-web, failed, interrupted and their cleanup completion remain unavailable
without approved Gate B source policy. Full Phase 1 installed/home/release
acceptance also remains outstanding.

Intended covering command — **NOT RUN**, only for the later runtime owner after
callable prerequisites exist:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_status_mutations.py --tb=short
```
