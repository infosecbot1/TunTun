# Search Status repository installation/read foundation — implementation report

2026-09-23. DONE_WITH_CONCERNS — I1 corrected, source rereview C0/I0/M0.
Four deferred-fetch regressions observed RED then GREEN; corrected Ruff,
format and mypy gates passed. After the preserved failed run 84891 and a
root-authorized retry justified by changed storage capacity, unchanged-source
full persistence handle 11937 passed all 62 cases; affected regression handle
53384 passed all 126 cases. Both are terminal exit 0. Sole Python/SQL runtime
is explicitly returned to root, with no author runtime remaining. The original
disk-I/O failure is not erased or established to have a single cause by the
successful retry. Final evidence and hashes are recorded below. Root's final
combined acceptance gate remains separate from this author's delivery.
This is the same future full repository, not full Task 3, production activation,
home readiness or Phase 1 completion.

## Authority and exact ownership

Followed `search-status-repository-read-foundation-implementation-brief.md`,
accepted blueprint sections 2–6 and the section 10 state/selection invariants,
design acceptance, actual migration `0023_search_status_lifecycle.py`, all
prepared tests and their coverage-supplement report, and actual accounting and
receipt verifier interfaces. Used the TDD, systematic-debugging and
verification-before-completion skills. No child agents.

All commands use the assigned live-cloud-production-composition worktree. Root
explicitly handed this agent the sole Python/SQL lane. Existing .venv and
private synthetic SQLCipher fixtures only. No dependency changes, installs,
uv run, Git writes, external access, listeners, providers, native capture,
installed data, credentials or production startup activation.

Owned files only:

- New `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py`.
- Existing `tests/integration/search/test_search_status_persistence.py`.
- This prefix's exact before-image, scoped patch and report in `.superpowers/sdd`.

All file writes used apply_patch. Ruff emitted proposed formatting diffs, which
were converted to apply_patch input; Ruff did not directly write either file.
Original prepared test semantics and equality/source/rollback/page assertions
remain. No migration, UoW/facade, accounting verifier, producer, budget guard,
private bridge, bootstrap, owner/API/UI or dependency file changed.

## Reviewed-v1 source delta and hashes

The before-image was captured before any test edits and matches the brief:

```
0f1c4bd8b50c5949cc2474291b3c0a4471555fcce42e5c78ad61da9f1fddea5a .superpowers/sdd/search-status-repository-read-foundation-before-test.py
78134f4dfd9531679eed9630324f9fd33acd3d14d8e3a8054e3445465639fe7c apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
2a57305e4924db03290afd44adcf05d67c2bb4d2d936f164591af3fbcde7ab1c tests/integration/search/test_search_status_persistence.py
417f679f91cc97b34e71d2df8c8365901e0890d68ac5c8b7185d35be863e4a2b .superpowers/sdd/search-status-repository-read-foundation-scoped.patch
```

The patch contains the new production source against /dev/null and exact
dirty-before-to-final test diff. It is not a HEAD diff and does not absorb
earlier unrelated user changes. Besides necessary imports, `_select` marshalling
and formatting, test edits add scoped regression cases and their helpers.
Original source producers remain unchanged.

Accepted prerequisite files remain byte-identical to the supplied frozen report:

```
68c16335e9f9aa1e4afdf6b3e1915a5370beb278300eca3fdedad2bdce2983a5 services/search/receipts.py
8012e9d10d1a68a0752cc6b3adbe63eb1d9e7d0133d7b8dd98cf4a0982b67273 services/budget/evidence.py
d08e8cea8b24042764380007d7dfeb7ee72dadd841b73c9a1b719ce9e4bfd558 services/budget/guard.py
```

## Implementation and source boundaries

The module exposes frozen/slotted LegacySearchRouteKey and SearchStatusEvidence,
closed content-free SearchStatusSourceUnavailable, SearchStatusWriteConflict,
and SqlSearchStatusRepository(budget_evidence, clock) with the two assigned
install/select methods. It adds no fake producer/permit/CAS methods or callbacks.
Evidence has precisely the accepted fields, no financial amounts, content,
commitments, SQL rows, mutable containers or private ownership capabilities.

Every method uses only its original caller UoW. No commit, rollback, replacement
UoW, provider call, publication, source repair or audit generation occurs.
The trusted clock is sampled once. Returned identities, bounded int64 metadata,
closed phases, exact bools, canonical UTC times and source relationships are
validated synchronously before evidence construction. Arbitrary construction of
a dataclass does not authenticate a source. The canonical contract parser's
zero-offset TzInfo(0) dates are normalized to datetime.timezone.utc at the route
boundary; stored status times still require exact canonical round trips.

Both authentic synchronous verifier functions are reused without modification.
Source verification errors translate into the accepted content-free reason set.
Read-side SQL errors become accounting_unavailable. Installer SQL writes remain
outside that translation so injected DatabaseError reaches the caller and its
original transaction rolls back. Genuine outstanding and conservative failure/
cancelled/ambiguous accounting does not invoke the success-only receipt verifier
when the exact receipt key is absent. Existing receipts require that verifier.

### Installation and complete-marker behavior

- Validate the single version/protocol/baseline marker and exact completion/count
  shape. Missing marker is damage. Incomplete installation rejects committed
  partial index/current/watermark state without clearing or resuming it.
- Independently exhaust route and receipt GLOB streams in binary-key order,
  LIMIT 256, cursor initially '', advancing after each fully processed record.
  No OFFSET or unbounded source fetchall. The existing canonical parsers enforce
  65,536-byte route and 32,768-byte receipt limits; malformed suffixes remain
  candidates and exact full-key equality is required.
- Route pass verifies real accounting and inserts only genuine legacy issue-time
  metadata, revision zero and null operation/phase/validation/receipt fields.
  The independent receipt pass authenticates and attaches each exact receipt.
- Reverse index pages reopen source/receipt relationships and compare both
  directions and current scan counts. Initial reverse/current/household pages
  have no BLOB lower bound, so malformed SQLite text keys cannot hide below it;
  subsequent pages use the last validated UUID bytes. Memory stays page-bounded.
- Complete marker and historical counts are written only after all checks.
  Complete-marker startup validates existing sources/index/current/watermarks
  without writes, relabeling, resetting sequences or repairing damage.
  Installation counts are historical and are not compared with lifetime totals.

### Selection and new-state validation

Read validates the household pointer/current target before choosing a candidate.
New admission sequences outrank legacy issue times; exact current/index copies
collapse only after identity/revision/phase/validation/source agreement. Equal
sequences with different keys fail. Retained/current sequences are bounded by
the preserved watermark; operation aliases across current/index households fail.
Legacy tie-breaking is canonical issue time followed by UUID bytes, never
updated_at, receipt arrival or settlement order.

The selected route/reservation/call/ledger/receipt sources are reopened. The exact
turn receipt key must agree even with a null pointer, so no late receipt binding
or older-receipt splice occurs in GET. Index issue time is checked against the
selected current route too. Complete empty coverage with a retained empty
watermark returns None without resetting it. Read issues no prefix/history scan.

Active phases enforce their required sources; genuine outstanding data remains
outstanding evidence. validation_entered requires authentic succeeded terminal
accounting and a current transition time no earlier than that settlement.
Answered/rejected require the exact verified receipt outcome. Retained new rows
without their matching current owner must be terminal, because legitimate
summary replacement requires completed terminal cleanup. Active rows with their
matching current owner remain supported by the implementation. Gate B-dependent
no_web/interrupted/failed proof remains pending_recovery under the enforced-null
audit schema; audit IDs/times are always null. Current admission/transition times
are real stored times; retained route-only new evidence has neither.

## TDD and runtime record

Every listed command uses the existing .venv; handles were re-polled after
observation timeout, never restarted. Tests use genuine pre-upgrade reserve,
route persist/consume, provider marking/usage/finish, settlement and receipt
writers. Corruption tests change only private synthetic metadata/source copies.

1. Staged the public frozen value types and callable closed install/select
   boundary; no missing-import failure is counted as behavioral RED.
   `.venv/bin/pytest -q tests/integration/search/test_search_status_persistence.py -k 'incomplete_coverage_becomes or legacy_receipt_outcome' --tb=short`
   Handle 62071, terminal exit 1: all three genuine empty/receipt cases fail at
   the staged installation boundary's coverage_incomplete.
2. Initial implementation, full prepared 21-case command: handle 8055, exit 1,
   7 passed/14 failed in 130.35s. Canonical Pydantic route times carry TzInfo(0),
   which the new evidence validator incorrectly rejected by UTC identity.
   Corrected only canonical-route time normalization; no fixture/assertion change.
3. Focused initial command, handle 99855, exit 1: empty case passed, two receipt
   cases reached equality and exposed _SynchronousDataRecord vs original frozen
   evidence identity. This confirmed the brief's exact marshalling concern.
4. `_select` now asserts exact evidence/key types, frozen/slotted shape, bounded
   primitives and null discrimination inside the sync worker. It transports
   explicit primitive tuples and reconstructs validated evidence outside
   run_sync, including SearchOperationKey without sending its custom __post_init__
   through the facade. Original equality/source assertions remain. No UoW or
   key-contract relaxation. Non-pagination command `-k 'not 257'`, handle 95334,
   exit 0: all 19 prepared non-page cases passed in 12.15s.
5. Added two adversarial regressions. Focused `-k 'current_and_retained_equal or reverse_inventory_includes'`,
   handle 93979, exit 1: both DID NOT RAISE (a malformed text orphan below the
   initial BLOB cursor; equal sequence/different operation keys). Corrected
   inventory start and exact-key conflict validation. Handle 87377, `-k 'not 257'`,
   exit 0: all 41 then-current non-page cases passed in 19.60s.
6. Added exact input/metadata/protocol checks, successful read purity and clock
   sampling, historical counts/empty watermark, content-free SQL errors and
   real outstanding/conservative accounting cases. Full command handle 52823,
   terminal exit 0: 50 passed in 213.69s, including all original 21 cases and
   both real 257-route/receipt trigger interruptions and atomic rollback proofs.
7. Root/self-review produced eight additional negative metadata cases around
   genuine sources. Focused command:
   `.venv/bin/pytest -q tests/integration/search/test_search_status_persistence.py -k 'retained_active_new or current_copy_reopens or validation_transition_cannot or closing_validation_bit' --tb=short`
   Handle 62995, exit 1: all eight DID NOT RAISE. Cases: retained orphan active
   reserved/first_pass/validating/closing (four); current/index issue-time
   disagreement; validating timestamp before real settlement; closing validation
   with failed accounting or no accounting (two). Corrections enforce retained
   terminal ownership, exact index/source issue-time agreement, validation's
   authentic succeeded settlement provenance and current transition chronology.
   Same command, handle 19047, exit 0: all eight passed in 3.79s.
   These are negative corruption fixtures, explicitly not successful new writer
   fixtures and not claims of actual producer integration.
8. Final full command, handle 43450:
   `.venv/bin/pytest -q tests/integration/search/test_search_status_persistence.py --tb=short`
   Terminal exit 0: 58 passed, one existing warning, in 195.55s. All original
   21 prepared cases plus 37 added cases passed at the exact frozen source.
9. Only after observing 43450's terminal exit, ran the affected existing-source
   regression command:
   `.venv/bin/pytest -q tests/integration/search/test_search_accounting_verification.py tests/integration/search/test_search_receipts.py tests/integration/search/test_search_route_persistence.py --tb=short`
   Handle 1075, terminal exit 0: 126 passed, two existing warnings, in 42.90s.
   Additional warning is the existing tests.fixtures.provider_routes pytest
   assertion-rewrite warning. No source edits followed these runs.

No genuine source-construction fixture defect was found. Original producers
were not weakened. Existing LangChain allowed_objects deprecation warning
remains visible.

## Static validation and runtime-discipline deviation

Final Ruff check and format check both exited 0 (2 files already formatted):

```
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py tests/integration/search/test_search_status_persistence.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py tests/integration/search/test_search_status_persistence.py
MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
```

Initial static checks exposed formatting/import issues and RowMapping/local
variable/error-field typing. Those narrow corrections now pass. Final mypy
handle 34233 exited 0, no issues in one source file; existing unused platform
override note only.

Deviation: final mypy unexpectedly returned a live handle after the 1-second
observation window, and the orchestration mistakenly dispatched pytest 43450
before observing mypy's terminal. It immediately re-polled the same mypy handle,
which returned exit 0. This was a brief typechecker/Python-test overlap, with no
second SQL workload or database writer. Root was told immediately. Only 43450
was live at that point. Subsequent runtime commands awaited terminal before
dispatch. Both final runtime handles are now observed terminal as recorded above.

A read-only ps diagnostic during the earlier long pagination run was denied by
the sandbox. It was not retried, escalated or used to kill/discover processes;
all actual runtime observation uses the exact retained tool handles.

## Remaining gates and limitations

- Final 58-case persistence and 126-case accounting/receipt/route regression
  results are green. Independent source review/acceptance is still pending.
- New operation selection/state validation is implemented, but positive actual
  new-operation evidence still requires forthcoming genuine permits, start/CAS,
  source bindings and writer integration. Negative forged metadata around real
  financial sources does not satisfy that producer proof obligation.
- No startup installation activation occurred. Actual producer source/metadata
  coupling, private ownership and original-UoW acknowledgements, removals,
  recovery/cleanup owners, Gate B/Task 4, bootstrap/composition and owner/API/UI
  integration remain mandatory before full Task 3 or production acceptance.
- Existing complete coverage validates rather than repairs. Any real source
  corruption or missing required Gate B proof remains a typed unavailable state.

## Reviewed-v1 freeze and prior runtime handback

Final hash validation confirms the exact production source, tests, before-image,
scoped patch and all three accepted prerequisite sources match the hashes above.
No source edits occurred after the final Ruff/format/mypy checks or final tests.
No Git commit was made. Root's independent source-only reviewer has the frozen
delta. Any later accepted finding needs a separately recorded correction and
fresh proportional validation; this report does not claim that review is passed.

The last runtime handle was 1075, observed terminal exit 0. All other listed
handles are terminal. There are no live Python/SQL processes owned by this agent.
Sole Python/SQL runtime ownership is explicitly returned to root now. This
delivery does not authorize or perform production installation, writer activation,
Gate B substitution, an alternate status design, or completion of full Task 3.

## I1 correction — current frozen delta

Root accepted independent review C0/I1/M0, report SHA
`8f5e318d93c16b748df2e4c19f13cb781e0bc3b248e908da7e12da2efccb5727`,
under `search-status-repository-read-foundation-review-adjudication.md`.
The actual live CursorResult was returned by `_read` and consumed outside its
SQLAlchemyError handler. This was a real content-free-boundary defect, despite
failing closed; the prior execute-failure test could not exercise it.

The receiving-code-review skill informed source verification before editing.
Author performed source-only preparation while root's combined reviewed-v1 gate
was live. Only after root explicitly reported handle 28717 terminal exit 0
(184 passed, two existing warnings, 455.50s) and handed back sole runtime did
the author capture reviewed-v1 before-images and make the following correction.
Root's 184-case result is root-reported, not attributed to this author.

### Narrow production correction

Replaced `_read` with four private materializing helpers: `_read_one`,
`_read_many`, `_read_mapping`, `_read_mappings`. Each executes and fully consumes
its exact one-row or already-bounded page read inside one SQLAlchemyError
handler. No live cursor escapes. Result-fetch errors now raise exactly
SearchStatusSourceUnavailable('accounting_unavailable') with suppressed raw
exception cause. Every previous SQL query, keyset cursor and LIMIT is preserved.

All three direct installer INSERT/UPDATE callsites remain direct and unchanged;
there is no blanket exception wrapper around installation, UoW change, verifier
edit, public helper, callback authority or general production result proxy.
The only remaining production exec_driver_sql calls are the four private reads
and three direct writes, confirmed by source scan. All 58 existing tests remain.

### Genuine deferred-fetch RED/GREEN

Command:

```
.venv/bin/pytest -q tests/integration/search/test_search_status_persistence.py -k 'deferred_' --tb=short
```

- Handle 5742, terminal exit 1: all four new cases fail because a raw
  SQLAlchemy OperationalError escapes after successful execution/consumption.
  This is genuine deferred-fetch RED, not an import or fixture prerequisite.
- Handle 18064, terminal exit 0: four passed, 58 deselected, existing LangChain
  warning only, 3.12s after the bounded helper correction.

The test-only delegating result fault operates on the actual original sync UoW
instance and connection. Every targeted SELECT executes normally, then its real
result is consumed before the synthetic SQLAlchemyError is injected. There is
no substituted financial source, callback facade, alternate transaction or
new-operation positive fixture. The cases cover mapped coverage `.all()`, exact
route `.fetchone()`, selected mapped index `.first()`, and installer receipt-page
`.fetchall()` after a real route-index INSERT. The latter explicitly proves
tentative index count 1, still-incomplete coverage, original 256-row query shape
and empty initial receipt cursor before faulting. It then requires original
caller rollback to the complete pre-install snapshot and zero index rows.
Read cases require exact closed reason/text, no exposed cause, and unchanged
full persisted snapshots. Original raw write-trigger rollback tests are retained.

### Current statics, source freeze and artifacts

The exact Ruff check, format check and source-aware mypy commands recorded above
were rerun after correction and all exited 0 synchronously before starting the
full tests. Two files already formatted; mypy no issues in one source file with
only the existing unused platform override note. Formatting was applied using
apply_patch. No runtime overlap, observation-timeout restart, process discovery
or escalation occurred in this correction release.

Current frozen SHA-256:

```
7fe5e1a8644e2ce393f7d847ce23e2bd7f342d1877ced892f90d4005d41fed73 apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
3f698e839e640da98ae62983cc34a02f61c7a54551a56bbc7b64c84c5887143b tests/integration/search/test_search_status_persistence.py
5585d4fb55e82446eb98627ace1f29f6fe43efa10d8e3271a513afd7f280aa56 .superpowers/sdd/search-status-repository-read-foundation-i1-correction.patch
84cc965dde48121200dbe1a607c0de448942e1f3c57b260e36566e4b762ae021 .superpowers/sdd/search-status-repository-read-foundation-scoped.patch
```

Preserved reviewed-v1 artifacts:

```
78134f4dfd9531679eed9630324f9fd33acd3d14d8e3a8054e3445465639fe7c .superpowers/sdd/search-status-repository-read-foundation-reviewed-v1-source.py
2a57305e4924db03290afd44adcf05d67c2bb4d2d936f164591af3fbcde7ab1c .superpowers/sdd/search-status-repository-read-foundation-reviewed-v1-test.py
417f679f91cc97b34e71d2df8c8365901e0890d68ac5c8b7185d35be863e4a2b .superpowers/sdd/search-status-repository-read-foundation-reviewed-v1-scoped.patch
```

The original prepared-test before-image remains byte-identical at
`0f1c4bd8b50c5949cc2474291b3c0a4471555fcce42e5c78ad61da9f1fddea5a`.
The correction-only patch is reviewed-v1-to-current; the updated full scoped
patch remains original-dirty-before-to-current, and the prior full patch is
preserved separately. No unrelated file is included in either delta.

### Full runtime gate and environmental capacity evidence

Runtime handle 84891 ran:

```
.venv/bin/pytest -q tests/integration/search/test_search_status_persistence.py --tb=short
```

It collected 62 cases and exited 1 after 17.33s: 5 failed, 13 passed, 44 setup
errors, one existing warning. Shown setup traces fail in the unchanged
open_sqlcipher `BEGIN IMMEDIATE` during private database migration/setup with
sqlcipher3 OperationalError('disk I/O error'), before repository execution.
No full-suite pass is claimed. The output was large/truncated; the full final
summary was observed, but not every individual failure trace was retained.

Read-only filesystem checks immediately afterward showed worktree, /private/tmp
and the configured private temporary root all on the same 100%-full data volume,
with only 114Mi available. This is evidence of an environmental capacity concern
consistent with the SQL I/O failures, not a source-fix assertion or proven sole
cause. No unrelated storage scan, process discovery, file deletion, source change,
test weakening, restart or subsequent runtime occurred before that handback. Exact corrected source
and test hashes above were revalidated unchanged. Root was notified immediately;
the affected 126-case regression was then unrun for this correction release.

The author's own three private pytest directories were checked read-only:
pytest-219 and pytest-220 occupy 0B; pytest-221 occupies 480K. Removing them would
not materially remedy the shared volume capacity. No files were removed.

At that point, BLOCKED on the environmental runtime gate pending capacity resolution/root
direction. All handles (5742, 18064, 84891) are observed terminal; no author-owned
Python/SQL runtime remains. Sole runtime ownership is explicitly returned to
root at this blocker. Focused RED/GREEN and statics are complete, but full
62-case persistence and 126-case affected regression still require successful
fresh runs before acceptance. Root and the same independent reviewer may inspect
this exact frozen source-only delta. No production activation is claimed.
All prior limitations on actual new-operation writer proof, private ownership,
removal/recovery, Gate B and owner integration remain mandatory and unchanged.

### Changed-capacity authorization and final runtime gates

Root subsequently reported the shared Data volume had externally increased
from 114Mi available to 2.7Gi and then 5,140,524KiB (about 4.9Gi), with no deletion
by root. Root's targeted read-only du handle 63018 was terminal before releasing
sole Python/SQL ownership back to the author. Root explicitly authorized one
unchanged-source retry, conditional on a fresh capacity check, using the complete
62-case collection with --maxfail=1 (early abort on failure, no exclusions).

The author's immediate pre-dispatch read-only df result, chunk 8d2063, showed
17,481,904KiB available (about 16.7Gi) on the same Data volume for the worktree
and private temporary root. No cleanup, dependency action or source/test change
was performed. This changed-environment evidence justified the one retry; an
observation timeout did not. No further retry was needed or performed.

```
.venv/bin/pytest -q tests/integration/search/test_search_status_persistence.py --tb=short --maxfail=1
```

Handle 11937, observed terminal chunk d5a479: exit 0, **62 passed**, one existing
LangChain warning, 322.09s. The same live handle was retained throughout. This
includes both 257-row paging/write-error rollback cases and all four new
deferred-fetch regressions. It does not retroactively turn handle 84891 into a
pass, establish the sole cause of all its failures, or recover its truncated
individual failure traces.

Only after 11937 was observed terminal, ran:

```
.venv/bin/pytest -q tests/integration/search/test_search_accounting_verification.py tests/integration/search/test_search_receipts.py tests/integration/search/test_search_route_persistence.py --tb=short
```

Handle 53384, observed terminal chunk ce5efb: exit 0, **126 passed**, two existing
warnings (LangChain and pytest provider_routes assertion rewriting), 42.80s.
No overlapping Python/SQL runtime, process discovery, restart on timeout or
source edits occurred in this retry/regression sequence.

### Independent rereview, final hashes and handback

Same-reviewer source rereview closed I1 with C0/I0/M0:
`search-status-repository-read-foundation-i1-rereview.md`, SHA-256
`9e8eb3e0e6794986ba1213e6634ea4e84391d9f74b98202966ac3ec31d1f76ff`.
Root reported fully reading and accepting that source-only result. Runtime
evidence above is author-observed and separate from that source-only review.

Final read-only hash validation, chunk 86f3fe, confirms the current source/test,
correction-only patch, original-baseline full patch, original prepared-test
before-image, three reviewed-v1 artifacts and the three accepted prerequisite
sources all remain byte-identical to their recorded SHA-256 values. No source
or test changed after corrected statics, focused GREEN, or either final gate.

All author-owned runtime handles are terminal. The final handle was 53384,
exit 0; sole Python/SQL runtime ownership was explicitly returned to root after
observing that result. Only this report was edited afterward. Root's planned
fresh corrected non-page combined gate and final acceptance are not claimed
here. No Git commit, installed-data operation or production activation occurred.

Delivery status: DONE_WITH_CONCERNS for this bounded installation/read stage.
Actual new-operation writes, permit/CAS/source coupling, private owner identity,
removal/recovery, Gate B and owner integration remain mandatory future work on
the same full repository. Negative corruption metadata tests around genuine
financial sources are not positive new-operation writer proof. This is not
full Task 3, home readiness or Phase 1 completion.
