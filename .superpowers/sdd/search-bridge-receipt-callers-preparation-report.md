# Bridge receipt callers — unapplied source preparation

2026-09-23. PREPARED, UNAPPLIED, UNEXECUTED. This report and the named patch are
the only authored files. The live bridge target remains unchanged. No production
or shared-helper edit, Python/import, SQL execution, collection, test, static
check, Git action, child agent, installation, external access, installed data,
native capture or process inspection occurred. The designated writer retains
sole runtime ownership. No runtime ownership was taken or transferred here.

## Deliverable and application boundary

The complete proposed edit is
`.superpowers/sdd/search-bridge-receipt-callers-prepared.patch`, SHA-256
`f31c620a9ebbb16c67a934b1900a140fcea355ddfd71588752bae5d4b00cdbf1`.
It is an `apply_patch` input document (`*** Begin Patch` / `*** Update File`),
not a numbered unified Git diff. Its only target is
`tests/integration/search/test_search_status_bridge_transactions.py`.
Do not apply until root reviews and explicitly transfers it to the sole writer
after any consuming gate is terminal. This preparer did not dry-run or parse the
patch with a program and did not construct a modified copy of the target.

Required unchanged target before-image:
`bfcc9bd426d221e94a2aecdde8f1c97a97420c802054044a962c3ba26de2b31f`.
The target was rehashed after artifact creation and still has that identity.
The final report hash is returned separately in the handback message to avoid
a self-referential manifest. No final applied-target hash or test pass is claimed.

## Controlling authority and diagnosis

Read completely the new preparation brief, original bridge root acceptance,
original contract acceptance, implementation brief, complete execution contract,
receipt retry adjudication, signing amendment, and answer-path implementation
brief. The entire current 1,591-line bridge test module was read during the
preceding review. Systematic-debugging and TDD instructions were also read.
Their implementation/test steps remain with the released sole writer; source
preparation does not substitute for execution evidence.

Root supplied the authoritative terminal `70912/bbba0b`: 516 passed, 10 failed
in 215.47 seconds. Eight failures stop at the obsolete generic receipt issuance
inside `_receipt_cursor`; two separate unsent-route index cleanup failures remain
genuine D failures. This report did not execute or independently reproduce them.

The source cause is precise: generic `_SearchStatusBridge._mutation` rejects
`bind_receipt`. Actual `handoff.status_receipt` requires the current same-task
ANSWERING/no-plan body, a canonical sealed prepared envelope, and its exact
route/admission/full source tuple. `_receipt_cursor` previously manufactured
source UUIDs and candidates and attempted the now-rejected generic issuance.
Changing only the issuer or passing opaque receipt bytes would leave synthetic
source proof. The proposal instead reaches the authentic source transaction.

Root's preparation brief expressly preserves the originally accepted isolated
probe mechanics after receipt creation. Execution contract section 7 and original
root acceptance distinguish those mechanics from authentic source and durable
cleanup integration. This is existing scope, not a policy exception or D waiver.

## Proposed construction

The existing lightweight `database` fixture and all unaffected tests remain
unchanged. A separate `receipt_database` fixture is used only by the six affected
functions/eight parameterized cases. It locally reuses
`test_search_status_budget_writes._database_at` for the real private migrated
SQLCipher schema, creates the existing `bridge_probe` through an actual original,
and delegates its lifetime to the existing fixture. The only added catalog
dependency is the existing `tests.fixtures.budget` plugin and `catalog` fixture.
No route-clock or budget-evidence fixture is implicitly required by these cases.

`_receipt_cursor` retains the caller's exact handoff, bridge, record, clock and
task. It calls `handoff.check(record)` and assembles a passive shared `_Owner`
service bundle using `bridge.clock`, the identical worker facet, a genuine
BudgetEvidenceService with the existing synthetic fixture root/key ID, real
SqlSearchStatusRepository, BudgetGuard, SqlcipherCurrentProviderReviews with
the existing fixture runtime identities, and SearchBudgetService. The observed
factory returns each actual original unchanged. It never invokes shared
`_owner`, begins another body, creates a replacement admission or wraps a UoW.

Function-local signing imports avoid the concrete import cycle: signing imports
validation and route helpers, both of which import this module's WAIT_SECONDS.
No such test module is imported from bridge module scope. At helper execution
time, the bridge module is fully initialized.

The genuine source chain is:

1. `signing._validated`: actual start/decision writes, signed reservation and
   owned route persistence, real plan publish/answer, actual consumed provider
   claim, first-pass transition, succeeded/finished/signed settled accounting,
   exact validation source read, and committed validation transition.
2. `signing._stores`, `_draft`, `_prepare`: real configured signer and repository,
   a valid answered draft, single source-based preparation snapshot, exact
   immutable envelope, full read exit, real specialized receipt issuance, and
   retained validation key/revision/source fence comparison.
3. `signing._record`, `_outcome`, `_assert_bound`: real receipt claim/rebuild/
   strict insert/bind/current/index/candidate transaction; original commit,
   complete exit and acknowledgment; canonical receipt equality and exact SQL
   current/index/source equality. The terminal outcome remains revision 6 and
   phase answered, as in the original helper's event sequence.

A bounded forwarding observer calls the original `_WorkerFacet._record_candidate`
with untouched arguments, then records only calls on the identical source facet.
It retains the genuine reservation permit for the existing stale-permit test
and the exact receipt candidate produced by the real repository. It neither
constructs a positive receipt candidate nor alters results, claims, commit or
acknowledgment. The class method is restored before the helper returns. Only
the actual candidate and, when requested, the actual reservation permit escape.

All originals retained by the guard, route adapter, validation attempts and
receipt stores are closed in helper finalization in the current owning task.
All closes are attempted. A primary exception remains primary; drainage failure
adds a fixed built-in BaseException note. A drainage-only failure is raised.
The helper never calls finish, resource cleanup, replacement admission, or a
fixture context that releases the caller's body. No owner, task, original or
closure is returned. This matters for the existing weak-owner collection case.

The producer helpers retain their existing bounded route-authority limitation:
the route source is genuinely persisted against authentic signed finance, but
its subject/consent fields are fixture contract values. This is repository and
adapter proof, not actual live consent authorization or full workflow composition.

## Durable-source invariant and preserved assertions

The new `_receipt_sources` is an independently exited read that returns only
the canonical stored receipt string plus complete current and route-index row
tuples for the original household/turn. It reads from SQL rather than trusting
the bridge cursor. The receipt has already passed `_assert_bound`. Equality of
these snapshots also checks all durable revision, phase, pointer, session and
cleanup fields. There is no SQL update, removal, cleanup-complete write or repair.

Every case snapshots immediately after genuine receipt creation and compares
after the later isolated mechanics. Turnover checks each original household
after bridge retirement and before admitting/preparing the next one. Thus the
existing bridge-only completion cursor may advance while the real SQL terminal
row remains at revision 6 with cleanup incomplete. That distinction is explicit
in proposed comments and is not hidden by a fabricated projection mutation.

All original assertion lines and all parameterizations in the six test functions
remain. Only fixture arguments, the helper catalog argument, local fixture alias,
primitive snapshot storage and extra invariance assertions are added.

| Original test function | Cases | Preserved assertions and added invariant |
| --- | --- | --- |
| `test_real_finish_seals_one_completion_permit_and_acknowledgment_gates_replacement` | 1 | One finish-kind mark_cleanup_complete permit at terminal revision; actual lease/entry release; repeat finish returns None; replacement/check blocked while pending; foreign task bind/ack/retry reject; actual probe rollback then same-token retry commits; replacement then admitted; old start cannot issue/claim; SQL snapshot unchanged after these mechanics. |
| `test_dead_weak_finish_owner_cannot_be_replaced_or_taken_over` | 1 | Actual child task begins and finishes; body authority clears; weak reference identifies exact task; task is collectable after one loop turn and gc.collect; dead witness prevents bind/ack/retry and replacement; stored primitive SQL snapshot unchanged from before finish. No task/owner/original is added to the saved dictionary. |
| `test_real_finish_failure_never_seals_completion` | 1 | Real finish_body monkeypatch failure escapes; no finish permit; real method restored; existing lifetime-only release; replacement still rejected; SQL remains unchanged. |
| `test_receipt_preserved_and_late_close_generation_needs_own_ack` | before, after | Existing scripted cleanup and Event interleavings unchanged; pre-claim cause change rejects and rolls back, post-claim result commits; acknowledged generation differs appropriately; scopes alone cannot cover a generation; follow-up captures proper revision; answered outcome/receipt ID preserved; one completion and weak-owner clearing; SQL remains unchanged afterward. |
| `test_finish_without_all_scopes_or_cause_ack_keeps_pending` | scope, generation | Existing close acknowledgment without scopes, or scopes without cause acknowledgment; finish returns None, lease releases, no finish permit, replacement rejected; SQL remains unchanged. |
| `test_bounded_turnover_clears_retired_slot_and_never_revives_stale_permits` | 1, four iterations | Actual bridge completion/retirement sequence; all original slot/reference clearing assertions; reservation lookup rejected; real start and observed real reservation permits retained as stale tokens; original turn sealed/drained/retired; each household SQL snapshot unchanged before next admission; all stale claims rejected by a later real worker; bridge points only to next slot. |

No test name, parameter set, skip/xfail, selection filter, timeout, Event barrier,
existing cleanup script, rollback expectation, generation expectation or stale
token assertion is relaxed. Existing unrelated expiry, cancellation, commit/
candidate delivery, incomplete-exit, unknown-outcome and recovery tests remain
outside the patch. Generic bind_receipt stays rejected in production and in its
existing negative coverage.

## Source dependency map

| Source | Used facts and unchanged responsibility |
| --- | --- |
| `tests/fixtures/search_status_owned.py` | Passive `_Owner`, genuine runtime identities/review recipe, service graph pattern; start_deciding owns actual repository start/decision. No helper edit or second owner creation. |
| `tests/fixtures/budget.py` | Existing signed-evidence root convention and valid synthetic catalog; no no-op `provider_reviews` fixture used. |
| `test_search_status_budget_writes.py` | Migration-backed `_database_at`; `_ready`, actual prepared/reserved budget path transitively reached by route helper. |
| `test_search_status_route_writes.py` | `_reserved_route`, canonical sealed route, actual persistence adapter and status binding. WAIT_SECONDS back-import explains local import requirement. |
| `test_search_status_validation_transitions.py` | `_route` publishes/resumes actual plan and consumes genuine route; `_attempt`, `_advance_accounting`, `_validation_sources` drive authentic transitions/finance. WAIT_SECONDS back-import remains unchanged. |
| `test_search_status_receipt_signing.py` | `_validated`, `_stores`, `_draft`, `_prepare`, `_record`, `_outcome`, `_assert_bound` used without modification; current root runtime transfer governs this helper module despite its historical held-draft header. |
| `operation_handoff.py` | Actual current owner/task/lease, ANSWERING/no-plan receipt issuance, specialized envelope/source checks, weak finish owner and generation mechanics. |
| `status_writes.py` | Generic receipt rejection, sealed specialized permit, identical worker facet, real candidate/commit/exit acknowledgment; no bypass or new issuer. |
| `receipts.py` | Genuine source preparation, immutable draft/expected receipt, HMAC rebuild, strict insert, record and source verification. |
| `search_status_repository.py` | Actual receipt/current/index CAS and authentic emitted candidate; no durable D completion writer is supplied by this patch. Repeat legacy-index installation verifies existing sources during turnover, without faking cleanup. |

## Mandatory remaining proof and exact proposed command

After root review and explicit source/runtime release to the sole writer, apply
only against the exact checked target before-image and run the WHOLE module:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_status_bridge_transactions.py --tb=short
```

This command has NOT been run here. Do not substitute only the eight repaired
nodes for the whole-module gate. The original related 12-module gate, affected
current-byte Ruff/format checks, full-wave independent review and root proof
remain required by the controlling implementation brief. All original warnings,
failures, exact handles and terminal results must remain visible. A fixture/API
migration result is not a new production behavioral RED/GREEN claim.

The after-receipt probe scripts establish only isolated bridge finish, claim,
acknowledgment, generation and retirement mechanics. They do not prove durable
D cleanup, actual source removal, startup/recovery, production second admission,
or real cleanup completion. The two reported unsent-route index cleanup failures
remain outside this patch and required to fix in their genuine owner scope.
No full Phase 1, production, home, installed, release or external readiness claim
follows from this source artifact.

## Source identities and drift check

All 14 source hashes from the preceding review were reconfirmed unchanged during
this preparation. No drift was observed or overwritten. This is a source-read
statement, not a Git/HEAD or clean-worktree assertion.

```text
bfcc9bd426d221e94a2aecdde8f1c97a97420c802054044a962c3ba26de2b31f  tests/integration/search/test_search_status_bridge_transactions.py
e9c821aad07b269c885d60a8d8149b66bf1ea4076f861a62cad1d50c9df8a5c8  tests/fixtures/search_status_owned.py
fa9b2117eff273c825d673c15dc2e1c6db8819febf1cd63dbcfba514132cbd85  tests/integration/search/test_search_status_budget_writes.py
1fd24ae9b1644873820be530d7daeb1bcf0b3bf01859b15ad2c4b5ae7cad5f6f  tests/integration/search/test_search_status_route_writes.py
7409c1acd796cb01fe9ab64826348ef275d8f5b6f954f8075ff7067962dcd503  tests/integration/search/test_search_status_validation_transitions.py
ab421f28a09176ea74dc05255a3139f87ac2ed202c55e8e7ea15df160176c584  tests/integration/search/test_search_status_receipt_signing.py
2c394e5fa979d07cb40a02cb077436acddacc48e406f2a4706f20953fb5b73b2  tests/fixtures/budget.py
15f096c1f185c8f5c3ae3548953f48860ce90f4eb0f424ddda8fe3967f9e35b0  apps/core/src/tuntun_core/services/search/operation_handoff.py
505ab5927f98bbbf184b48389b53fae08673e9ef3e9ea68baac872b773777682  apps/core/src/tuntun_core/services/search/status_writes.py
18890729624111d7fbf574ec10cd2760a098b210136d5919e3e361a04f77534c  apps/core/src/tuntun_core/services/search/receipts.py
f634038efbb122626abba4b0d5c33a34122ce05e57bb4f3847538ed1ee4ff437  apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
8fa0a28e4bca68d152a668966ddaa24c74de6e6771b1d7369e3c5dbcf27b8afd  .superpowers/sdd/search-status-answer-path-implementation-brief.md
3d2a347556f625bc001d4a523a1a2c4bd30e4cc2c3e273bff27f4f50ad24d826  .superpowers/sdd/search-status-receipt-retry-root-adjudication.md
be5d7f3f97f9ae6e00e16c6f87cb905bf8d75bdbc407d0f6ee5e3118dfe8e379  .superpowers/sdd/search-status-receipt-retry-signing-amendment.md
192af835fb8ec6e1a037aada094ff6dc45d38c188ea246bab149121278377bd6  .superpowers/sdd/search-bridge-receipt-callers-preparation-brief.md
d1e39289e36dcab1dd30ac85506d7717ccb768e018cd4138c52d82acdf4ebe35  .superpowers/sdd/search-status-private-bridge-root-acceptance.md
f495da8ab8ea81843b37aad827ad9cd67141d2ba886b49c3f96e8ac7da2a437c  .superpowers/sdd/search-status-private-bridge-contract-acceptance.md
882e6424b771dbc58c20c791945a34d632382f78557c4910c9a51c45172f7349  .superpowers/sdd/search-status-private-bridge-implementation-brief.md
ae4caf2b74c78d1baea2657fee4daedba2202651b0f0905ace6ebac91677952f  .superpowers/sdd/search-status-private-bridge-execution-contract.md
```

The prepared patch was manually read in full after writing it. No source-aware
checker, formatter, parser, import or runtime was used to validate the proposal.
Those limitations are deliberate under this preparation-only release. The
complete patch/report are frozen for root review; the live target and all shared
sources remain with their current owners.
