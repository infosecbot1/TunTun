# Search Status private ownership bridge implementation plan

> For agentic workers: use superpowers:subagent-driven-development for the controller and superpowers:test-driven-development for implementation. No commits: the user's standing no-Git-write hold overrides skill defaults.

**Goal:** Implement the accepted bounded private mutation ownership and original-transaction acknowledgment mechanism in the real search handoff, as the next mandatory part of full Task 3.

**Architecture:** The actual handoff admission and existing body/cleanup owners issue identity capabilities. One bounded slot binds each attempted write to its actual original async UoW and matching worker transaction; only known commit plus complete exit installs a verified repository candidate. The repository/source writers and production workflow must subsequently use this mandatory mechanism; this is not an alternate optional status system.

**Tech stack:** Existing Python asyncio/threading/dataclasses/weakref, existing privacy admission/lease and SQLCipher async UoW. Existing .venv only.

## Controlling requirements and scope

Read the COMPLETE accepted `.superpowers/sdd/search-status-private-bridge-execution-contract.md`, SHA256 ae4caf2b74c78d1baea2657fee4daedba2202651b0f0905ace6ebac91677952f. Its sections 2–5 are the exact value, method, state-machine and actual-owner requirements; section 7 is the concrete TDD matrix. Its section 6 requires lifecycle/restart variants to reject until genuine outer-owner authorization/preflight is wired; this task must not invent that authority. Read acceptance f495da8ab8ea81843b37aad827ad9cd67141d2ba886b49c3f96e8ac7da2a437c and rereview 2e98c8a0fac48e5da12c175b12f6822878df038f9f05397848ebe809508a11d0.

Read accepted repository blueprint section 10, actual operation_handoff.py, status_lifecycle.py and the actual transaction outcome source. Do not follow superseded missing-outcome claims in old maps. `AsyncUnitOfWork.run_sync` invokes `operation(sync)` with the actual synchronous UoW. It quarantines RESULTS, not the callback input. The original accessor already exists and must not be changed.

This release covers one independently reviewable ownership/transaction mechanics package. It does NOT accept full Task 3 or deployment. Actual start/CAS/source binding/removal/recovery and mandatory workflow/producer composition remain the next implementation, not optional future enhancements. Preserve this fidelity even where existing uninstrumented facade fixtures become incompatible with the mandatory constructor.

## Global constraints

- Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
- Use apply_patch for all source, test, before-image and artifact edits. Preserve unrelated dirty work.
- NO Git writes, stage/commit/merge/push/PR/cleanup/new worktree; NO install/download/sync/uv run, dependency changes, network/listener/browser/SSH/VPN/Reachy/provider/native-capture/installed-data/Keychain/credential/commissioning actions.
- Runtime only after explicit root handoff: sole Python/SQL owner, one process at a time, existing .venv and private synthetic SQLCipher only. Observe every retained handle through terminal before starting the next. Observation timeout is not termination and never authorizes restart. No process discovery or kill.
- No child agents. Root arranges independent review. Report progress and concrete live/terminal handles to root.
- No changes to UoW protocols/adapters/facade, migration/schema, status_lifecycle.py, accounting verifiers, dependencies, actual repository, production workflow/bootstrap/producer/lifecycle callers or policy.
- No optional status=None/enabled bypass, no-op production repository, boolean completion proof, caller-supplied outcome acknowledgment, public permit issuer, lease/task/scheduler/history registry, or whole-conversation task join.
- Until approved Gate B proof exists, no_web/failure/interruption cannot acquire fabricated production terminal authority. A mechanics-only test candidate is not authentic source proof.

## Owned files and exact baseline

Create:

1. `apps/core/src/tuntun_core/services/search/status_writes.py` — private values, bounded slot/attempt/claim/candidate/ack machinery and private bridge.
2. `tests/unit/search/test_status_writes.py` — focused private value/slot ownership and deterministic state-machine tests.
3. `tests/integration/search/test_search_status_bridge_transactions.py` — real handoff, privacy tracker, async/sync SQLCipher UoW identity, cancellation, exit and retry mechanics.

Modify:

4. `apps/core/src/tuntun_core/services/search/operation_handoff.py`, before SHA e6907c696612d41dc72df0ee2b5b4b28f0f37fc9bb47998af89f260e9af9f0d3 — mandatory bridge dependency and actual admission/suspension/resumption/close/cleanup/finish integration.
5. `tests/integration/search/test_search_operation_handoff.py`, before SHA ea06d4f98218938476f59ae28944ed5d960e3ae7c3e3c0cddd5756084608f0e8 — only necessary direct-handoff mechanics additions or corrections; do not weaken existing production-facade expectations, delete/skip/xfail them, or fake completed workflow composition.

Artifacts only with `.superpowers/sdd/search-status-private-bridge-implementation-` prefix, including before images, exact dirty-before/final scoped.patch and implementation-report.md. Existing accepted execution contract/acceptance/rereview are not owned.

## Exact interfaces

Use all exact permit/source-fence/_SourceIds/_Candidate fields and closed event/ack values from contract sections 2–3. Permit classes are frozen/slotted/init=False/eq=False/repr=False and normally nonconstructible; compare live object identity, not field equality. Validate method-free primitive records at trusted construction/use boundaries.

```python
_SearchStatusBridge(*, process_epoch: UUID, clock: _Clock)
_OperationHandoff(operations, resolve_admission, routes, citations, *, status: _SearchStatusBridge)
_OperationHandoff.status_start(record) -> SearchStatusStartPermit
_OperationHandoff.status_mutation(record, *, event, sources) -> SearchStatusMutationPermit
_OperationHandoff._status_cleanup_mutation(record, cleanup, *, event, sources) -> SearchStatusMutationPermit
_OperationHandoff.status_bind_transaction(record, permit, original) -> None
_OperationHandoff.status_acknowledge(record, permit) -> _Ack
_OperationHandoff.status_retry(record, permit) -> None
_OperationHandoff._status_wait_attempt(record) -> None  # async
_OperationHandoff.finish(record, disposition) -> SearchStatusMutationPermit | None
```

The worker facet exposes only `claim(permit, transaction)`, `require_claim(permit, transaction)` and `_record_candidate(permit, transaction, *, candidate)`. Select one private accessor name and document it for the next actual repository task. The facet must not expose minting or broaden authority. The bridge is constructed for one handoff, not a global registry. Require same process epoch at eventual production composition; no epoch derived from public observation.

## Task 1 — Identity ownership and original-UoW state machine

- [ ] Capture exact before images and confirm the two hashes above. Record original handoff test baseline before production edits once runtime is handed over.
- [ ] Add first tests for actual begin/one token, cross-task denial, copied-token rejection and actual worker/original-UoW mismatch before mutation. Missing imports/API are prerequisite failures only. Stage the minimum closed callable boundary, then observe genuine behavioral RED before implementing each mechanics group.
- [ ] Implement exact one-slot capability issuance/revocation and worker transaction claim under short synchronous Lock. Read accessors outside lock then revalidate attempt identity inside. Never SQL/await/call arbitrary callback or loop-affine lease/current_task in worker or under the lock.
- [ ] Bind the actual entered outer UoW before dispatch. Retain its source by identity and captured transaction ID; require active/exact original outcome. Worker must locally verify its active matching ID before first source mutation. A second claim rejects; require_claim is the sole same-attempt continuation.
- [ ] Capture candidate before callback return. Ack directly reopens the retained original accessor; commit AND exit_complete installs cursor once, rollback leaves cursor unchanged, unknown/incomplete/missing committed candidate blocks. No caller DTO or normal callback result decides outcome.
- [ ] Implement same-token immutable rollback retry with exact actual owner, unchanged cursor and no close/retirement; no fresh UUID/token. Committed old start is verification-only, not new allocation. Keep unknown bounded but unresolved; no boolean resolution shortcut.

The real-UoW test writer has this shape, confined to tests:

```python
original = database.factory()
permit = handoff.status_start(record)
try:
    async with original:
        handoff.status_bind_transaction(record, permit, original)
        def write(db):
            facet.claim(permit, db)
            db.exec_driver_sql("INSERT INTO bridge_probe(value) VALUES(?)", (1,))
            facet._record_candidate(permit, db, candidate=test_candidate)
            return None
        await original.run_sync(write)
        await original.commit()
finally:
    outcome = handoff.status_acknowledge(record, permit)
assert outcome == "committed"
```

The fixture must construct its candidate explicitly with the contract's exact fields and realistic revision/event relationships. Its probe is only mechanics evidence, never canonical financial/search-source acceptance. Use existing real scratch factory fixtures/reference tests; no fake positive accounting or production adapter substitute.

## Task 2 — Actual handoff, close causes and one-shot completion

- [ ] Integrate actual admission/current-record/current-task identity at begin/check, exact resumed owner after answer, suspension clears strong task authority and refuses unresolved attempts. Unwind newly entered lease if slot initialization fails.
- [ ] Synchronous _request records all six closed causes, coalesces only two physical scope buckets, increments generation only on genuinely new cause/scope and revokes unclaimed body/terminal work. Preserve existing cleanup owner/fallback and self-join safeguards.
- [ ] Drain only the prior bound/claimed attempt to original exit/ack before competing cleanup/removal work. Never wait for it inside a new transaction or commit/close another task's UoW. Keep immediate close/privacy fencing.
- [ ] Implement both ordering cases from contract section 5: new cause before terminal claim invalidates captured token and requires its bound original to settle before new owned selection; new cause after claim preserves known committed terminal result, requires terminal-preserving close_requested acknowledgment for the new generation and all new resource scopes before finish. Saved claim generation remains valid for require_claim/candidate/ack.
- [ ] Require actual acknowledged terminal source, all applied scopes and acknowledged cause generation before successful finish. Only actual successful finish_body seals one finish permit. Failure releases required lifetime resources but preserves pending status/readiness fence; disposition strings do not supply proof.
- [ ] Retain only weak exact finishing-task witness after active task/lease authority clears. Bind/ack/retry completion require that exact live task. Proven rollback retries same completion permit without refinish. Dead/different task rejects; replacement blocked until completion/removal acknowledgment. Clear witness at completion/removal/retirement.
- [ ] Lifecycle/restart minting remains closed until their genuine owner plumbing is implemented. Do not add authorization-free pre_cancel or treat IDs/source fences as authority. Report actual integration prerequisites rather than inventing policy.

## Task 3 — Deterministic TDD, source freeze and handback

- [ ] Execute EVERY mechanics case in contract section 7: queued close vs claim; real cancellation after captured candidate and after actual driver commit; known commit with incomplete exit and same-owner aclose recovery; rollback retry/wrong-owner/close drift; unknown/missing candidate; publication failure; exact successful/failed/one-shot finish; error→cancel, new wide scope, duplicates, both terminal claim orderings and receipt preservation; weak owner death; bounded turnover and stale capability rejection.
- [ ] Use deterministic events/barriers for ordering, no added arbitrary timeout/sleep to force interleavings. Existing loop-yield synchronization may be retained where needed; do not relax timeout assertions.
- [ ] Run new unit and real bridge transaction suites, existing transaction-outcome suite, and full actual handoff integration suite. The existing facade currently lacks mandatory bridge/writer composition: record exact resulting failures and classify that staged prerequisite honestly. No excludes/xfails/no-op dependency injection may turn it into a claimed complete facade pass.
- [ ] Run Ruff check/format for owned Python files and source-aware mypy for the two production files. Keep inherited warnings/notes visible and report unrelated held dependency gaps accurately; no installs/ignore switches.
- [ ] Self-review against complete contract, freeze exact source/test hashes and dirty-before/final patch, and write report containing RED/GREEN commands, terminal handles, scope, candidate-transport proof, cancellation/claim/finish evidence, structural concerns and every remaining mandatory integration gap.
- [ ] Explicitly return sole Python/SQL runtime to root with all known handles terminal. Independent spec/quality review is required before bounded acceptance; full Task 3/full Phase 1 remain active.

Covering commands (serial, after each predecessor is observed terminal):

```sh
.venv/bin/pytest -q tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/storage/test_transaction_outcomes.py --tb=short
.venv/bin/pytest -q tests/integration/search/test_search_operation_handoff.py --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/services/search/status_writes.py apps/core/src/tuntun_core/services/search/operation_handoff.py tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/search/test_search_operation_handoff.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/search/status_writes.py apps/core/src/tuntun_core/services/search/operation_handoff.py tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/search/test_search_operation_handoff.py
MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/services/search/status_writes.py apps/core/src/tuntun_core/services/search/operation_handoff.py
```

## Controller checklist and handoff status

- [x] Accepted design and independent corrected-contract review inspected.
- [x] Actual existing handoff, UoW interface and incompatible facade fixture inspected; exact baseline hashes recorded.
- [x] Existing linked worktree confirmed; no new worktree/install/Git operations.
- [x] Ownership paths disjoint from repository read correction/review.
- [x] Source-only preparation release: the assigned implementer may read required sources, capture the two exact before images with apply_patch, and author the two NEW test files. Do not edit production or the existing handoff test yet. Do not import/collect/run anything. This disjoint preparation can proceed while the root repository gate and separate repository correction own runtime.
- [x] Full implementation release: root completed read-foundation acceptance after author62+126 and root186 corrected tests, final statics and C0/I0/M0 rereview. Root80001 and59988 are observed terminal. A fresh implementer receives sole Python/SQL runtime at dispatch; root and all other workers then remain source-only. Read the existing source-preparation report and preserve its exact before-images. The earlier preparation worker is no longer present after turn interruption; its tests are unexecuted drafts, not RED/GREEN evidence.
- [ ] Independent implementation review and proportional root verification.
- [ ] Following real repository mutator, producer/workflow, authorized lifecycle/recovery and owner/API/UI integration completed before production activation.

### Preparation handoff clarification

The selected private accessor is `_SearchStatusBridge._worker_facet()`, exposing only claim/require_claim/_record_candidate and no issuer. Root permits a test-only `_clean` subclass for isolated actual cleanup-owner/candidate interleavings, but it cannot prove production `_clean` sequencing. Keep unmodified actual `_clean` coverage of fencing/drain before resource-UoW entry, scopes/fallback/failure and lack of completion without authentic terminal proof. No production callback or bypass is authorized; actual repository terminal writer orchestration remains mandatory in subsequent integration. The source-preparation report173357ca records this limitation.

The data volume briefly exhausted free space during the prior repository gate. Read-only capacity checks later showed29Gi available; no manual cleanup occurred. If a real disk I/O/setup error recurs, preserve it, stop further runtime, inspect only task-relevant read-only capacity facts and report to root. Do not delete files, discover/kill processes, assume every failure is environmental, or restart on observation timeout.
