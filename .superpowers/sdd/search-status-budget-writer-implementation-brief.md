# Owned budget reservation integration — implementation group

2026-09-23 bounded exception to the original-UoW unchanged clause: read and follow
search-status-budget-native-note-root-amendment.md. Only the two native secondary
note helper bodies and their genuine note-format tests are additionally released,
after current34516 is terminal. All transaction mechanics remain frozen; separate
before-images/delta and integrated safe-note RED/GREEN/review are mandatory.

> For agentic workers: use subagent-driven-development, test-driven-development and verification-before-completion. Runtime is granted only by the explicit controller dispatch below. All Git-write holds override commit defaults.

**Goal:** Make actual search reservation insertion, canonical turn binding, warning mutation and owned status CAS one transaction, acknowledged by its original task only after commit and complete exit.

**Architecture:** SearchBudgetService prepares immutable financial inputs before minting the real owner's bind token. BudgetGuard preserves shared ordinary finance kernels but exposes a mandatory owned search wrapper; the worker claims before source writes and invokes the genuine status repository bind in that same callback. Real canonical source checks and captured revision govern both first bind and separate read-only committed verification.

**Tech stack:** Existing Python, SQLCipher/SQLAlchemy, contracts, asyncio UoW, Ruff/mypy/pytest. No new dependency.

## Authority, inputs and boundaries

Work only in `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
Use apply_patch for all edits. Preserve unrelated dirty work. No children.
No Git writes/stage/commit/merge/push/PR/new worktree/cleanup, dependency install,
download/sync/uv run, network/browser/listeners/SSH/VPN/robot/provider/native
capture/installed DB/Keychain/credentials/commissioning, process discovery/kill.
Existing .venv and private synthetic SQLCipher are allowed ONLY after explicit
sole-runtime handoff; each command must be observed terminal before the next,
including static checks. Timeout never licenses a restart.

Required read: adopted source-writer interface report ef2465af and root
adjudication89554365, blueprint b5f415f9 sections4/6/10, accepted bridge contract
ae4caf2b and root acceptance d1e39289, plus the current repository mutation
acceptance/freeze supplied with dispatch. If mutation acceptance is absent,
do not execute this group. The original UoW remains unchanged. Root's explicit
`search-status-budget-retry-root-amendment.md` is controlling for the narrow
bridge/handoff extension below; the earlier unsealed reservation signature is
superseded. Read that amendment in full before touching source. No broader
bridge or cleanup redesign is authorized.
The source-only budget draft/report under preparation brief e1c7e06e is test
input, not a passed gate. Read it and correct prerequisite/fixture mistakes
honestly before claiming behavioral RED.

Owned exact production files:

- `apps/core/src/tuntun_core/services/budget/guard.py`
- `apps/core/src/tuntun_core/services/search/consent_budget.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py`
- `apps/core/src/tuntun_core/services/search/status_writes.py`: ONLY mandatory
  sealed reservation input, exact existing-slot lookup/retirement checks.
- `apps/core/src/tuntun_core/services/search/operation_handoff.py`: ONLY the
  amendment's actual deciding-owner reservation issuance/lookup methods.

Owned tests:

- `tests/integration/search/test_search_status_budget_writes.py`
- `tests/integration/search/test_search_budget.py`
- `tests/unit/budget/test_boundaries.py`
- `tests/unit/search/test_status_writes.py` and
  `tests/integration/search/test_search_status_bridge_transactions.py`: exact
  sealed-input field/issuance/continuation/retirement cases and necessary
  mechanics-fixture wiring; preserve existing original-UoW/cleanup assertions.
- `tests/integration/search/test_search_status_persistence.py`: ONLY genuine
  migration0022 reservation fixture adaptation and directly affected regressions.
- If a shared actual-owner test helper is necessary, create only
  `tests/fixtures/search_status_owned.py`, factoring real fixture setup used by
  the new budget tests and the two boundary tests; no production test-only API.

Own artifacts `.superpowers/sdd/search-status-budget-writer-implementation-*`
except this root brief. No mode_policy/workflow/container/route/receipt changes
in this group. Those producer/caller migrations remain mandatory next groups;
do not add permissive compatibility to avoid their pending required arguments.
Frozen current guard d08e8cea, consent budget4d9e924d, search budget testa46562d3
and boundary test58e25252 were verified6868ab. Capture exact before-images and
full hashes at dispatch; repository/persistence/new draft have newer baselines.

## 1. Shared finance kernels and mandatory search entry

Preserve existing non-search categories, one generated ID per attempt, signed
pricing semantics, denomination/overflow handling, review purposes, denial
priority, month/freeze/commitment limits, exact source/binding/warning rowcounts,
and result contract. Do not modify settlement/accounting verification logic.
Generic `reserve(request)` rejects `category == 'web_search'` before preparation
or source insertion. Ordinary reserve uses the same genuine kernels below.

```python
def _prepare_reservation(self, request: BudgetReservationRequest, *,
                         reservation_id: UUID) -> _PreparedReservation: ...
def _reserve_prepared_in_uow(self, db: UnitOfWorkProtocol, *,
                             prepared: _PreparedReservation) -> BudgetReservation: ...
async def _reserve_search(self, prepared: _PreparedReservation, *,
                          handoff: _OperationHandoff, record: _Record,
                          ownership: SearchStatusMutationPermit,
                          status: _WorkerFacet,
                          status_repository: _ReservationStatusWriter
                          ) -> BudgetReservation: ...
```

These are signatures, not permissive placeholder implementations. Stage only
callable boundaries necessary to reach behavior; observe genuine RED before
implementing each behavior. Factor the actual current reserve implementation,
not a copied legacy writer. `_PreparedReservation` is frozen input with exact
UUID/canonical request/created and expiry times/signed pricing bytes and primitive
quote values. It is neither authority nor a callback result. No owner/UoW/handle,
mutable request or live pricing object is retained. Revalidate input/source
consistency in the kernel; no new public caller-supplied financial authority.

Current review/month/expiry/clock/freeze/commitment checks must use the real
transaction's trusted current time. Retained creation time does not authorize
an expired attempt, previous month, stale provider review or future clock.
Retry preserves original ID/request/attempt/time/expiry/quote/signature, while
fresh live financial constraints can still deny or reject. No automatic retry
loop/policy is introduced. Test normal non-search behavior and changed clock,
review, month and limits explicitly, not just first-call static fixtures.

SearchBudgetService requires `status` and `status_repository` constructor
keywords. Its reserve_one_call requires real handoff/record keywords, keeps
exactly-one web-search call ceiling, builds request and once-only UUID/prepared
input synchronously, then issues mandatory sealed `status_reservation` with the
exact reservation ID and `_prepared_reservation_input(prepared)` bytes. Generic
bind_reservation issuance rejects. Add `_resume_reservation` exactly as the root
amendment: real current-owner lookup, sealed decode, genuine rollback retry or
committed read-only verification, no replacement input or automatic retry policy.
BudgetReservePort reflects these real preparation/owned reserve signatures;
it also requires the amendment's `_read_committed_search_reservation` method.
The service committed branch calls that guard-owned read/result seam, not private
factory access or duplicated finance parsing. Retain release_unsent semantics.
TYPE_CHECKING owner imports avoid cycles.

## 2. Real repository bind and verification

```python
def bind_reservation_in_uow(self, uow, *, key, expected_revision, ownership,
                            reservation_id, recorded_at) -> int: ...
def verify_bound_reservation_in_uow(self, uow, *, key, resulting_revision,
                                    reservation_id, recorded_at) -> None: ...
```

The writer already claimed the exact actual worker before any source mutation;
bind uses `require_claim`, never a second claim. Validate captured event/key/r,
actual turn/session and source tuple, complete coverage/current-pointer agreement,
cleanup=false, deciding/vfalse with no reservation/route/receipt. Reopen the
just-inserted canonical source using accepted accounting verifier and authentic
turn mapping; recorded_at equals real source creation, within admission/current
trusted time. Allowed source -> reserved; denied -> deciding with exact zero
reserved/no-transport proof. Increment once via exact HH/op/sequence/r CAS and
require rowcount1; candidate captures actual source ID and resulting state.
No denied state is labeled reserved or finalized as no_web. GateB remains held.

Extend same-phase active refresh only as justified by these new real sources:
deciding with denied reservation and reserved with allowed reservation, keeping
exact v/source tuple and revalidating real source facts. Route/first-pass/
validating/terminal events remain closed pending their actual subsequent writers.
Keep reader invariants and accepted source-less cases unchanged.

Verification is separate read-only source/current/key/revision/recorded-time
comparison with complete coverage; no INSERT, warning, candidate, repair,
revision advance or authority grant. Missing/different source fails. A producer
selects this path only from its actual retained original committed ack, never
caller committed=True or SQL-derived latest authority. Later mutations retire
old attempt authority. Generic reserve never serves as a replay fallback.

The guard's `_read_committed_search_reservation` is mandatory as specified in
the root amendment's I1 resolution: exact genuine committed lookup before and
after a fully exited read-only UoW, complete prepared-input equality, same-read
status verification plus represented source-input comparison, canonical result
reconstruction, no worker claim/bind/ack or policy reclassification. Its callback
does not capture handoff/record. Allowed/reserved and denied/deciding committed
cursors are distinct from the issuance/rollback empty-source deciding cursor.

## 3. Original transaction ownership and error preservation

Worker lexical callback captures only prepared input, permit/captured key/r,
trusted worker facet and repository/guard; not handoff/record. Sequence:

```python
status.claim(ownership, db)
result = self._reserve_prepared_in_uow(db, prepared=prepared)
status_repository.bind_reservation_in_uow(
    db, key=ownership._key, expected_revision=ownership._expected_revision,
    ownership=ownership, reservation_id=prepared.reservation_id,
    recorded_at=prepared.created_at,
)
return result
```

Original loop-side task creates/enters its existing UoW, binds exact original,
awaits this callback and commit, exits, then acknowledges that same permit.
Return result only for known committed+exit-complete acknowledgment. Preserve
primary exception/cancellation if exit or acknowledgment also fails; add only
safe secondary notes. If entry/bind never occurred, do not turn unclaimed into
rollback or replace the original error with an ack error. Retain unresolved
state. Incomplete exit recovery may use ONLY original object's existing aclose
in the original task before surrendering authority; never a new UoW or cleanup
task. Unknown remains fenced even if later close succeeds. Cancellation after
known commit still propagates after cursor acknowledgment, never repeats write.
Tests must establish these shell behaviors with the genuine original UoW, not
synthetic outcome tokens. Do not create a generic callback transaction broker.

## 4. Caller/test adaptation and gates

- [ ] Capture before-images/hashes, including the accepted five-file bridge
  baseline. First reproduce absent sealed-input/continuation behavior with real
  bridge/UoW tests; implement only the root amendment and preserve all existing
  mechanics. Adapt the budget draft to its actual mandatory issuance helpers.
  Stage callable prerequisites; observe actual
  positive/denial/bypass/ownership REDs from the prepared draft.
- [ ] Implement preparation/kernel + mandatory wrapper and repository bind;
  focused GREEN for actual allowed/denied source and atomic rollback groups.
- [ ] Observe/reproduce callback/CAS/rowcount/rollback-retry and live constraint
  failures; implement each with exact original identity and no source recreation.
- [ ] Cover commit cancellation, incomplete exit and exact committed verification
  using deterministic barriers/faults with finally-drained tasks. Any unprepared
  case from draft report is required work, not silently omitted coverage.
- [ ] Migrate existing one-call service test to mandatory actual-owner behavior
  or the shared real fixture; keep all existing price/ceiling assertions. Migrate
  only the two web_search boundary tests to actual owned setup while preserving
  exact genuine provider-review and signed-price expectations. Other categories
  must remain unchanged and pass the full budget suites.
- [ ] In migration0022 `_prepare_route`, create request/prepared reservation
  then run the SAME production kernel in the real predecessor UoW, commit and
  exit. This is the only post-refactor test kernel bypass permitted for genuine
  historical pre-barrier sources. No status table/admission/legacy flag or copied
  writer. Keep source settlement/route/receipt recipes otherwise unchanged here.
- [ ] Run full new budget tests, existing search budget, both budget directories,
  original mutation tests and full persistence62 including both257 paging tests.
  Run accepted bridge/transaction108 and scoped statics, strictly serial.
- [ ] Inventory remaining direct web_search reserve callers from adopted report;
  record any actual failures or unrun pending caller suites. The earlier1029
  full-search pass is historical, not proof after this mandatory API change.
  Do not skip/xfail changed assertions or claim whole search/production green.
- [ ] Freeze exact before/final patch, full hashes and report for independent
  review. Explicitly return sole runtime only after all retained handles terminal.

Commands use existing `.venv/bin/pytest -q ... --tb=short`, with paths above;
budget directories are `tests/unit/budget tests/integration/budget`. Accepted
bridge suite is `tests/unit/search/test_status_writes.py`,
`tests/integration/search/test_search_status_bridge_transactions.py`, and
`tests/integration/storage/test_transaction_outcomes.py`.
Ruff check and format --check all owned source/tests. Source-aware mypy uses
`MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src`
and `--follow-imports=silent` on all five changed production files.

Report at `.superpowers/sdd/search-status-budget-writer-implementation-report.md`:
actual implementation/TDD failures and fixture corrections, exact gates/handles,
warnings, scope delta, remaining caller/writer dependencies and any concern.
This group is not full Task3 or Phase1 completion. Actual route/receipt producers,
validation, lifecycle/cleanup/recovery, committed-start replay, workflow/composition,
owner/API/UI, GateB and installed/home/release gates remain mandatory.

## Controller release — 2026-09-23

Repository increment accepted509e6f664c5b11945b31f3fb5972a747a69e51d8c643f2eae030c52c08db2a33
in `search-status-repository-mutation-root-acceptance.md`, with root verification
3d178df0 (fresh180 + scoped statics) and final13-entry author manifest5164ad0f.
Root64009 and26281 are both terminal; prior author returned runtime explicitly.
Sealed-input amendmentaa17f70b is controlling, including the complete committed
read/result seam. Independent amendment re-review87e6616b is C0/I0/M0 and fully
root-read9eae59; original I1 review2ff66f26 remains preserved. These are source
contract decisions, not acceptance of code that has not been implemented.

At explicit dispatch the new budget implementer receives sole Python/SQL runtime
and the owned production/bridge/existing-test files above. Fresh hashes of all
five sources and five existing tests were verified87ec26. Capture their exact
before-images BEFORE editing. Original UoW must remain unchanged.

Temporary disjoint-file reservation: `/root/search_status_budget_tests_amendment`
is finishing SOURCE-ONLY edits to `test_search_status_budget_writes.py` and its
amendment artifacts. The implementer must NOT edit/import/collect that draft
until root provides its final frozen hash and explicit file handoff. Begin the
mandatory sealed-input bridge/handoff TDD in the two owned bridge test files;
the source-only draft work is independent. Do not run broad search collection
while the draft's callable prerequisites are absent. After draft handoff, capture
its exact before-image and continue the rest of this same task. No additional
user approval or automatic-retry policy is implied by this staging.

Exact earlier requirement paths (all beside this file):
`search-status-source-writer-interface-report.md`,
`search-status-source-writer-interface-root-adjudication.md`,
`search-status-task3-repository-blueprint.md`,
`search-status-private-bridge-execution-contract.md`,
`search-status-private-bridge-root-acceptance.md`,
`search-status-budget-retry-root-amendment.md`.

### Parallel shell-test file addition

Root and writer agreed a disjoint preparation lane after the original draft
handoff. NEW `tests/integration/search/test_search_status_budget_shell.py` is
authorized as an additional required test file for this task. A source-only
preparer initially owns it under `search-status-budget-shell-tests-preparation-brief.md`;
writer must not edit/import/collect it until root frozen-hash handoff. Writer
continues codec/retirement and existing caller migrations. After handoff, the
writer owns its genuine prerequisite/RED/GREEN fixes and complete shell test gate,
and includes it in Ruff/format/final freeze/review. Existing budget helper names
remain stable or re-exported if factored. No production authority or runtime
concurrency changes; all prior source/transaction requirements still apply.
