# Revocation accounting — authentic transaction repair

2026-09-23. Root releases this required accounting prerequisite after accepting
ordinary cleanup (acceptance4ef74a82). This is a new bounded implementation task,
not the full profile cleanup/backup or Search Status implementation.

## Read first and confirmed defect

Read `search-revocation-accounting-red.md` completely and the accounting portions
of Task 2 in `search-settled-cleanup-production-blueprint.md` (current45b0257b;
only its ordinary Task 1 checkboxes are complete). Root independently ran the
real-chain frozen test at `tests/integration/search/test_search_revocation_accounting.py`:
session32625→a05c8b, 2 genuine failures at empty cost ledger, no setup failures.
Both marked_sent and network_invocation_starting calls become ambiguous/finished
and reservations become settled/finished without the ledger. The ordinary author
first observed the same RED9ba3ba. No need to rediscover it or rewrite its assertions.

`identity_repositories._settle_budget_reservation` performs only the reservation
UPDATE, and the revocation summary claims atomic settlement. Existing reconciler
and guard skip terminal reservations, so there is no later bookkeeping owner.
Fix that actual shared production path, not just the new test or future profile
coordinator. Preserve existing exact proven-unsent cancellation/release behavior.

## Implementation obligations

1. Expose `BudgetGuard.settle_in_transaction(tx, request, now)` as the no-commit
   entry to the SINGLE existing authenticated settlement implementation. Normal
   guard settlement and the existing reconciler use it too. Retain real pricing/
   usage verification, transport rules, charge/totals/cap calculation, exact
   reservation CAS, unique ledger insert, and freeze facts. No nested UoW, second
   pricing engine or weaker SQL settlement is permitted.
2. Replace the shared subject-provider finalizer's network-started shortcut with
   that same-UoW guard call while call and reservation are still started/sent.
   The real guard closes the ambiguous call and books the full conservative cost.
   Verify actual canonical route ownership and call/request/attempt/reservation
   binding before invoking it. Never delete a route in this accounting task.
3. Both SqlProviderCallsRevocationPort and its bound-UoW repository facade must
   use the shared finalizer and actual settlement dependency. Eliminate the
   production weak SQL fallback and any summary claiming atomic settlement
   without the exact ledger. Legacy fallback adapters, if still required by
   existing callers, must delegate to the authentic writer or fail closed; they
   must not retain their old terminal-only UPDATE.
4. Terminal replay is read-only, exact and idempotent. For attributable retained
   terminal sources require real matching call/reservation/unique ledger and
   authentic committed pricing/usage/conservative proof, rather than just settled
   columns. Missing, contradictory or duplicated accounting is an error, not
   zero or authorization to backfill historical state. Preserve successful
   settlement's strict usage proof. Do not recompute historical cap flags using
   today's totals. Share an appropriately narrow verifier with the guard/source
   domain; do not copy weaker matching logic into each adapter.
5. Preserve evidence quarantine behavior. Roll back the original revocation UoW
   before recording any required guard freeze in a separate owned transaction;
   bound facades cannot open a nested UoW or borrow another task's transaction.
   Surface exact request/reason to the real outer transaction owner as needed.
   Unknown commit outcome is not rollback. Failed finalization leaves effect
   completion unclaimed and accounting/source rows unchanged.
6. Compose ONE actual BudgetGuard for the production SQLCipher factory/clock/
   evidence/catalog/configured limits. Build it before the identity workers and
   pass the same instance to CoreContainer and every subject/search revocation
   consumer/facade. Factory facade registration must finish before first UoW
   entry; preserve AsyncUnitOfWorkFactory's existing registration/ownership
   safeguards. Do not introduce a mutable late-binding service locator, second
   guard, or allow-all/default SQL settlement path to dodge constructor wiring.
   Standalone component/test callers must explicitly provide their required
   dependencies; missing production accounting authority must fail before work.
   Profile-destroyer injection will be added with its actual coordinator in the
   next stage, not as an unused placeholder here.

These are existing-accounting correctness and minor internal DI changes, not a
new financial/retention/audit policy. Gate B and all outstanding major decisions
remain held. Do not refactor unrelated identity/action/search logic.

## Exact production ownership

May edit only:

- `apps/core/src/tuntun_core/services/budget/guard.py`
- `apps/core/src/tuntun_core/services/budget/reconciler.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py`
- `apps/core/src/tuntun_core/bootstrap/container.py`
- `apps/core/src/tuntun_core/services/identity/subject_revocation_handlers.py`

If a concrete required quarantine/composition seam needs another production
path, report its exact path and reason before editing it; root can resolve a
minor scope extension promptly. No migration, ordinary route helper, receipt
store, profile destruction, backup, audit policy, async UoW engine, or status
writer changes are included in this stage.

Test ownership:

- `tests/integration/search/test_search_revocation_accounting.py`: preserve its
  real-chain assertions; explicit new dependency wiring, formatting and stronger
  negative/replay/rollback cases are allowed after preserving the root baseline.
- `tests/integration/search/test_search_receipts.py` and
  `tests/integration/search/test_search_revocation.py`: constructor dependency
  updates only unless root approves a demonstrated needed regression addition;
  preserve the accepted ordinary behavior and assertions.
- `tests/integration/identity/test_subject_revocation_handlers.py`
- `tests/integration/identity/test_production_container_wiring.py`
- `tests/unit/budget/test_settlement.py`
- `tests/integration/budget/test_expiry_reconciliation.py`
- `tests/identity_support.py` only for genuinely shared explicit synthetic
  accounting setup, not weakening production checks.

Discover other direct constructor callers read-only. Return a compact exact
additional test-path list if required, rather than editing all tests or hiding
dependencies in optional production defaults.

### Root scope clarification — 2026-09-23

The source inventory confirms the shared factory helper cannot create a real
BudgetGuard from only engine/clock/identity keys. An immutable split between
base identity facades and explicit revocation-accounting facades is authorized.
The full production installer and identity container still require the actual
guard; they must finish installing both maps before first UoW entry. Production
creates bare factory, one configured guard, both facade maps, then identity and
Core sharing that exact guard. Base factory-only repository users may remain
non-accounting only with explicit API/documented scope; they must not be
represented as fully composed revocation runtimes. No optional late-use
unavailable-authority placeholder is permitted.

Authorize a shared synthetic composition helper in tests/identity_support.py
returning the real factory and authentic guard, and dependency-only caller
updates in the following additional test/support files as actually required.
Preserve dirty before copies and assertions. No production-policy defaults or
fake successful settlement may be introduced:

- tests/integration/actions/test_action_repository.py
- tests/integration/actions/test_external_execution.py
- tests/integration/data_lifecycle/test_export_delete.py
- tests/integration/faults/state_boundary_support.py
- tests/integration/identity/test_enrollment_sql.py
- tests/integration/identity/test_local_authentication.py
- tests/integration/identity/test_local_guest_disclosure_presentation.py
- tests/integration/identity/test_profile_consent_migration.py
- tests/integration/memory/test_child_memory_proposal_authority.py
- tests/integration/storage/test_child_trial_consent.py
- tests/integration/storage/test_enrolled_face_templates.py
- tests/integration/storage/test_family_consent_release_runtime.py
- tests/integration/storage/test_owner_approval_evidence_producers.py
- tests/integration/storage/test_owner_backup_views.py
- tests/integration/storage/test_owner_consent_views.py
- tests/integration/storage/test_owner_memory_mutations.py
- tests/integration/storage/test_owner_metadata_views.py
- tests/integration/storage/test_owner_profile_mutations.py
- tests/integration/storage/test_owner_profile_results.py
- tests/integration/storage/test_owner_provider_budget_views.py
- tests/integration/storage/test_owner_reachy_access_views.py
- tests/integration/storage/test_owner_read_runtime.py
- tests/integration/storage/test_owner_recovery_runtime.py
- tests/integration/storage/test_owner_search_views.py
- tests/integration/storage/test_production_owner_passkeys.py
- tests/integration/storage/test_profile_persona_version_coherence.py
- tests/integration/test_installed_guest_context_lifecycle.py
- tests/integration/test_owner_provider_budget_http.py
- tests/security/test_local_presence.py
- tests/security/test_persisted_suppression_receipts.py
- tests/security/test_recovery.py

Root approved the concrete services-only composition for
scripts/release_ceremony_composition.py and scripts/security_gate.py. Current
source has no authoritative catalog/limit input for constructing a guard. Add a
frozen Task1IdentityServicesContainer and
build_task1_identity_services_container with actual existing identity services,
transactional subject handlers/cascade, search outbox/effects, and capability
stage, extracted/reused from the existing pre-worker composition. This shape
does not construct provider postcommit handlers/processors/workers or claim
their readiness. The full identity builder uses that same real services
composition and then adds its guard-backed workers with required exact guard
and facade binding. Scripts consume the services-only builder and retain their
actual authentication/policy/consent/enrollment dependencies. Preserve accepted
async ownership and partial-runtime cleanup. Do not invent catalog/limit
configuration, fake workers, default success, or weaker release checks. Add
focused proof for both services-only and full construction.

The stable tests.identity_support helper is now
build_test_task1_accounting_factory(engine, clock, keys), returning the actual
(factory, guard) before first UoW. Root transferred the 24 mechanical full-
identity caller paths listed in accounting-caller-slice-a-brief.md and
accounting-caller-slice-b-brief.md to two disjoint SOURCE-ONLY workers. This
implementation owner must not edit them until their frozen handoffs. Root's
source inventory confirmed that six special base-factory-only paths need no
dependency rewrite: test_local_presence, test_owner_search_views,
test_owner_provider_budget_views, test_owner_backup_views,
test_owner_reachy_access_views, and test_installed_guest_context_lifecycle.
The primary author retains all production/scripts/shared-helper paths, its
original identity/accounting/budget tests, and SOLE Python/SQL runtime. Include
the returned caller patches in final combined verification/review, not as
separately passing or accepted work.

## TDD and verification

Use test-driven-development and verification-before-completion. Preserve actual
dirty baselines of every owned existing file with apply_patch under
`.superpowers/sdd/search-revocation-accounting-before/` before any edit; verify
byte equality and hashes. Existing ordinary baseline copies remain immutable.
The independent two-case RED already establishes the primary defect. Observe
new REDs for: failed ledger insertion rolls back call/reservation; pricing/usage
failure and quarantine; repeat revocation books exactly one ledger; terminal
ledger missing/tampered fails closed; exact shared guard/factory binding; no
provider/network action. Use actual synthetic SQLCipher/evidence for these
boundaries, not a mocked settlement callback.

You own the sole existing Python/SQL lane. Root and other agents are source-only
until you return it. Use existing `.venv/bin/python -m pytest` and existing
Ruff/mypy; no uv run/sync, installs, network, installed DB, real credentials,
native capture, robot/VPN/listener/browser, Git stage/commit/push/worktree or
cleanup commands. All edits/copies/report/diff files use apply_patch. No child
runtime or second implementation owner.

First run the focused accounting regression, identity revocation and exact
composition tests; then affected budget/reconciliation and accepted ordinary
four-module gate. Expand checks proportionally to the actual constructor paths
changed, report exact test inventory/results, and preserve known warnings.
Root independently verifies the frozen final scope; a broader goal completion
or home-readiness claim is not part of this task.

Write `.superpowers/sdd/search-revocation-accounting-implementation-report.md`
and dirty-baseline `.superpowers/sdd/search-revocation-accounting-review.diff`.
Report actual baseline/final hashes, RED/GREEN, terminal handles, exact changes,
unresolved dependencies, and runtime return. Freeze all owned paths when done.
