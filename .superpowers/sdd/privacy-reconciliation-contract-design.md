# Privacy reconciliation contract design

Design-only source trace, 2026-09-21. No implementation, tests, Git writes, installed-state access, network, hardware or keys were used. This prepares the next integration increment; it does not establish production privacy completion. Paths are repository-relative; `core/` below means `apps/core/src/tuntun_core/`.

## Recommendation

Keep job leasing exclusively in `PrivacyPostResponseWorker` and `PrivacyPostResponseJobRepository`. Change the existing genuine budget/audit adapters to implement the worker's job-row interfaces, with exact key validation. They do not need a claim: both currently use only `claim.job`, and neither validates a live processing lease. Do not add a shim that constructs `PrivacyPostResponseJobClaim`, nor let an adapter claim, renew, mark, complete or retry the worker's job.

Add a separate exact global-scope request for real global operations. A job with `turn_id=None` must invoke a proven global reconciliation service or fail pending; it must not inherit the current budget adapter's empty success. Global/restart recovery is not a leased activation job and must never be represented as one.

Two accompanying changes are necessary for this to work beyond happy-path unit fixtures: make audit replay independent of mutable job effect flags, and make the global budget sweep cover all relevant open reservations under an actual admission/quiescence barrier. Neither a method rename nor a generated UUID establishes those properties.

## Existing ownership and durable contracts

`core/workers/privacy_post_response_worker.py`:

1. `persist_accepted_drafts()` persists mailbox/retry drafts using `repository.insert_once`. Response acceptance remains an in-memory handoff; adapter construction must perform no persistence.
2. `drain_once()` calls `recover_stale(now)`, persists accepted drafts, obtains `claim_next(now)`, then calls `process(claim)`.
3. `process()` retains/shields its owned processing task. `_process_with_renewal()` runs `_heartbeat()` and `_process_inner()` together. Heartbeat calls `renew(claim, now)`; failure sets `lease_lost`, cancels processing and prevents successful marking. The claim's embedded deadline is a snapshot; renew updates the database, not the frozen claim.
4. `_run_effects_once(claim, lease_lost)` gets `pending_components(claim, now)`, starts component work plus outstanding transport/budget/audit work concurrently, validates each returned receipt, then calls `mark_component_once` or `mark_effect_once` with the original real claim. It calls `complete(claim, now)` only if the batch has no errors. `_process_inner()` retries ordinary errors via `retry_pending`; lease loss is propagated.
5. Worker timeout/cancellation does not make downstream effects transactional with its marker. A real adapter may commit and then lose its caller or lease before the marker is stored. Replaying downstream operations is therefore required even with correctly fenced job ownership. Preserve Reachy's separate noncancelable task adoption behavior.

`core/adapters/sqlcipher/privacy_post_response_job_repository.py` is the only job-lease authority:

- `claim_next`: atomically changes oldest pending row to processing; creates owner UUID, increments fence and attempt count, sets heartbeat/deadline, commits, returns exact claim.
- `recover_stale`: returns expired processing rows to pending and clears owner/deadline. It does not authorize stealing a live foreign lease.
- `renew`, `pending_components`, `mark_component_once`, `mark_effect_once`, `complete`, `retry_pending`: retain their live-claim fencing. `_claim_is_live` checks job ID, processing state, owner, fence and database `leased_until > now`.
- `mark_effect_once`: requires exact receipt type, matching job ID/generation/key, and live claim even on replay; a different downstream receipt for an already recorded effect is a collision.
- `complete`: requires all three effect flags and the exact expected completed component set. It is the completion authority; an adapter's successful return does not complete the job.
- `load`, `load_by_receipt`, `outstanding`, `has_outstanding_jobs`: existing inspection operations, not lease acquisition substitutes.

`core/services/privacy/post_response_jobs.py` defines exact `PrivacyPostResponseEffectReceipt(job_id, effect_name, authority_generation, idempotency_key, downstream_receipt_id)`. Job receipts use `for_job(...)`; job keys are `privacy-job:{job_id}:effect:{transport_reconcile|budget_reconcile|audit_append}`. `require_effect_receipt_matches_job` checks exact types and job/effect/generation/key. Global keys use `privacy_global_effect_idempotency_key(base_key, effect)`; **do not use `for_job` for a global receipt**, because it constructs a different key.

Current `require_global_effect_receipt_matches` verifies effect/generation/key and UUID types, but does not match `job_id` to the recovery receipt ID. The repaired global contract should pass the expected scope/receipt ID and check equality too.

## Concrete job API repair

Implement these methods on the existing adapters; add typed worker protocols rather than continuing `Any` for these two dependencies:

```python
PrivacyBudgetReconciliationAdapter.reconcile_open_once(
    job: PrivacyPostResponseJobRow, *, idempotency_key: str
) -> PrivacyPostResponseEffectReceipt

PrivacyAuditReceiptAdapter.append_privacy_once(
    job: PrivacyPostResponseJobRow, *, idempotency_key: str
) -> PrivacyPostResponseEffectReceipt
```

Require exact job type and the exact derived effect key before side effects. Convert internal helpers from claim to job (or an immutable projection of job). Existing claim methods may temporarily delegate using `claim.job` if tests/callers require migration, but the worker should use the canonical row methods directly. No adapter should interpret a supplied row/claim's Python type as proof of lease ownership.

For a non-null turn, preserve genuine `BudgetGuard.reconcile_turn(BudgetReconciliationRequest(turn_id=..., proofs=()))`. `core/services/budget/guard.py:750` loads canonical `budget.turn.*` bindings, checks reservation/request/attempt/turn identity, skips terminal states, releases proven-unsent reservations and settles sent/uncertain cases through existing evidence handling. Preserve exact tuple/`BudgetSettlement` result validation. A legitimate empty tuple after inspecting an actual turn is allowed; skipping inspection because the turn is null is not. The deterministic downstream ID can remain an operation identity, not be described as a standalone durable settlement ledger receipt. Durable evidence is in reservation/settlement state; crash replay can re-run the guard safely.

For a null-turn job, the method must obtain the same validated global scope/quiescence service described below and execute its sweep, then return a **job-keyed** effect receipt for this activation. Until that exists, raise a specific unsupported-global-scope error so the worker keeps the job incomplete. Merely routing null turn to `drain_before_ready()` is wrong: that method selects only expired rows.

## Audit replay repair is part of the increment

`core/services/audit/privacy_receipts.py` already appends through `AsyncAuditLedger` in its caller-owned async UoW. It checks/loads `runtime_settings['privacy.audit_effect.{job_id}']`, validates canonical `AuditReceipt` against `audit_receipts`, validates the expected canonical audit body, rolls back on replay, or appends audit plus marker in one transaction and commits. Keep those integrity checks and atomicity.

Its current payload includes `transport_reconciled`, `transport_receipt_id`, `budget_reconciled`, `budget_receipt_id`. This conflicts with the worker's concurrent effects. Example: audit commits with both flags false; transport/budget worker markers commit; audit worker marking fails or the process exits; the next claim sees true flags. The existing audit marker loads, but recomputed payload commitment differs and replay fails forever. Testing replay with the same synthetic claim misses this.

Recommended minimal semantic repair: audit the immutable accepted activation/recovery request, not claim final reconciliation. Use a versioned payload purpose/schema and accurate action code (for example `privacy.post_response.request_recorded`), retaining job ID, activation receipt ID, generation, activation source/turn, original response state/local-close/edge facts, original missing ACK codes and original recovery classification. Omit mutable downstream effect flags/IDs and processing lease metadata. Keep replay's original `AuditReceipt.occurred_at`, deterministic event ID, payload commitment and body verification. `receipt_state` is the response receipt's state, not a later assertion that all effects finished. A separate completion audit is not required for this increment and should not be silently implied.

Handle existing v1 markers explicitly: parse/version-dispatch and verify the stored body/receipt using the prior contract and its original committed effect snapshot, binding immutable identity to the current job; never delete a conflicting marker or accept arbitrary bodies. If supporting old mutable snapshots safely requires more persistent evidence than currently stored, fail with an explicit migration-required error and provide a deliberate migration design. Do not loosen `_require_matching_audit_receipt` to get a green replay test. Before implementation, determine whether persisted v1 data is a supported upgrade case; no installed data was inspected here.

Alternative (larger): persist a frozen audit-input snapshot before concurrent effects and retain the existing event shape. Ordering audit last alone is insufficient unless a stable post-effect row is loaded under the real lease and the audit semantics are correspondingly changed; fabricating a refreshed claim is not an acceptable shortcut.

## Global/restart contract and actual work

`global_reconcile_once` currently requires native authority closed, creates/caches one `PrivacyRecoveryReceipt` per `(source, process_epoch, generation)` attempt, runs nine components and three effects, validates receipts and drops the cached attempt only on total success. `_global_attempts` is process memory. A new process has a new epoch and attempt identity. `recover_before_ready` does the global sweep **before** draining durable activation jobs; it then waits for outstanding live leases or raises `PrivacyRecoveryDeferred`. Do not collapse these stages.

The current receipt has generation/source/created time/closed flag but omits explicit process epoch; budget receives only generation and key. Introduce a frozen service-layer `PrivacyGlobalReconciliationRequest` carrying recovery ID, base idempotency key, source, process epoch, generation, accepted-at time, and validated scope identity. Move/share the recovery receipt DTO out of the worker if necessary to avoid services importing a worker. Do not add lease fields. Both global methods should accept this exact request plus their derived effect key:

```python
budget.reconcile_all_open_once(scope, *, idempotency_key)
audit.append_global_privacy_recovery_once(scope, *, idempotency_key)
```

Bind these requests to an injected scope validator/barrier owned by the existing native authority/composed runtime. Validate closed state, epoch and generation before starting and before accepting completion; a caller-provided boolean is insufficient. Preserve the installed process lease/startup owner; no new adapter-owned background loop or claim authority. Serialize/coalesce overlapping sweeps through the existing worker/runtime owner, and make downstream operations replay-safe even if a previous cancelled operation finishes late.

Budget needs a **real privacy-wide selector**, not the current expiry/restart selector renamed. `ExpiredBudgetReconciler._reconcile_batch` currently selects `state IN ('reserved','sent')` by `expires_at <= now`, or by `created_at <= cutoff` for restart, bounded by batch size (default 1000). It inspects matching `provider_calls`, releases proven-unsent `(not_claimed/no call)` or `(claim_begun/started/no usage)` cases, otherwise calls guard settlement, and freezes evidence quarantine on relevant settlement/evidence failures. `reconcile_restart_batch`, `drain_restart_open_attempts`, and `drain_before_ready` expose the two existing selection modes.

Extract/reuse those bounded mechanics with a separate explicit privacy-all-open mode, preserving binding/evidence/quarantine handling. Under validated closed admission and a barrier that has drained pre-close admitted reservation/transport work, scan all relevant open rows in the database ownership scope, repeat bounded batches, and prove no remaining selected rows before returning. A zero-row scan after a valid barrier is meaningful success. A zero-row scan concurrent with pre-admitted work that can still reserve is not. Audit the database's household ownership scope before relying on database-wide selection; if shared, require a real scoped selector, not a claimed household field.

The barrier matters because the worker currently runs transport and budget concurrently. A global budget adapter must wait on the shared quiescence barrier, or the worker must stage global transport/quiescence before budget. Prefer the latter when transport completion genuinely proves that barrier; do not infer it from any UUID-shaped transport receipt. The same consideration applies to per-turn calls if the existing transport/coordinator ownership permits late reservation creation. Reuse that owner rather than adding a competing cancellation owner.

For startup, keep `StartupTurnRecovery`/`drain_restart_open_attempts(cutoff)` and its process-lease/safety sequencing. Privacy's later all-open sweep may find nothing because startup already reconciled; it still validates scope and scans. For periodic privacy recovery, no wall-clock cutoff alone proves coverage of pre-close admitted work; the all-open selector under quiescence avoids clock-skew/cutoff gaps. Genuine settlement outcomes remain conservative when usage is unknown.

Global audit should reuse the same ledger/marker machinery with a distinct namespaced key (e.g. `privacy.audit_global_effect.{recovery_id}`), exact immutable scope binding and original occurred-at replay. Its payload records recovery requested/observed closure, never successful global cleanup while effects are concurrent. Return a global-keyed effect receipt with `job_id=scope.recovery_id`. Durable marker/audit commit makes retry of one attempt idempotent; restart uses a new attempt identity and can truthfully create a new recovery event while idempotently reconciling already-terminal budget rows. Do not promise cross-process exactly-once recovery events from the current in-memory attempt cache. If that promise is required later, it needs durable recovery-attempt allocation, separate from job leasing.

## Real composition points

- `core/bootstrap/container.py` already builds `core.budget_guard`, `sqlcipher_uow_factory`, trusted `clock`, and `ExpiredBudgetReconciler(..., core.budget_guard)` before `_build_privacy_post_response_runtime`. Construct the genuine budget adapter there with that exact guard and the explicitly scoped global reconciliation service.
- `build_sqlcipher_action_memory_runtime` in `core/bootstrap/action_memory.py:561` creates `AsyncAuditLedger(AuditLedger(keys.audit_chain.key_id, keys.audit_chain.root_key, clock))`. It also has `keys.audit_payload`. Extract/share this appender as a composition dependency (or expose a narrow audit-appender field on `ActionMemoryRuntime`) and inject it into privacy. Avoid reaching into unrelated action services' private fields.
- Construct `PrivacyAuditReceiptAdapter(sqlcipher_uow_factory, shared_audit, clock=clock, audit_commitment_root=task1_keys.audit_payload.root_key, audit_commitment_key_id=task1_keys.audit_payload.key_id)`. Audit-chain keys sign the ledger; audit-payload keys commit private payloads. They are different dependencies and must not be substituted.
- `_build_privacy_post_response_runtime` currently checks non-null budget/audit/transport and async component methods only. Validate the actual required job/global async contracts and wire typed dependencies. Presence of an arbitrary object is not successful composition.
- The current privacy factory precedes `TurnCoordinator` construction. Any real quiescence/cancellation binding must be available before constructing an enabled runtime (move composition after the concrete owner exists, or use a sealed late binding that cannot start/admit until bound). Budget/audit wiring alone must not enable production privacy with synthetic transport/components.

## Implementation sequence and fixtures

1. Add typed job/global protocols and exact scope/key validation; migrate genuine job adapter entrypoints and worker typing. Preserve worker/repository claim ownership and all response-path behavior. Keep unsupported global jobs pending until the scoped implementation lands.
2. Repair immutable audit semantics and version handling; share the real production ledger dependency. Test commit-before-worker-marker replay with a changed job row, not just repeated calls using one claim.
3. Add scope validation/quiescence composition, privacy-all-open bounded reconciliation and global audit marker operation. Strengthen global receipt matching with expected recovery ID. Wire both real adapters only once their global contracts are available.
4. Add real-worker integration fixtures before declaring this increment complete. Production enablement still depends on truthful transport/component bindings; that broader work is not authorized by this document.

Concrete fixtures to extend, without running or editing them in this design task:

- `tests/unit/budget/test_privacy_reconciliation.py`: migrate exact row calls; wrong key/type fails before guard access; non-null turn uses real guard contract; null turn cannot succeed by skipping work. Replace the old empty-turn success expectation with scoped sweep or explicit failure.
- `tests/unit/audit/test_privacy_receipts.py`: use its SQLCipher/UoW/real ledger fixture; verify one audit row and stable downstream ID across clock advance, reclaimed owner/fence, and changed transport/budget flags after audit commit. Retain corrupt/missing marker/audit-row/body rejection and wrong immutable scope tests. Cover v1 marker policy explicitly.
- `tests/unit/privacy/test_post_response_job_repository.py` plus `test_post_response_worker_supervisor.py`: use actual repository `insert_once`/`claim_next` to obtain claims; connect genuine adapters. Lose lease after downstream commit but before marker; old claim cannot mark/complete; recovered claimant replays effects successfully. Inject audit-only marker failure after transport/budget marks and assert eventual completion without duplicate audit. Assert lease renew remains solely worker-owned.
- `tests/integration/budget/test_expiry_reconciliation.py`: add privacy sweep cases with unexpired reserved/sent rows, valid unsent evidence, unknown sent usage, corrupted binding/usage evidence and >1 batch. Exercise startup terminal rows followed by privacy sweep, zero-row valid scope, clock skew, and blocked pre-close admission work. Scope/generation change must prevent accepted success; quarantine must prevent success receipt.
- Production wiring tests (`tests/integration/identity/test_production_container_wiring.py` and relevant privacy runtime fixtures): assert exact shared guard/UoW/ledger and key roles without reading real keys; incompatible injected adapters reject construction; no response invocation performs UoW writes. Global partial retry reuses attempt key, audit appears once for that attempt, process restart uses a new epoch/attempt, and global receipts with another recovery UUID reject.

Completion evidence for the later increment must show real adapter execution and durable replay through the worker, not merely a fake object exposing its method names. Budget/audit receipts are accounting/control facts and do not establish a physical stop or seven-domain production coverage.
