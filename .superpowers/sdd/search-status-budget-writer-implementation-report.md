# Owned budget writer implementation — v2 final handoff

2026-09-23. Bounded implementation and author verification are complete; root
acceptance and the wider Phase1/Task3 remain pending. All author handles are terminal;
sole Python/SQL runtime is explicitly returned with this final report. No Git writes, installs,
external/installed/credential/robot activity or child agents used by this writer.
All source edits used apply_patch; Ruff mechanical formatting/import cleanup is
the documented formatter exception. Under native amendment5a1d4a39, only the two
native cleanup-note helper bodies additionally changed; transaction mechanics did not.

## Captured baseline

Exact before-images: `search-status-budget-writer-implementation-before/`.
Before full SHA-256 manifest: `search-status-budget-writer-implementation-before.sha256`.
This includes five production files, five owned existing tests, and the accepted
unchanged operation-handoff test as the fifth bridge-baseline file. The amended
budget draft b08d1615 was captured separately after explicit root handoff. Its
preparation docstring was historical and is now updated. The shell draft376765ba
and five native source/test baselines were also captured before edits. Verification
f3b1e5 matched all17 changed existing file before-images exactly, including both
root-frozen drafts. New tests/fixtures/search_status_owned.py has no baseline.

## Actual staged evidence so far

Each runner was observed terminal before another command was started.

- 61306 / d69e11 terminal1: exact-field/generic-unsealed issuance true REDs;
  two lookup tests failed on absent issuance methods (prerequisites, NOT
  behavioral RED). 4failed59deselected,1warning,0.80s.
- 43293 / 2c40d5 terminal0: bridge unit/transaction/original-outcome suites,
  111passed1warning13.51s after sealed issuance/lookup extension.
- 35309 / 714921 terminal1: new draft five outcome positives reached deliberate
  fail-closed owned-wrapper boundary; generic reserve bypass genuine RED.
  6failed5passed51deselected1warning7.26s. Ownership negatives under the stub
  are not treated as proof of ownership behavior.
- 99007 / 26e5e3 terminal0: actual real-source outcome/atomic rollback/rowcount/
  ownership/original commit-exit/same-token immutable-retry groups,
  17passed45deselected1warning12.10s.
- 86146 / d19e4e terminal1: committed read boundary and source-bound refresh
  failures; live constraints and independently signed alternate-input negatives
  passed. 10failed14passed38deselected1warning27.28s.
- 72232 / a68b59 terminal0: entire original amended budget draft,
  62passed1warning59.32s.
- 82755 / feafac terminal1: newly added strict codec test RED for bool quote
  amount and bool tier bound; 2failed13passed93deselected2warnings7.70s.
- 95486 / e6e026 terminal1 (output037338): 23passed1failed84deselected2warnings
  22.98s. The sole failure was fixture misuse: FakeClock.advance rejects negative
  values. Corrected with an earlier injected real guard clock, preserving the
  required future-source rejection. All codec, migrated caller and independently
  authenticated stored-price substitutions in that selection otherwise passed.
- 5809 / 6a2b1b terminal0: full unit/integration budget directories plus existing
  search budget,308passed2warnings60.48s.
- 30816 / 795880 terminal0: amended bridge112 + original repository mutation72,
  184passed1warning38.65s. New plan/answer rejection and actual retired reservation
  tokens are included in the unchanged genuine mechanics fixture chain.
- 34516 / 045cae terminal0: complete persistence62, including both257-row paging
  cases,62passed1warning482.36s. No exclusions, restarts or substituted timeouts.

The separate original-owner shell draft was collected only after root handoff
7d4abd34 and34516 terminal. 57674/f426d4 passed its original31 cases with1warning
in27.77s. Future route/receipt drafts remain outside scope and uncollected.

Inherited warning: LangChain pending allowed_objects default deprecation.
Combined fixture suites also disclose PytestAssertRewriteWarning for already
imported tests.fixtures.provider_routes. Initial Ruff found formatting/import
issues; mechanical cleanup applied, final static checks are recorded below.

## Implementation currently present

Mandatory sealed reservation issuance and genuine resolved lookup; canonical
closed versioned prepared-input codec retaining immutable full request, exact
UUID/creation/expiry and signed quote/commitment bytes; existing finance kernel
factored for ordinary and owned search reserve; generic web_search rejection;
real source claim before INSERT and same-transaction authenticated bind/CAS;
allowed/denied cursor differentiation; original-task commit/exit/ack shell with
primary-error preservation; separate guard-owned read-only committed result
reconstruction and exact owner lookup before/after read exit; source-aware
reserved/denied same-phase refresh. No route/receipt/validation/terminal events
opened. Historical migration0022 source fixture uses the same finance kernel.

Shared actual-owner fixture: tests/fixtures/search_status_owned.py. Original
budget draft helper names remain available as imports for the independent shell
preparer. The one-call service test and two web_search boundary tests now use
actual owner/service writes and preserve their original review/price assertions.

## Frozen implementation details

The closed canonical versioned input contains full request, exact UUID, original
creation/expiry and genuine signed quote/commitment bytes. No mutable object graph
or live clock/catalog/request/quote authority is retained. Parser bounds:1MiB
envelope,16KiB request, existing131072-byte snapshot,4096-byte commitment; expiry
remains positive and at most900seconds. Duplicate/extra/missing fields, wrong
primitive types (including bool-as-int), noncanonical bytes/UUID/time, incomplete
quote pairing and oversized/malformed inputs fail closed. An invented32-tier
ceiling was removed; a genuinely signed33-tier contiguous LLM price schedule
tests exact round-trip plus real evidence authentication. Existing byte bounds,
strict tier primitive/field schema and selected-tier checks remain.

Generic web_search reserve and generic bind_reservation issuance reject. Only the
actual current deciding body can seal; lookup accepts its authentic unsuperseded
acknowledged token at exact unchanged rollback cursor or committed r+1 source.
Plan publication, answer bodies, copied/foreign records, other tasks, closure,
retirement and supersession reject. No live-owner call is inside the bridge lock.

Finance uses one factored genuine kernel, not a duplicate writer. Original quote,
UUID/request/times survive retry; live month/time/provider review/freeze/current
commitments are rechecked. Claim precedes source INSERT; authenticated source proof
and full sealed equality precede same-transaction CAS. A separately valid signed
alternate row is insufficient. Existing outcomes, warning/denial order, accounting
boundaries and rowcount behavior remain. Allowed->reserved and denied->deciding
both bind the exact genuine source at r+1.

The lexical original enter/run/commit/exit/aclose/ack wrapper is not a transaction
broker. It preserves the exact primary exception/cancellation, only acknowledges
an actually bound original, recovers only that same original after incomplete
exit, fences unknown outcomes, and never delivers before committed acknowledgment
and exit. Pre-entry/claim/pre-bind faults do not invent rollback authority.

Rollback continuation decodes retained bytes then uses authentic retry and the
same wrapper, without a retry loop or repricing. Committed continuation uses one
separate real read-only original with authentic lookup before/after exit, exact
key/r+1/source/time and genuine full-input proof. It never claims, binds, commits,
acknowledges, inserts or reclassifies the result against later live policy.
Read cancellation/error/exit failure or concurrent closure/supersession cannot
deliver. Reservation-only refresh preserves its exact proved source. Route,
receipt, validation and terminal event authority remain closed.

Native amendment5a1d4a39 and diagnosis9d2b6c6b authorized exactly two helper-body
edits: BaseException.add_note with existing fixed prefix plus literal action.
Neither secondary payload/type/str/repr/args nor overridden primary add_note is
used. The guard's own fixed-stage notes use the same bypass. No native transaction,
ownership, worker, commit, exit, outcome or quarantine mechanics changed. Native
tests cover real entry/rollback/close and async ownership release, overridden
primary hooks, secondary __str__ sentinels, incomplete original recovery, and
actual shell native-close faults. Old message assertions were migrated narrowly
to exact fixed notes and entire-note sentinel absence.

## Additional RED/GREEN evidence and statics

- 77185/9ed44e terminal1:10failed5passed198deselected1warning6.05s. Genuine
  native/budget note REDs: secondary payload leakage, secondary __str__ calls and
  overridden primary hook replacing primary. Async expected action typo corrected
  to actual 'ownership release', with no safety assertion removed.
- 25382/664f9c terminal1:2failed2passed28deselected1warning3.05s. Genuine guard
  note overridden-hook RED, fixed with BaseException.add_note.
- 18449/3a683e terminal0: full three storage suites + strengthened shell32,
  250passed1warning67.73s after correction. Includes actual assertion-failure
  barrier teardown releasing worker/original, retaining source/cursor invariants.
- 93611/e6f88a mypy terminal1:10 codec union-narrowing type errors. Added explicit
  casts after exact runtime primitive checks plus canonicalizer typing; no runtime
  validation removed. 24878/39ccf6 terminal0: no issues in7production files.
  Inherited config note: unused LocalAuthentication/Quartz/Security sections.
- 11227/14571a terminal1:1failed78deselected2warnings7.29s. New33-tier test was
  mistakenly synchronous around a task-owned fixture: prerequisite-only failure.
- 25598/db651b terminal1:1failed78deselected1warning5.08s. After async fixture
  correction, genuine old32-tier ceiling rejection RED; ceiling then removed.
- c98669 Ruff check terminal0: all18owned files pass. daae31 Ruff format--check
  terminal0:18already formatted. No skip/xfail or filtering of required cases.
- V1 frozen-source combined gate88228/df4132 terminal0:603passed2warnings556.34s.
  Includes full expanded budget79, original-shell32, existing budget308 and
  bridge/outcome/mutation184 after safe-note correction; no source delta during run.

Exact commands (all from the assigned worktree's existing .venv):

```text
.venv/bin/pytest -q tests/unit/budget tests/integration/budget tests/integration/search/test_search_budget.py --tb=short
.venv/bin/pytest -q tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/storage/test_transaction_outcomes.py tests/integration/search/test_search_status_mutations.py --tb=short
.venv/bin/pytest -q tests/integration/search/test_search_status_persistence.py --tb=short
.venv/bin/pytest -q tests/integration/storage/test_transactions.py tests/integration/storage/test_async_transactions.py tests/integration/storage/test_transaction_outcomes.py tests/integration/search/test_search_status_budget_shell.py --tb=short
.venv/bin/pytest -q tests/integration/search/test_search_status_budget_writes.py tests/integration/search/test_search_status_budget_shell.py tests/unit/budget tests/integration/budget tests/integration/search/test_search_budget.py tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/storage/test_transaction_outcomes.py tests/integration/search/test_search_status_mutations.py --tb=short
MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent <seven apps/core paths in final SHA manifest>
.venv/bin/ruff check <all18paths in final SHA manifest>
.venv/bin/ruff format --check <all18paths in final SHA manifest>
```

The first two gates were repeated in final88228 after native correction. Persistence
source/fixture has not changed since34516; root amendment explicitly permits
retaining that terminal expensive gate for a note-format-only correction.

## Exact frozen source artifacts

- Final18-file manifest search-status-budget-writer-implementation-final.sha256:
  1c5785a658354ee973ae08ab55b216ab76e8e5585fb64eeab65d487402657538.
- Full-context dirty-before/final search-status-budget-writer-implementation-full-context.patch:
  314f804ce383a9a6929f4f7d342626cad55fc4343f0f5f2ddd7d1b2e719af438.
- Separate2native-helper/3storage-test search-status-budget-writer-implementation-native-note.patch:
  11f915edebdd69dc092fa3d860532f94aef46221ae9d98069999067eadb4027a.

## Independent review I1 correction and v2 freeze

Independent source review66929cd5 found C0/I1/M0: both guard wrappers nested
same-original incomplete-exit recovery inside successful entry, while real native
entry can fail after BEGIN and retain an incomplete original/lock. Root confirmed
and released exactly this bounded correction. Receiving-review guidance was used
to read/verify the finding against the real adapter before implementation.

Only guard.py and test_search_status_budget_shell.py changed from v1. Exact v1
correction before-images live in search-status-budget-writer-implementation-i1-before/;
verified f82968 guard37b18b0f and shell8f8e5980 match v1. All v1 manifest/deltas remain
preserved, and the native delta is unchanged. Both wrappers now check original
outcome and attempt original.aclose outside `if entered`; __aexit__ stays inside,
and write acknowledgment stays conditional on actual binding. No replacement UoW,
new owner, cleanup task, native mechanics or financial/repository change occurred.

The two new actual write/committed-read tests invoke genuine BEGIN then fail entry
and the first native cleanup. They assert production recovery on that same original
and task BEFORE primary propagation/fixture teardown, retained exact primary and
safe opaque notes, released writer lock, no source insertion/callback/claim/bind/
commit/ack/retry, unclaimed write authority, unchanged cursor/database, retained
committed acknowledgment and an actual successful subsequent read. Finally teardown
restores faults and drains the actual originals even when the assertion fails.

- 97196/786dc5 terminal1:2failed32deselected1warning4.98s. Genuine write/read REDs
  both fail the production-recovery-before-propagation assertion, not a prerequisite.
- 41336/5d202f terminal1:2failed32deselected1warning3.11s. Production recovery now
  succeeded; test incorrectly expected native aclose to invoke sync.__exit__ again.
  Native source inspection423f4a/9a37a7 shows it invokes sync.close. Corrected
  transparent instrumentation to observe that actual close separately, retaining
  all recovery/authority/lock/result assertions. This was a fixture expectation fix.
- 87757/5b28cf terminal0:2passed32deselected1warning3.02s, genuine focused GREEN.
  All three focused runs used the identical command:
  `.venv/bin/pytest -q tests/integration/search/test_search_status_budget_shell.py -k partial_entry --tb=short`.
- Ruff18 check8db041 and formatcb4545 terminal0; mypy7 95491/abd771 terminal0,
  same inherited unused-platform-section note. No source changes after v2 freeze.
- Covering v2 gate73236/e22582 terminal1:410passed39failed1warning431.59s.
  All required budget79/shell34, three native storage and accepted bridge/outcome
  cases passed. Every failure is in the additionally included unchanged
  test_search_operation_handoff.py, at existing workflow.py:795 constructing
  _OperationHandoff without its mandatory status keyword. These39 are real deferred
  composition failures, not behavioral I1 failures, not unrun and not accepted.
  No compatibility workaround, skip or out-of-scope workflow edit was made.
  The combined command is NOT claimed green. Its terminal tool output was truncated
  at3500tokens from6864, but exact tally, common constructor cause and all39 failed
  test IDs were retained in
  search-status-budget-writer-implementation-v2-deferred-handoff-failures.md.
  Per root direction, no410-case rerun merely to obtain exit0 was performed.
  Exact command:

```text
.venv/bin/pytest -q tests/integration/search/test_search_status_budget_writes.py tests/integration/search/test_search_status_budget_shell.py tests/integration/storage/test_transactions.py tests/integration/storage/test_async_transactions.py tests/integration/storage/test_transaction_outcomes.py tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/search/test_search_operation_handoff.py --tb=short
```

This reruns all owned budget write/shell cases, all three native storage suites and
accepted bridge/outcome cases, with unchanged operation-handoff suite additionally.
V1's603 terminal evidence retains unrelated existing finance/mutation coverage;
I1 only changes the two original-entry cleanup paths. Full persistence62 is retained
under root's explicit no-repeat exception; neither its source nor fixture changed.

V2 exact identities, all under .superpowers/sdd/:

- search-status-budget-writer-implementation-v2-final.sha256:
  71c13ec043abc2fb3ab677e6f4b80274ea26837e9ce055f50402ffa8eb66e90f.
- search-status-budget-writer-implementation-v2-full-context.patch:
  b600936bdd075262b1dc4ea22a8467c0d930ae407a487f49d443448756e5a008.
- search-status-budget-writer-implementation-i1-correction.patch:
  6d3b58e2951d33b0e4399877fcfe8ed024e129003f65b90d74f6103a2dab471c.

Source inventory f82968 independently confirms exactly two production executions
of the shared reserve kernel (owned and ordinary guard), plus only the authorized
historical0022 fixture. Missing constructor/owner forwarding matches the deferred
callers below. No new permissive bypass or future-draft import/collection occurred.

Independent I1 re-review227abe10313213d18e034cf2d2ab9bdc6de8463c3a13cb8708b636f2f96c870d
is C0/I0/M0 (root fully read aa34fd). No source change requested. Post-run checksum
verification618023 confirms all18 v2 manifest entries still match exactly.

## Pending mandatory work / deferred callers

No author runtime handle remains live. Root independent fresh verification and
acceptance remain pending; whole-search suites are not claimed green.
Known deferred callers include production mode_policy/workflow/container, search
receipt/provider_execution/revocation_accounting/accounting_verification/
operation_budget_drain/execution_authority tests, lifecycle profile_search_transaction/
integrity/delete_backup/export_delete tests, and privacy/test_global_reconciliation_runtime.py.
These are UNRUN after mandatory API changes, not passing or accepted.
Root source-only crosscheck ddc4e4 identifies exact current missing constructor
kwargs at apps/core/src/tuntun_core/bootstrap/container.py:2927,
tests/integration/privacy/test_global_reconciliation_runtime.py:871,
tests/integration/search/test_search_operation_budget_drain.py:137 and
tests/integration/search/test_search_execution_authority.py:97.
Direct web_search guard.reserve fixtures remain at
tests/integration/data_lifecycle/test_profile_search_transaction.py:66,
tests/integration/data_lifecycle/test_profile_search_integrity.py:590,
tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py:382 and
tests/integration/data_lifecycle/test_export_delete.py:7916.
No compatibility bypass is authorized.

Writer source crosscheck618023 additionally confirms direct calls at
tests/integration/search/test_search_receipts.py:121,
tests/integration/search/test_search_provider_execution.py:54,
tests/integration/search/test_search_revocation_accounting.py:54 and:186,
tests/integration/search/test_search_accounting_verification.py:165, and the
operation_budget_drain fixture's wrapped direct guard call at:73. The exact
service constructor and lifecycle locations above were reconfirmed. These suites
remain UNRUN after the mandatory API change; unlike the additional handoff39,
their expected incompatibility is source inventory, not executed failure evidence.

Actual route/receipt producers, validation, lifecycle/cleanup/recovery,
committed-start replay, workflow/composition, owner/API/UI, GateB and all installed/
home/release gates remain outside this increment and mandatory later work.
