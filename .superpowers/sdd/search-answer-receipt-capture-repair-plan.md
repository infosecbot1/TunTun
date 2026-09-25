# Answer/receipt capture repair plan

> **For agentic workers:** Use superpowers:executing-plans only after ROOT's explicit source release. This source-only diagnosis authorizes no implementation, runtime or caller activation.

**Goal:** Restore genuine subject admission for the ordinary receipt tests without weakening their receipt, accounting or successful-close assertions.

**Architecture:** Opt the receipt caller into the already accepted `answer_fixture(subject_mode="captured")` through its answer-shell adapter. Keep its exact production-issued context and persistent original custody distinct from per-operation count observations. Do not rebuild the accepted workflow/answer capture wrappers.

**Tech stack:** Existing pytest/asyncio, SQLCipher originals, production subject source and native search handoff; no dependency or production change.

## Evidence and exact cause

ROOT's `search-receipts-downstream-baseline-terminal.json` records two terminal jobs: positive ordinary-close **2 failed** (2.12s), remaining functions **7 failed / 1 passed** (5.03s). All nine failures occur before test bodies at answer-shell `_case:71`, with `PermissionError("search_subject_binding_required")` and the secondary cleanup note. These results do not establish the eventual result of ordinary close after valid admission. The baseline manifest pins receipts to `733178ac1f90fe2bb1c4f9a07726fed33d6c973aa54c85c6582f11162adde180`.

Actual chain:

`test_search_receipts._owned_receipt_case:262` → `test_search_status_answer_shells._case:59` → `search_answer_path.answer_fixture:449` in its default **unprepared** mode → public `workflow.decide` → `_start_status` → `SqlSearchStatusRepository.start_in_uow:413`.

Unprepared mode manually admits the tracker but installs no subject source/preparation and exposes no captured context (`search_answer_path.py:463-480`). The answer shell then constructs `_provider_context()` afresh. The repository correctly rejects a start permit without its authenticated subject binding. Changing receipt signing or accepting value-equal contexts cannot repair this.

The chain does **not** invoke `test_search_status_workflow_shell._case`. That accepted helper is a lifecycle/custody reference, not a missing call to insert. The directly usable existing adapter is `answer_fixture(..., subject_mode="captured")`: it selects the existing encrypted adult, real identity/consent services and production source before preparing once; it exposes `f.provider_context is f.capture.context` and uses the real session admission resolver (`search_answer_path.py:482-513`). Its default unprepared behavior is explicitly qualified and must remain unchanged.

## Smallest coherent source scope

Modify only these two existing paths after release:

1. `tests/integration/search/test_search_status_answer_shells.py::_case` — add keyword-only `subject_mode="unprepared"`, forward it unchanged to `answer_fixture`, and select `f.provider_context` only for captured mode. Preserve all existing positional calls and six path stages. Add captured-only custody observation below; do not globally activate the module's closing/UNKNOWN fault matrix.
2. `tests/integration/search/test_search_receipts.py::_owned_receipt_case` — explicitly call `_case(..., subject_mode="captured")`. Preserve the original receipt signing configuration, store/orchestrator wiring, all eight fixture-consuming test functions (nine parameterized cases), and the independent writer-signature test.

The exact admission expression is:

```python
context = f.provider_context if subject_mode == "captured" else _provider_context()
plan = await f.workflow.decide(f.admission.turn_id, context)
```

For captured mode assert before decide that the context, source, manager, tracker, admission, subject and existing adult are the genuine accepted objects. Preserve `ControlledSearchPlannedBranch`, exact record/plan adoption and all subsequent adapter/first-pass/validation setup. Never call the synthetic `_Authority` for captured mode, replace a used source, copy the context, or reinstall a subject after start.

**Unchanged:** `tests/fixtures/search_answer_path.py`, `tests/fixtures/search_subject_capture.py`, workflow-shell helper, shared database owner, native production and the borrowed-capture qualification files. No new helper implementation is needed for subject production. If a required change overlaps these accepted boundaries, stop for a separate release rather than extend this scope.

## Captured-only original and lifecycle custody

- [ ] Preserve the list initially shared by `f.originals` and `f.capture.originals` as the persistent capture inventory. The current answer-shell `f.originals = []` at line139 intentionally resets local operation counts; do **not** redirect `capture.originals` to that replacement or lose earlier originals. Keep the persistent list and later count list separately named/retained.
- [ ] After the accepted captured wrapper yields, but **before decide or any caller setup await**, install an exact-database-factory allocation observer: call original `AsyncUnitOfWorkFactory.__call__` once, assert zero identity occurrences in the persistent operation inventory, append once before returning the same original. Keep it active through setup, caller body, native body release and capture finalization; use a surrounding lexical patch scope so fixture exit is covered. Accepted capture preparation retains its existing setup custody unchanged. No factory substitution inside the production source, duplicate appender, or count-list merge.
- [ ] A passive `AsyncUnitOfWork.__aenter__` witness must verify exactly one persistent occurrence for each observed caller original before native entry. The existing shell/preparation factories continue appending only to their local count inventories. Raw calls through policy/authority, adapter, receipt verification/load and the test's SQL/accounting reads must remain real and retained, even when they bypass those local factories. Each allocation is forwarded unchanged; observations must not claim mutation authority.
- [ ] Preserve the original same-task `aclose` of counted operation originals before outer answer-fixture exit. Capture/verify all remaining observed originals are terminal; setup/authority/caller inspection reads must not inflate the existing operation-count assertions. Do not catch an unexpected native close error as success. If adding same-task drainage for other retained originals, preserve the first primary, append actual errors to database custody, and continue only the safe original cleanup order—not resetting owner state.
- [ ] Observe the exact selected handoff `_request` return before any wait; retain its cleanup object and real owner task immediately in the database task list, once by identity. The existing workflow-shell observation at lines309-324 is the reference. Never fabricate a cleanup owner or late-poll an already removed task. Any setup/error path must keep the lexical observation scopes installed through actual cleanup.
- [ ] Unwind in native order: restore test-local faults; drain actual caller originals; let unchanged `_release_answer_body` publish the record to capture; observe any actual cleanup owner/result; then let unchanged capture release its producer/body and run its own real manager finish/context-session end. Preserve primary and secondary identities and sticky database errors. Do not manually call manager finish/cancel, tracker retire, record finish, or source release to manufacture a clean fixture exit.

The accepted answer wrapper intentionally supplies `_NoResources`, not proof of durable cleanup. Receipt-positive tests that install real lifecycle resources must retain that installation on the **existing graph**, exactly as today. A real cleanup result containing an error is not success merely because its task returned normally. Additional custody inspection must preserve that distinction.

## Dependencies and non-negotiable terminal boundary

`test_completed_receipt_survives_ordinary_turn_close` installs `SearchRouteTurnLifecycle` on the existing workflow/handoff, verifies authentic receipt/accounting, publishes genuine body quiescence, then requires public close success. Its `finally` checks retain receipt, route and byte-for-byte accounting evidence even if close fails. Keep both decision IDs, the post-close resume rejection, CLOSED/lease-none assertions, and retired cursor assertion unchanged.

Production handoff cleanup finalization can raise `search_status_pending_recovery` if `finish` returns no completion (`operation_handoff.py:827-841`); tracker fault and manager refusal can then persist. A committed receipt, finished Python task, emptied registry or released body is not a terminal completion proof. Valid subject capture may expose that later Gate B/D boundary; this baseline did not reach it. If it does, preserve the failure and exact finally assertions, retain roots, and stop for separately approved terminal-source semantics. Do not convert these two positive tests into denial tests, xfail them, move their success requirement into an expected-failure child, synthesize completion/receipt, clear a slot/fault, or weaken accepted capture/database teardown.

Normal receipt cases must likewise be reported as unqualified if their native finalization fails after their original body assertions pass. A subject-admission repair is not whole-module GREEN and is independent of borrowed Task 1's record-free qualification; it requires no borrowed-session source change or five-native-caller activation.

## Exact regression inventory and staged ROOT gates

- [ ] ROOT saves fresh two-file beforeimages and reuses the authentic nine-failure baseline. First run `test_receipt_reopens_real_settlement_and_persists_only_commitments` independently after the minimal opt-in/custody change. Require actual native start sidecar plus public decide success and every existing receipt/accounting/privacy-body assertion; record any later failure separately rather than treating changed failure location as GREEN.
- [ ] Run every function in `tests/integration/search/test_search_receipts.py` independently (outer process bound at most180s): `test_receipt_reopens_real_settlement_and_persists_only_commitments`, `test_receipt_retry_is_idempotent_but_changed_result_conflicts`, `test_completed_receipt_survives_ordinary_turn_close` (both decisions), `test_receipt_rejects_forged_unknown_and_unsettled_routes`, `test_receipt_rejects_expired_transient_excerpts`, `test_receipt_enforces_decision_source_and_usage_evidence_bindings`, `test_receipt_rejects_matching_forged_terminal_usage_evidence`, `test_receipt_records_zero_source_limitation_without_private_bodies`, `test_receipt_writer_has_no_caller_supplied_settlement_or_cost_seam`. Preserve full SQL/snapshot/native-outcome/authenticated-source/count/retry/no-reentry assertions.
- [ ] Regress the accepted default/captured contracts in `tests/integration/search/test_search_answer_capture_fixture.py` and existing fault parent `tests/integration/search/test_search_answer_capture_fixture_faults.py`; the workflow-shell and existing-subject capture qualification remain reference regressions, not edit targets. Preserve both implicit and explicit unprepared-mode tests and constructor-only/read-only `answer_fixture` consumers.
- [ ] Direct shared answer-shell callers are its own fifteen test functions (all existing path/boundary/fault parameters), receipt `_owned_receipt_case`, and `tests/integration/search/test_two_pass_search.py::_owned_case`. The latter must remain unprepared in this bounded receipt release; its eleven functions, including the existing next-turn retirement prerequisite, are a later migration frontier. Do not turn this optional parameter into global activation of all callers. Default-path regressions may retain baseline binding failures; record them honestly.
- [ ] `test_search_status_answer_path.py` and `test_search_status_answer_components.py` call `answer_fixture` directly, not answer-shell `_case`. Leave their constructor/read-only cases and explicit unprepared defaults intact. Their real workflow-start callers need a separately inventoried capture/containment release; do not infer coverage from this receipt repair.
- [ ] ROOT freezes the two-file delta, verifies untouched accepted helper hashes, runs approved static checks and independent source review. Report exact passing/failing selectors and any remaining Gate B/D blocker. No commit, install, network, production policy decision or wider activation follows implicitly.

## Source anchors

```text
tests/integration/search/test_search_status_answer_shells.py c48dc071e96829b5f83dc705360e0ee7d30ba2bc0b1ff65b4505f05404a4ca44
tests/integration/search/test_search_receipts.py 733178ac1f90fe2bb1c4f9a07726fed33d6c973aa54c85c6582f11162adde180
tests/integration/search/test_search_status_workflow_shell.py 0a8f83982df791baf6141138e93f182f0093b1cd0b744cce6b79e47a05a05fc8
tests/fixtures/search_answer_path.py 28668eec4c7585288097fa3fdb8a1a90edc0f868bac956f04d9848c715b6b754
tests/integration/search/test_two_pass_search.py e183330691bcea50027216fded292ef79dc1b6a91ce6b21d8b924099f5760abb
```

Only this report was written. Debugging/plan skills were used to separate the proven admission cause from the still-unreached cleanup boundary; no runtime or repair was performed.
