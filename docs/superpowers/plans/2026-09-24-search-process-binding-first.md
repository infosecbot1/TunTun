# Search Process Binding First Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. ROOT must separately authorize runtime after source review.

**Goal:** Deny an actual controlled-search start unless its original native transaction belongs to the retained configured factory and database target under the exact genuinely acquired process lease.

**Architecture:** The service bridge forwards its already-owned original to a neutral process-binding port. A private bootstrap adapter validates acquired lease identity, exact async/sync/factory roots and the existing native SQLCipher path guard in the same start writer. This adds no connection, migration, replacement owner, restart authority or subject fallback.

**Tech Stack:** Existing Python 3.12 .venv, SQLCipher, SQLAlchemy, pytest and current original-transaction bridge.

## Global Constraints

- SOURCE ONLY until ROOT freezes and dispatches this complete plan and the process-fixture-roots appendix.
- Companion source freeze: `2026-09-24-search-process-fixture-roots.md`, SHA256 `da6d554768f32baa1e49b637b509600d34f869af7d4e88d77f6799b9f82271b7` (325 lines). Read and apply its complete scoped recipes with this plan.
- Cwd for all commands: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition.
- Keep all unrelated dirty files, accepted identity/capture/lease behavior and all existing negative native/cleanup assertions.
- No Git writes, dependency operations, downloads, network/provider, installed data/credentials, listener/native UI, robot or VPN.
- No migrations or sidecar reads/writes. Current isolated low-level subject compatibility remains unchanged; production still requires authentic exact-context capture. This is NOT durable subject binding completion.
- The acquired-lease acceptance is a prerequisite; do not edit lifecycle.py. Supported-API custody is the contract, not arbitrary private-descriptor tamper immunity.
- Same-process configured epoch is not durable restart completeness. Path/native identity does not grant restore, quiesce, profile deletion or cleanup-complete authority.
- Every real SQL status start, including isolated test composition, must configure the real process guard. Pure bridge_probe and read-only projection tests do not call start_in_uow and need no synthetic process proof.
- Original permit, worker claim, native acknowledgment, rollback and cleanup ownership stay unchanged.
- Baseline ROOT owns tests/integration/search/test_search_process_binding_baseline.py: observed source 89ce25eda0d88b56f4151a5bb9e54931837416b6654024311e87c95583eed9c8 after ROOT's cleanup-order correction. Its real held control and two behavioral REDs (released original; wrong configured database) were reconfirmed in1760b7 and retained in ROOT's baseline evidence. The companion appendix may extend only its scratch helper for genuine privacy-disabled composition; preserve all baseline assertions and record the final hash. Do not count earlier setup failures as RED.

---

## Task 1: Functional process/target guard and original start integration

**Production files:** create apps/core/src/tuntun_core/bootstrap/search_process_binding.py; modify only apps/core/src/tuntun_core/services/search/subject_binding.py (protocol/imports), services/search/status_writes.py (private configuration/forwarding), adapters/sqlcipher/search_status_repository.py (one start check), and bootstrap/container.py (real build/receiver wiring).

**Interfaces:** SearchProcessBindingPort.require_start(original, transaction, *, epoch); _SearchProcessBinding(*, lease, factory, database, epoch); bridge._configure_process_binding; worker.require_start_process.

- [ ] Preserve exact beforeimages and confirm baseline hash before editing. The already-observed existing-interface RED is the TDD baseline; new-interface tests below are supporting evidence, not substitute RED.
- [ ] Add the complete production code below, then fixture wiring and tests before running any broad gate.

### Original process and database-target adapter

Add the following neutral protocol to
`apps/core/src/tuntun_core/services/search/subject_binding.py` (imports `Protocol`
and `UnitOfWorkProtocol` are required):

```python
class SearchProcessBindingPort(Protocol):
    def require_start(
        self, original: object, transaction: UnitOfWorkProtocol, *, epoch: UUID
    ) -> None: ...
```

Protocol ellipsis is Python's complete protocol method declaration, not an omitted
implementation. Concrete bootstrap implementation follows in full.

Create `apps/core/src/tuntun_core/bootstrap/search_process_binding.py`:

```python
from __future__ import annotations

from pathlib import Path
from uuid import UUID

from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork, AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.restore_ownership import _require_restore_database_in_tx
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.bootstrap.lifecycle import CoreProcessLease
from tuntun_core.config.secure_paths import absolute_lexical_path
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol


class _SearchProcessBinding:
    def __init__(
        self, *, lease: CoreProcessLease, factory: AsyncUnitOfWorkFactory,
        database: Path, epoch: UUID,
    ) -> None:
        if type(lease) is not CoreProcessLease or type(factory) is not AsyncUnitOfWorkFactory:
            raise TypeError("search_process_binding_roots_required")
        if type(epoch) is not UUID or epoch.int ==0:
            raise TypeError("search_process_epoch_required")
        database = absolute_lexical_path(database)
        lease.require_held()
        if lease.path !=database.parent / "core-process.lock":
            raise PermissionError("search_process_database_root_mismatch")
        self._lease, self._factory = lease, factory
        self._database, self._epoch = database, epoch

    def require_start(
        self, original: object, transaction: UnitOfWorkProtocol, *, epoch: UUID
    ) -> None:
        self._lease.require_held()
        if (
            type(original) is not AsyncUnitOfWork or type(transaction) is not UnitOfWork
            or epoch !=self._epoch or original._sync is not transaction
            or original._engine is not self._factory._engine
            or transaction.engine is not self._factory._engine
            or original._executor is not self._factory._executor
            or original._transaction_lock is not self._factory._transaction_lock
            or self._factory._closing or self._factory._closed
        ):
            raise PermissionError("search_process_original_mismatch")
        # This existing primitive proves only actual tx/native/path identity.
        # It issues no restore fence or ownership/recovery capability.
        _require_restore_database_in_tx(transaction, database=self._database)
        self._lease.require_held()
```

No new connection is opened by verification. The actual original's NativeTerminal,
QualifiedSQLCipherConnection, DatabasePathGuard and PRAGMA main path agree; public
engine URL and caller UUID are not database-target proof. The bridge must supply
the original, not a caller argument to the writer.

### Bridge original and process configuration

In `services/search/status_writes.py`, import `SearchProcessBindingPort` alongside
existing subject types. Add `self._process_binding: SearchProcessBindingPort | None
= None` to the bridge constructor. Add these complete methods to `_SearchStatusBridge`:

```python
    def _configure_process_binding(self, binding: SearchProcessBindingPort) -> None:
        with self._lock:
            if binding is None or self._process_binding is not None or self._slot is not None:
                _reject()
            self._process_binding = binding

    def _require_start_process(
        self, permit: SearchStatusStartPermit, transaction: UnitOfWorkProtocol
    ) -> None:
        self._worker(permit, transaction, claiming=False)
        with self._lock:
            slot = self._slot
            if (
                slot is None or slot.start is not permit or slot.attempt is None
                or slot.attempt.original is None or self._process_binding is None
                or permit._process_epoch !=self.process_epoch
            ):
                _reject()
            original, binding = slot.attempt.original, self._process_binding
        binding.require_start(original, transaction, epoch=permit._process_epoch)
        self._worker(permit, transaction, claiming=False)
```

Add the forwarding method to `_WorkerFacet`:

```python
    def require_start_process(
        self, permit: SearchStatusStartPermit, transaction: UnitOfWorkProtocol
    ) -> None:
        self.__bridge._require_start_process(permit, transaction)
```

This configuration is private trusted composition, not a public generic registry.
No missing-binding fallback exists: all actual starts call the mandatory check.
The original is used synchronously and never returned to a caller or retained in
a second owner. All native acknowledgment/settlement remains unchanged.

In `bootstrap/container.py`, import `_SearchProcessBinding`; immediately after
the actual bridge is constructed in `_build...` and before status repository
construction, insert:

```python
                search_status_bridge._configure_process_binding(
                    _SearchProcessBinding(
                        lease=lease, factory=sqlcipher_uow_factory,
                        database=configured_state_root / _PRODUCTION_DATABASE_NAME,
                        epoch=process_epoch,
                    )
                )
```

The build already holds that exact actual lease. In `compose_controlled_search`,
after the existing status graph checks, require the receiver roots before any
new producer/workflow publication:

```python
        process = status._process_binding
        if (
            type(process) is not _SearchProcessBinding
            or process._lease is not self.core_process_lease
            or process._factory is not self.core.sqlcipher_uow_factory
            or process._epoch !=status.process_epoch
        ):
            raise TypeError("production_search_process_binding_required")
        process._lease.require_held()
```

In `install_simulated_guest_app`, immediately after the existing
`production search receiving root mismatch` check and before
`authority._binding_status()` or any context-provider allocation, insert the
same receiving-root check against the retained bridge:

```python
            process = self._search_status_bridge._process_binding
            if (
                type(process) is not _SearchProcessBinding
                or process._lease is not self.core_process_lease
                or process._factory is not self.core.sqlcipher_uow_factory
                or process._epoch != self._search_status_bridge.process_epoch
            ):
                raise TypeError("production_search_process_binding_required")
            process._lease.require_held()
```

The preceding receiving-root predicate already rejects a missing receiver bridge
via the exact authority/workflow/handoff root comparisons; add an explicit
`self._search_status_bridge is None` operand to that predicate so static narrowing
is direct. This is not a new acquisition, registration or producer reset. A
foreign precomposed runtime cannot omit the receiver's process check.

Actual target qualification occurs inside the first original native start writer,
not through an untrusted path string during composition. No `privacy_process_epoch`
test seam may turn a different UUID into restart-removal authority.

In apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py::start_in_uow insert exactly one line immediately after the existing subject_for_start call, before its subject branch and before coverage/household/watermark writes:

```python
        self._status.require_start_process(ownership, uow)
```

Do not change `if subject is not None`, subject expiry/generation/delete fencing, committed verification or any later writer in this prerequisite. The bridge already requires the authentic original worker and permit before the process check. Denial follows the existing genuine rollback path.

## Task 2: Preserve actual-SQL positive fixtures with one process root per database

**Files:** tests/integration/search/test_search_status_budget_writes.py, tests/fixtures/search_status_owned.py, tests/integration/search/test_search_status_mutations.py, tests/integration/search/test_search_status_bridge_transactions.py, tests/integration/search/test_search_status_workflow_shell.py, tests/fixtures/search_answer_path.py; four explicit alias sites and data-lifecycle module described below. Additional composed roots are specified completely in the companion 2026-09-24-search-process-fixture-roots.md.

- [ ] Apply the following process-only changes. Do not apply the later subject-capture appendix's async-owner conversion or subject fields.

### Shared database lifetime (complete replacement)

In `test_search_status_budget_writes.py`, add imports `sys`, dataclasses `field`, contextlib `suppress`
and `CoreProcessLease` from `tuntun_core.bootstrap.lifecycle`. Replace `_Database`
and `_database_at` with this code. Keep its existing `database` and
`alternate_database` fixtures unchanged.

```python
@dataclass(frozen=True, slots=True)
class _Database:
    engine: Engine
    factory: AsyncUnitOfWorkFactory
    path: Path
    process_lease: CoreProcessLease
    process_epoch: UUID
    additional_factories: list[AsyncUnitOfWorkFactory] = field(default_factory=list)
    additional_cleanup_tasks: list[asyncio.Task[None]] = field(default_factory=list)
    additional_cleanup_errors: list[BaseException] = field(default_factory=list)


_DATABASE_CUSTODY: list[dict[str, Any]] = []


@asynccontextmanager
async def _database_at(tmp_path: Path) -> AsyncIterator[_Database]:
    private = Path(os.path.realpath(tmp_path)) / "owned-budget"
    private.mkdir(mode=0o700)
    path = private / "status-budget.db"
    key = bytes(range(32))
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = path
    config.attributes["sqlcipher_key"] = key
    command.upgrade(config, "head")
    engine = create_sqlcipher_engine(path, key)
    custody: dict[str, Any] = {
        "engine": engine, "factory": None, "lease": None,
        "additional_factories": [], "shutdowns": [],
        "additional_cleanup_tasks": [],
        "additional_cleanup_errors": [],
    }
    _DATABASE_CUSTODY.append(custody)
    try:
        factory = AsyncUnitOfWorkFactory(engine)
        custody["factory"] = factory
        lease = CoreProcessLease.acquire(private / "core-process.lock")
        custody["lease"] = lease
        yield _Database(
            engine, factory, path, lease, uuid4(), custody["additional_factories"],
            custody["additional_cleanup_tasks"],
            custody["additional_cleanup_errors"],
        )
    finally:
        primary = sys.exception()
        try:
            if custody["additional_cleanup_errors"]:
                raise custody["additional_cleanup_errors"][0]
            for cleanup_task in custody["additional_cleanup_tasks"]:
                if not cleanup_task.done():
                    raise RuntimeError("search_database_owner_cleanup_pending")
                cleanup_task.result()
            factories = list(reversed(custody["additional_factories"]))
            if custody["factory"] is not None:
                factories.append(custody["factory"])
            for owned_factory in factories:
                coroutine = owned_factory.aclose()
                try:
                    shutdown = asyncio.create_task(coroutine)
                except BaseException:
                    coroutine.close()
                    raise
                custody["shutdowns"].append(shutdown)
                done, _ = await asyncio.wait({shutdown}, timeout=10)
                if shutdown not in done:
                    raise RuntimeError("search_database_shutdown_pending")
                shutdown.result()
                assert not owned_factory.terminal_cleanup_quarantined
                assert owned_factory._active_owner is None
                assert not owned_factory._transaction_lock.locked()
            engine.dispose()
            # Scratch deletion is still under the original held process lease;
            # no supported competing acquisition can intervene before unlink.
            if custody["lease"] is not None:
                custody["lease"].require_held()
                for candidate in (path, Path(f"{path}-wal"), Path(f"{path}-shm")):
                    candidate.unlink(missing_ok=True)
                custody["lease"].release_after_shutdown()
        except BaseException as cleanup:
            if primary is None:
                raise
            with suppress(BaseException):
                BaseException.add_note(primary, f"search database cleanup: {type(cleanup).__name__}")
        else:
            _DATABASE_CUSTODY.remove(custody)
```

No lock-file unlink. Pending shutdown/native uncertainty retains exact task,
factory, engine, lease and scratch path; no second cleanup task or guessed success.
If acquisition itself fails before a lease is returned, the newly created
factory/engine are disposed but database files are not deleted without acquired
custody. The held lock file stays as an ordinary reusable lock file after release.

### Shared owner (keep synchronous API)

In `tests/fixtures/search_status_owned.py`, import `_SearchProcessBinding` from
`tuntun_core.bootstrap.search_process_binding`. Replace its single bridge
construction with:

```python
    bridge = _SearchStatusBridge(process_epoch=database.process_epoch, clock=clock)
    bridge._configure_process_binding(_SearchProcessBinding(
        lease=database.process_lease, factory=database.factory,
        database=database.path, epoch=database.process_epoch,
    ))
```

No other change to `_owner`, manual tracker admission, `_Owner` fields or route
recipes in this process-only task. Its observer `original_factory` still returns
the exact actual original from `database.factory`.

### Local mutation database and owner

In `tests/integration/search/test_search_status_mutations.py`, import `_Database`
and `_database_at` from `test_search_status_budget_writes`; delete the local
two-field `_Database` definition and replace only `_scratch_database`:

```python
@asynccontextmanager
async def _scratch_database(tmp_path: Path, name: str) -> AsyncIterator[_Database]:
    root = Path(os.path.realpath(tmp_path)) / name
    root.mkdir(mode=0o700)
    async with _database_at(root) as database:
        yield database
```

Keep `database`/`other_database` fixture names and all positive/negative assertions.
No test asserts the old scratch basename. Remove now-unused imports `Engine`,
Alembic `command`/`Config`, `create_sqlcipher_engine` and
`AsyncUnitOfWorkFactory` only where no remaining references exist. Add the same
`_SearchProcessBinding` import. Change `_owner` signature to:

```python
def _owner(
    database: _Database, budget_evidence: BudgetEvidenceService,
    *, household_id: UUID | None = None,
) -> Iterator[_Owner]:
```

Inside it use the exact bridge construction/configuration block above. In this
one file replace every `_owner(budget_evidence` with
`_owner(database, budget_evidence`, including both operands of combined contexts.
These exact replacements change only the real database root supplied at setup;
wrong-original tests still use their separate genuine `other_database` original.

### Receipt bridge owners, leaving pure bridge-probe tests unchanged

In `test_search_status_bridge_transactions.py::receipt_database`, replace
`yield _Database(source_database.engine, source_database.factory)` with:

```python
        yield source_database
```

Change only that fixture's return annotation to `AsyncIterator[Any]` because the
real source database has additional retained root fields. Keep the local
two-field `_Database` and the `database` probe-only fixture unchanged. Add
`_SearchProcessBinding` import; in `_receipt_owner` use the exact bridge block
above. Its six callers, receipt cursor builder, four-turn bridge turnover,
manual tracker lifecycle and all negative cleanup assertions stay unchanged.
The pure `_owner()` issues bridge_probe candidates without SQL status start; it
does not get a fake process guard.

### Workflow and actual answer fixtures

Add `_SearchProcessBinding` import in
`tests/integration/search/test_search_status_workflow_shell.py`; replace `_case`'s
bridge construction with:

```python
    bridge = _SearchStatusBridge(process_epoch=database.process_epoch, clock=route_clock)
    bridge._configure_process_binding(_SearchProcessBinding(
        lease=database.process_lease, factory=database.factory,
        database=database.path, epoch=database.process_epoch,
    ))
```

In `tests/fixtures/search_answer_path.py`, add the same import. Set
`privacy = PrivacyAuthorityStore(database.process_epoch)` instead of a newly
generated unrelated epoch. Immediately after the existing bridge construction:

```python
    bridge._configure_process_binding(_SearchProcessBinding(
        lease=database.process_lease, factory=factory,
        database=database.path, epoch=database.process_epoch,
    ))
```

No context producer is configured by this prerequisite. The accepted binding
tests retain their real replacement admission/producer setup and are not made to
rebind an already configured subject issuer.

### Four existing factory-only shared owners

Add this import in `tests/unit/budget/test_boundaries.py`,
`tests/integration/search/test_search_budget.py`, and
`tests/integration/search/test_search_accounting_verification.py` and export
`search_database` via each module's `__all__`:

```python
from tests.integration.search.test_search_status_budget_writes import database as search_database
```

In exactly these definitions replace parameter `async_uow_factory` with
`search_database`:

```text
tests/unit/budget/test_boundaries.py::test_web_search_budget_requires_exact_current_provider_review_purpose
tests/unit/budget/test_boundaries.py::test_web_search_budget_uses_real_provider_review_price_and_inserts_reservation
tests/integration/search/test_search_budget.py::test_search_call_count_is_server_issued_and_exactly_one
tests/integration/search/test_search_accounting_verification.py::source_case
```

First body statement becomes `async_uow_factory = search_database.factory`.
Replace only their four `database = SimpleNamespace(factory=async_uow_factory)`
lines with `database = search_database`. Keep synchronous `_owner` calls and
all existing subject/context inputs in this prerequisite. Remove imports only
if now genuinely unused. No broad provider-route fixture change.

### Data lifecycle's same-factory source chain

In `tests/integration/data_lifecycle/test_profile_search_integrity.py`, add:

```python
from tests.integration.search.test_search_status_budget_writes import database as search_database

__all__ = ["search_database"]


@pytest.fixture
def route_database(search_database):
    return search_database


@pytest.fixture
def async_uow_factory(route_database):
    return route_database.factory
```

These module-local overrides retain every test's existing factory and engine
observer correspondence. Existing provider price/catalog fixtures remain intact.
Add required keyword `database: Any` to `_source_chain`, remove its
`database = SimpleNamespace(factory=async_uow_factory)` statement, and replace it
with `assert database.factory is async_uow_factory`. Every one of the 12 calls
already has a `route_database` parameter in scope; add exactly this argument to
every `_source_chain(` invocation (including the two in the combined context):

```python
        database=route_database,
```

Keep `SimpleNamespace`: this module still uses it for a ledger object. Keep all route removal/deletion
assertions and existing signed source construction unchanged.

## Task 3: Focused actual-native guard regressions

**Create:** `tests/integration/search/test_search_process_binding.py`.

These supplementary cases exercise real SQLCipher originals and genuine lease
acquisition. They run only after the full guard and fixture code is present.
The existing production baseline's two actual behavioral REDs remain primary.

```python
from __future__ import annotations

from copy import copy
from uuid import uuid4

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.bootstrap.search_process_binding import _SearchProcessBinding

from tests.integration.search.test_search_status_budget_writes import database

__all__ = ["database"]
pytestmark = pytest.mark.asyncio


def _binding(database):
    return _SearchProcessBinding(
        lease=database.process_lease, factory=database.factory,
        database=database.path, epoch=database.process_epoch,
    )


async def test_same_original_target_is_read_only_and_opens_no_verification_connection(
    database, monkeypatch,
):
    binding = _binding(database)
    async with database.factory() as original:
        def forbidden():
            raise AssertionError("process verification opened a second connection")

        with monkeypatch.context() as patch:
            patch.setattr(database.engine, "connect", forbidden)
            def verify(tx):
                before = tx.exec_driver_sql("SELECT total_changes()").scalar_one()
                binding.require_start(original, tx, epoch=database.process_epoch)
                assert tx.exec_driver_sql("SELECT total_changes()").scalar_one() == before
            await original.run_sync(verify)
        await original.rollback()
    assert original.terminal_release_complete
    assert original.transaction_outcome.state == "rolled_back"
    database.process_lease.require_held()


async def test_same_engine_other_actual_factory_original_is_not_the_configured_original(database):
    binding = _binding(database)
    foreign = AsyncUnitOfWorkFactory(database.engine)
    # Retain before first native entry. The database fixture must prove BOTH
    # factories terminal before disposing their shared engine or releasing lease.
    database.additional_factories.append(foreign)
    assert foreign._engine is database.factory._engine
    assert foreign._executor is not database.factory._executor
    async with foreign() as original:
        with pytest.raises(PermissionError, match="^search_process_original_mismatch$"):
            await original.run_sync(lambda tx: binding.require_start(
                original, tx, epoch=database.process_epoch,
            ))
        await original.rollback()
    assert original.terminal_release_complete
    database.process_lease.require_held()


async def test_copied_genuine_acquisition_cannot_configure_process_authority(database):
    copied = copy(database.process_lease)
    with pytest.raises(RuntimeError, match="^core_process_lease_not_held$"):
        _SearchProcessBinding(
            lease=copied, factory=database.factory, database=database.path,
            epoch=database.process_epoch,
        )
    database.process_lease.require_held()


async def test_wrong_epoch_or_closed_original_does_not_reuse_held_process_authority(database):
    binding = _binding(database)
    async with database.factory() as original:
        with pytest.raises(PermissionError, match="^search_process_original_mismatch$"):
            await original.run_sync(lambda tx: binding.require_start(original, tx, epoch=uuid4()))
        await original.rollback()
    assert original.terminal_release_complete
    async with database.factory() as current:
        with pytest.raises(PermissionError, match="^search_process_original_mismatch$"):
            await current.run_sync(lambda tx: binding.require_start(
                original, tx, epoch=database.process_epoch,
            ))
        await current.rollback()
    database.process_lease.require_held()
```

Append these two integration cases to the existing local mutation module, where
all referenced helpers already exist and `_owner` now receives the real database:

```python
async def test_actual_start_requires_configured_process_guard_before_sql_mutation(
    database, budget_evidence,
):
    with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        bridge = owner.handoff.status
        retained = bridge._process_binding
        assert type(retained) is _SearchProcessBinding
        # Negative-only adversarial removal, not synthetic positive authority.
        bridge._process_binding = None
        try:
            await _reject(database, owner, owner.start, lambda tx: _start_write(tx, owner))
        finally:
            bridge._process_binding = retained
        assert owner.record.status.cursor is None
        database.process_lease.require_held()


async def test_live_process_guard_cannot_be_reconfigured_by_current_owner(
    database, budget_evidence,
):
    with _owner(database, budget_evidence) as owner:
        bridge = owner.handoff.status
        retained = bridge._process_binding
        with pytest.raises(PermissionError):
            bridge._configure_process_binding(_SearchProcessBinding(
                lease=database.process_lease, factory=database.factory,
                database=database.path, epoch=database.process_epoch,
            ))
        assert bridge._process_binding is retained
        await _install(database, owner)
        key = await _start(database, owner)
        assert key == owner.record.status.cursor.key
```

These new cases may not replace an existing positive test with denial. The primary
baseline, current mutation positives, shared financial route tests, committed
readback, and both production engine compositions remain required GREEN gates.

## Task 4: Finite verification and honest handback

- [ ] Read the complete companion process-fixture-roots appendix before changes.
  Apply its real composed root changes as part of this same activation. Its
  `_status_graph` consumers and guest receiving-root cases are not optional.
- [ ] Source-check the final scoped diff before execution. Do not run an incomplete
  fixture conversion and interpret setup errors as behavioral RED/GREEN.
- [ ] Run these exact finite groups, stopping at the first unexpected failure for
  ROOT's source checkpoint. A known warning is not a failure; do not weaken a
  native/coverage assertion to accommodate the guard.

Existing `.venv` only; execute from the required workdir. The wrapper kills and
joins its own bounded process group on timeout/interruption; it does not poll or
terminate unrelated processes. No file is written by this shell declaration.

```sh
bounded() {
  .venv/bin/python -c '
import os, signal, subprocess, sys
def interrupted(signum, frame):
    raise KeyboardInterrupt
signal.signal(signal.SIGTERM, interrupted)
child_env = dict(os.environ, TMPDIR="/private/tmp", PYTHONDONTWRITEBYTECODE="1")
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

Primary existing-interface baseline plus four native tests and two start tests:

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_search_process_binding_baseline.py \
  tests/integration/search/test_search_process_binding.py \
  tests/integration/search/test_search_status_mutations.py::test_actual_start_requires_configured_process_guard_before_sql_mutation \
  tests/integration/search/test_search_status_mutations.py::test_live_process_guard_cannot_be_reconfigured_by_current_owner
```

Expected9 PASS (3 original baseline parameter nodes,4 native,2 mutation), no source
or accounting writes on either denied baseline. The held control still writes
the genuine starting projection through the actual production original.

Local original/transaction and retained readback compatibility:

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_search_status_mutations.py::test_real_admitted_start_allocates_once_and_selection_is_read_only \
  tests/integration/search/test_search_status_mutations.py::test_start_rollback_same_permit_retry_allocates_sequence_one \
  tests/integration/search/test_search_status_mutations.py::test_worker_of_other_real_transaction_cannot_allocate \
  tests/integration/search/test_search_status_workflow_shell.py::test_real_start_then_decision_originals_and_acknowledged_rows \
  tests/integration/search/test_search_status_bridge_transactions.py::test_real_finish_seals_one_completion_permit_and_acknowledgment_gates_replacement \
  tests/integration/search/test_search_status_bridge_transactions.py::test_bounded_turnover_clears_retired_slot_and_never_revives_stale_permits \
  tests/integration/search/test_search_status_start_replay.py::test_start_replay_after_own_or_later_ack_is_exact_and_read_only
```

Shared financial/route/answer and all four factory-only root cases:

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_search_status_budget_writes.py::test_public_service_binds_every_real_financial_outcome \
  tests/integration/search/test_search_status_budget_writes.py::test_status_cas_failure_rolls_back_already_written_source_binding_and_warning \
  tests/integration/search/test_search_status_route_writes.py::test_route_source_index_current_commit_and_exit_before_delivery \
  tests/integration/search/test_search_status_answer_shells.py::test_lost_commit_delivery_acknowledges_only_after_full_exit \
  tests/unit/budget/test_boundaries.py::test_web_search_budget_requires_exact_current_provider_review_purpose \
  tests/unit/budget/test_boundaries.py::test_web_search_budget_uses_real_provider_review_price_and_inserts_reservation \
  tests/integration/search/test_search_budget.py::test_search_call_count_is_server_issued_and_exactly_one \
  tests/integration/search/test_search_accounting_verification.py::test_genuine_route_less_states
```

The three factory-only direct tests already pass before this change (ROOT1ada17,
source evidence `.superpowers/sdd/search-process-binding-shared-before-terminal.json`).
They must remain positive tests, not process-denial assertions.

Data-lifecycle same-source and accepted shared subject semantics:

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/data_lifecycle/test_profile_search_integrity.py::test_genuine_target_settled_graph_is_retained_evidence \
  tests/integration/data_lifecycle/test_profile_search_integrity.py::test_complete_unrelated_graph_passes_and_preserves_exact_source_bytes \
  tests/integration/search/test_search_subject_binding.py
```

Run the companion appendix's exact graph, guest, budget-drain and two privacy
node commands next; do not replace them with directory-wide test discovery.
All commands must terminate before handback. Static gates cover each changed
production/fixture/test path in this plan and the companion manifest. The exact
production strict type gate is:

```sh
bounded .venv/bin/mypy --strict --no-incremental --cache-dir=/dev/null \
  apps/core/src/tuntun_core/bootstrap/search_process_binding.py \
  apps/core/src/tuntun_core/bootstrap/container.py \
  apps/core/src/tuntun_core/services/search/subject_binding.py \
  apps/core/src/tuntun_core/services/search/status_writes.py \
  apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
```

- [ ] Keep verbatim raw command/result/poll objects, every failure and corrective
  source checkpoint. Preserve exact beforeimages, regenerate task-only diff and
  final SHA256 manifest, and report all runtime handles terminal. No Git commit.
- [ ] Request independent source review against these bounded invariants. ROOT
  performs fresh final verification after explicit runtime return.
- [ ] Report only process/target start binding achieved. Durable sidecar migration,
  legacy unresolved linkage, authenticated historical projection reads, actual
  last-owner retention/removal and restart/deletion authority remain separate.

## Self-review boundary

Source self-review is complete for the five production paths, the24-path combined
manifest, real fixture/API names, complete new test bodies and exact finite
commands. ROOT independently checked the existing selected nodes. No runtime was
executed by the author for this plan; expected test results are not observations.

The guard uses the retained factory original, native guard/path and genuine lease;
no raw UUID/path/engine URL grants authority. Rechecking lease before and after
the synchronous check establishes held authority at those checks, not a new
shutdown exclusion or promise against arbitrary private-FD tampering. This slice
does not change the supported release protocol. Existing owned shutdown/native
uncertainty remains authoritative.

The source-only author must freeze this plan together with its exact companion
hash and complete Ruff path manifest before dispatch. No production claim follows
from this planning artifact alone.

### Exact combined24-path static and hash manifest

The complete activation includes5 production and19 fixture/test files. Only the
new bootstrap guard and focused test module are new files; preserve beforeimages
of the remaining22. The baseline's only change is the explicit companion helper
extension; its three behavioral assertions remain unchanged. No sidecar/migration
or accepted lifecycle.py edit is in this manifest.

```sh
process_paths=(
  apps/core/src/tuntun_core/bootstrap/search_process_binding.py
  apps/core/src/tuntun_core/bootstrap/container.py
  apps/core/src/tuntun_core/services/search/subject_binding.py
  apps/core/src/tuntun_core/services/search/status_writes.py
  apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
  tests/integration/search/test_search_process_binding.py
  tests/integration/search/test_search_status_budget_writes.py
  tests/fixtures/search_status_owned.py
  tests/integration/search/test_search_status_mutations.py
  tests/integration/search/test_search_status_bridge_transactions.py
  tests/integration/search/test_search_status_workflow_shell.py
  tests/fixtures/search_answer_path.py
  tests/unit/budget/test_boundaries.py
  tests/integration/search/test_search_budget.py
  tests/integration/search/test_search_accounting_verification.py
  tests/integration/data_lifecycle/test_profile_search_integrity.py
  tests/integration/search/test_search_status_graph.py
  tests/integration/search/test_search_process_binding_baseline.py
  tests/integration/search/test_controlled_search_workflow_composition.py
  tests/integration/search/test_search_operation_budget_drain.py
  tests/integration/privacy/global_reconciliation_support.py
  tests/integration/privacy/test_global_reconciliation_runtime.py
  tests/integration/privacy/test_transport_reconciliation.py
  tests/integration/api/test_guest_bootstrap.py
)
bounded .venv/bin/ruff check "${process_paths[@]}"
bounded .venv/bin/ruff format --check "${process_paths[@]}"
shasum -a 256 "${process_paths[@]}"
```

Use Ruff autofix/format only for task-owned imports and changed blocks/new files.
If a whole-file format check exposes unrelated preexisting formatting, checkpoint
ROOT before rewriting it. Type/import/wrapping fixes that preserve the frozen
behavior are mechanical; changed expected errors, cleanup semantics or assertions
require source checkpoint.

The companion's exact composition/cancellation gates, using the same wrapper:

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_search_status_graph.py \
  tests/integration/search/test_controlled_search_workflow_composition.py::test_first_pass_commitment_is_exact_before_web_mode_policy_decides
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_search_operation_budget_drain.py \
  tests/integration/privacy/test_global_reconciliation_runtime.py::test_controlled_search_pending_handoff_is_covered_before_budget_scan \
  tests/integration/privacy/test_transport_reconciliation.py::test_adapter_cancellation_closes_real_controlled_search_owner
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/api/test_guest_bootstrap.py::test_production_container_composes_controlled_search_runtime_and_installs_routes \
  tests/integration/api/test_guest_bootstrap.py::test_controlled_search_first_pass_receives_production_web_search_breaker \
  tests/integration/api/test_guest_bootstrap.py::test_controlled_search_composition_rolls_back_active_canceller_on_adapter_failure
```
