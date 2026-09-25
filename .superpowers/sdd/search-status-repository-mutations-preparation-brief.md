# Search status repository mutation tests — parallel preparation

> For agentic workers: use superpowers:subagent-driven-development and test-driven-development. This release is SOURCE-ONLY test preparation, not runtime or production implementation permission.

**Goal:** Prepare executable, real-SQLCipher acceptance tests for actual admitted start and source-less active phase CAS so the next repository implementation can begin directly with genuine behavioral REDs.

**Architecture:** The real `_OperationHandoff` issues exact private permits and binds an original async UoW. `SqlSearchStatusRepository` consumes only its worker validation facet and writes/captures candidates inside that transaction. No test fabricates a candidate, status cursor, successful cleanup or financial proof. This is preparation within full Task 3, not a replacement for source writers, lifecycle/recovery or production composition.

**Tech stack:** Existing Python/pytest/SQLAlchemy/SQLCipher adapters and Alembic migrations. No dependency changes.

## Global constraints

- Work only in `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
- ROOT AND THIS WORKER ARE SOURCE-ONLY. `/root/search_status_private_bridge_execution` exclusively owns Python/SQL runtime. Do not run Python, pytest, Ruff, mypy, imports, test collection, SQL or any other runtime; no children. Read-only shell/source/hash/diff operations are allowed.
- Use apply_patch for every file/artifact edit. No shell or Python file-write tricks.
- No stage/commit/merge/push/PR/cleanup/new worktree, installs/download/sync/uv run, network/browser/listener/SSH/VPN/Reachy/provider/native capture, installed databases/Keychain/real credentials or commissioning.
- Do not edit any other worker's files. Preserve accepted dirty source and tests. No mocks or monkeypatches may supply positive ownership, transaction outcome, candidate, source or completion authority.
- No optional `status=None`, no-op writer, skips/xfails, fake receipt/audit, test-only production API or authorization-free lifecycle/restart issuer.
- Gate B policy is unapproved. No-web, failed and interrupted terminal transitions remain unavailable without the required authentic approved source. This preparation does not decide that policy.
- Prepared tests are UNEXECUTED. Missing imports/methods/constructor arguments are prerequisite errors, not behavioral RED. Later runtime owner must establish callable production boundaries and observe genuine failures before implementing the tested behavior.

## Owned paths

Create only:

1. `tests/integration/search/test_search_status_mutations.py` — focused real repository mutation tests below.
2. `.superpowers/sdd/search-status-repository-mutations-preparation-report.md` — coverage map, exact assumptions and unexecuted status.

You may create additional report-only artifacts with the exact `.superpowers/sdd/search-status-repository-mutations-preparation-` prefix, except this root-owned brief. Do not edit persistence/bridge/handoff tests or production modules.

## Read first and use exact accepted contracts

- `.superpowers/sdd/search-status-task3-repository-blueprint.md` sections 2, 4, 6 and 10 (SHA b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10).
- `.superpowers/sdd/search-status-private-bridge-execution-contract.md` sections 2, 3 and 7 (SHA ae4caf2b74c78d1baea2657fee4daedba2202651b0f0905ace6ebac91677952f).
- Accepted actual `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py` (SHA 7fe5e1a8644e2ce393f7d847ce23e2bd7f342d1877ced892f90d4005d41fed73); actual schema `0023_search_status_lifecycle.py`; actual `status_lifecycle.py` key validation and existing original UoW outcome interfaces.
- `tests/integration/search/test_search_status_persistence.py` for authentic scratch migration/budget fixture conventions and primitive selection result transport. It is read-only to this worker.
- The bridge source and its new tests are concurrently changing. Use accepted interface contracts, not transient stubs as expected behavior. Consult root for a concrete discrepancy.

## Chosen internal composition interface

Root and bridge implementer confirmed this compatible required constructor keyword for the following repository increment:

```python
repository = SqlSearchStatusRepository(
    budget_evidence=budget_evidence,
    clock=clock,
    status=bridge._worker_facet(),
)
```

It is not implemented yet. The facet exposes only `claim`, `require_claim` and `_record_candidate`; source writer first claim and repository continuation are distinct. For this source-less start/transition increment, the repository itself calls claim. Tests MUST NOT pre-claim or call `_record_candidate`.

Exact repository interfaces:

```python
start_in_uow(uow, *, household_id, operation_id, turn_id,
             context_session_id, admitted_at, ownership) -> SearchOperationKey
transition_in_uow(uow, *, key, expected_revision, phase,
                  validation_entered, event, ownership) -> int
```

Do not return `SearchOperationKey`, permits or evidence dataclasses directly through the existing run_sync data-only result boundary. Call repository inside the callback, assert or transport only primitives there, and let the bridge receive its real repository-produced candidate internally. Reconstruct comparison-only keys outside from primitive IDs/sequence or retain the known expected key from a prior acknowledged owner permit; do not inject it into bridge state.

The required transaction pattern (adapt names/types locally):

```python
record = handoff.begin(admission.turn_id)
permit = handoff.status_start(record)
original = database.factory()
try:
    async with original:
        handoff.status_bind_transaction(record, permit, original)
        result = await original.run_sync(lambda tx: invoke_repository_as_primitives(tx))
        await original.commit()
finally:
    acknowledgment = handoff.status_acknowledge(record, permit)
assert acknowledgment == "committed"
```

For forced rollback, raise a test exception after the repository call but before commit; exit and acknowledge the same original, assert `rolled_back`, then `status_retry(record, permit)` in the exact original owning task and repeat with that same permit and immutable arguments. Fixture teardown may release the real lifetime for test cleanup only; it must not call successful status finish or claim terminal completion for active source-less states.

## Test preparation checklist

- [ ] Confirm target is absent and accepted repository hash. Read the required exact interfaces before authoring.
- [ ] Create a private real migrated scratch database fixture, actual AsyncUnitOfWorkFactory, FakeClock, actual PrivacyOperationTracker/SessionAdmission and `_OperationHandoff` with `_SearchStatusBridge`. Tiny no-op external route/citation cleanup dependencies are allowed only because these source-less tests never assert resource cleanup; document the limitation. Reuse stable existing fixture conventions; do not copy the entire legacy financial chain or import another test's internals as substitute production behavior.
- [ ] Install empty legacy coverage through the actual caller-owned repository installer and commit before starts. Include a separate start-before-install rejection test proving no watermark/current/index mutation.
- [ ] Fresh actual admission/start: exactly one watermark sequence, exact current pointer, revision 0, phase starting, validation false, cleanup false, exact immutable admitted tuple and no sources/index rows. Actual `select_in_uow` returns corresponding source-backed status evidence. Assert SQL state and owner mutation cursor agree only after real commit/exit acknowledgment.
- [ ] Start rollback: entire watermark/current allocation disappears, cursor remains unavailable, same exact permit/input retry succeeds with sequence 1 (not 2). Do not mint another start token.
- [ ] Immutable start argument mismatch cases: household, operation UUID, turn, context-session and admitted_at each rejected with no writes. Exact input UUIDs/times originate from the real permit; no arbitrary replacement operation identifier is accepted.
- [ ] Copied start permit and mismatched worker transaction rejection: use actual original binding/worker transaction IDs; assert no repository writes. The existing bridge tests cover mechanics, but this test must establish they protect the real repository's first SQL mutation.
- [ ] A second independently admitted actual owner for the same household cannot replace an existing starting/deciding row. Its failed transaction leaves the first current tuple, watermark and source set unchanged. Use separate real bridge/handoff owners, not a forged current row.
- [ ] Existing watermark with absent current pointer: controlled mechanical SQL setup may establish only that valid watermark metadata shape; fresh admitted start uses last_sequence+1 and never resets it. Clearly label this as allocation arithmetic, not proof of an authorized deletion workflow. Include int64-exhaustion rejection with no writes.
- [ ] Actual decision_entered transition: starting→deciding at exactly revision+1; bind the genuine owner permit/original UoW, commit and acknowledge, then verify SQL/evidence and next permit's captured revision. No direct candidate insertion.
- [ ] Allowed equal active_phase_refresh for starting and deciding: identical facts, exactly one revision advance. No transition to a different phase and no validation false→true via refresh.
- [ ] Illegal source-less combinations reject atomically: generic transition into reserved/first_pass/validating/answered/rejected/starting, decision_entered with wrong phase/validation, active_phase_refresh with changed phase/validation, and an event differing from the captured permit. Choose actual permits the bridge legitimately issues; if it rejects before the repository, assert that boundary explicitly, not pretend repository CAS was exercised.
- [ ] Exact CAS inputs: wrong household/operation/sequence/revision and stale earlier token after an acknowledged transition reject without moving the row or watermark. Never refresh SQL revision to rescue a stale token. Distinguish worker identity rejection from persisted predicate rejection in the test/report.
- [ ] Transition rollback leaves original SQL phase/revision and acknowledged cursor unchanged; same owner/permit retry succeeds once. A wrong owning task cannot retry or bind it.
- [ ] Trusted clock moving backward before admitted_at/previous transition causes rejection. Use real FakeClock API or replace a mutable fixture clock value; do not mock transaction/source authority.
- [ ] Selection remains read-only after these genuine positive mutations; no settings/source backfill is performed by observation. Mutation tests assert exact before/after snapshots for failure cases, not merely exception type.
- [ ] Self-review every test against the exact accepted contract, report coverage and every omitted source-dependent case. Do not add fake terminal fixtures to claim replacement/recovery/receipt/completion coverage.
- [ ] Report exact file hash and intended covering command, explicitly NOT RUN:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_status_mutations.py --tb=short
```

## Remaining full Task 3 obligations (not narrowed by this preparation)

Real BudgetGuard reservation/denial + atomic bind; route issuance + index bind; successful accounting/validation + immutable receipt + terminal bind; actual successful finish and cleanup completion; legacy/current/profile source removal through authorized actual owners; retained-source UUID/replay cases; all close/claim/cancellation source races; restart/recovery pages; mandatory workflow/startup/composition; Gate B and owner/API/UI. Full Phase 1 also retains installed/home/release acceptance. These must use genuine writers and source proof, not the source-less tests in this release.

## Report contract

Write the preparation report with files changed, exact cases/assertions, interface assumptions, source-only checks, unexecuted status, self-review concerns and remaining mandatory coverage. Return only DONE/DONE_WITH_CONCERNS/NEEDS_CONTEXT, report path and a concise summary. No commits and no runtime handback is needed because runtime was never granted.
