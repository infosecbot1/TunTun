# Orphan-route pair capture implementation plan

> For agentic workers: use superpowers:executing-plans for each explicitly released stage. ROOT owns all execution/qualification; this proposal is not a source release.

**Goal:** Preserve both original orphan-receipt rejection tests while containing their genuine failed capture/session close until exact normal child exit.

**Architecture:** Extract the unchanged inline body behind optional passive evidence and use a dedicated two-scenario child probe. Reuse only immutable native-task/identity/DB-root utilities; keep existing empty and persistence contracts unchanged.

**Tech stack:** Existing Python/pytest async fixtures, genuine SQLCipher UoWs, native search/session lifetime APIs, standard-library subprocess launcher.

## Constraints, evidence, and ownership

This is a minor test-lifetime integration repair, not production/privacy design or Gate B/D completion. No new authority, terminal source, receipt repair, cursor fabrication, acknowledgment, native cleanup retry/reset, provider/context substitution, or accepted-error parameter. No helper/production edits. All imports, collection, tests, lint/format and process execution are solely ROOT's. No Git/install/network/installed DB/robot/VPN operations.

Basis: `search-route-orphan-two-lifetime-contract.md` SHA-256 `55c7376f38370db7d81c9392c6f015fa92822aeaa466475f727ed5f22762a7c6`. ROOT baseline `9eac58` / session `39581`: original entire module 7 FAIL + 7 ERROR in 5.05s. Raw `search-route-empty-next-baseline-terminal.json` SHA-256 `fb93b0c74b35514027d638e4ef33e4d0d8ddf82435c759658248bda67b482a65`. ROOT's full trace establishes all original bodies returned normally, then actual manager M SafetyBlockedError(provider_operations_unproven), caused by RuntimeError(operation_coverage_unproven). It does **not** measure the future C-first database order or every added task/state predicate. Those are strict source-derived qualification conditions below, not new runtime results.

Exact future ownership is two Python paths:

1. Caller worker: `tests/integration/search/test_search_owned_route_empty_released.py`.
2. ROOT/probe worker: NEW `tests/fixtures/search_route_orphan_capture_probe.py`.

The two original selectors are the caller's `test_owned_no_cursor_orphan_receipt_rejects_empty_capture[never_started]` and `[rolled_back_start]`. Current caller SHA-256 is `708e6079b929bbf6e7b333cc195db458f19dcdb55fbdac705a5156b8a5eda3b5`, containing frozen empty representatives. This is a planning witness, **not** a future patch base: first accept final empty-three, then save/reverify its current caller beforeimage and all existing guards. New orphan probe is absent at this read; verify absence again before release. Preserve accepted empty-three/pair regions byte-identically.

## Alternatives and reuse decision

- Extending the persistence probe would weaken its committed-original/nonempty-cursor contract; extending the empty probe would mix sealed checked_empty/CLOSED/applied-scope success with unsealed rolled_back/CLEANUP_FAILED rejection. Reject both, including generic exception/phase/acknowledgment parameters.
- Extracting a common full runner now would expand beyond two files and require requalification of accepted probes. It is not justified for this bounded pair and is not authorized.
- **Choose a dedicated orphan-specific checker and close observer**, sharing unchanged `_observe_native_tasks`, `_check_background`, `_same_items`, `_terminal` from the direct probe and `_database_roots` from the capture-fault probe. Do not copy a complete 400-line probe or its domain-specific checks. Keep only necessary launcher/real-DB orchestration and this fixed orphan contract; if implementation needs a broad common extraction, stop for a separate proposal.

Utility guards: `search_answer_direct_capture_probe.py` = `2aaa86d5e3a08863e4c74950093eab89c511d9708c4b94af6935186a01e65934`; `search_capture_fault_probe.py` = `e99f421ba75bdb73aaec94173b6d684bb3ff6d1858df6af560a0cb0251b5e708`. Their imports remain child-local. Parent launcher imports only the standard library. No importing an entire accepted probe's `_probe` or retry-close helper.

## Task 1: representative body and fixed evidence interface

- [ ] After prerequisites/review/explicit release, extract:
  `async def _run_owned_no_cursor_orphan_receipt_rejects_empty_capture(database, route_clock, catalog, budget_evidence, monkeypatch, stage, *, capture_evidence=None)`.
- [ ] Keep the existing public decorator, both IDs and native signature unchanged; delegate without evidence. All original statements, assertions, SQL contexts, four observers, comments, callback exception propagation, request/failed calls and final assertion remain in their original order. Optional None means original behavior, not captured-mode substitution.
- [ ] Add only four guarded passive checkpoints; no callback modifications or duplicate factory/capture/ack/SQL instrumentation:

| Checkpoint | Exact nested dictionary contents |
| --- | --- |
| `admitted`, immediately inside genuine owner yield before any setup await | `owner, record=owner.record, slot=owner.record.status, initial_attempt=owner.record.status.attempt, initial_start=owner.record.status.start, initial_settlement=owner.record.status.attempt.settlement, body_task=asyncio.current_task(), owner_originals=owner.originals` |
| `setup`, after four original monkeypatch installations, before original request | `stage, owner, record, slot, before, receipt_key, cursor=slot.cursor, acknowledged=slot.acknowledged, acknowledgment=slot.acknowledgment, lease=record.lease, producer=record.producer_quiescent, lifecycle, citations=handoff.citations, native_factory, owned_close, real_capture, real_ack, originals, attempts, factory_tasks, route_tasks, capture_errors, capture_returns, capture_states, route_errors, route_returns, acknowledgments, network_calls` |
| `cleanup`, after original request/owner assertion and P construction, before first wait | `cleanup, cleanup_owner=cleanup.owner, cleanup_settlement=cleanup.settlement, primary=primary` |
| `body`, only after original final `assert network_calls == []` | `owner, record, slot, stage, before, receipt_key, cursor=slot.cursor, phase=record.phase, acknowledged=slot.acknowledged, acknowledgment=slot.acknowledgment, original, outcome, attempt, result, rejection, owner_result=cleanup.owner.result(), settlement_result=cleanup.settlement.result(), primary_notes=tuple(getattr(primary, "__notes__", ()))` |

Set top-level `body_complete=True` LAST in the final guarded block. The actual lists remain reachable through setup; do not copy/rebuild them as custodians or fabricate an after snapshot. The original snapshot assertion occurs earlier than several important rejection/ack/future/network checks, so it cannot mark body completion.

Add import alias `run_capture_child as run_orphan_capture_child` from the new probe, preserving both existing launcher bindings. Add exactly one temporary async tmp_path-only node:
`test_owned_orphan_route_capture_representative_never_started` → `orphan_never_started`.
Probe interface is `run_capture_child(tmp_path, scenario)`. Representative stage accepts only that literal. No rolled-back child activation yet.

## Task 2: strict orphan native contract

Use actual existing evidence, not new synthesized outcome objects. Body P, cleanup C and manager M are three distinct exceptions.

**Body/source:** Original insertion remains the real `runtime_settings` orphan receipt row with JSON "{}" at the actual turn's key, while current/index are absent. Existing real capture SQL trace requires no writes; original full snapshot equality preserves the orphan row. There is no repair/delete, extra read or inferred after-state. Existing capture/route returns remain empty, network calls empty, and original catch proves exact P identity.

**C/result:** C is exact `SearchStatusSourceUnavailable`, not base PermissionError, with reason `coverage_mismatch` and args `("coverage_mismatch",)`. Existing capture_errors and route_errors contain exactly that C. P is exact CancelledError args `("orphan receipt producer cancellation",)`, with exactly the original opaque SourceUnavailable note. Cleanup owner is the actual single done/noncancelled task with exception None; its actual `_Result` is identical to DONE/noncancelled settlement.result and body.result, with error C. No setup_error/fallback driver/fallback_started; cleanup started, scopes `{False: "cancel"}`, applied_scopes empty, causes cancel, generation 1/acknowledged 0.

**Native original/attempt:** Existing originals and attempts are singleton lists; factory_tasks and route_tasks are exactly [cleanup.owner]. Original is genuine AsyncUnitOfWork with same nonzero UUID as attempt.transaction_id, actual rolled_back/full exit/terminal release and released task/sync/lock ownership. Retained route attempt is bound/entry_settled/capture_started, but capture_stored/sealed/claimed are false; recorded capture flags remain `(True, False, False, False, None)`. Native acknowledgment is exactly rolled_back, never checked_empty. Attempt settlement DONE/noncancelled/None; original/capture/candidate/ownership/source_fence/expected_sources cleared; slot.route_removal None and route_removal_ack uses the same token. No new acknowledgment call.

**Final state:** record phase CLEANUP_FAILED/closing; lease/plan/cleanup/producer_quiescent None, retained producer DONE/None. Slot body_task/attempt/route_removal/finish_permit absent, finish_attempted true, not retired; cursor stays None, cause generations 1/0. Tracker keeps CLEANUP_REQUEST_FAILED. Cleanup does not replace C with pending-recovery PermissionError.

| Stage | Initial start future and ordinary acknowledgment |
| --- | --- |
| never_started | Retained real unbound initial attempt is revoked/removed, unclaimed, no transaction ID/original/candidate; initial settlement remains pending/noncancelled. Ordinary acknowledged None / unclaimed. |
| rolled_back_start | Actual start write rolls back/full exits and original acknowledgment remains exact start permit / rolled_back. Initial attempt has real nonzero transaction ID and claimed start; original/candidate cleared, initial settlement DONE/noncancelled/None. |

The unrelated never-started future is not route settlement, cleanup settlement or a bound-original refusal. Keep all three future identities distinct; never resolve one in observation.

Source chain: repository `_route_removal_capture:2115–2170` raises C on orphan receipt; route lifecycle `:630–713` retains it through real native rollback/ack, reraising C before its generic pending-recovery branch; status `_ack_route_original:2380–2483` gives unsealed rolled_back and clears/settles route attempt; handoff `:609–621,655–672,714–839` preserves C through failed/_direct_owned/_capture/_wait and chooses CLEANUP_FAILED. These files are witnesses only.

## Task 3: real close, manager tasks, and first-C finalizer refusal

Create genuine child-local `_database_at`, process lease/factory/epoch, clock/catalog/evidence and patch context. Keep all actual roots, lists/tasks/errors/evidence strongly held until child exit. Invoke the private body in the real child task; do not replace its inline lifecycle or introduce an adapter/route inventory.

Install immutable native-task observation before body execution with initially empty native_evidence. Patch only the genuine `search_subject_capture.close_search_subject_capture` binding used by its contextmanager, saving its original. For the exact selected database/record/capture/subject/owner-originals graph, require full body_complete and primary None; validate the fixed body contract before new custody insertion. Set native_evidence["fixture"] to that exact CapturedSearchSubject, not a facade/copy. Earlier body failures or nonselected graphs delegate saved close unchanged without inserting C and cannot pass qualification.

Require initial database error/task lists empty, then append cleanup.owner once and C once after complete original body, immediately before saved close once with identical task/record/primary arguments. No deduplication/reset. Saved close must run even though outcome is failure; qualification observes its genuine M separately.

Exact M: SafetyBlockedError args `("turn_safety_blocked:provider_operations_unproven",)`, cause exact RuntimeError args `("operation_coverage_unproven",)`. Actual capture.finish_task, manager finish operation and coordinator barrier terminate noncancelled with identical M. Native observers retain tasks before registry removal; one finish/one barrier, actual outer_barrier/reachy_safety/reachy_attempt/tracked_task_join roles, qualified safety and join results, no reconciliation or task-construction fallback. Use `_check_background(..., reconciled=False)`, not broader predicates.

After failure: capture.body_released true, session_finished false, capture cleanup_errors [M], capture global custody retained; exact admission/TurnBinding and sealed drain retained, coordinator SAFETY_BLOCKED, tracker fault sticky. Distinguish process lease/binding from TurnBinding. Database errors identity-ordered [C, M] and tasks [cleanup.owner, capture.finish_task]. This C insertion is **new passive custody**, not a measured uninstrumented baseline list.

Owner originals and capture setup originals are distinct disjoint inventories. Local lifecycle originals is the overlapping owner subset, not another custodian. Source predicts one owner original; require multiplicity, never append/deduplicate to manufacture it. Lexical install/start/orphan-insert/snapshot transactions are not fabricated into these lists. No adapter list exists. All observed original outcomes must already be terminal/released; factory unlocked/unquarantined.

Exit actual DB context outside M's catch and require identical first C, not a replacement error. Its actual finalizer checks additional_cleanup_errors first (:124–125), so this refuses shutdown/disposal/scratch deletion/process-lease release. Recheck `_database_roots`, tasks, sticky errors and held roots after refusal, without another close. Expected error scopes check exact identities and args, not broad any-error acceptance. Normal exact child exit is the containment boundary; bounded subprocess timeout fails and reaps only that exact child. Require actual child PID/process-group marker and zero normal exit; no success marker after an incomplete body.

## Task 4: finite staged qualification and final migration

All commands below are **ROOT-only proposed gates**, not executed here. Use ROOT's established environment/runner. In selectors, S is `tests/integration/search`.

- [ ] First finish and accept current empty-three; independent review approves this plan, then explicit ROOT source release. Recheck hashes/new-file absence and save current beforeimage. The old measured RED already exists; before implementation ROOT reruns the exact unchanged orphan pair if needed for the new source checkpoint: `pytest -q S/test_search_owned_route_empty_released.py::test_owned_no_cursor_orphan_receipt_rejects_empty_capture`. Required diagnosis is original body returned then native M, not collection/earlier failure.
- [ ] Representative-only source freeze, full diff/preservation and independent source review. ROOT qualifies temporary never-started node (1), accepted original empty function (3), accepted already-released function (2), and full persistence module (7): **13 distinct cases**. Preserve both original orphan public variants as native delegates; do not include them as passing acceptance yet.
- [ ] Review actual representative evidence including C identity, unsealed rolled_back, CLEANUP_FAILED, pending unrelated initial future, genuine M and first-C DB refusal. Failure stops for source-grounded correction/review; no acceptance broadening.
- [ ] Only then explicitly release literal `orphan_rolled_back_start`, fixed final mapping `{"never_started": "orphan_never_started", "rolled_back_start": "orphan_rolled_back_start"}`, original public signature `(tmp_path, stage)`, unchanged decorator/two IDs, and removal of the single temporary node. Preserve private body/evidence and all other caller source byte-identically. Freeze/review both paths.
- [ ] ROOT first qualifies the newly activated exact `test_owned_no_cursor_orphan_receipt_rejects_empty_capture[rolled_back_start]` (1), then final full caller (7) plus full `test_search_route_persistence.py` (7), full `test_search_route_closing_capture_faults.py` (5), and the following unchanged `test_search_owned_route_entry_faults.py` controls (7): `test_unowned_indexed_route_callers_fail_closed_without_mutation` (3), `test_unowned_mixed_selected_set_rejects_before_first_financial_mutation` (1), `test_unowned_route_guard_rejects_incomplete_status_proof_without_mutation` (2), `test_privacy_revoke_rolls_back_real_earlier_deletes_on_indexed_route_guard` (1). This final primary gate is **26 distinct cases**.
- [ ] Separate unchanged controls: full `test_search_status_route_policy.py` (21) plus `test_search_status_answer_path.py` and `test_search_status_answer_components.py` (15 combined): **36 distinct cases**. Final union is **62**, not repeated-case totals. ROOT verifies collection counts and actual outputs; mismatches are not silently accepted. Final independent source/evidence review and guard comparison precede acceptance.

No Python implementation is released by this plan. Existing empty-three/probes remain frozen; unexpected native outcomes require ROOT review, never production authority invention.

