# Next privacy integration: source-grounded input, not an accepted design

2026-09-21. Read-only preparation while search handoff receives independent review.
No next production edits, enablement, new authority or commissioning are approved
by this note. Preserve the existing native authority, operation tracker and actual
cancellation owners. Complete current search acceptance first.

Main inspected these current boundaries:

- `workers/privacy_post_response_worker.py:_run_effects_once` calls transport
  `reconcile_open_once(job, idempotency_key=...)` and budget of the same name in
  one effect batch. `global_reconcile_once` requires a closed authority snapshot
  and calls `reconcile_all_open_once(authority_generation=..., idempotency_key=...)`.
- `services/budget/privacy_reconciliation.py:PrivacyBudgetReconciliationAdapter`
  exposes only `reconcile_privacy_budget(claim)`. It reconciles one activation turn
  when non-null and otherwise returns a receipt without an all-open scan. This is
  not a matching implementation of either actual worker budget method.
- `bootstrap/container.py:_build_privacy_post_response_runtime` accepts injected
  component, transport, budget and audit objects and passes them to the real
  worker. Concrete production integration remains to be established; existence
  of this composition method is not completed runtime evidence.
- `services/privacy/operation_lifetime.py:PrivacyOperationTracker` provides exact
  per-turn admission/seal/drain/retirement and native permit checks. Its current
  public surface has no closed-global observation/drain proof. Do not substitute
  a permanent process seal or empty scan for actual producer quiescence.
- `services/privacy/authority_store.py` defines closed observation and verified-owner
  reopening. This note has not established an authorized composed reopen caller.

Next investigation must trace the actual transport cancellation owner, all-open
budget repository semantics, worker retry/idempotency/lease behavior, and exact
native observation identity through real synthetic-native/UoW tests. Do not add
a second canceller/reconciler, fabricate successful receipts, relax deadlines,
or infer global safety from the now-covered per-turn provider/PTT/search paths.
