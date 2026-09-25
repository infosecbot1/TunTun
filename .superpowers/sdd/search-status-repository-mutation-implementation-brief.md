# Actual repository mutation implementation — first TDD group

> For agentic workers: controller uses subagent-driven-development; implementer uses test-driven-development and verification-before-completion. No commits/Git writes. This is the next group of the full Task3 writer chain, not a redefinition of Phase1 or Task3 as source-less status.

**Goal:** Implement genuine admitted start/allocation and initial active-phase CAS through the accepted real ownership bridge and original UoW, preserving the already accepted installer/read foundation.

**Architecture:** Actual handoff supplies one immutable permit, binds the real outer UoW, and acknowledges only its commit/exit. Repository validates its mandatory worker facet, immutable inputs, coverage and exact current/watermark predicates before writes, then captures its verified candidate before callback return. Financial binds and authentic terminal/completion/removal/recovery form the immediately following groups; no production activation until the whole mandatory chain is wired.

## Inputs — read exact requirements before editing

- `.superpowers/sdd/search-status-task3-repository-blueprint.md` sections2–6 and10, SHAb5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10. Section10 supersedes earlier key-only signatures and is the eventual full event relation.
- `.superpowers/sdd/search-status-private-bridge-execution-contract.md`, SHAae4caf2b74c78d1baea2657fee4daedba2202651b0f0905ace6ebac91677952f; actual accepted bridge/handoff and original transaction interfaces.
- Bridge root acceptance `.superpowers/sdd/search-status-private-bridge-root-acceptance.md`, SHAd1e39289e36dcab1dd30ac85506d7717ccb768e018cd4138c52d82acdf4ebe35; frozen5manifest4a3f2c21; independent reviewe74b9a32; root108/static verification93c78efb. Do not change/reimplement accepted bridge or UoW.
- Prepared real tests `tests/integration/search/test_search_status_mutations.py`, SHAb1f4265dd0a313d46341bf67903909202492a2f262e1af27440c2f1d5ec7b73f; preparation briefdf123d73 and report14205c05. All46 cases are UNEXECUTED, not existing REDs.
- Next real source-writer interface reportef2465af and root adjudication89554365: preserve its required future coupling/validation/replay path; do not implement an alternate optional system.

## Authority and owned files

Worktree `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

Own only:

1. `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py`, before SHA7fe5e1a8644e2ce393f7d847ce23e2bd7f342d1877ced892f90d4005d41fed73.
2. `tests/integration/search/test_search_status_mutations.py`, before SHAb1f4265d above. Treat as test-first draft, correct fixture/API errors honestly before behavioral RED; retain substantive accepted assertions.
3. `tests/integration/search/test_search_status_persistence.py`, before SHA3f698e839e640da98ae62983cc34a02f61c7a54551a56bbc7b64c84c5887143b. Only necessary mandatory constructor fixture wiring and direct read-foundation regression additions relevant to this increment. Existing accepted reader/installer cases may not be weakened/excluded. Two current repository constructor sites at456–457 and1792 need real facet injection, not a no-op.
4. Artifacts with `.superpowers/sdd/search-status-repository-mutation-implementation-` prefix (except this root-owned brief): exact before images, scoped dirty-before/final patch, report and frozen hashes.

Use apply_patch for every source/test/artifact edit. Preserve all unrelated dirty work. No children. NO Git writes/stage/commit/merge/push/PR/cleanup/new worktree; no dependencies/install/download/sync/uv run, network/browser/listener/SSH/VPN/Reachy/provider/native capture/installed DB/Keychain/credentials/commissioning. No process discovery/shell kill; observation timeout is not terminal and never licenses restart.

At explicit dispatch you receive SOLE Python/SQL runtime using existing .venv and private synthetic SQLCipher only. Root has observed41447/64417/83830 terminal and author/reviewer lanes are source-only. Run one process at a time; inspect exit/session result BEFORE the next process, including static checks. Poll exact retained handles until terminal. A stuck test needs source diagnosis and controller instruction, not a fresh overlapping runner. Report live/terminal handles promptly.

## Exact interfaces and implementation group

Require constructor keyword `status: _WorkerFacet` alongside existing budget_evidence/clock. Same bridge facet as actual handoff; no optional/status=None/disabled/no-op fallback. The worker facet has ONLY claim/require_claim/_record_candidate. Avoid runtime import cycles through LegacySearchRouteKey; use established TYPE_CHECKING or local exact imports where needed.

```python
start_in_uow(uow, *, household_id: UUID, operation_id: UUID,
             turn_id: UUID, context_session_id: UUID,
             admitted_at: datetime,
             ownership: SearchStatusStartPermit) -> SearchOperationKey
transition_in_uow(uow, *, key: SearchOperationKey, expected_revision: int,
                  phase: SearchOperationPhase, validation_entered: bool,
                  event: SearchStatusTransitionEvent,
                  ownership: SearchStatusMutationPermit) -> int
```

SearchStatusTransitionEvent has exactly the eight values in blueprint10.3.
This group establishes fresh start, decision_entered and active_phase_refresh
from genuinely produced starting/deciding rows, with source-less illegal
event/phase/source rejection. Do not claim the whole generic event method or
financial/terminal state machine is accepted from this subset. No generic
terminal/validation bypass is permitted. Future allowed source-bound events
must be implemented/tested with actual source writers in the next groups;
keep unreachable/unproven paths closed, not fabricated or silently treated as
valid source-less success. Report each remaining event/method explicitly.

Fresh start claims once before first INSERT. Match exact permit identity and all
immutable UUID/time inputs; reject invalid nil/type/tz values. Require complete
coverage, authenticate any existing predecessor and replacement gate, preserve
watermark and exact pointer. Reject operation UUID conflicts across both current
and retained new index before first insert; no INSERT OR IGNORE. Insert watermark
0 only if absent, reject int64 exhaustion, allocate last_sequence+1 and exact
new row revision0/starting/vfalse/cleanupfalse/no sources. Update pointer under
captured previous watermark/pointer predicate with rowcount1. Every write remains
in caller original UoW; no commit, new UoW, observer publication or source side
effects. Existing current can be replaced only through authentic terminal source
and cleanup completion proof; this source-less group has no positive replacement
fixture and must never use forged terminal metadata to make one.

Transition claims exactly once, checks immutable key/revision/event/input against
the actual permit, complete coverage/current-pointer agreement and no cleanup
freeze. Reopen exact source state through accepted helpers. decision_entered is
starting→deciding, no sources, vfalse. Initial active refresh is same actual phase,
same v/source facts, revision+1. All malformed combinations reject before writes.
Trusted time cannot precede admission or previous transition. CAS predicates
include HH/op/sequence/expected revision and exact affected rowcounts; later
source-bound index mirror semantics remain required, not replaced by HH-only SQL.

Record exact _Candidate only after all SQL predicates succeed; no test/caller
candidate injection. It captures actual resulting key/revision/phase/v/cleanup
and empty source references. Worker callback returns only permitted primitives
to async caller; private key/candidate/permit/outcome accessors never cross result
quarantine. Only the real owner acknowledges after original commit AND full exit.

Known-committed start token may NOT be rebound/claimed. Same-token affirmative
rollback retry is required now. Separate actual-owner/read-only committed-start
verification is an explicit following seam from adopted interface§3; do not
invent a verification-as-claim mode, latest-pointer authority or UUID tombstones.

## TDD and verification sequence

- [ ] Confirm exact input hashes and capture before-images through apply_patch.
- [ ] Stage only required constructor/callable boundaries so prepared tests can
  reach behavior. Missing API/import/fixture errors are NOT behavioral RED.
- [ ] Establish genuine RED for fresh start and immutable ownership/rejection
  groups before implementation. Implement allocation/candidate capture and verify
  focused GREEN. Add necessary genuine corruption/replay/rowcount cases without
  fabricating positive financial/terminal state.
- [ ] Observe genuine decision/refresh/clock/CAS/rollback failures before each
  implementation group; make them pass with actual repository/UoW/owner paths.
  Preserve exact same-token retry and wrong-task/mismatched-worker assertions.
- [ ] Run entire prepared mutation suite, correct any fixture mistakes without
  hiding them as product bugs or counting constructor failures as behavioral RED.
- [ ] Run full accepted persistence/read suite including both257 paging cases;
  do not add -k exclusions. Existing authoritative financial fixtures remain
  unchanged except real idle facet constructor injection for pure read/install.
- [ ] Run accepted bridge/transaction suites to expose real integration drift.
  Existing facade39 constructor failures remain tracked for mandatory later
  production composition; this increment must neither disguise nor broaden them.
- [ ] Run Ruff check/format on three owned files, source-aware mypy on repository.
  Freeze source/tests/scoped patch/report for independent review. Return runtime
  only after every retained handle is observed terminal. Report inherited warnings,
  all failed gates and exact remaining full-state/source/writer obligations.

Commands, strictly serial with actual terminal checks:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_status_mutations.py --tb=short
.venv/bin/pytest -q tests/integration/search/test_search_status_persistence.py --tb=short
.venv/bin/pytest -q tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/storage/test_transaction_outcomes.py --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py tests/integration/search/test_search_status_mutations.py tests/integration/search/test_search_status_persistence.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py tests/integration/search/test_search_status_mutations.py tests/integration/search/test_search_status_persistence.py
MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
```

Full report path `.superpowers/sdd/search-status-repository-mutation-implementation-report.md`.
Return concise status, exact test results/handles, report/freeze paths and concerns.
No task/Phase1 completion claim. After this group, actual reserve/route/receipt
binds, validation/terminal/finish/removal/recovery, committed-start replay, real
workflow and owner/API/UI remain immediate mandatory work, not optional features.
