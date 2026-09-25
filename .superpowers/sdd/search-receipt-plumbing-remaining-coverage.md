# Remaining receipt-plumbing compatibility coverage

Source-only inventory, 2026-09-24. No runtime, collection/import, lint, formatting, Git, or source changes were performed. This report does not authorize implementation or change any positive-cleanup oracle.

## Boundary and current evidence

The five changed files expose these optional-factory helpers: `search_status_owned.py` (`_setting`, `_commit_status`, `start_deciding`), budget writes (`_ready`), route writes (`_reserved_route`, `_adapter`), validation transitions (`_route`, `_advance_accounting`, `_validation_sources`), and receipt signing (`_validated`, `_assert_bound`). Omitted/explicit-None factory selection must retain the prior database factory and operation counts. `_owner`, `_cursor`, `_attempt`, `_stores`, database fixtures, and the other modules' same-named `_assert_bound` helpers are not changed APIs.

The frozen source reference is `search-receipt-current-checkpoint-source.sha256`. ROOT reports the eight receipt callers accepted and the full bridge/signing selection **78 passed** (`b8cf2f`, session67602). At this task's dispatch, the refreshed prior-nine **197-case** selection and shell-four **123-case** selection were still running; this inventory does not assume their outcomes.

Those selected fifteen modules are budget writes, route writes, start replay, shared closing faults, route closing faults, capture-series fixture, capture-series ordering, start UNKNOWN faults, capture-series fixture faults, budget shell, route shell, validation transitions, shared shell faults, bridge transactions, and receipt signing. Probe-module calls reached by those parents are already in this boundary.

## Additional direct consumers: fifteen modules

Paths below are relative to the worktree. Line numbers identify actual helper invocations, including module-local fixture/builders, rather than imports alone. Each row is an additional compatibility obligation, not a newly established failure.

| Module | Changed helper call sites | Qualification distinction |
| --- | --- | --- |
| `tests/unit/budget/test_boundaries.py` | `start_deciding`:347,409 | Two exact affected tests named below were historically green; not refreshed. |
| `tests/integration/search/test_search_budget.py` | `_setting`:38; `start_deciding`:41 | Exact call-count test historically green; not refreshed. |
| `tests/integration/search/test_search_durable_subject_routes.py` | `_reserved_route`:31; `_adapter`:42 | Entire three-case module historically green; not refreshed. |
| `tests/integration/search/test_search_durable_subject_projections.py` | `start_deciding`:140 | Entire twelve-case module historically green; not refreshed. Other tests also consume `_real_route` transitively. |
| `tests/integration/search/test_search_status_route_policy.py` | `_ready`:97; `_adapter`:98 | Shared `_case` reaches normal, cancellation, unknown/incomplete and close-owner branches; no current result inferred. |
| `tests/integration/search/test_search_route_persistence.py` | `_reserved_route`:1032,1095; `_adapter`:1035,1097 | Direct mismatch test and `_real_route` builder; includes omitted successful lifecycle cleanup lanes. |
| `tests/integration/search/test_search_owned_route_entry_faults.py` | `_reserved_route`:678; `_adapter`:680 | Mixed-selection test historically green; full module not established by that selection. |
| `tests/integration/search/test_search_owned_route_empty_released.py` | `start_deciding`:42 | `[deciding]` is the direct default call; successful empty/already-released cleanup assertions remain required. |
| `tests/integration/search/test_search_accounting_verification.py` | `_ready`:151; `_adapter`:222; `_validation_sources`:389; signing `_assert_bound`:399 | Real-success reopening test historically green, not the entire module. |
| `tests/integration/search/test_search_status_receipt_codec.py` | `_validated`:62 | `_baseline` uses genuine setup even for codec-oriented tests; do not omit it as purely isolated codec coverage. |
| `tests/integration/search/test_search_status_receipt_integrity.py` | `_validated`:205; signing `_assert_bound`:215 | Full decision-by-fault matrix remains unqualified by the selected fifteen. |
| `tests/integration/search/test_search_status_receipt_financial_drift.py` | `_validated`:313; signing `_assert_bound`:332 | Preserve every decision/field/stage combination, including committed delivery loss. |
| `tests/integration/search/test_search_status_receipt_shells.py` | `_validated`:42,61,75,132,172,271 | Includes real finish dispositions, misuse, draft-component and preexisting-receipt cases. |
| `tests/integration/search/test_search_receipts.py` | signing `_assert_bound`:336,405,482,760; `_advance_accounting`:570 | Reopening/retry/forgery/limitation and successful ordinary-turn-close lanes remain distinct. |
| `tests/integration/data_lifecycle/test_profile_search_integrity.py` | `_route`:94; `_advance_accounting`:136; `_validation_sources`:137; signing `_assert_bound`:167 | Real settled-graph/source integrity coverage; not permission to activate held profile-deletion work. |

Historical evidence is `search-capture-integration-root-report.md`: its 464-pass checkpoint included 22 representative shared cases plus full projections12/routes3. `search-shared-capture-implementation-report.md` supplies the eight representative selectors. Among this table, only the following representative nodes were included: the two boundary nodes below, search-budget call count, accounting real-success reopening, and owned-route mixed selection. Historical success is useful prioritization evidence, not post-plumbing acceptance; whole-module claims for accounting, entry faults, or boundaries would overstate it.

## Finite ROOT-owned selections

Use independent process-group-bounded jobs with an outer deadline **no greater than 180 seconds** per job, ROOT's existing scratch/free-space checks and no-bytecode/no-cache policy. This is a ceiling, not a predicted completion time. Record terminal status and exact collected/deselected coverage; a timeout is incomplete qualification, not a passing or failing behavioral verdict.

1. Low-cost default-argument refresh: run each following node independently (all native parameters), followed by each of the two complete durable-subject modules independently:
   - `tests/unit/budget/test_boundaries.py::test_web_search_budget_requires_exact_current_provider_review_purpose`
   - `tests/unit/budget/test_boundaries.py::test_web_search_budget_uses_real_provider_review_price_and_inserts_reservation`
   - `tests/integration/search/test_search_budget.py::test_search_call_count_is_server_issued_and_exactly_one`
   - `tests/integration/search/test_search_accounting_verification.py::test_real_success_reopens_in_caller_uow_without_writes`
   - `tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_mixed_selected_set_rejects_before_first_financial_mutation`
2. Remaining direct modules: independent jobs for route policy, route persistence, owned-route empty/released, receipt codec, integrity, financial drift, receipt shells, receipts, and profile-search integrity. For the larger codec/accounting/integrity matrices, partition up front by existing top-level test function, and by existing parameter IDs if needed; preserve the complete parameter inventory. Complete accounting and entry-fault functions not selected in step1 also need their own jobs. No broad aggregate is needed to establish this finite direct-consumer surface.
3. Isolate positive cleanup selections from other functions for clear diagnosis, without dropping them from the ledger: route persistence's `test_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity` and `test_turn_lifecycle_reconciles_real_in_flight_route_without_unsent_release`; empty/released's `test_owned_empty_route_is_read_only_and_fully_released` and `test_owned_already_released_unsent_route_removes_only_owned_sources`; receipts' `test_completed_receipt_survives_ordinary_turn_close`. Retain all their parameters and successful-cleanup assertions. Route-policy unknown/incomplete/closed-owner branches likewise deserve separate bounded runs, not an assumption of either success or failure.

Step1 is a useful compatibility smoke, not acceptance of all fifteen extra modules. Selecting only a normal receipt case does not qualify receipt retry, sealed-baseline drift, loss/cancellation, authentication, or finalization behavior.

## Separate standing positive-cleanup debt

`search-borrowed-session-capture-inventory.md` records five baseline failures requiring actual borrowed-manager/terminal-source work, not optional-factory plumbing:

- `tests/integration/search/test_search_operation_budget_drain.py::test_actual_wrapper_joins_search_reserve_worker_before_reconciliation`
- `tests/integration/search/test_search_operation_budget_drain.py::test_unregistered_search_drain_covers_late_reserve_commit`
- `tests/integration/search/test_search_operation_budget_drain.py::test_unregistered_search_drain_covers_queued_reserve_before_claim`
- `tests/integration/privacy/test_global_reconciliation_runtime.py::test_controlled_search_pending_handoff_is_covered_before_budget_scan`
- `tests/integration/privacy/test_transport_reconciliation.py::test_adapter_cancellation_closes_real_controlled_search_owner`

These are **not direct consumers of the changed helper APIs**; unchanged database imports do not add them to the fifteen-module count. Their standing debt is report-backed, not a new execution here. Each belongs in its own bounded positive gate when the separately approved borrowed-capture work is ready. Do not turn successful cleanup into expected denial, manufacture a receipt, reset custody flags, or substitute a second manager. Omitted positive lanes in the preceding section are not thereby declared to share these known failures.

Answer/workflow/API modules importing only unchanged database or helper symbols, and further `_real_route` consumers such as unsent-budget proof, owned-route capture authority/delivery/candidate-gap/preservation, remain broader transitive integration obligations. They are not new direct optional-argument consumers and are not silently claimed covered. This inventory establishes scope and proposed selections only; no additional source defect or runtime failure is asserted.
