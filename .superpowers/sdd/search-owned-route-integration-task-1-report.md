# Owned current-route cleanup integration — implementation evidence

Status: DONE_WITH_CONCERNS. Implementation and scoped verification are complete; all source/runtime ownership is returned to root. The fifteen baseline Gate B/D regression failures and independent root acceptance remain open. No full Phase 1 acceptance or Gate B completion is claimed.

## Starting state

All 15 existing scoped source/test paths were preserved using apply_patch before edits in `search-owned-route-integration-before/`, with exact SHA256 in its manifest. The initial three new modules and subsequently adopted candidate-gap and preservation modules are recorded absent. No Git write, external access, installation, schema change, provider, Reachy, VPN, or installed database action occurred.

## RED evidence

Exact initial focused command from the brief:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_owned_route_entry_faults.py tests/integration/search/test_search_owned_route_capture_authority.py tests/integration/search/test_search_owned_route_delivery.py tests/integration/search/test_search_owned_route_empty_released.py --tb=short -m 'not live_cloud and not reachy_hardware'
```

Session 3538, terminal chunk abf1dc, exit 1: 66 failed, 4 passed, 1 warning in 43.80s. 59 failures were missing-owned-method assertions; the seven old-unowned-guard executions comprised four expected missing PermissionError failures and three test-construction errors corrected below. Full terminal output is saved in `search-owned-route-red-terminal.jsonl`.

The mixed-set second-route assertion helper assumed one global current/index row. A local copy preserves every original assertion but scopes those two SQL reads to the produced household and route; no shared out-of-scope helper was modified. The two negative corruption fixtures returned SQL CursorResult across run_sync; they now return its exact rowcount primitive. The exact three-case rerun (session 91097, terminal chunk 70ee46, exit 1) produced 3 expected DID NOT RAISE failures in 2.94s, with the inherited warning.

Constructor-negative command:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_operation_handoff.py::test_constructor_requires_both_route_lifecycle_methods --tb=short -m 'not live_cloud and not reachy_hardware'
```

Session 47374, terminal chunk 46395a, exit 1: 2 failed, 2 passed, 1 warning in 1.75s. The two missing/noncallable owned-method cases fail for absent constructor rejection; existing close_turn validation passes. During RED only, the valid counterpart used the existing callable close_turn as a placeholder because positive fixture migration was deliberately deferred. The final test uses the actual close_owned_turn method.

Root's candidate-gap supplement was installed before production, including absent-before manifest entry. Command `.venv/bin/pytest -q tests/integration/search/test_search_owned_route_candidate_gap.py --tb=short -m 'not live_cloud and not reachy_hardware'`: session 76000, terminal chunk 00968d, exit 1, 2 missing-owned-method failures, 1 warning in 1.72s.

Root's four preservation tests arrived after production began. They were installed exactly then; no preimplementation RED is claimed for those four.

## Integration and first diagnostic

Applied coordinated bridge, handoff, repository, owned shell, mandatory workflow ports, strict fixture migrations, five live-owned observers, closed facet inventory, and independent six-field marker branches while preserving the receipt reader's four-field branch. Used Ruff's mechanical import fixes and formatter; no assertions were removed or weakened.

First focused postimplementation command is identical to the initial focused command, live session 72939. It reached 62 reported executions before a diagnosed fixture teardown deadlock; it is not a completed suite and no final count/duration is claimed yet.

Narrow persistence diagnostic session 48082, terminal chunk 56fa6d, exit 1: 1 failed, 1 warning in 1.55s. A read-only pytest exception observer then printed the real cleanup exception (session 59405, terminal chunk 54e661, exit 1, 1 failed, 1 warning in 1.32s). Root cause: `_route_removal_capture` unconditionally called the existing success-only `_receipt`, which requires settled+succeeded accounting before checking receipt absence. Thus actual unsent/sent capture rejected with `SearchStatusSourceUnavailable(accounting_unavailable)`.

Root explicitly adopted the correction: conditional receipt verification only when current.receipt_id exists; keep `_prove`'s existence/binding check and `_route_receipt_proof`'s exact absence check unchanged. The success-only verifier is not modified.

The initial failure exposed a deterministic fault-test teardown deadlock at execution 62, native_exit variant: `fail_exit` asserts committed before delegating the real exit, and patched `recover` also asserts committed before native close. An earlier capture rejection therefore leaves the real rollback original and lock unreleased. The database fixture's factory.aclose waits indefinitely on that exact lock. This is a source-supported deadlock diagnosis, not an inference from silence. Root was asked for an explicit instruction to terminate only this trapped process and narrow test fault injection to committed originals; no stop/restart was performed without that instruction.

Initial mypy session 41257, terminal chunk 5cd265, exit 1: five narrowing errors in two of five checked sources (candidate exact-string branch, optional sequence/cursor and raw snapshots). The inherited unused-section note for LocalAuthentication was observed. No new protocol mismatch was reported.

All intermediate handles and exact diagnostic outputs are saved in `search-owned-route-intermediate-terminal.jsonl`. Every pytest invocation to date reports the inherited LangChainPendingDeprecationWarning; it is not suppressed.

## Corrections, completed focused proof, and source freeze

Root authorized termination only of the source-proven deadlocked pytest original. Session-handle ETX did not terminate it. Read-only exact argv matching identified PID 44171 and lsof verified this worktree cwd; only that PID received SIGTERM. Original session 72939 was then polled terminal: chunk 8efb58, exit 143. This remains an incomplete failed run, not a passing proof.

After that terminal result, applied the approved conditional receipt call-site fix. Fault intercepts now delegate earlier rollback unchanged and inject only on the intended genuinely committed original; reached-fault assertions remain mandatory. There is no outer-test native rescue or success waiver.

Subsequent seven-module run session 29592 (terminal cf782a, exit 1): 64 passed, 12 failed, 1 warning in 53.66s. Seven trigger cleanup callbacks returned CursorResult; corrected to execute then return None. A foreign synchronous UnitOfWork retains its closed Connection, so its assertion now verifies both closed UnitOfWork and closed Connection, retaining actual rollback assertion. The four preservation tests exposed registration timing in the test harness.

Next seven-module run session 60224 (terminal 713bc9, exit 1): 72 passed, 4 failed, 1 warning in 59.70s. Moving the test signal registration earlier collided with the container's genuinely registered worker. Final preservation observer wraps and delegates the actual registered revocation worker's offer_nowait, after fixture entry and before decision. It records real signals without replacing registration or inventing terminal state. Narrow preservation session 5689 (terminal c015fb, exit 0): 4 passed, 1 warning in 11.49s.

Mypy corrections add post-validation non-null assertions and widen the preservation candidate's local inspection variable to object before its exact type/string check. No runtime validation, receipt verifier, accounting proof, or candidate equality was weakened.

Final focused command:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_owned_route_entry_faults.py tests/integration/search/test_search_owned_route_capture_authority.py tests/integration/search/test_search_owned_route_delivery.py tests/integration/search/test_search_owned_route_empty_released.py tests/integration/search/test_search_owned_route_candidate_gap.py tests/integration/search/test_search_owned_route_preservation.py --tb=short -m 'not live_cloud and not reachy_hardware'
```

Session 57261, terminal chunk 48d461, exit 0: **76 passed, 1 warning in 65.41s**. This includes both supplemental candidate-gap cases and all four preservation cases. The latter were added after production began and have no preimplementation RED claim.

Final statics: Ruff check exit 0 for five production files (eac8aa) and fifteen test/fixture files (d4d0c9); Ruff format --check exit 0 for the same sets (fee0af, 84cc5b). Mypy with MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src and --follow-imports=silent, the five scoped production paths, session 35662 terminal d242ee exit 0: Success: no issues found in 5 source files. The inherited unused-section LocalAuthentication note remains. Exact complete static commands and terminal tool outputs are in search-owned-route-final-focused-terminal.jsonl.

Source checkpoint is frozen for independent review before the long regression run. Full before-relative diff is search-owned-route-integration-task-1.diff; SHA256 for all twenty scoped final files is search-owned-route-integration-final.sha256. The before manifest records fifteen real before-images plus five absent new files. Checkpoint generator completed b10fcf exit 0. No runtime handles remain live at this checkpoint. Overall specification acceptance and long regression completion are not yet claimed.

## Completed native and consumer regression

Exact command:

```sh
.venv/bin/pytest -q tests/integration/storage/test_transaction_outcomes.py tests/integration/storage/test_async_transactions.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/search/test_search_status_route_shell.py tests/integration/search/test_search_unsent_budget_proof.py tests/integration/search/test_search_status_workflow_shell.py tests/integration/search/test_search_status_mutations.py tests/integration/search/test_controlled_search_workflow_composition.py tests/integration/search/test_search_operation_handoff.py tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_graph.py tests/integration/search/test_search_status_answer_path.py tests/integration/api/test_guest_bootstrap.py --tb=short -m 'not live_cloud and not reachy_hardware'
```

Launch d71498 / session 86108 / terminal a9cbd9, exit 1: **559 passed, 15 failed, 1 warning in 201.39s**. All 574 executions reached terminal; there was no skip, xfail, exclusion beyond the authorized marker expression, test retry, timeout substitution, or assertion-to-success conversion. Full command, every poll, complete failure traces, warning and terminal summary are preserved in search-owned-route-regression-terminal.jsonl.

All fifteen exact failed node names are present in the preceding final 600-case baseline (search-status-answer-path-implementation-report.md, final changed-wave section, terminal d941de: 570 passed/30 failed). Source/report comparison a6fad3 exited 0: fifteen failures, zero absent from that baseline. The first read-only comparison used Ruby's unavailable filter_map and exited 1 (30dcbe); its map/compact compatibility correction changed no source or test and produced the successful comparison.

Current failure classification:
- Six pending-recovery failures: composition first-pass exact commitment; close fencing; pending-body/rejected admission; failure handoff/external close; concurrent wide close; actual two-pass late citation cleanup[True]. The two relevant original _SearchOperationClosed primaries and additional cleanup PermissionError notes remain visible.
- Five operation_coverage_unproven failures: three producing-stage facade drain cases, same-binding duplicate decision[failure], actual two-pass late citation cleanup[False].
- Three cleanup_request_failed faults: repeated-cancel shared-owner default/custom/eager.
- One genuine original-status-owner-not-retired assertion: old-direct-close/admitted replacement.

These remain incomplete Gate B/D project work, not a green regression suite. No new failure family appeared. The requested native transaction, bridge, unsent-budget, route-shell, workflow-shell, mutation, status unit/graph/answer-path and guest-bootstrap cases outside those exact fifteen pass. This result does not assert that unselected history/consent/engine/privacy/installed gates pass.

## Exact final static commands

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/services/search/status_writes.py apps/core/src/tuntun_core/services/search/operation_handoff.py apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py apps/core/src/tuntun_core/services/search/route_authorization.py apps/core/src/tuntun_core/services/search/workflow.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/search/status_writes.py apps/core/src/tuntun_core/services/search/operation_handoff.py apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py apps/core/src/tuntun_core/services/search/route_authorization.py apps/core/src/tuntun_core/services/search/workflow.py
.venv/bin/ruff check tests/fixtures/search_status_owned.py tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_owned_route_entry_faults.py tests/integration/search/test_search_status_workflow_shell.py tests/integration/search/test_search_status_mutations.py tests/integration/search/test_controlled_search_workflow_composition.py tests/integration/search/test_search_operation_handoff.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/search/test_search_owned_route_capture_authority.py tests/integration/search/test_search_owned_route_delivery.py tests/integration/search/test_search_owned_route_empty_released.py tests/integration/search/test_search_owned_route_candidate_gap.py tests/integration/search/test_search_owned_route_preservation.py tests/unit/search/test_status_writes.py tests/integration/api/test_guest_bootstrap.py
.venv/bin/ruff format --check tests/fixtures/search_status_owned.py tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_owned_route_entry_faults.py tests/integration/search/test_search_status_workflow_shell.py tests/integration/search/test_search_status_mutations.py tests/integration/search/test_controlled_search_workflow_composition.py tests/integration/search/test_search_operation_handoff.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/search/test_search_owned_route_capture_authority.py tests/integration/search/test_search_owned_route_delivery.py tests/integration/search/test_search_owned_route_empty_released.py tests/integration/search/test_search_owned_route_candidate_gap.py tests/integration/search/test_search_owned_route_preservation.py tests/unit/search/test_status_writes.py tests/integration/api/test_guest_bootstrap.py
MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/services/search/status_writes.py apps/core/src/tuntun_core/services/search/operation_handoff.py apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py apps/core/src/tuntun_core/services/search/route_authorization.py apps/core/src/tuntun_core/services/search/workflow.py
```

All five commands reached exit 0 on the frozen source. Full command/result objects and final mypy terminal are retained in search-owned-route-final-focused-terminal.jsonl. The source remained unchanged throughout the full regression and independent-review window.

## Self-review, scope and handback

Reviewed before-relative production, constructor/fixture migrations and new test paths against the adopted code inputs, then reread the complete native shell, repository capture/reopen/removal, bridge token/original/claim/candidate/acknowledgment methods, pending finish barrier and whole-selected-set unowned guard. Confirmed:
- Mandatory owned lifecycle/repository ports, exact repository facet and minted owner/fence identity.
- One retained actual original before observations, outside-lock outcome/release validation, both exit and terminal release required, no replacement original, and bounded same-owner recovery.
- Separate closed primitive capture, complete target-set reopening and exact checked SQL predicates, transactional budget release/source deletion/status cursor/outbox.
- Empty rollback-only path; already-released unsent path; sent, settled, answered and rejected preservation without cursor/cause/terminal-cleanup synthesis.
- A missing candidate, unknown outcome or acknowledgment failure cannot yield cursor installation, owner release or cleanup success.
- Unowned turn/subject/privacy selections fail closed before indexed unsent deletion, with real rollback of earlier privacy work.
- Strict/unavailable doubles remain strict, native fault hooks are asserted reached, and constructor negatives remain present.

Before-image check 92fad7 exited 0: all fifteen preserved original hashes match the manifest. Post-regression final-source check bb0db7 exited 0: all twenty current source/test paths match the frozen final manifest. Final before-relative diff SHA256 is 632c931dd05881ca32fe053d1356138dc86c2e2b8537ee08339a49d2629e6821. Twenty-file final manifest SHA256 is 96020694feb360bf2a2af51127b789b85878edd60906df84992044b2064891ad. Both are unchanged from the independent-review freeze.

The TDD, systematic-debugging and verification-before-completion skills governed ordered RED/implementation/GREEN, cause-based fixture corrections and evidence-based claims. Subagent-driven-development was consumed as the adopted workflow; root owns independent source review. No Git writes, commit, installation, network/provider/Reachy/VPN, installed database, credentials, schema, consent design or Gate B/history expansion was performed.

**Handback: DONE_WITH_CONCERNS.** This coupled integration is implemented and the focused seventy-six cases and all scoped statics pass. The authorized regression completed with the fifteen existing failing Gate B/D nodes above; independent root task acceptance/fresh verification and the still-open full Phase 1 work are not claimed complete. No live runtime handles remain. All scoped source ownership and all Python/test/static runtime ownership are explicitly returned to root at this handback.

## Exact regression failure-node baseline mapping

Each current node below occurs verbatim in `search-status-answer-path-implementation-report.md` at the recorded line. Complete current failure traces are in `search-owned-route-regression-terminal.jsonl` (session 86108, terminal a9cbd9).

- `tests/integration/search/test_controlled_search_workflow_composition.py::test_first_pass_commitment_is_exact_before_web_mode_policy_decides` — prior baseline report line 684.
- `tests/integration/search/test_search_operation_handoff.py::test_actual_facade_body_blocks_drain_at_producing_stage[authority_provider]` — prior baseline report line 687.
- `tests/integration/search/test_search_operation_handoff.py::test_actual_facade_body_blocks_drain_at_producing_stage[mode_policy]` — prior baseline report line 688.
- `tests/integration/search/test_search_operation_handoff.py::test_actual_facade_body_blocks_drain_at_producing_stage[adapter_authorizer]` — prior baseline report line 689.
- `tests/integration/search/test_search_operation_handoff.py::test_close_fences_running_producer_and_joins_quiescence` — prior baseline report line 690.
- `tests/integration/search/test_search_operation_handoff.py::test_shared_owner_published_before_start_and_repeated_cancel[default]` — prior baseline report line 691.
- `tests/integration/search/test_search_operation_handoff.py::test_shared_owner_published_before_start_and_repeated_cancel[custom]` — prior baseline report line 692.
- `tests/integration/search/test_search_operation_handoff.py::test_shared_owner_published_before_start_and_repeated_cancel[eager]` — prior baseline report line 693.
- `tests/integration/search/test_search_operation_handoff.py::test_same_binding_terminal_duplicate_decision[failure]` — prior baseline report line 694.
- `tests/integration/search/test_search_operation_handoff.py::test_old_direct_close_cannot_mutate_admitted_replacement_and_storage_is_bounded` — prior baseline report line 695.
- `tests/integration/search/test_search_operation_handoff.py::test_pending_body_and_rejected_admission_does_not_consume_plan` — prior baseline report line 696.
- `tests/integration/search/test_search_operation_handoff.py::test_failure_hands_off_before_method_exit_and_external_close_coalesces` — prior baseline report line 697.
- `tests/integration/search/test_search_operation_handoff.py::test_concurrent_wide_close_added_during_citation_await_is_not_lost` — prior baseline report line 698.
- `tests/integration/search/test_search_operation_handoff.py::test_actual_two_pass_body_and_late_citation_cleanup[False]` — prior baseline report line 699.
- `tests/integration/search/test_search_operation_handoff.py::test_actual_two_pass_body_and_late_citation_cleanup[True]` — prior baseline report line 700.
