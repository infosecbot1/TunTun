# Repository admitted start and initial phase CAS — corrected v2 report

2026-09-23. Bounded staged implementation; full Task3/Phase1 and production activation
remain incomplete. Three owned source/test files are frozen for independent review.
V1 is NOT accepted: independent review74498da3 found C0/I1/M0; root adjudication
47684841 required the retained-new allocation correction. V1 artifacts and exact
report/source snapshots are preserved. V2 fixes I1 with genuine RED/GREEN evidence;
all corrected full runtime and scoped static gates now pass as recorded below.
All retained handles are terminal; independent root verification/acceptance remains
separate from this implementer report.

## Scope and frozen source

- Required real `status: _WorkerFacet` constructor dependency; no nullable/default
  status, production bypass, facade/UoW change or replacement bridge.
- Actual start claims once in the bound original worker, validates exact immutable
  admission, canonical non-nil UUID/UTC values, complete coverage, household
  pointer/watermark, operation conflicts across current and retained index, and
  unexpected existing receipt. Allocation preserves the watermark and checks
  every INSERT/UPDATE rowcount. Candidate is recorded only after all predicates.
- Actual initial transition claims once, compares captured key/revision/event,
  reopens current/pointer/source state, checks immutable turn/session, trusted time
  and closed phase predicates, then executes exact HH/op/sequence/revision CAS.
  Only starting→deciding and unchanged starting/deciding refresh are admitted.
- No commit/new UoW, observer publication, source side effect, caller candidate
  injection or private-result escape. Tests use real original owner commit+exit+ack.
- Persistence test changes are only real idle bridge-facet constructor wiring
  at its two repository constructors plus required imports. Accepted authoritative
  financial fixture construction and all reader/installer assertions are retained.

Manifest: `search-status-repository-mutation-implementation-frozen-v2.sha256`.
Full-context three-file before/final delta:
`search-status-repository-mutation-implementation-final-scoped-v2.patch` (765d06b4).
It includes complete final mutation tests, including their preprepared real owner
fixture; reviewers must examine all 72 cases, not only newly added assertions.
Frozen repository ba4607bd; mutation tests 0c57d56c; persistence tests 7e71c3c0.
Explicit v1→v2 correction delta: `implementation-correction.patch` (b1e5bd23).
Original final-scoped.patch9ea2acc2/frozen.sha256 and v1 snapshots remain unchanged.

Exact dirty-before images are the three `implementation-before-*.py` artifacts:
repository 7fe5e1a8, mutation draft b1f4265d, persistence 3f698e83. Their complete
hashes match the brief. An initial artifact serialization added a trailing blank
line; this was corrected with apply_patch and all before hashes reverified.
No Git commands, staging, commits, broad dirty work edits, external access,
installation, installed DB, credentials, robot, process discovery/kill or cleanup
were performed. Source/test/artifact changes, including formatter diffs, used
apply_patch. Existing synthetic fixture teardown is unchanged.

## TDD and exact runtime record

All Python/SQL/static commands ran strictly serially in existing .venv, with
private synthetic SQLCipher storage only. No process was restarted on silence.
Raw captured test evidence is in `implementation-execution-evidence.txt`.

| Attempt | Exact handle / terminal chunk | Result and classification |
| --- | --- | --- |
| Callable boundaries, focused start RED | 47338 / 5972f0 exit1 | 8failed,38deselected,3.16s. Empty methods returned None: key-result assertion fails, and invalid-input calls do not provide required PermissionError rejection. No missing import/API/constructor error. This is explicitly initial missing-behavior RED, not an observed SQL mutation defect. |
| Allocation first focused gate | 6625 / 953b2c exit1 | 13passed,4failed,29deselected,7.53s. Parameter substring also selected transition tests; those still returned None. Start/rollback/immutable argument/wrong-worker/watermark cases pass. |
| Entire draft transition RED | 73793 / 75c3c8 exit1 | 26failed,20passed,21.08s. Decision/refresh/CAS/rollback/clock paths reach the empty transition and fail int-result assertions; includes negative phase requests. |
| Initial complete GREEN | 19796 / 53f03f exit0 | All original46pass,15.31s. No original assertion removed. |
| Additional edge coverage | 58749 / e6ffcc exit1 | 22pass,1failed,46deselected,6.78s. Failure is a NEW TEST FIXTURE ERROR: missing runtime_settings.version, not a product RED. |
| Corrected receipt corruption RED | 75866 / 949321 exit1 | 1failed,68deselected,0.80s: DID NOT RAISE SearchStatusSourceUnavailable. Valid repository allocation incorrectly coexisted with an unexpected stored turn receipt. |
| Expanded complete GREEN | 94451 / 2093e2 exit0 | 69pass,21.83s after pre-insert receipt check. |

Each test runner reports one inherited LangChainPendingDeprecationWarning about
allowed_objects. No warning suppression was added.

Additional tests cover canonical/nil/type/time inputs, committed-start rebinding
and reclaim rejection, repeated start callback rejection, conflicting operation
UUID in current/index, pointer/revision/turn/session/coverage/source corruption,
and four real SQL zero-affected-row failure points with full original rollback
and same-token retry. Corrupt index/receipt data is negative-only; no fabricated
terminal, financial, audit or cleanup-complete success fixture was added.

Fixture/edit corrections: original46 draft needed no behavioral/fixture changes.
My initial persistence constructor patch matched an earlier clock keyword; source
inspection corrected that before any persistence execution. The added receipt
fixture version correction is separately classified above. Ruff diff reformatted
the prepared draft without removing substantive assertions.

## Static checks and pending full regression gates

- Ruff check 84d152 exit0 initially. Format diff 0b32ae exit1 reported two files
  needing formatting; applied its diff via apply_patch. Format d5cd3f exit0.
- Ruff check bb42ef exit1 then exposed one new overlong SQL string after
  formatting. Split string via apply_patch; final Ruff check b7fe48 exit0 and
  format check27a460 exit0: all three files clean.
- Source-aware mypy12055 /224be9 exit0: no issues in repository. Inherited
  pyproject unused sections LocalAuthentication/Quartz/Security notes remain.
- V1 full persistence35061 /d29981 exit0:62pass,1warning,357.96s, both257 cases.
- Corrected full persistence94554 /3d13d3 exit0:62pass,1warning,410.41s;
  both genuine257 paging cases included, no exclusions.
- Accepted status bridge/transaction48242 /a5812a exit0:108pass,1warning,18.29s.
- Final frozen, post-format mutation4169 /818e44 exit0:72pass,1warning,39.76s.
- Known unchanged facade gate remains root-tracked39 constructor failures/4pass;
  this slice neither repairs nor disguises mandatory later production composition.

## Self-review and remaining mandatory obligations

Repository imports the accepted worker/permit classes; LegacySearchRouteKey is
TYPE_CHECKING-only in status_writes, avoiding a runtime cycle. Existing read and
installer implementation is unchanged. Claim precedes first write; only repository
produces candidates. Missing source, clock reversal, stale identity and malformed
events fail closed. Rowcount failures require caller original rollback, tested at
watermark insert/current insert/pointer update/current CAS. No unowned commit is
introduced. The source-less helper records empty references only after its exact
no-source predicates.

Replacement is conservatively CLOSED for every existing current row: authenticate
it with existing source helpers, then conflict. Real terminal-source + successful
cleanup-completion replacement must be implemented and tested in the following
group; this report does not claim the full replacement branch is delivered.

Adjacent reused-turn integration proof, checked at root request: persistent uniqueness is
NOT proven by admission. PrivacyOperationTracker.admit_turn405–422 rejects a turn
only while retained; release deletes its state at520. TurnCoordinator.start381–413
and SessionManager.start path accept caller turn UUIDs without a persistent-source
lookup. Handoff.begin230–241 prevents current identical binding reuse, not reuse
after retirement/restart. A newly admitted reused HH/turn can therefore coexist
with a prior indexed route or budget.turn binding (unless the exact receipt
presence check rejects it). No broad source scan was added speculatively.
Root47684841 establishes that coexistence itself is not a second v1 defect: the
contract is operation-scoped, so do not invent durable turn uniqueness or claim
turn-wide absence. The mandatory following production test must construct genuine
prior route/reservation without receipt, install, readmit the same turn through
actual coordinator/session, then start/decide and invoke real source writers.
Include reservation-only history; prove no adoption/misattribution/resurrection
of old source/accounting or incorrect lifecycle reconciliation. No production
zero-cost assurance follows before mandatory operation/source coupling is proven.

## I1 correction and fresh evidence

V1 could allocate sequence1 with an absent watermark despite retained NEW
metadata, collide at retained sequence10 when watermark9 survived, or allocate
over retained active metadata with no current owner even when watermark10 existed.
No broad source scan or watermark repair was added. Start now materializes only
the greatest retained new-index row through _read_mapping, validates _status_row
and exact household, calls existing _validate_index_owner (watermark, key and
terminal owner consistency), then _prove before first INSERT. Existing operation
UUID collision gates still run. The accepted helpers and read foundation remain
unchanged. Negative fixtures have active reserved metadata only; no terminal
source or successful financial fixture is fabricated.

17095 /1782f0 exit1: all3 cases genuinely DID NOT RAISE,69deselected,1warning,1.90s.
99845 /239dd9 exit0: corrected full72pass,1warning,37.03s. The new assertions verify
coverage_mismatch specifically, immediate complete DB unchanged before rollback,
original terminal rollback, unchanged cursor and complete post-exit DB unchanged.
Format diff83ba8b exit1 required only new-test formatting, applied via apply_patch.
Fresh Ruff2ac615/format5d1cfc exit0 for all3 files; source-aware mypy69451 /d31cfb
exit0 with inherited unused-section notes. Corrected source remained frozen through
all final gates above. Root reports re-review60b5 read; root acceptance and its
fresh combined mutation/bridge/static verification are separately owned.

Final commands (strictly serial, no exclusions):

```sh
.venv/bin/pytest -q tests/integration/search/test_search_status_persistence.py --tb=short
.venv/bin/pytest -q tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/storage/test_transaction_outcomes.py --tb=short
.venv/bin/pytest -q tests/integration/search/test_search_status_mutations.py --tb=short
```

Final raw gate evidence is in implementation-final-verification.txt; I1 RED and
corrected initial GREEN are in implementation-execution-v2-evidence.txt. Final
manifest also freezes this report, correction report and evidence. No runtime
handles remain live. The lane is returned to root after final artifact/hash
verification; this implementer remains source-only afterward.

Remaining event obligations: first_pass_entered; validation_entered with authentic
successful accounting and captured call/ledger IDs; active_phase_refresh for
reserved/first_pass/validating with exact source predicates; close_requested for
real cleanup/restart including terminal-preservation; no_web_decided,
failure_finalized and interruption_finalized with approved GateB sources.
All reject in this increment; no generic terminal/validation bypass exists.

Remaining methods/seams: bind_reservation (including genuine denied rows), bind_route,
bind_receipt with current/index mirror and source-before-bind claim; exact committed
source verification; separate genuine owner/read-only verify_started_in_uow (known
committed start is never rebound or reclaimed); mark_cleanup_complete and actual
finish proof; authentic predecessor replacement; source/profile removal and recovery
enumeration; lifecycle preflight/fence/drain and distinct restart ownership.
Actual BudgetGuard/route/receipt kernels and mandatory wrapper/caller migration,
both validation/receipt branches, workflow/finally original-task resolution,
real process epoch/composition and owner/API/UI remain immediate mandatory work.
No production activation, full Task3, Phase1, installed/home readiness or release
acceptance is claimed.
