# Profile-search cleanup composition preflight

Status: **SOURCE-PREPARED / READ-ONLY PREFLIGHT ONLY** (2026-09-23). This is a
call-site map, not runtime verification, accounting-patch review, or acceptance.
No production or test source was changed for this preflight.

## Concrete interface gap

The source does not yet publish the required composition interface:

- `SqlProfileDataDestroyer.__init__` currently accepts only `uow_factory`,
  `clock`, `closures`, and optional `subject_revocations`
  (`apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py:2784`). It has
  no required `BudgetGuard` dependency.
- `build_sqlcipher_lifecycle_external_action_provider` likewise has no guard
  parameter (`apps/core/src/tuntun_core/bootstrap/action_memory.py:452`). Its
  internal destroyer construction is the production injection boundary at
  line 547.
- `SqlProfileDeletionSourceIntegrity` is not present under
  `apps/core/src/tuntun_core`. The approved composition contract now fixes it
  as the factory-only adapter supplied to `ProfileDeletionService` through the
  required `source_integrity` keyword.

The approved exact internal keywords are now resolved: the builder requires
`budget_guard`; `SqlProfileDataDestroyer` requires `budget_guard`; and
`ProfileDeletionService` requires `source_integrity`. The builder composes
`SqlProfileDeletionSourceIntegrity` from its existing `async_uow_factory`, passes
that adapter to the service, and passes the received guard separately to its one
internal destroyer construction. The destroyer uses the shared synchronous graph
validator inside its active transaction; injecting the async adapter into the
destroyer would risk a nested unit of work. No second guard, optional/default
guard, late lookup, or evidence-free callback is permitted.

## Production path

| Call site | Factory / clock / keys | Existing exact guard | Narrow injection |
|---|---|---|---|
| `apps/core/src/tuntun_core/bootstrap/container.py:2514` | `sqlcipher_uow_factory` / `clock` / `task1_keys` | The local `budget_guard` created at line 2368 is registered into the same factory, passed to identity, and passed unchanged into `CoreContainer`; `core.budget_guard` is that same object after the binding checks in `CoreContainer.__init__`. | Add the builder's required guard argument using `core.budget_guard` (the canonical validated field). Do not construct a guard here. |
| `apps/core/src/tuntun_core/bootstrap/action_memory.py:547` | Builder arguments `async_uow_factory` / `clock` / `keys`; closures use `keys.action_parameters`; profile crypto uses `keys.profile`. | Must be the new required `budget_guard` builder argument received from the caller above. | Pass `budget_guard` at this sole internal `SqlProfileDataDestroyer(...)` call. Separately compose `SqlProfileDeletionSourceIntegrity(async_uow_factory)` and pass it as `source_integrity` to the enclosing `ProfileDeletionService(...)`. |

Production compatibility is concrete: the single guard is created with
`sqlcipher_uow_factory`, `clock`, `price_catalog`, `provider_reviews`, and
`budget_evidence`; its accounting facades are installed on that same factory;
identity receives it; and `CoreContainer` verifies identity of factory, clock,
catalog, reviews, evidence, limits, and expiry before storing it as
`core.budget_guard` (`container.py:1274-1298`, `2368-2391`, `2461-2474`).

## Lifecycle-builder test callers

Every caller in this table already creates one authentic test guard with
`build_test_task1_accounting_factory(engine, clock, keys)`, passes that exact
object to `build_task1_identity_container`, and uses the same factory, clock,
and key bundle at the lifecycle builder. The narrow change is to pass the named
existing guard into the builder; none needs a second guard.

| Path and call | Factory / clock / keys | Existing guard to inject |
|---|---|---|
| `tests/integration/data_lifecycle/test_export_delete.py:3088` | `factory` / `clock` / `keys` | `factory_budget_guard` |
| same file `:6261` | `factory` / `clock` / `keys` | `factory_budget_guard` |
| same file `:6442` | `factory` / `clock` / `keys` | `factory_budget_guard` |
| same file `:6575` (restart) | `restarted_factory` / `clock` / `keys` | `restarted_factory_budget_guard` |
| same file `:6673` | `factory` / `clock` / `keys` | `factory_budget_guard` |
| same file `:6787` (restart) | `restarted_factory` / `clock` / `keys` | `restarted_factory_budget_guard` |
| `tests/integration/test_owner_provider_budget_http.py:195` | `factory` / `clock` / `keys` | `budget_guard` |
| `tests/integration/storage/test_owner_profile_results.py:171` | `factory` / `clock` / `keys` | `budget_guard` |
| `tests/integration/storage/test_owner_profile_mutations.py:182` | `factory` / `clock` / `keys` | `budget_guard` |
| `tests/integration/storage/test_owner_read_runtime.py:362` | `factory` / `clock` / `keys` | `budget_guard` |
| `tests/integration/storage/test_owner_memory_mutations.py:195` | `factory` / `clock` / `keys` | `budget_guard` |

The `BudgetEvidenceService(bytes(range(32)), "budget-evidence-v1", clock)`
passed to `build_sqlcipher_action_memory_runtime` in these tests is a separate
action-memory fixture dependency. It is not the accounting authority to inject.
The guard returned by `build_test_task1_accounting_factory` owns
`BudgetEvidenceService(keys.receipt.root_key, keys.receipt.key_id, clock)` and
is the object registered into the factory's accounting facades.

## Direct destroyer test callers

| Path and call | Current composition | Required narrow handling |
|---|---|---|
| `tests/integration/data_lifecycle/test_export_delete.py:1856` in `_sql_profile_deletion_service` | `factory`, `clock`, and `keys` are local; `factory_budget_guard` is already returned by the authentic accounting helper and passed to identity. | Pass that exact `factory_budget_guard` as `budget_guard` to the destroyer. Compose the factory-only adapter at the surrounding `ProfileDeletionService` and pass it as `source_integrity`. |
| same file `:5822` | `factory`, `clock`, `keys`, and `factory_budget_guard` are all local and aligned. | Pass `budget_guard=factory_budget_guard`; this direct destroyer test does not own service-level adapter composition. |
| same file `:5932`, `:6061`, and `:6146` | All three receive `factory` and `clock` from `_profile_closure_scenario`. That helper creates `factory_budget_guard` with its local deterministic `keys` and passes it to identity, but currently returns neither the guard nor keys. The callers recreate the same deterministic key bundle only for closure verification. | Thread the already-created `factory_budget_guard` out of `_profile_closure_scenario` and pass it as `budget_guard` at all three destroyer calls. Do not call the guard helper again. These direct destroyer tests do not own service-level adapter composition. |
| same file `:7326` in `test_sql_profile_data_destroyer_resumes_after_profile_tombstone_crash_window` | The only direct destroyer caller here using a bare `AsyncUnitOfWorkFactory`; it has a local `clock`, deterministic test keys only for closures, no identity container, no installed accounting facades, and no search graph. | Preserve the bare factory and low-level/non-cascade coverage. Before the first unit of work, create the existing real `build_test_budget_guard(async_uow_factory, clock, keys)` and pass it as `budget_guard` to the destroyer. This uses real evidence without installing facades, adding a production seam, or introducing a fake/default. |

There are no other `SqlProfileDataDestroyer` or lifecycle-builder calls in the
eight scoped files.

## Accounting evidence classification

1. **Compatible guard construction, not automatically genuine rows.**
   `build_test_task1_accounting_factory` builds its guard from the exact factory,
   clock, and caller key bundle, uses `keys.receipt` for `BudgetEvidenceService`,
   and registers accounting facades with that same guard. This makes every
   helper-backed call above dependency-compatible. Merely using the helper does
   not prove a persisted search chain exists.

2. **Raw unsent lifecycle row.** `_seed_deletion_inventory` calls
   `_insert_lifecycle_search_budget_reservation`, which directly inserts a
   `reserved` / `not_claimed` reservation with `{}` snapshot JSON and synthetic
   commitment fields, then directly inserts the search-route runtime setting.
   `test_sql_profile_deletion_cascade_closes_seeded_inventory_without_resurrection`
   proves cleanup/release of that raw unsent row. It is not a signed, sent,
   provider-call, usage-receipt, cost-ledger, settled-receipt chain and must not
   be described as one.

3. **Raw owner budget-view rows.** The HTTP caller's imported
   `provider_support._seed_reservation` directly inserts both `settled` and
   `reserved` rows with `{}` snapshots and synthetic commitment text for read
   projection. Those are not genuine settlement evidence and do not strengthen
   deletion-integrity coverage.

4. **Genuine persisted chain used by the separate prepared integrity slice.**
   `tests/integration/search/test_search_receipts.py::_settled_route` reserves
   through `BudgetGuard`, persists and consumes the route, marks transport sent,
   records provider invocation and a signed usage receipt through one shared
   `budget_evidence` instance, settles through the same guard, and requires a
   `cost_ledger` row. `_store` then persists the controlled-search receipt with
   the same factory and budget-evidence verifier. Its catalog supplies the
   retained price/FX snapshot inputs, and the reservation/provider-call/ledger
   snapshot helper reads the persisted evidence. This is the genuine chain;
   its fixture signing material is internally compatible because the exact
   `budget_evidence` instance is shared end-to-end. It is distinct from the
   lifecycle and budget-view row seeders above.

## Implementation checklist / resolved boundary

- Add required `budget_guard` parameters to the builder and destroyer; keep
  source integrity (`ProfileDeletionService.source_integrity`, factory-only
  adapter) separate from budget settlement authority (the exact existing
  guard).
- Compose `SqlProfileDeletionSourceIntegrity(async_uow_factory)` in the builder
  and pass it only to `ProfileDeletionService`. Keep destroyer validation inside
  its active transaction through the shared synchronous graph validator; do
  not inject the async adapter into the destroyer.
- Apply the builder injections in the table, thread the scenario guard to its
  three direct consumers, and use `build_test_budget_guard` with the retained
  bare factory in the tombstone-resume test.
- Preserve the raw-unsent test as raw-unsent coverage; rely on the separate
  genuine-chain integrity tests for route/receipt/provider-call/ledger proof.
- There is no remaining composition-interface question in this preflight. The
  source change remains held until accounting acceptance and the implementation
  owner releases it.
- Runtime, import, static, SQL, and test verification remain outstanding and
  belong to the implementation/acceptance owner.
