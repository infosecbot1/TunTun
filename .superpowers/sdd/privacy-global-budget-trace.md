# Privacy global budget source trace — bounded preparation

2026-09-21. Read the next-integration input and privacy-worker-effects checkpoint.
Used systematic-debugging for source/root-cause tracing only; no implementation.
All paths below are relative to this worktree. No production/test/docs edits,
Git writes, installs, provider/network/listener/hardware/credentials/installed DB use.
Only this report was written. The 417 baseline/current 426 dirty paths and search
freeze were left untouched; this trace does not independently re-audit their hashes.
No whole-Phase1, global-quiescence, production enablement or home claim.

## Confirmed contract mismatch

- `apps/core/src/tuntun_core/workers/privacy_post_response_worker.py:517`:
  job effects invoke `budget.reconcile_open_once(job, idempotency_key=...)` with
  an exact `PrivacyPostResponseJobRow`, not a claim. Components, transport, budget
  and audit run in the same batch (`:543`), with no transport-before-budget barrier.
- `apps/core/src/tuntun_core/workers/privacy_post_response_worker.py:810`:
  global recovery checks a closed authority snapshot and calls
  `budget.reconcile_all_open_once(authority_generation=..., idempotency_key=...)`
  at `:856`. Neither the observation object nor a drain proof is passed to budget.
- `apps/core/src/tuntun_core/services/budget/privacy_reconciliation.py:21`:
  the concrete adapter only exposes `reconcile_privacy_budget(claim)`, demands an
  exact claim (`:25`), invokes `reconcile_turn` with empty proofs for a non-null
  activation turn (`:27`), and emits a receipt without budget work for a null turn.
  It exposes neither actual worker method. No all-open method exists on BudgetGuard.
- `tests/unit/budget/test_privacy_reconciliation.py:81` exercises the old method
  with a recording fake. Its null-turn test (`:102`) explicitly expects no scan;
  equal receipts on repeat do not prove durable settlement or global safety.
  `tests/integration/faults/state_boundary_support.py:1305` also calls the old
  claim method against `_CoordinatorBudget`, not actual worker + SQL budget.

## SQL scope, binding and settlement facts

- `apps/core/src/tuntun_core/services/budget/guard.py:176`: reserve inserts a
  reservation and canonical `BudgetTurnBindingV1` under `budget.turn.<id>` (`:213`)
  in one UoW, committing at `:248`. Binding includes household/turn/request/attempt.
- `apps/core/src/tuntun_core/services/budget/guard.py:750`: `reconcile_turn`
  enumerates runtime-settings mappings filtered by JSON turn ID (`:760`), parses
  each selected binding with canonical JSON and a 1024-byte cap (`:770`), resolves
  the reservation (`:779`), and compares request/attempt/turn (`:792`). It does not
  compare household against an independent column in that reservation lookup.
- Therefore this is mapping-driven per-turn discovery, not reservation-driven
  all-open discovery. An open reservation with an absent or out-of-scope mapping
  is not enumerated by this query. JSON SQL errors can occur before canonical
  parser errors. A global adapter cannot infer all-open coverage from iterating
  only successfully parsed turn mappings or receiving an empty settlement tuple.
- `apps/core/src/tuntun_core/services/budget/guard.py:803`: supplied proof pairs
  must belong to discovered bindings; SQL transport evidence drives release and
  settlement. Terminal states settled/released/denied are skipped (`:808`).
- `apps/core/src/tuntun_core/services/budget/guard.py:659`: proven-unsent release
  requires ordering-v1 reserved/not-claimed with no call, or exact claim-begun
  started call with no usage. It cancels the claimed call and releases the row in
  one UoW (`:694`, `:714`); it does not fabricate a zero-charge cost-ledger entry.
- `apps/core/src/tuntun_core/services/budget/guard.py:438`: settlement validates
  reservation state, pricing snapshot and call evidence. A sent started call with
  matching marked-sent/network-starting phase becomes ambiguous (`:486`) and is
  conservatively charged (`:539`). Successful calls require authenticated usage
  (`:525`); malformed/missing evidence can quarantine/freeze and raise (`:644`).
  Reservation transition and cost-ledger insertion are one transaction (`:571`,
  `:592`, `:647`). These are the existing accounting rules to preserve.
- `apps/core/src/tuntun_core/services/budget/guard.py:808`: repeated turn scans
  skip terminal rows; release/settle races recheck terminal state (`:813`, `:824`).
  `settle` alone is not a replay API: terminal reservations are rejected at `:452`.
  An empty reconciliation tuple can mean releases, already-terminal rows or no
  discovered rows; it is not an explicit all-open completion record.
- `apps/core/src/tuntun_core/services/budget/reconciler.py:42`: existing
  `ExpiredBudgetReconciler` directly scans reserved/sent reservations, across turns,
  with expiry<=now OR created_at<=restart_cutoff, ordered and batch-limited (`:50`).
  It calls the existing guard's locked release/settle methods (`:85`, `:97`) in
  one batch UoW; evidence quarantine freezes after rollback (`:114`). Public drain
  APIs (`:128`, `:132`) repeat full batches. This is real existing reuse territory,
  but expiry is not all-open-now and restart cutoff is not a producer-drain proof.
  This scan does not parse turn bindings; a global contract must explicitly decide
  how missing/corrupt mappings affect completion without silently excluding rows.

## Replay, lease and production boundaries

- `apps/core/src/tuntun_core/services/privacy/post_response_jobs.py:193` requires
  exact effect receipt type, matching job/effect/generation/key; global validation
  (`:217`) checks effect/generation/key and UUID types, not budget SQL completion.
- `apps/core/src/tuntun_core/workers/privacy_post_response_worker.py:567` validates
  receipts and marks successful independent effects. Failures leave retries
  (`:638`); heartbeat loss cancels processing (`:701`). Budget SQL can have committed
  before marking, so retries must reconcile terminal state without a second charge.
- `apps/core/src/tuntun_core/adapters/sqlcipher/privacy_post_response_job_repository.py:935`
  marks require matching receipt scope, a live owner/fence/unexpired lease (`:985`),
  and reject a different receipt ID on a previously marked effect (`:972`).
- `apps/core/src/tuntun_core/workers/privacy_post_response_worker.py:820`: global
  attempt identity is cached per source/process-epoch/generation across failed
  retries; success removes it (`:913`). Later sweeps get fresh sequence-derived
  IDs (`:100`). No durable global budget effect marker is written by this method.
  Receipt identity alone cannot prove that a completed SQL scan stayed complete.
- `apps/core/src/tuntun_core/bootstrap/container.py:2262`: privacy runtime is
  disabled by default; budget injection is an optional object (`:2266`). Enabled
  construction checks presence (`:2967`) but does not validate budget async methods,
  and passes it straight to the worker (`:3003`). Repository-wide production source
  search found no construction of `PrivacyBudgetReconciliationAdapter` at this seam.
  The separately constructed expiry reconciler (`:2449`) belongs to startup/periodic
  budget recovery (`:2478`, `:2491`), not the injected privacy budget port (`:2503`).

## Diagnostic executed and next behavioral test

- Existing `.venv/bin/python` 3.12.14; inline script with bytecode disabled, no files
  or database. Actual worker + actual adapter + actual BudgetGuard; a UoW sentinel
  would fail if reached. Existing in-memory job repository, blocking clock, static
  authority and synthetic other effects isolate the adapter interface.
- Terminal process result: exit 0, tool chunk `812790`, elapsed 1.89s.
  Job: `PrivacyEffectBatchError privacy_effect_batch_failed:budget`;
  persisted in-memory state pending/budget=false/transport=true/audit=true.
  Global: `PrivacyEffectBatchError privacy_global_sweep_partial:budget`;
  `global_sweep_count=0`; both required adapter methods absent; remaining asyncio
  tasks=0. This establishes interface failure only, not SQL/global correctness.
- Real SQL fixture: `tests/unit/privacy/sqlcipher_support.py:31` creates a migrated
  temporary SQLCipher DB with synthetic key and closes/disposes it. Actual worker/
  repository/replay harness: `tests/integration/privacy/test_post_response_audit_replay.py:83`
  injects marker failure; `:158` verifies reclaims; `:194` checks stale lease marks.
- Real budget inputs: `tests/fixtures/provider_routes.py:31` / `:55` provide migrated
  DB/UoW; `tests/fixtures/budget.py:12`, `:144`, `:164` provide catalog/reviews/evidence.
  `tests/integration/budget/test_provider_operation_budget_drain.py:56` constructs
  actual guard, and `:107` gates a real commit after cancellation; durable binding,
  terminal state and ledger-count replay assertions are at `:152` and `:169`.
- Next bounded regression should put real reserved and sent rows from multiple
  turns (including non-expired rows) behind the actual adapter in an actual worker,
  with a null-turn activation and a closed global recovery call. Assert actual
  terminal states, canonical binding preservation, expected charge and one ledger
  row per settled reservation; fail budget marking once after commit and reclaim.
  Include missing/corrupt mapping and evidence quarantine cases that cannot earn
  success while unresolved; stale job claims cannot mark. Initial expected failure
  is the interface mismatch above, separate from the later all-open semantics test.
- To cover late producers, reuse the commit gate and existing operation tracker;
  hold a reservation producer across closure and assert no budget scan/completion
  until the real cancellation owner establishes drain. Existing native fixture seam:
  `tests/integration/providers/test_native_privacy_routes.py:21` creates synthetic
  process authority and uses verified-owner reopen only in the isolated fixture;
  `:58` checks epoch/generation/raw-word identity. No live reopen is authorized here.

## Design decision still needed, not implemented

The existing worker schedules transport and budget concurrently. Establish one
shared, current closed-observation quiescence boundary with the existing tracker
and cancellation owners before any all-open budget scan; neither a return receipt,
an empty SQL result nor a global boolean seal supplies it. Define all-open scope
over reservations, mapping-corruption behavior, and replay identity using existing
guard/reconciler ownership, without adding a second accounting/cancellation owner.
`apps/core/src/tuntun_core/services/privacy/operation_lifetime.py:306` through `:377`
exposes per-turn admission/seal/drain/retire, no closed-global proof API.
`apps/core/src/tuntun_core/services/privacy/authority_store.py:94` defines exact
epoch/closed/generation/raw-word observation; verified-owner reopen is `:191`.
See root's `privacy-global-transport-trace.md` for the complementary owner trace.

All processes launched by this trace are terminal; no running handles/child agents.
Initial source discovery exited 2 for unprefixed paths; corrected to apps/core/src.
Subsequent tool processes exited 0; no diagnostic failures or pending processes.
Only the one bounded diagnostic was run; no test suite, provider or installed DB.
