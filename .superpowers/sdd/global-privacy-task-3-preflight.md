# Global privacy Task 3 — root source preflight

2026-09-21. Preparation only; Task3 implementation remains gated on Task1 review.
Read the task brief and selected formal spec for binding requirements.

## Confirmed source seams

- Existing budget/reconciler.py has one six-column selected-row dispatch inside
  _reconcile_batch: id,attempt_id,state,outcome,gateway_ordering_version,transport_phase.
  The new all-open SELECT additionally needs request_id for mapping validation;
  adapt validated rows into that same six-column dispatch rather than silently
  changing tuple order for expiry/restart.
- _release_unsent_locked returns None and creates no cost ledger; it verifies
  not_claimed/no-call or exact claim_begun/started/no-usage again, updates calls if
  present, and transitions reservation to released/finished.
- _settle_locked returns BudgetSettlement and preserves authenticated pricing,
  usage, conservative charge and uniqueness. Existing dispatch converts only
  BudgetEvidenceQuarantined and OverflowError into ReconciliationEvidenceQuarantined.
  Ordinary transport-shape PermissionError remains its existing category.
- Existing _reconcile_batch catches ReconciliationEvidenceQuarantined OUTSIDE the
  factory async context; rollback/exit happens before Guard._freeze_evidence_quarantine.
  Preserve this sequencing in both paths. Freeze looks up the actual reservation
  month by reservation_id/attempt_id.
- Legacy privacy adapter constructor takes BudgetTurnReconciler and its claim
  method keeps turn-only semantics. Optional new pair must not accidentally
  permit a global call through that legacy helper.
- The new reconciliation_boundary module imports ExpiredBudgetReconciler at
  runtime. Avoid a reverse top-level import when adding proof types: postponed
  annotations/TYPE_CHECKING and a method-local exact-type import preserve the
  acyclic runtime import path.

## Real fixture composition

tests/fixtures/provider_egress.py:
- _create_production_context at949 performs real BudgetGuard.reserve with actual
  pricing/evidence, records redaction receipt and returns context/reservation/Guard.
- ProductionProviderGatewayCase at1135 provides begin_claim, mark_sent,
  mark_network_invocation_starting, invoke/finish, ledger/row/marker inspection.
- production_provider_gateway_case at1873 uses async_uow_factory and returns that
  case. Its Guard is standalone and repository is _RecordingProviderCallRepository
  subclass. Its gateway authorizer is BoundAuthorizerFake.
- Therefore this fixture graph is NOT an acceptable exact boundary graph.
  Reuse its authenticated row/evidence setup as historical database state, then
  build the native Core graph over the SAME factory/evidence/catalog/clock using
  make_native_case. Do not replace Core Guard/repository/gateway with those fixture
  objects or weaken exact boundary checks to make tests pass.
- Match validated provider-default budget values to any intended hard/soft-limit
  test setup. CoreContainer reads those values when creating its actual Guard.
  Do not claim a fixture's different Guard configuration tests Core hard-cap behavior.

## Causal test notes

- Use actual UnitOfWork.commit thread gates and forwarding callbacks, not an
  alternate factory wrapper that changes exact composition identity.
- Keep native proof fresh for every SQL case; issue a fresh scope for a retry,
  with same durable job/effect keys when testing receipt replay.
- Whole database includes historical rows from other turns/households; that is
  not evidence of independently authenticated household provenance.
- Distinguish malformed stored UUID text from malformed mapping payload; preserve
  canonical UUID checks and rollback with no receipt. Mapping quarantine must
  use the selected row's actual valid reservation/attempt identity and actual month.
  Escalate any concrete ambiguity instead of inventing an alternate accounting owner.
- No new tests run during this preflight, no source changes, no acceptance claim.
