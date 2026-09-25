# Repository start / initial CAS — independent v1 review

2026-09-23. Spec compliance: **issues found**. Task quality: **needs fixes**.
Finding counts: **Critical 0 / Important 1 / Minor 0**. This is a source-only
review of the frozen v1 subset, not merge, production, full Task3 or Phase1 approval.

## Reviewed identity and scope

- Exact full-context dirty-before/final patch: SHA-256
  `9ea2acc20b8ce493c7100544190da16a67756b2e93f1b91b2e824206a09434ad`,
  all 4,535 lines read, including complete final mutation tests and persistence
  fixture/test context. No HEAD-relative delta or unrelated history was used.
- Repository `dcbff490212ab4b17d01d133a8bfe02855592a08a14c9387e415f91b93bb525a`;
  mutation tests `08433ed6c2e5752e3b396a5eede9ed7850dd9b1ae64345a7df1827dbd1572af5`;
  persistence tests `7e71c3c0a90f9c3bc3babb86805e35eb3d45c2a59080cea6e6f0466787fa1fca`.
- All four frozen-manifest entries matched at entry and after the substantive
  review. No v2 correction is reviewed or preaccepted here. The controller
  notified me that the author independently noticed missing retained-watermark
  validation and may correct it after the live runtime gate terminates.
- Requirements brief `0f572dd5e96b9735b424ff9705a5b496d0d0727faf347abd4f13664597ba991b`,
  blueprint `b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10`
  sections 2–6/10, and bridge execution contract
  `ae4caf2b74c78d1baea2657fee4daedba2202651b0f0905ace6ebac91677952f`
  were checked. Also read bounded bridge root acceptance and adopted source-writer
  interface/refinement. Author report at review:
  `906815d5647a6fe010e9944a8ca6ed5d73f1a127c908444458e3204de74ad823`.
- No hunk cut off a function, so the changed source was reviewed from the patch;
  targeted line-location searches supplied the file anchors below.

## Strengths and verified subset

All source paths below are relative to this worktree.

- `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py:268`
  requires the worker facet with no optional/default path. At :287 and :389,
  actual start/transition claim before writes. Exact permit identity and worker
  transaction matching come from the existing bridge, not caller UUID equality.
  The concrete `_WorkerFacet` and bridge `_worker` at
  `services/search/status_writes.py:418,568` confirm single claim and candidate
  constraints; the repository does not add an alternate issuer.
- Repository :289–306 validates exact non-nil UUIDs, canonical UTC admission time
  and every immutable start argument against the permit. :314–322 rejects
  operation UUID conflicts across both tables before allocation; :324–331 rejects
  the exact preexisting turn receipt. :333–372 preserves a valid existing empty
  watermark, rejects int64 exhaustion and predicates the pointer update on the
  captured watermark/null pointer. The retained-index omission is I1 below.
- Repository :389–453 checks captured key/revision/event, exact body/empty-source
  shape, actual current pointer, source proof, turn/session, and the closed initial
  phase relation. Only starting→deciding and same-phase starting/deciding refresh
  succeed. `_status_row`/`_household` reject active cleanup-complete state and
  noncanonical/future admission or transition times; the one sampled clock is
  reused for writes. Unsupported source-bound/terminal events stay closed.
- Repository :457 requires one affected row for each allocation or CAS write;
  :461 records a repository-built empty-source candidate only after all SQL
  predicates succeed. No commit, new UoW, source mutation, observer publication or
  caller candidate parameter was introduced.
- `tests/integration/search/test_search_status_mutations.py:113,176,236` uses real
  tracker/handoff/bridge and actual outer/worker UoWs. Results cross quarantine as
  primitive tuples/ints. `_commit` checks that callback return and commit before
  exit cannot install a cursor; acknowledgment after full exit does. `_reject`
  at :264 checks unchanged SQL immediately before rollback as well as afterward.
  :410/434/789 test real rollback and immutable retry; :486 tests a wrong actual
  worker; :902/:924 test committed/repeated start rejection; :987 reopens damaged
  source/current data; :1025 faults all four write rowcount sites and proves full
  outer rollback followed by same-token retry. No positive row/cursor is injected.
- Persistence changes at
  `tests/integration/search/test_search_status_persistence.py:457,1795` only wire
  real idle bridge facets and their imports. Original financial fixtures and all
  assertions, including both 257-source paging cases, remain intact.

## Important I1 — allocation does not validate retained new-operation ownership

**Location:**
`apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py:307–336`
and the relied-on `_household` at :816–863.

`_household` returns `(None, None)` when watermark/current are absent and
`(watermark, None)` for an empty pointer. It never consults other retained new
index entries. Start then searches those entries only for the newly issued
operation UUID and allocates `previous + 1`. Thus a same-household retained new
entry for another operation survives all checks even when its sequence exceeds
the watermark or the watermark is missing. There is no cross-table constraint
to stop insertion of the resulting current row/pointer. A retained sequence 5
with absent watermark permits a committed sequence 1; watermark 4 plus retained
sequence 5 permits a different operation with the same household sequence 5.
Later selection rejects these states, but start has already acknowledged an
invalid allocation and changed durable state.

There is a second case within the same missing retained-owner validation:
watermark 9, empty current pointer and a retained **active** new entry at sequence
5 permits start at sequence 10. The accepted `_validate_index_owner` at :865–888
requires a retained new operation without its exact current owner to be terminal;
selection therefore rejects that already-corrupt active predecessor. Start must
not turn that missing owner into a fresh operation merely because the scalar
sequence bound happens to pass. A maximum-sequence-only fix does not address this
case. Legacy entries are intentionally different and need no new watermark.

This violates the brief's complete coverage/current-watermark validation before
writes and blueprint §6's genuinely absent watermark, no sequence reset, and
authentic predecessor/replacement boundary. The accepted selector's checks are
not protection for a mutator that never calls them.

**Required correction/proof:** validate the relevant retained new-index/watermark
and owner relationships before the first INSERT; reject damage rather than
reconstructing a watermark, deleting evidence or accepting fabricated completion.
Add precise negative cases for absent watermark, behind watermark (including an
equal resulting sequence), and active retained metadata with a sufficiently high
watermark but no current owner. Use the existing real permit/UoW plus immediate
unchanged-SQL and post-rollback assertions. These negative corruption fixtures do
not require pretending a real terminal writer exists. Existing empty watermark
arithmetic and operation-UUID collision tests (:552 and :948) do not cover them.

## Reused-turn source concern — evaluated, production invariant remains unproven

The admission-path concern is real, not excluded by handoff identity mechanics:
`services/privacy/operation_lifetime.py:405–422` rejects only currently retained
turn IDs, and `retire_turn` at :514–520 deletes that memory. The actual coordinator
calls retirement at `services/sessions/turn_coordinator.py:969`; its start at
:381–413 accepts a supplied UUID without consulting persistent search sources.
`services/sessions/manager.py:174–229` likewise accepts a caller turn with an
available explicit context session. `services/search/operation_handoff.py:230–241`
prevents reuse of a current binding/pending slot, not persistent reuse after
retirement or restart.

Repository start :314–331 checks operation-ID conflicts and the exact receipt key,
but not prior routes or budget bindings for the admitted household/turn. A genuine
legacy route without a SearchReceipt can therefore coexist with a newly admitted
starting/deciding operation for the same turn. `services/budget/guard.py:355–369`
persists household/turn/request/attempt in the canonical budget binding, and
`services/search/receipts.py:299–313` verifies those values; these sources do not
carry the new status operation ID. `_prove` at repository :999–1020 follows bound
reservation/route pointers, so null pointers do not discover that historical data.

I do **not** classify coexistence alone as a second demonstrated v1 bug: the
specified projection and no-source state are per **operation**, and an older
operation's authentic retained sources are not automatically sources of a newly
generated operation. This slice does not compute money or claim turn-wide absence.
However, neither it nor actual admission establishes a durable turn-uniqueness
invariant. It cannot support a production assertion that null pointers mean no
existing financial work for that turn. Future mandatory writer coupling cannot
retroactively distinguish an unbound source from historical work merely by
asserting that the turn UUID is fresh.

**Concrete missing integration check:** create a genuine pre-barrier route and
canonical reservation without receipt, install it, then admit the same turn UUID
through the actual coordinator/session path with a valid new context and perform
start/decision using the real bridge. Cover a reservation-only binding as well.
The controller must settle and test whether that admission is rejected or is a
distinct operation whose subsequent binds, reconciliation and receipt ownership
cannot adopt/misattribute old work. No broad runtime/source scan, synthetic
positive terminal row, UUID tombstone or new source policy is authorized by this
review. This is a named unresolved cross-task proof, not production clearance and
not a claim that reuse is impossible. No second Important finding is inferred
without the missing ownership/consumer behavior.

## Evidence and cannot-verify items

- Review executed only source reads/searches and SHA checks, plus writing this
  report. No Python, SQL, Node, imports, collection, runtime tests, external work,
  Git/source edits or child agents. The full v1 patch is the evidence for code
  conclusions; runtime results remain author evidence, not independent reruns.
- Captured author evidence includes terminal chunk `2093e2`, exit 0: 69 mutation
  tests passed in 21.83s before final formatting; `224be9`, exit 0: source-aware
  mypy passed. The report transparently distinguishes empty-method behavioral
  REDs, the later receipt rejection RED, and the new receipt fixture's missing
  runtime_settings.version error. It does not count that fixture error as a
  product RED. Reported final Ruff/format checks pass.
- At the reviewed report hash, full 62-case persistence (including both 257 cases),
  accepted bridge/transaction suites, and final post-format mutation execution
  are **pending**. Controller identified persistence handle `35061` as live at
  dispatch. No completion was inferred from silence or a running handle. The
  author/controller should attach actual terminal evidence and then perform
  proportional verification of the corrected source.
- Captured mutation output's `LangChainPendingDeprecationWarning` originates at
  `.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17`
  importing `JsonPlusSerializer` and concerns future `allowed_objects` defaults.
  The mypy output notes preexisting unused LocalAuthentication/Quartz/Security
  configuration sections. These are disclosed inherited dependency/configuration
  noise, not pristine whole-project output or a new source warning. No suppression
  was added; they do not form a new defect in this bounded change.
- Current-row replacement is intentionally closed at repository :309–313 even
  after source verification. That is safe staged behavior, not proof of the later
  authentic terminal plus cleanup-complete replacement branch. The implementation
  brief explicitly permits the source-less subset and forbids fabricated success.
- Financial binds, first-pass/validation, terminal events, completion, lifecycle
  removal, recovery, committed-start read-only verification, production workflow
  composition and owner/API/UI remain unimplemented/unverified here. Existing
  facade 39 constructor failures/4 passes and Gate B/installed/home/release holds
  remain controller-tracked. Unsupported methods/events were not quietly opened.

Quality assessment: the scoped implementation is readable and the real-owner
transaction tests are substantive. **Fix I1 and review its exact corrected delta**
before accepting this repository subset; pending runtime and cross-task proof
must retain their stated limits. No source or production approval is issued.
