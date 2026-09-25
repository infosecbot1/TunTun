# Startup Ownership Continuity Implementation Plan

> **For agentic workers:** Use `superpowers:executing-plans` only after ROOT accepts both the fresh-Mac producer and restore-target-binding prerequisite and explicitly transfers runtime custody. This document grants no implementation/runtime authority. No agent, worktree, Git operation, or competing gate is authorized by this plan.

**Goal:** The actual data-lifecycle startup hook preserves a fully verified eligible installation or establishes durable negative ownership state, without minting positive records or admitting setup.

**Architecture:** One SQLCipher adapter uses the shared exact factory under a retained installation lease. It fully retires its initial target-bound classification UoW before any positive authority observation; a matching positive candidate receives a separate target-bound validation UoW. Negative state is fenced before releasing the inspection lease, then projected only through the accepted target-bound restore helper under that helper's own lease.

**Tech Stack:** Existing Python 3.12, SQLCipher/SQLAlchemy, AsyncUnitOfWorkFactory, OwnershipStore, existing signed-record verification, pytest with temporary real SQL and synthetic authority fixtures.

## Prerequisites, interpretation, and exact scope

- Binding sources: main continuity plan Task 5 step 2 (`docs/superpowers/plans/2026-09-23-installation-ownership-continuity.md:1256`) and Appendix D (line 2269); current accepted lifetime/closure contracts override its stale example signatures. ROOT's terminal-SQL-first interpretation is explicit below.
- Required accepted interface from `.superpowers/sdd/restore-target-binding-task-plan.md`: `_require_restore_database_in_tx(tx: Any, *, database: Path) -> None`, and mandatory target validation inside `run_fenced_restore` before projection. Do not dispatch this task against the earlier unbound helper. Re-read the accepted final prerequisite source/hash at dispatch; if that private interface differs, ROOT resolves the small adapter contract before implementation.
- Required producer state: fresh-Mac implementation frozen/accepted. Read its final recovery service/container beforeimages before editing the narrow seams below; preserve its required boundary injection, replay/publication split, rollback/classification, and cleanup. Do not rely on its unfinished source.
- Scope is preservation/negative closure only. No intent/ready publication, target-key creation, signing, initialization retry, epoch replacement, setup listener/app, credential recovery, native capture adoption, legacy migration, quarantine reset, or new authority policy.
- ROOT interprets the decision-table terminal SQL row (main plan line 1264) before the broad malformed-positive row (line 1268). Existing terminal SQL is irreversible negative evidence: use its existing closure ID/reason without examining positive files or calling authority. Foreign/malformed positives cannot override it.
- Main-plan line 1270's authority-before-writer rule applies to the writer consuming positive authority. The first classification writer must already be terminal before authority is observed, and the subsequent exact-positive validation writer starts afterward. No authority call happens inside an active SQL writer. This explicit sequencing resolves the literal Appendix D sample's conflict with terminal-first inspection.
- Keep accepted store/native/UoW/factory/restore-helper implementation unchanged in this task. Shared factory lifetime belongs to production; do not call `factory.aclose`, dispose its engine, or pass `finish_scope` from reconciliation.
- No runtime during planning. Future runtime is limited to source-audited temporary fixtures, fixed synthetic keys and frozen fixture clocks. No installed paths, native authentication, real credentials/Keychain, external authority, network/listeners/providers/devices/Reachy/VPN, clock/settings changes, dependency installation, or Git writes.

Seven implementation-owned paths, after dispatch:

| Path | Exact responsibility |
| --- | --- |
| `apps/core/src/tuntun_core/adapters/sqlcipher/ownership_reconciliation.py` (new) | Target-bound inspection, retained originals, terminal-first decision table, separate negative projection |
| `apps/core/src/tuntun_core/deploy/installation_ownership.py` | Shared locked positive-record function, required public ready checker reuse, guarded quarantined-lease diagnostic only |
| `apps/core/src/tuntun_core/services/data_lifecycle/recovery.py` | Neutral optional async startup callback and ordered invocation |
| `apps/core/src/tuntun_core/bootstrap/container.py` | Mandatory production callback composition with configured path/shared factory |
| `tests/integration/data_lifecycle/test_ownership_reconciliation.py` (new) | Real startup decision matrix, wrong-target and terminal/lifetime faults, neutral hook tests |
| `tests/integration/deploy/test_installation_ownership_lifecycle.py` | Parameterize the existing exact-positive-lease retention test with hostile notes; preserve other accepted test bodies |
| `tests/integration/identity/test_production_container_wiring.py` | One construction-only callback identity test |

No accepted `restore_ownership.py` edit is needed: ROOT approved extracting the reusable target checker in its prerequisite's existing two-path scope.

## Required process bound for every planned command

All executable gates below, including RED/GREEN, compatibility, Ruff, and mypy, use this exact wrapper. It bounds each owned child group to 180 seconds; on timeout/interruption it kills that group and reaps the child. Keep raw tool responses and stop after timeout rather than starting another gate with unresolved custody. Every pytest call disables cacheprovider.

```sh
bounded() {
  .venv/bin/python -c '
import os, signal, subprocess, sys
def interrupted(signum, frame):
    raise KeyboardInterrupt
signal.signal(signal.SIGTERM, interrupted)
child_env = dict(os.environ, TMPDIR="/private/tmp")
child = subprocess.Popen(sys.argv[1:], start_new_session=True, env=child_env)
try:
    result = child.wait(timeout=180)
except BaseException:
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    child.wait(timeout=10)
    raise
raise SystemExit(result)
' "$@"
}
```

## Task 1: Shared positive verification and exact-primary diagnostic dependency

**Interfaces consumed:** `_PositiveLease`, `InstalledOwnershipContext`, `read_intent_locked`, `require_ready_locked`, `_read_verified_scope`, and existing public `require_installed_ownership_ready(layout, key)`.

**Interface produced:** private adapter-facing `require_installed_records_locked(store: LockedOwnershipStore, context: InstalledOwnershipContext) -> OwnershipIntent`. It verifies the two immutable records and their existing scope binding without locking again, opening SQL, or signing.

- [ ] After acceptance/runtime handoff, save exact beforeimages for the five existing owned paths and absence markers for the two new paths. Read accepted prerequisite and producer reports/raw outcomes; audit only the planned fixture seams. Do not use the broad dirty-branch diff as task evidence.

- [ ] Add `@pytest.mark.parametrize("hostile_notes", [False, True])` to existing `test_positive_lease_retains_exact_tuple_when_merge_raises` (`test_installation_ownership_lifecycle.py:1098`), add that argument, and set `primary.__notes__ = ()` only in the True case. Keep its real lock, failing `_merge_originals` callback, retained exact tuple, exact KeyboardInterrupt/cause assertions, and fixture-owned lock cleanup unchanged:

```python
@pytest.mark.parametrize("hostile_notes", [False, True])
def test_positive_lease_retains_exact_tuple_when_merge_raises(
    issued_install, monkeypatch, hostile_notes
):
    # Existing body unchanged apart from this insertion after primary creation:
    # primary = KeyboardInterrupt()
    if hostile_notes:
        primary.__notes__ = ()
```

This existing seam tests lease error handling only and creates no native original. It does not claim fabricated objects are native terminal evidence. The new startup suite separately tests actual native originals.

- [ ] Run the True case for meaningful existing-entrypoint RED:

```sh
bounded .venv/bin/python -m pytest -q -p no:cacheprovider 'tests/integration/deploy/test_installation_ownership_lifecycle.py::test_positive_lease_retains_exact_tuple_when_merge_raises[True]' --tb=short
```

Expected baseline: unguarded `_PositiveLease.__exit__` add-note raises TypeError instead of the original KeyboardInterrupt. The lease/tuple are still retained; diagnostic replacement is the specific defect. Preserve unmodified terminal output. Missing fixture/import is not the expected RED.

- [ ] Change only the diagnostic call within `_PositiveLease.__exit__`'s existing quarantined/error branch:

```python
try:  # noqa: SIM105 - diagnostics cannot interrupt retained-original propagation.
    BaseException.add_note(
        error, "ownership original native cleanup retained until process exit"
    )
except BaseException:
    pass
return False
```

Do not release the quarantined context, change `_denied`/native predicates, or remove registry entries. No other accepted native cleanup diagnostic is an edit target.

- [ ] Add the shared locked function and replace only the pair of record-reader calls in `require_installed_ownership_ready` with it. Context observation remains before that public check's lease; its synchronous exact SQL readback remains unchanged:

```python
def require_installed_records_locked(
    store: LockedOwnershipStore, context: InstalledOwnershipContext
) -> OwnershipIntent:
    intent = read_intent_locked(store, context)
    require_ready_locked(store, context, intent)
    return intent


def require_installed_ownership_ready(layout: ReleaseLayout, key: bytes) -> OwnershipIntent:
    context = installed_ownership_context(layout)
    lease = _PositiveLease(layout.database)
    with lease as store:
        intent = require_installed_records_locked(store, context)
        _read_verified_scope(layout, key, intent, lease)
        return intent
```

- [ ] Repeat the same RED node for GREEN and both parameter cases. Required public-ready compatibility is listed in the finite gate section. No ready/init/positive-reconciliation signing path is refactored.

## Task 2: Exact leased startup adapter and neutral composition

**Consumes:** exact `AsyncUnitOfWorkFactory`; its original `terminal_release_complete`/`quarantine_original_uow`; private accepted `_require_restore_database_in_tx`; strict SQL row/exact-genesis helpers and frozen known-legacy classifier; shared locked positive verification; accepted two-argument `run_fenced_restore` publisher contract.

**Produces:** `InstallationOwnershipReconciler(database: Path, uow_factory: AsyncUnitOfWorkFactory).reconcile() -> Awaitable[None]`. It preserves or denies; None is never setup capability.

- [ ] Add `test_startup_preserves_terminal_cause_without_authority` and `test_startup_preserves_exact_positive_after_terminal_classification` described below before the adapter. Initial missing-module RED only establishes the new API seam; do not misreport it as behavioral security proof. Task 1 provides the existing-behavior RED; the real decision tests must subsequently run against the complete adapter and hook. Prefer the two fixtures/expectations below over mocking the factory, SQL row parser, marker, or positive verifier.

- [ ] Add this complete adapter body to the new module. Imports remain in the adapter; the service never imports SQLCipher or deployment machinery.

```python
from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.installation_ownership import (
    _present,
    ownership_row_in_tx,
    require_exact_genesis_in_tx,
)
from tuntun_core.adapters.sqlcipher.native_terminal import preserve
from tuntun_core.adapters.sqlcipher.restore_ownership import (
    PublicationCompletion,
    PublisherLease,
    _require_restore_database_in_tx,
    require_known_legacy_negative_in_tx,
    run_fenced_restore,
)
from tuntun_core.config.secure_paths import absolute_lexical_path
from tuntun_core.deploy.installation_ownership import (
    _PositiveLease,
    installed_ownership_context,
    require_installed_records_locked,
)
from tuntun_core.deploy.lifecycle import ReleaseLayout, owner_home
from tuntun_core.deploy.ownership_store import LockedOwnershipStore
from tuntun_core.services.identity.installation_ownership import OwnershipIntent

_CLOSED_REASONS = {
    "closed_restore": "restore",
    "closed_enrolled": "enrolled",
    "closed_failed": "failed_install",
}
_Observation = tuple[dict[str, Any] | None, bool]


class _InspectionLease(_PositiveLease):
    def __init__(self, database: Path, factory: AsyncUnitOfWorkFactory) -> None:
        super().__init__(database)
        self.factory = factory
        self.original: AsyncUnitOfWork | None = None


def _observe(
    tx: Any, database: Path, positive: OwnershipIntent | None
) -> _Observation:
    _require_restore_database_in_tx(tx, database=database)
    if not _present(tx):
        require_known_legacy_negative_in_tx(tx)
        return None, False
    row = ownership_row_in_tx(tx)
    exact = False
    if row["state"] == "eligible" and positive is not None:
        # A valid but nonmatching scope is negative evidence, not malformed SQL.
        if (
            row["scope_json"] == positive.canonical().decode("utf-8")
            and row["scope_sha256"] == positive.digest()
        ):
            try:
                require_exact_genesis_in_tx(tx, positive)
            except PermissionError:
                # Strict row was parsed in this same transaction; owner/history
                # rejection cannot preserve positive eligibility.
                exact = False
            else:
                exact = True
    return row, exact


class InstallationOwnershipReconciler:
    def __init__(self, database: Path, uow_factory: AsyncUnitOfWorkFactory) -> None:
        if type(uow_factory) is not AsyncUnitOfWorkFactory:
            raise TypeError("ownership exact factory required")
        self._database = absolute_lexical_path(database)
        self._factory = uow_factory

    async def _inspect(
        self, lease: _InspectionLease, positive: OwnershipIntent | None = None
    ) -> _Observation:
        if lease.original is not None and not lease.original.terminal_release_complete:
            raise RuntimeError("ownership_original_cleanup_incomplete")
        original: AsyncUnitOfWork | None = None
        primary: BaseException | None = None
        observed: _Observation = (None, False)
        try:
            original = self._factory()
            # Lease is strongly registered before entry; retain directly before
            # any native work or potentially allocating failure-retention helper.
            lease.original = original
            await original.__aenter__()
            observed = await original.run_sync(
                lambda tx: _observe(tx, self._database, positive)
            )
        except BaseException as error:
            primary = error
        if original is not None:
            for _ in range(3):
                if original.terminal_release_complete:
                    break
                try:
                    await original.aclose()
                except BaseException as error:
                    primary = preserve(primary, error)
            if not original.terminal_release_complete:
                # These assignments precede validators, tuples, diagnostics or
                # snapshots. The registered lease owns original + shared factory.
                lease._denied = True
                self._factory._terminal_quarantine_original = original
                if primary is None:
                    primary = RuntimeError("ownership_original_cleanup_incomplete")
                try:
                    self._factory.quarantine_original_uow(original)
                except BaseException as error:
                    primary = preserve(primary, error)
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)
        return observed

    @staticmethod
    def _fence(store: LockedOwnershipStore, reason: str, operation: UUID) -> UUID:
        return UUID(store.fence(reason, operation).first_operation_id)

    async def _decide(self, store: LockedOwnershipStore, lease: _InspectionLease) -> UUID | None:
        existing = (
            store.require_fenced() if store.read("closed.json") is not None else None
        )
        if not os.path.lexists(self._database):
            raise PermissionError("ownership_startup_database_unavailable")
        row, _ = await self._inspect(lease)
        if existing is not None:
            return UUID(existing.first_operation_id)
        if row is not None and row["state"] in _CLOSED_REASONS:
            return self._fence(
                store, _CLOSED_REASONS[row["state"]], UUID(row["closure_id"])
            )
        # Positive files/authority are not even inspected before terminal SQL.
        intent_raw = store.read("intent.json")
        ready_raw = store.read("ready.json")
        if row is None or row["state"] == "unavailable":
            if intent_raw is None and ready_raw is None:
                return None
            return self._fence(store, "inconsistent", uuid4())
        if intent_raw is None or ready_raw is None:
            return self._fence(store, "inconsistent", uuid4())
        try:
            layout = ReleaseLayout.for_home(owner_home())
            if layout.database != self._database:
                raise PermissionError("ownership_database_mismatch")
            context = installed_ownership_context(layout)
            positive = require_installed_records_locked(store, context)
        except Exception:
            # Existing Appendix D policy: unverified positive evidence cannot
            # preserve eligibility; negative closure needs no signer.
            return self._fence(store, "inconsistent", uuid4())
        row, exact = await self._inspect(lease, positive)
        if row is not None and row["state"] in _CLOSED_REASONS:
            return self._fence(
                store, _CLOSED_REASONS[row["state"]], UUID(row["closure_id"])
            )
        if row is not None and row["state"] == "eligible" and exact:
            store.require_open()
            return None
        return self._fence(store, "inconsistent", uuid4())

    async def reconcile(self) -> None:
        if self._factory.terminal_cleanup_quarantined:
            raise RuntimeError("sqlcipher_terminal_cleanup_quarantined")
        lease = _InspectionLease(self._database, self._factory)
        decision_primary: BaseException | None = None
        try:
            with lease as store:
                try:
                    operation_id = await self._decide(store, lease)
                except BaseException as error:
                    decision_primary = error
                    try:
                        store.fence("inconsistent", uuid4())
                    except BaseException as secondary:
                        preserve(decision_primary, secondary)
                    raise
        except BaseException as exit_error:
            if decision_primary is None:
                raise
            preserve(decision_primary, exit_error)
            # Lease/context cleanup cannot replace the decision's exact primary.
            raise decision_primary.with_traceback(decision_primary.__traceback__)  # noqa: B904
        if operation_id is None:
            return

        async def already_finalized(
            completion: PublicationCompletion, holder: PublisherLease
        ) -> None:
            completion.mark_completed()

        await run_fenced_restore(
            database=self._database,
            factory=self._factory,
            operation_id=operation_id,
            publish=already_finalized,
        )
```

The registered `_InspectionLease` subclass adds direct references only; it does not override lock/quarantine semantics. Original inspection errors remain failures even if close retries later finish. Unresolved original release denies factory admission and retains the real lease/resources; diagnostic/validator failure cannot bypass those assignments. No foreign engine/connection is adopted, no public quarantined close is attempted, and no new SQL begins merely because the writer lock was released.

The outer decision-primary guard is required even when the original is fully terminal and the lease is not quarantined. Accepted `_PositiveLease.__exit__` delegates to its real ownership context before removing its registry entry; that delegated cleanup can raise a different error, including a diagnostic failure. The adapter remembers the original decision/inspection exception before the best-effort fence and preserves/rethrows that exact object if exit separately raises. A failure on an otherwise successful lease exit also propagates and prevents projection. Do not suppress lease failure, re-enter or manually release its context, remove a registry entry, or change accepted lease/store cleanup semantics to make this guard pass.

Every native observation returns primitives only. Initial and positive-validation writers both invoke the accepted exact target check; a switching creator cannot reuse the first writer's target evidence. Negative projection invokes the separately accepted mandatory check again. Existing marker plus known old schema still uses the classifier and preserves old schema, while malformed old namespaces/rows fail without claiming SQL closure.

- [ ] Add `Awaitable` beside the service's existing Callable import if not already present after producer freeze. Add exactly this keyword/member to `DataLifecycleStartupReconciler` and invoke it between stager rollback and deletion cleanup:

```python
# Keyword-only constructor argument:
ownership_reconcile: Callable[[], Awaitable[None]] | None = None,
# Constructor assignment:
self._ownership_reconcile = ownership_reconcile
# reconcile_pending, immediately after restore-stager cleanup:
if self._ownership_reconcile is not None:
    await self._ownership_reconcile()
```

The optional default keeps capability-free in-memory callers intact. Production is mandatory below. Failure propagates before profile deletion/result cleanup; it cannot be swallowed as a clean startup.

- [ ] In `bootstrap/container.py`, import `InstallationOwnershipReconciler` and add this keyword to the existing actual `DataLifecycleStartupReconciler` construction while preserving the accepted fresh-Mac switcher's boundary injection:

```python
ownership_reconcile=InstallationOwnershipReconciler(
    configured_state_root / _PRODUCTION_DATABASE_NAME,
    sqlcipher_uow_factory,
).reconcile,
```

This constructor must neither read authority nor open SQL. It receives the already configured shared factory. The broader hook still runs only after global startup safety (`bootstrap/lifecycle.py:247`); do not change that lifecycle or infer setup availability.

## Task 3: Concrete synthetic behavioral matrix and finite verification

All new startup tests live in `test_ownership_reconciliation.py`. Import fixture dependencies explicitly from the existing source-audited test modules: `issued_install`, `_prepare`, `_dispatch`, and KEY from `test_installation_ownership_lifecycle`; `_migrate` from `test_restore_ownership_projection`; `fixture_intent` from `test_installation_ownership`. For every issued-install startup test, additionally monkeypatch `ownership_reconciliation.owner_home` to return `issued_install.layout.home`: the existing fixture patches the lifecycle/ownership module aliases but cannot replace an already imported alias in this new adapter. Use a local fixture engine/factory with `try/finally` shutdown for nonquarantined cases. Never import a real installed composition or access an installed home. `_dispatch` invokes the registered CLI in-process with synthetic fixture Keychain/approval; it does not launch a native executable.

- [ ] Build the first two cases with these exact setup/assertion sequences. Source-audit their completed code before runtime:

```python
# test_startup_preserves_terminal_cause_without_authority:
# Parameterize all three terminal states and positive files absent/corrupt.
# _migrate(temp_database, KEY); create_sqlcipher_engine(temp_database, KEY).
with UnitOfWork(engine) as tx:
    seed_genesis_in_tx(tx, fixture_intent())
    close_ownership_in_tx(
        tx, state=state, closure_id=str(closure_id),
        household_id=str(household_id) if state == "closed_enrolled" else None,
        subject_id=str(subject_id) if state == "closed_enrolled" else None,
    )
    tx.commit()
# Save parsed row before startup. Corrupt-file variant writes owner-only
# synthetic bytes to intent.json/ready.json in the real store; no valid signer.
# Patch ownership_reconciliation.installed_ownership_context to raise AssertionError.
# Patch LockedOwnershipStore.read observer to fail on intent/ready reads in this
# terminal-only case; closed.json reads retain the real implementation.
await DataLifecycleStartupReconciler(
    ownership_reconcile=InstallationOwnershipReconciler(database, factory).reconcile,
).reconcile_pending()
# Assert exact row unchanged, existing closure ID and mapped reason in marker,
# unchanged positive bytes, two original UoWs (classification + projection),
# both terminal, no retained lease, factory remains usable by its owner.

# test_startup_preserves_exact_positive_after_terminal_classification:
_, _, intent = _prepare(issued_install)
assert _dispatch(issued_install).exit_code == 0
# Create engine/factory for issued_install.layout.database and KEY.
# Snapshot raw intent/ready, forbid sign_record after initialization.
# Observe installed_ownership_context: assert first UoW's terminal flag true,
# factory transaction lock free, and attempt OwnershipStore(...).locked() raises
# ownership_busy (the single installation lease remains held).
await DataLifecycleStartupReconciler(
    ownership_reconcile=InstallationOwnershipReconciler(database, factory).reconcile,
).reconcile_pending()
# Assert two inspection originals terminal, zero projection calls, no marker,
# byte-identical signed records, exact eligible row/epoch, shared factory usable.
assert ownership_module.require_installed_ownership_ready(layout, KEY) == intent
```

These examples specify real fixture operations, not fabricated terminal flags. Record originals through observers that delegate to actual `AsyncUnitOfWork.__aenter__`/`aclose`; do not replace their behavior. Assertions on counts must distinguish initial, positive-validation, and projection original identities.

- [ ] Add the following bounded tests. Each named row has a distinct behavioral assertion; do not turn failures into mocks that merely assert a callback was called.

| Test name | Fixture variants and required evidence |
| --- | --- |
| `test_startup_existing_fence_preserves_first_identity` | Real valid marker + eligible/unavailable/each terminal/known-old SQL; no authority/positive reads; preserve marker bytes and original terminal cause, close supported nonterminal SQL; legacy revision/table inventory unchanged |
| `test_startup_missing_positive_records_close_eligible` | Neither, intent-only, ready-only; seed real eligible; inconsistent marker and closed_restore, no ready/intent creation, no signer; callback through actual service hook |
| `test_startup_unavailable_and_legacy_never_become_positive` | No positive files: no new marker/records, no authority. With positive file bytes: inconsistent marker; supported new SQL closed, legacy remains old. This is no setup capability in either case |
| `test_startup_invalid_positive_provenance_fails_closed` | Issued fixture; missing/corrupt ready, corrupt intent, valid foreign target/key/account/home via synthetic context replacement, ready epoch/genesis mismatch, SQL scope mismatch, SQL owner history. Preserve positive bytes, never sign, permanent inconsistent marker, no eligible result |
| `test_startup_authority_unavailable_cannot_preserve_eligibility` | Issued fixture with context/public-key lookup exception, synthetic only; classify as negative per Appendix D; closure and unchanged signed bytes. Cancellation/BaseException variant propagates same object after fencing, and must not be relabeled normal missing authority |
| `test_startup_malformed_sql_fences_and_stops` | Strict parser-invalid current ownership row; missing/malformed core version in the no-ownership-table legacy branch; ownership view instead of table; unqualified old head. Fixture corruption only after temporary migration; no migration/repair in startup, marker where store permits, exact read error propagated, no projection/downstream cleanup |
| `test_startup_missing_database_and_wrong_key_do_not_initialize` | Real requested path absent or existing encrypted file with a different fixed synthetic key; no positive mint/schema creation, negative marker where possible, failure. Missing-path case asserts no database created |
| `test_startup_malformed_store_is_not_repaired` | Invalid closed bytes, symlink/nonregular positive or marker fixture; no overwrite/delete, safe negative attempt only, failure rather than false closure acknowledgement |
| `test_startup_wrong_factory_target_never_projects_other_database` | Two real migrated targets A/B in separate parents; request A/factory B; mandatory check on first original fails, A fenced inconsistent where possible, B row unchanged, zero positive authority or projection, exact error/terminal cleanup |
| `test_startup_rechecks_each_original_target` | Creator routes first inspection to A, then positive validation to B; separately negative path routes classification A then projection B. Both reject at the actual later original; no SQL closure in B or positive success; use the prerequisite's temporary routed-opener pattern, not a fake SQL result |
| `test_startup_hook_orders_cleanup_and_propagates_failure` | Real DataLifecycleStartupReconciler with neutral event ports: rollback → stager cleanup → ownership → deletion → result; ownership error/cancellation suppresses later two and preserves exact object; omitted callback keeps capability-free behavior |

Closed SQL discovered in the positive-validation transaction has the same precedence: generate its closure marker without replacing its ID with an inconsistent UUID. Malformed SQL is not downgraded to a routine provenance mismatch. In the strict same-transaction scope check, only expected PermissionError denial becomes an `exact=False` verdict; non-PermissionError/native/parser failures still propagate. Tests must include strict malformed-row initial read and non-PermissionError validation failures.

ROOT source clarification: the accepted current-table classifier strictly parses
the ownership row; the frozen legacy classifier validates version namespaces only
when that table is absent. The missing/malformed version variants above exercise
that actual legacy branch. This task does not add a second current-schema migration
validator or broaden accepted schema policy based on an ambiguous fixture label.

- [ ] Add inspection lifetime tests using the accepted fault seams, each with a real temporary engine/factory and exact captured original. Required nodes:

| Test name | Required fault and proof |
| --- | --- |
| `test_startup_inspection_retries_exact_original_before_projection` | One transient native/wrapper close failure, then real terminal cleanup. Preserve the first error and fence; no projection in this failed attempt. A separately invoked later startup may reconcile successfully only after all originals terminal |
| `test_startup_inspection_quarantine_preserves_primary` | Persistent native close fault, parameter primary ordinary/cancellation/hostile `__notes__=()`, and factory quarantine-validator failure. Registered `_InspectionLease.original` and `.factory` exist before callbacks; factory denial slot set; original identity/primary/cause preserved; flock remains busy; zero positive/projection/downstream admission |
| `test_startup_post_unlock_failure_keeps_installation_lease` | Inject failure in actual original's post-unlock source-release stage, not its SQL close result; terminal false despite writer lock release; same retained lease/factory guarantees |
| `test_startup_lease_exit_failure_preserves_decision_primary` | Real inspection original fully terminal, then decision failure with hostile notes or normal decision success; delegated real ownership-context physical release followed by distinct synthetic cleanup failure. Preserve exact decision primary when present, otherwise propagate exact cleanup failure. No projection/downstream work, no manual cleanup retry or registry removal |
| `test_startup_prebind_unknown_native_is_not_adopted` | Reuse source-audited `_PrebindFault` seam from `test_prebind_native_terminal.py:20`: failing initialization plus native close before qualified capture. Retain exact SQLCipherCleanupError/native/guard and original without outer close/adoption; no second UoW, authority, or projection |
| `test_startup_repeated_cancellation_drains_original` | Hold actual worker callback with bounded Event coordination, issue cancellation twice, assert no replacement SQL and flock busy until worker released; first cancellation remains primary; cleanup uses exact original only |

Reuse `test_restore_ownership_projection.py:157`, line 1006 and `test_prebind_native_terminal.py:145` as source-audited cleanup patterns, not as runtime reset helpers. Nonquarantined fixture scopes close normally. For intentionally retained fixtures, save exact original/creator-worker references independently of the factory denial slot; undo injected fault, perform fixture-authorized physical cleanup on that known creator worker, dispose fixture engine there if needed, shut down its executor directly only after physical terminal cleanup, then release the real retained store context. Keep the denial flag/registry entry intact. Never reset quarantine or make the production original's unknown-capture terminal flag True; an uncaptured native is cleaned only through the fixture's independently recorded constructor identity/thread. ROOT must inspect final fixture cleanup before dispatching these nodes.

ROOT preflight refinement: every Event wait and async coordination wait in the new
cancellation/fault fixtures is bounded to at most 10 seconds. Release every worker
gate in finally and join the actual owned task/worker before fixture teardown; the
outer 180-second process bound is not a substitute for bounded in-test coordination.

ROOT also adopts the preflight's second-stage lifetime coverage refinement:
parameterize `test_startup_inspection_retries_exact_original_before_projection`
over initial classification and positive validation. The latter uses a genuine
issued temporary installation, lets its first classification original retire,
then injects the transient close fault on the second actual original only. Assert
the first original remains terminal, authority observed only after it retired,
the second exact original is retried to terminal, the original close error still
propagates, and no projection or downstream cleanup occurs in that failed attempt.
The separately invoked recovery check runs only after every original is terminal.
This adds no new production behavior or changes to sticky quarantine policy.

- [ ] Implement the new lease-exit regression on the startup test surface with this bounded observer pattern. Add the existing module/class/function imports used below to the new test file; no accepted test or production context is replaced by a fake success result. Both parameter cases use a real migrated temporary database, original UoW, permanent marker, and actual physical context release:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("decision_fails", [True, False])
async def test_startup_lease_exit_failure_preserves_decision_primary(
    tmp_path, monkeypatch, decision_fails
):
    from tuntun_core.adapters.sqlcipher import ownership_reconciliation as startup_module

    database = tmp_path.resolve() / "state" / "startup.db"
    _migrate(database, KEY)
    engine = create_sqlcipher_engine(database, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    with UnitOfWork(engine) as seed:
        seed_genesis_in_tx(seed, fixture_intent())
        seed.commit()
    primary = RuntimeError("synthetic decision failure")
    primary.__notes__ = ()
    cause = ValueError("synthetic original cause")
    primary.__cause__ = cause
    cleanup = RuntimeError("synthetic delegated context cleanup failure")
    observed = {"releases": 0, "projection": 0, "downstream": 0}
    real_init = startup_module._InspectionLease.__init__
    real_decide = startup_module.InstallationOwnershipReconciler._decide

    class DelegateThenFail:
        def __init__(self, actual):
            self.actual = actual

        def __enter__(self):
            return self.actual.__enter__()

        def __exit__(self, kind, error, traceback):
            self.actual.__exit__(kind, error, traceback)
            observed["releases"] += 1
            raise cleanup

    def observe_init(lease, target, shared_factory):
        real_init(lease, target, shared_factory)
        observed["lease"] = lease
        lease._context = DelegateThenFail(lease._context)

    async def observe_decide(reconciler, store, lease):
        operation_id = await real_decide(reconciler, store, lease)
        assert operation_id is not None
        assert lease.original is not None and lease.original.terminal_release_complete
        if decision_fails:
            raise primary
        return operation_id

    async def forbidden_projection(**kwargs):
        observed["projection"] += 1
        raise AssertionError("lease exit failure admitted projection")

    class Downstream:
        async def reconcile_pending(self):
            observed["downstream"] += 1
            return ()

    monkeypatch.setattr(startup_module._InspectionLease, "__init__", observe_init)
    monkeypatch.setattr(startup_module.InstallationOwnershipReconciler, "_decide", observe_decide)
    monkeypatch.setattr(startup_module, "run_fenced_restore", forbidden_projection)
    try:
        startup = DataLifecycleStartupReconciler(
            ownership_reconcile=startup_module.InstallationOwnershipReconciler(
                database, factory
            ).reconcile,
            profile_deletions=Downstream(),
        )
        with pytest.raises(RuntimeError) as caught:
            await startup.reconcile_pending()
        assert caught.value is (primary if decision_fails else cleanup)
        if decision_fails:
            assert primary.__cause__ is cause and primary.__notes__ == ()
        lease = observed["lease"]
        assert lease.original.terminal_release_complete and not lease.quarantined
        assert not factory.terminal_cleanup_quarantined
        assert observed["releases"] == 1
        assert observed["projection"] == observed["downstream"] == 0
        # Accepted lease semantics: delegated exit raised before registry removal.
        assert lease in ownership_module._POSITIVE_QUARANTINE
        with OwnershipStore(database).locked() as store:
            assert store.require_fenced().reason == "inconsistent"
        with UnitOfWork(engine) as check:
            assert ownership_row_in_tx(check)["state"] == "eligible"
    finally:
        # The real ownership context already released; do not call its exit again
        # or manually remove its registry entry. These are fixture-owned scopes.
        await factory.aclose()
        engine.dispose()
```

The True case must fail against the earlier plain-`with lease` adapter by exposing the distinct cleanup exception instead of `primary`; the False case must keep projection suppressed even with a valid negative decision. This is not manual unquarantine: the original already terminally completed and the injected wrapper delegates physical release exactly once. Its preserved registry entry reflects the accepted lease's existing error ordering.

- [ ] Add `test_production_container_wires_startup_ownership_reconciler` to the existing wiring file, using its `_build_production_container` and synthetic `installed_test_production_openai_runtime_identity`. Create `paths = _application_paths(tmp_path)` once, then monkeypatch that test module's `_application_paths` helper to return those exact paths when `_build_production_container` requests them. Inspect `production.startup_turn_recovery._data_lifecycle_reconciler._ownership_reconcile.__self__`: exact new adapter type, `_factory is async_uow_factory`, `_database == paths.data / "tuntun.db"`, and agreement with the existing switcher's `_database_path`. ProductionContainer exposes no `state_root` field; do not invent one. The new adapter constructor creates no factory/SQL/authority access and does not invoke reconciliation. Keep existing helper's temporary schema setup intact. Do not invoke the callback with this fixture's intentionally separate engine path, or call container start/provider/Reachy/presence. Finally release `core_process_lease` and close the fixture's shared factory as its owning test already does.

## Finite command list after source audit and runtime handoff

Task 1 RED/GREEN uses its exact bounded node above. Task 2's first new tests then run separately; after all added fixtures are source-audited, the complete new file is bounded. Do not broaden to whole deployment, container, fresh-Mac, or data-lifecycle modules.

```sh
bounded .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/deploy/test_installation_ownership_lifecycle.py::test_positive_lease_retains_exact_tuple_when_merge_raises --tb=short
bounded .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/data_lifecycle/test_ownership_reconciliation.py::test_startup_preserves_terminal_cause_without_authority tests/integration/data_lifecycle/test_ownership_reconciliation.py::test_startup_preserves_exact_positive_after_terminal_classification --tb=short
bounded .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/data_lifecycle/test_ownership_reconciliation.py::test_startup_lease_exit_failure_preserves_decision_primary --tb=short
bounded .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/data_lifecycle/test_ownership_reconciliation.py --tb=short
bounded .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/identity/test_production_container_wiring.py::test_production_container_wires_startup_ownership_reconciler tests/contract/test_dependency_direction.py --tb=short
bounded .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/deploy/test_installation_ownership_lifecycle.py::test_consumed_producer_actual_dispatch_exact_scope_and_ready tests/integration/deploy/test_installation_ownership_lifecycle.py::test_fixed_positive_path_is_enforced_outside_cli tests/integration/deploy/test_installation_ownership_lifecycle.py::test_readback_retains_exact_native_with_base_primary_and_opaque_notes tests/integration/deploy/test_installation_ownership_lifecycle.py::test_readback_retains_uncaptured_prebind_error_before_parent_recovery --tb=short
bounded .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/data_lifecycle/test_restore_target_binding.py tests/integration/data_lifecycle/test_restore_ownership_projection.py::test_managed_success_returns_only_after_sql_closure tests/integration/cli/test_direct_restore_continuity.py::test_storage_restore_cli_fences_projects_and_finishes_local_scope tests/integration/data_lifecycle/test_fresh_mac_restore_continuity.py::test_fresh_restore_fences_before_publish_and_returns_after_closure --tb=short
```

The last fresh-Mac node requires ROOT's final accepted producer report/source audit; current name discovery does not authorize its unfinished runtime. Existing positive-ready/native tests were read as synthetic fixture source; no external authority or subprocess executable is required. The dependency-direction suite is an existing finite source-contract gate. All new tests require ROOT's final source audit before execution.

Statics, exact seven paths only (shell array declaration performs no runtime action):

```sh
startup_paths=(apps/core/src/tuntun_core/adapters/sqlcipher/ownership_reconciliation.py apps/core/src/tuntun_core/deploy/installation_ownership.py apps/core/src/tuntun_core/services/data_lifecycle/recovery.py apps/core/src/tuntun_core/bootstrap/container.py tests/integration/data_lifecycle/test_ownership_reconciliation.py tests/integration/deploy/test_installation_ownership_lifecycle.py tests/integration/identity/test_production_container_wiring.py)
bounded .venv/bin/python -m ruff check --no-cache "${startup_paths[@]}"
bounded .venv/bin/python -m ruff format --check --no-cache "${startup_paths[@]}"
bounded env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/python -m mypy --strict --no-incremental --cache-dir=/dev/null apps/core/src/tuntun_core/adapters/sqlcipher/ownership_reconciliation.py apps/core/src/tuntun_core/deploy/installation_ownership.py apps/core/src/tuntun_core/services/data_lifecycle/recovery.py apps/core/src/tuntun_core/bootstrap/container.py
```

Expected selected tests/statics pass; report actual parameterized totals, inherited output noise, every raw terminal chunk and terminal process-group status. Do not claim test success from this plan. If a gate times out, stop, reap its owned group, report evidence, and return custody; no unbounded rerun is authorized.

## Decision table, limits, and major-decision gate

The completed adapter must implement the main-plan table with these explicit outcomes:

| Observation | Outcome |
| --- | --- |
| Existing valid marker | Preserve marker identity; validate actual target; close supported nonterminal SQL; preserve existing terminal SQL; known old stays old |
| No marker, valid terminal SQL | Before positive-file/authority reads, fence corresponding cause and existing SQL closure ID |
| No marker, eligible, both matching records/current context/exact scope/no history | Preserve only after both originals terminal; no marker/positive rewrite |
| Eligible missing/malformed/foreign positive evidence | Inconsistent fence and supported negative SQL projection; never mint ready |
| Unavailable/qualified old, no positive evidence | Remain unavailable; no authority call or positive record |
| Unavailable/old with positive files | Inconsistent fence; supported SQL closed, qualified old unmodified |
| Malformed SQL or target mismatch | Fence requested target where safe, propagate failure, no projection or downstream cleanup |
| Malformed/unsafe store | Fail closed; never overwrite/remove malformed immutable files |
| Authority unavailable with eligible positive files | Existing Appendix D permanent inconsistent denial; do not infer fresh target; cancellation/BaseException propagates with negative attempt |

No unresolved major authority decision is introduced by this plan. ROOT already chose terminal-first precedence and private target-check factoring; guarded diagnostic preservation and neutral callback composition are small contract adaptations. If execution instead requires transient authority-unavailability to remain unfenced/retryable, accepting unknown legacy schemas, a new setup/recovery capability, signer/key creation, or adoption/cleanup of unqualified natives, stop and report the exact source conflict for a separate decision. Do not implement those policies implicitly.

An authority outage therefore can permanently deny an otherwise eligible installation under the already specified Appendix D policy. That availability consequence is explicit, not a newly invented repair route. Startup cannot reissue ready, reset the marker, or restore eligibility after that denial.

## Final source-only and execution handoff

- [ ] At future implementation completion, preserve exact beforeimage delta for the seven paths, new tests, raw bounded RED/GREEN/final gate outputs, hashes, and a report naming all retained-resource fixture cleanup. Record `.superpowers/sdd/startup-ownership-continuity-task-terminal.json` and task-named review/report artifacts; do not modify ROOT's ledger.
- [ ] Request independent source spec/quality review; ROOT owns final source reading, finite rerun, and acceptance. All worker execution handles must be terminal before custody returns. No commit or whole-continuity/setup/installed-readiness claim follows.

Planning handoff: this artifact and the target-binding plan are the only edited files for this planning turn. No implementation, tests, interpreter, linter, Git, network, installed/native, credential, clock/settings, device, or other runtime operation was executed. Current producer files and ROOT ledger remain untouched.
