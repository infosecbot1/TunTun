# Original full-release observation implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox syntax for tracking.

**Goal:** Expose existing native full-release evidence without altering transaction semantics, enabling exact retained-original cleanup acknowledgment.

**Architecture:** Add a separate read-only observer protocol and native property over the already-existing completion bit. Verify every relevant pre-entry and entered-release state using real native transactions; do not introduce a search cleanup consumer in this prerequisite.

**Tech Stack:** Python 3.12, existing SQLCipher/SQLAlchemy, asyncio, pytest.

## Global Constraints

- Existing isolated worktree and venv only; source/offline only.
- Preserve dirty work. All source/test edits use apply_patch. No Git writes or commits.
- One named runtime owner. No install/sync/download/network/installed state/Keychain/provider/native capture/Reachy/VPN operations.
- Preserve TransactionOutcome fields, states, None behavior and native commit/rollback/cleanup ordering.
- Do not add the observer to UnitOfWorkProtocol, AsyncUnitOfWorkProtocol or TransactionOutcomeSource.
- Real native SQLCipher/locks/original-task recovery; no fabricated positive outcome, fake lock or test-task adoption of another task's transaction.
- Full release is not commit proof and does not upgrade unknown outcomes or create write authority.

### Task 1: Expose and verify native original full-release observation

**Files:**
- Modify `apps/core/src/tuntun_core/services/transactions/protocols.py`.
- Modify `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py`.
- Modify `tests/integration/storage/test_transaction_outcomes.py`.
- Modify only the existing `test_entry_failure_retains_live_writer_when_cleanup_cannot_close` in `tests/integration/storage/test_async_transactions.py`.
- Report `.superpowers/sdd/search-original-release-task-1-report.md`; complete before-relative diff `.superpowers/sdd/search-original-release-task-1.diff`.

Binding constraints for the extracted task brief:
- Existing isolated worktree and venv only; source/offline only.
- Preserve dirty work. All source/test edits use apply_patch. No Git writes or commits.
- One named runtime owner. No install/sync/download/network/installed state/Keychain/provider/native capture/Reachy/VPN operations.
- Preserve TransactionOutcome fields, states, None behavior and native commit/rollback/cleanup ordering.
- Do not add the observer to UnitOfWorkProtocol, AsyncUnitOfWorkProtocol or TransactionOutcomeSource.
- Real native SQLCipher/locks/original-task recovery; no fabricated positive outcome, fake lock or test-task adoption of another task's transaction.
- Full release is not commit proof and does not upgrade unknown outcomes or create write authority.

**Interfaces:** Add runtime-checkable `AsyncUnitOfWorkReleaseSource` with the read-only bool property `terminal_release_complete`; native `AsyncUnitOfWork` exposes the existing bit. No existing write or outcome interface changes.

- [ ] **Step 1: Write native regression tests before production code.**

Root preserves exact before-copies of all four files under
`.superpowers/sdd/search-original-release-before-task1-20260923/` before transfer.
Use these copies, not HEAD, for the final delta. The following preparation is
fully root-read (ccb359/10b170/07c128) and its code/additions are adopted for this
task, with this one root clarification: in its assertion helper, obtain the
property using `getattr(source, "terminal_release_complete", None)`, then retain
the exact bool/value assertions. This makes missing observation an assertion
RED rather than a collection failure. Its historical "source-only/not released"
preface describes preparation provenance; this plan releases these tests.

The new real-BEGIN contention seam must be exercised. If installed native
behavior needs a small test-only adjustment, preserve the actual competing
native writer and real failed BEGIN; report the change and evidence. Never
substitute a fake outcome, change production semantics or weaken assertions.

Root independently re-read native entry/exit, factory owner callbacks, real
UnitOfWork, NullPool engine and test fixtures. Baseline native outcomes37passed,
1inherited LangChain warning5.04s (74d160/ba99b3). Existing source assertions and
all original test cases stay intact.

#### Adopted exact native test code and insertion locations

# Native original-release observation: test preparation

2026-09-23. Source-only candidate code for the adopted
`docs/superpowers/specs/2026-09-23-search-original-release-observation-design.md`.
Only this preparation document was written. Production and test modules were not
edited; no test, Python, static checker, network or Git command was run. Root owns
the implementation plan, runtime release and execution.

## Intended test-module changes

Put the four new test functions below in
`tests/integration/storage/test_transaction_outcomes.py`. Add these imports there:

```python
from sqlalchemy import event
from tuntun_core.adapters.sqlcipher import async_unit_of_work as async_uow_module
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
```

The factory import block replaces the existing factory-only import. Existing imports,
`MigratedDatabase`, `_WAIT_SECONDS`, `_outcome`, `_assert_outcome`, `_insert`,
`_drain_cancelled_task` and `support` remain usable. Add this small assertion helper:

```python
def _assert_release_complete(source: AsyncUnitOfWork, expected: bool) -> None:
    value = source.terminal_release_complete
    assert type(value) is bool
    assert value is expected
```

The new accessor is first accessed inside a test/helper body, not during module
collection. Each candidate begins with an observation assertion before introducing
its fault or owned transaction. Missing API should fail at that assertion, while
the existing `aclose()` still provides cleanup in `finally`.

## Extend protocol/close-before-entry coverage

In `test_outcome_source_is_separate_from_existing_protocols`, retain every existing
assertion and replace the final four lines in its `try` (the initial None assertion
through the post-close None assertion) with:

```python
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, False)
        assert "terminal_release_complete" not in vars(protocols.UnitOfWorkProtocol)
        assert "terminal_release_complete" not in vars(protocols.AsyncUnitOfWorkProtocol)
        assert "terminal_release_complete" not in vars(protocols.TransactionOutcomeSource)
        assert isinstance(pending, protocols.AsyncUnitOfWorkReleaseSource)
        assert not isinstance(sync, protocols.AsyncUnitOfWorkReleaseSource)
        assert not isinstance(object(), protocols.AsyncUnitOfWorkReleaseSource)

        descriptor = vars(AsyncUnitOfWork)["terminal_release_complete"]
        assert isinstance(descriptor, property)
        assert descriptor.fset is None
        with pytest.raises(AttributeError):
            setattr(pending, "terminal_release_complete", True)
        _assert_release_complete(pending, False)

        # A real sync constructor already owns an identity; the async original
        # has never allocated a sync UoW and must not acquire one by observing it.
        sync_constructed = _assert_outcome(sync, "not_started", False)
        await pending.aclose()
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, True)
        await pending.aclose()
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, True)
        with pytest.raises(RuntimeError, match="closed"):
            await pending.__aenter__()
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, True)
        sync.close()
        _assert_outcome(sync, "not_started", True, sync_constructed.transaction_id)
```

This preserves the documented None contract and separately proves that a native
sync `not_started` observation has a real non-nil UUID. No outcome is constructed
by the test.

## New: cancellation while another native original owns the writer

```python
@pytest.mark.asyncio
async def test_cancelled_lock_wait_reports_release_without_releasing_holder(
    migrated_database: MigratedDatabase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_database.engine)
    holder = factory()
    pending = factory()
    waiting = asyncio.Event()
    original_guard = pending._entry_guard
    original_claim = pending._claim_owner
    constructors = 0
    claims = 0
    cleanup_tasks: list[asyncio.Task[object] | None] = []
    entering: asyncio.Task[None] | None = None

    def counted_constructor(engine: object) -> UnitOfWork:
        nonlocal constructors
        constructors += 1
        assert engine is migrated_database.engine
        return UnitOfWork(migrated_database.engine)

    def counted_claim() -> None:
        nonlocal claims
        claims += 1
        original_claim()

    def signal_before_wait() -> None:
        original_guard()
        waiting.set()

    async def enter_and_close() -> None:
        try:
            await pending.__aenter__()
            raise AssertionError("pending entered while holder still owned writer lock")
        except asyncio.CancelledError:
            # This catch runs after native __aenter__ has settled its lock-wait
            # cancellation, and before this same task performs explicit close.
            assert pending.transaction_outcome is None
            _assert_release_complete(pending, False)
            assert pending._task_owner is None
            assert pending._terminal_closed
            raise
        finally:
            cleanup_tasks.append(asyncio.current_task())
            await pending.aclose()

    try:
        _assert_release_complete(pending, False)
        await holder.__aenter__()
        holder_identity = _assert_outcome(holder, "active", False).transaction_id
        owner = asyncio.current_task()
        assert factory._active_owner is owner
        assert factory._transaction_lock.locked()

        # Install constructor observation after the real holder has entered.
        monkeypatch.setattr(async_uow_module, "UnitOfWork", counted_constructor)
        pending._claim_owner = counted_claim
        pending._entry_guard = signal_before_wait
        entering = asyncio.create_task(enter_and_close())
        async with asyncio.timeout(_WAIT_SECONDS):
            await waiting.wait()

        # The guard has no await. Before this test task resumes, the entry task
        # reaches the real locked asyncio.Lock.acquire() and suspends there.
        assert not entering.done()
        assert pending._task_owner is entering
        assert pending._sync is None
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, False)
        assert constructors == claims == 0
        with pytest.raises(RuntimeError, match="owning task"):
            await pending.aclose()

        entering.cancel()
        async with asyncio.timeout(_WAIT_SECONDS):
            with pytest.raises(asyncio.CancelledError):
                await entering
        assert cleanup_tasks == [entering]
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, True)
        assert pending._task_owner is None and pending._sync is None
        assert not pending._owns_lock and not pending._owner_claimed
        assert constructors == claims == 0

        # Completion means release of pending's own resources. It must not
        # mean that the shared lock or another original's authority is free.
        assert factory._transaction_lock.locked()
        assert factory._active_owner is owner
        assert holder._owns_lock and holder._owner_claimed
        _assert_outcome(holder, "active", False, holder_identity)
        _assert_release_complete(holder, False)
        await holder.rollback()
        await holder.aclose()
        _assert_outcome(holder, "rolled_back", True, holder_identity)
        _assert_release_complete(holder, True)
    finally:
        try:
            if entering is not None:
                if not entering.done():
                    entering.cancel()
                await _drain_cancelled_task(entering)
            else:
                # No entry task ever existed, so this original is unowned.
                await pending.aclose()
        finally:
            await holder.aclose()
            async with asyncio.timeout(_WAIT_SECONDS):
                await factory.aclose()
```

This uses no fake lock or scheduling sleep. The real holder and its close stay in
the test task; pending entry and cleanup stay in the entry task. The test-task
`pending.aclose()` call while entry waits is solely a negative ownership probe.

## New: distinguish owner-claim failure from sync-constructor failure

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("failure_stage", ("claim", "constructor"))
async def test_preallocation_failure_releases_only_authority_it_claimed(
    migrated_database: MigratedDatabase,
    monkeypatch: pytest.MonkeyPatch,
    failure_stage: str,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_database.engine)
    pending = factory()
    failure = RuntimeError(f"synthetic preallocation {failure_stage} failure")
    original_claim = pending._claim_owner
    original_release = pending._release_owner
    claims = 0
    releases = 0
    constructors = 0

    def claim() -> None:
        nonlocal claims
        claims += 1
        assert factory._transaction_lock.locked()
        assert pending._owns_lock
        if failure_stage == "claim":
            raise failure
        original_claim()

    def release() -> None:
        nonlocal releases
        releases += 1
        assert factory._active_owner is asyncio.current_task()
        assert pending._owner_claimed
        assert factory._transaction_lock.locked()
        original_release()

    def fail_constructor(engine: object) -> UnitOfWork:
        nonlocal constructors
        constructors += 1
        assert engine is migrated_database.engine
        assert failure_stage == "constructor"
        assert factory._active_owner is asyncio.current_task()
        assert pending._owner_claimed
        assert pending._sync is None
        raise failure

    try:
        _assert_release_complete(pending, False)
        pending._claim_owner = claim
        pending._release_owner = release
        monkeypatch.setattr(async_uow_module, "UnitOfWork", fail_constructor)
        with pytest.raises(RuntimeError) as raised:
            await pending.__aenter__()
        assert raised.value is failure
        assert claims == 1
        assert constructors == int(failure_stage == "constructor")
        assert releases == int(failure_stage == "constructor")
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, True)
        assert pending._sync is None and pending._task_owner is None
        assert not pending._owns_lock and not pending._owner_claimed
        assert not factory._transaction_lock.locked()
        assert factory._active_owner is None
        await pending.aclose()
        await pending.aclose()
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, True)
        assert releases == int(failure_stage == "constructor")
        assert support._household_count(migrated_database.engine) == 0
    finally:
        pending._claim_owner = original_claim
        pending._release_owner = original_release
        await pending.aclose()
        async with asyncio.timeout(_WAIT_SECONDS):
            await factory.aclose()
```

The constructor fault replaces only the construction call with an exception: it
does not return a fake unit or outcome. Claim success uses the native callback;
release delegates to the native callback. Claim failure never calls that release.
There is no worker submission because entry cannot reach native sync allocation.

## New: preallocation source-release failure remains incomplete after unlock

```python
@pytest.mark.asyncio
async def test_preallocation_source_release_failure_requires_original_task_retry(
    migrated_database: MigratedDatabase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_database.engine)
    pending = factory()
    entry_failure = RuntimeError("synthetic original constructor failure")
    release_failure = RuntimeError("synthetic original source-release failure")
    original_release = pending._release_owner
    original_sources = pending._release_result_sources_after_unlock
    release_calls = 0
    source_calls = 0

    def fail_constructor(engine: object) -> UnitOfWork:
        assert engine is migrated_database.engine
        assert factory._active_owner is asyncio.current_task()
        assert pending._owner_claimed
        raise entry_failure

    def release_owner() -> None:
        nonlocal release_calls
        release_calls += 1
        original_release()

    def fail_sources_once() -> None:
        nonlocal source_calls
        source_calls += 1
        assert pending.transaction_outcome is None
        assert pending._sync is None
        assert not pending._owns_lock and not pending._owner_claimed
        assert not factory._transaction_lock.locked()
        assert factory._active_owner is None
        assert pending._task_owner is asyncio.current_task()
        _assert_release_complete(pending, False)
        if source_calls == 1:
            raise release_failure
        original_sources()

    try:
        _assert_release_complete(pending, False)
        monkeypatch.setattr(async_uow_module, "UnitOfWork", fail_constructor)
        pending._release_owner = release_owner
        pending._release_result_sources_after_unlock = fail_sources_once
        with pytest.raises(RuntimeError) as raised:
            await pending.__aenter__()
        assert raised.value is entry_failure
        assert (
            "additional async unit-of-work cleanup failure (ownership release)"
            in raised.value.__notes__
        )
        assert "synthetic original source-release failure" not in " ".join(
            raised.value.__notes__
        )
        assert release_calls == source_calls == 1
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, False)
        assert pending._terminal_closed
        assert pending._sync is None
        assert pending._task_owner is asyncio.current_task()
        assert not factory._transaction_lock.locked()
        assert factory._active_owner is None

        async def foreign_retry() -> None:
            with pytest.raises(RuntimeError, match="owning task"):
                await pending.aclose()

        async with asyncio.timeout(_WAIT_SECONDS):
            await asyncio.create_task(foreign_retry())
        assert release_calls == source_calls == 1
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, False)
        assert pending._task_owner is asyncio.current_task()

        await pending.aclose()
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, True)
        assert source_calls == 2 and release_calls == 1
        assert pending._task_owner is None
        assert not pending._result_sources_until_unlock
        assert not pending._captured_sources_until_unlock
        await pending.aclose()
        assert source_calls == 2 and release_calls == 1
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, True)
    finally:
        pending._release_owner = original_release
        pending._release_result_sources_after_unlock = original_sources
        await pending.aclose()
        async with asyncio.timeout(_WAIT_SECONDS):
            await factory.aclose()
```

No worker result can exist before allocation. This test deliberately faults the
native source-release *stage* with empty source lists; it must not fabricate a
result source to imply that work occurred. The existing entered-UoW test below
already exercises actual retained `_WorkerRecord` sources and their release.

## New: failed real BEGIN retains a real not_started identity

```python
@pytest.mark.asyncio
async def test_failed_real_begin_has_not_started_identity_and_complete_release(
    migrated_database: MigratedDatabase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_database.engine)
    pending = factory()
    holder = UnitOfWork(migrated_database.engine)
    allocated: list[UnitOfWork] = []
    constructed: list[protocols.TransactionOutcome] = []
    configured: list[Connection] = []
    listening = False

    def record_constructor(engine: object) -> UnitOfWork:
        assert engine is migrated_database.engine
        unit = UnitOfWork(migrated_database.engine)
        allocated.append(unit)
        constructed.append(_assert_outcome(unit, "not_started", False))
        return unit

    def no_driver_busy_wait(connection: Connection) -> None:
        # Only the attempted writer connects after this listener is installed.
        # Keep native BEGIN/retry behavior, but avoid DBAPI busy-timeout sleeps.
        connection.exec_driver_sql("PRAGMA busy_timeout = 0")
        configured.append(connection)

    try:
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, False)
        holder.__enter__()
        _assert_outcome(holder, "active", False)
        monkeypatch.setattr(async_uow_module, "UnitOfWork", record_constructor)
        event.listen(migrated_database.engine, "engine_connect", no_driver_busy_wait)
        listening = True
        async with asyncio.timeout(_WAIT_SECONDS):
            with pytest.raises(OperationalError) as raised:
                await pending.__aenter__()
        assert raised.value.statement == "BEGIN IMMEDIATE"
        assert len(allocated) == len(constructed) == len(configured) == 1
        original = allocated[0]
        identity = constructed[0].transaction_id
        assert original.connection is configured[0]
        assert not original._begun
        assert original.closed and configured[0].closed
        _assert_outcome(original, "not_started", True, identity)
        failed_begin = _assert_outcome(pending, "not_started", True, identity)
        assert failed_begin is not None
        assert constructed[0].state == "not_started"
        assert constructed[0].exit_complete is False
        _assert_release_complete(pending, True)
        assert pending._sync is None and pending._task_owner is None
        assert not pending._owns_lock and not pending._owner_claimed
        assert not factory._transaction_lock.locked()
        assert factory._active_owner is None
        assert holder.active
        await pending.aclose()
        _assert_outcome(pending, "not_started", True, identity)
        _assert_release_complete(pending, True)
    finally:
        if listening:
            event.remove(migrated_database.engine, "engine_connect", no_driver_busy_wait)
        try:
            await pending.aclose()
        finally:
            holder.close()
            async with asyncio.timeout(_WAIT_SECONDS):
                await factory.aclose()
```

The holder is a native SQLCipher `UnitOfWork`; no fake engine/connection or
manufactured error/outcome is used. It holds the real database writer reservation
on a separate connection while the async factory's own real lock remains available.
The worker's actual `BEGIN IMMEDIATE` therefore fails. Native retry delays remain
unchanged; only that new connection's SQLite busy timeout is zero. The engine uses
`NullPool`, so the listener does not modify a shared pooled connection or the
already-open holder. This is distinct from lock-wait cancellation and from a
constructor exception that leaves `transaction_outcome` absent.

## Add assertions to existing entered-transaction tests

### Successful entered exit

In `test_async_worker_identity_and_terminal_snapshot_survive_sync_clearance`:

- After the initial None assertion, add `_assert_release_complete(pending, False)`.
- After the active outcome assertion and after the committed/rolled-back outcome
  inside the context, add the same false assertion.
- After each completed outcome assertion following context exit or `aclose`, add
  `_assert_release_complete(pending, True)`.

### SQL close failure

In `test_async_connection_close_failure_retains_outcome_and_writer_ownership`:

- At the start of the outer `try`, add `_assert_release_complete(pending, False)`.
- After `failed_close = _assert_outcome(...)`, add the false assertion.
- After the successful close retries and complete outcome assertion, add the true
  assertion. Preserve existing real row, original identity and close-count checks.

### Ambiguous cancelled driver commit

In `test_cancelled_original_driver_commit_failure_remains_unknown_through_exit`,
keep its actual failed driver commit, cancellation, primary-error notes and
same-task `finally: await pending.aclose()` unchanged. Add these assertions:

```python
    # Inside mutation(), immediately after async with pending begins:
    _assert_release_complete(pending, False)

    # Immediately after in_flight = _assert_outcome(pending, "unknown", False):
    _assert_release_complete(pending, False)

    # Immediately after the final unknown/True outcome assertion:
    _assert_release_complete(pending, True)
    released = _assert_outcome(pending, "unknown", True, in_flight.transaction_id)
    assert released.state == "unknown"
    assert in_flight.state == "unknown" and in_flight.exit_complete is False
```

Full native release must remain independent of the SQL outcome: true does not
upgrade `unknown` to committed or rolled back. Preserve the existing zero-row
assertion and its comment that row absence is not original rollback proof.

### Entered owner/source-release failures

In `test_async_release_failure_masks_sql_exit_until_owned_retry`, retain its
existing `(terminal, release_stage)` parameter matrix and real `_WorkerRecord`.
Make these exact additions:

```python
    # In fail_once(), immediately after attempts += 1:
    _assert_release_complete(pending, False)
```

```python
    # At the beginning of the outer try, before entering pending:
    _assert_release_complete(pending, False)

    # Immediately after failed_release = _assert_outcome(...):
    _assert_release_complete(pending, False)

    # Immediately after the existing `if release_stage == "owner"` block:
    else:
        assert not pending._owns_lock and not pending._owner_claimed
        assert not factory._transaction_lock.locked()
        assert factory._active_owner is None

    # After foreign_retry has completed, before the owning-task aclose:
    _assert_release_complete(pending, False)

    # After each existing post-aclose complete outcome assertion:
    _assert_release_complete(pending, True)
```

The `else` belongs to the existing `if release_stage == "owner"`; this is an
insertion description, not one contiguous executable block. Existing assertions
already establish source retention, native SQL closure, original task recovery,
rejected foreign recovery, retry count two, old immutable outcome remaining
incomplete and actual persisted/rolled-back row count.

### Successful BEGIN followed by partial-entry failure

Extend `test_entry_failure_retains_live_writer_when_cleanup_cannot_close` in
`test_async_transactions.py`; do not create a duplicate scenario. Use its existing
real `original_enter(unit)` and `fail_before_close` seams. No additional import is
needed. Exact additions:

```python
    # At the beginning of the existing outer try:
    assert type(pending.terminal_release_complete) is bool
    assert pending.terminal_release_complete is False

    # After the existing pending._sync.active / locked assertions:
    active = pending.transaction_outcome
    assert active is not None
    assert type(active.transaction_id) is UUID and active.transaction_id.int != 0
    assert active.state == "active" and active.exit_complete is False
    assert pending.terminal_release_complete is False
    assert pending._task_owner is asyncio.current_task()
    assert factory._active_owner is asyncio.current_task()

    async def foreign_retry() -> None:
        with pytest.raises(RuntimeError, match="owning task"):
            await pending.aclose()

    async with asyncio.timeout(10):
        await asyncio.create_task(foreign_retry())
    assert pending.transaction_outcome == active
    assert pending.terminal_release_complete is False
    assert pending._sync is not None and pending._sync.active
    assert factory._transaction_lock.locked()

    # After the existing owned retry and unlocked assertions:
    released = pending.transaction_outcome
    assert released is not None
    assert released.transaction_id == active.transaction_id
    assert released.state == "rolled_back" and released.exit_complete is True
    assert pending.terminal_release_complete is True
    assert pending._task_owner is None and factory._active_owner is None
    assert active.state == "active" and active.exit_complete is False
    await pending.aclose()
    assert pending.transaction_outcome == released
    assert pending.terminal_release_complete is True
```

Keep the existing primary-error identity and redacted cleanup-note assertions.
The real BEGIN succeeded, so this path must produce native rollback with the same
ID on recovery; it must never be acknowledged through the outcome-None branch.

## Source basis and execution questions

- `adapters/sqlcipher/async_unit_of_work.py:109`: None starts before allocation;
  `:266`: full-release bit is last, after source release and owner clearance;
  `:318`: lock-wait failure bypasses `_finish_exit`, while claim/constructor faults
  use it; `:426`: same-task guard precedes explicit cleanup.
- `adapters/sqlcipher/unit_of_work.py:59`: native construction creates the real
  `not_started` ID; `:82`: actual connect/BEGIN failure preserves it; `:168`:
  native terminal cleanup controls rollback and close.
- `tests/integration/storage/conftest.py:26`: real migrated SQLCipher fixture;
  `adapters/sqlcipher/engine.py:13`: real unpooled engine with `NullPool`.
- Existing target tests: outcome protocol separation at `test_transaction_outcomes.py:310`,
  entered identity at `:336`, SQL close failure at `:465`, ambiguous cancelled
  driver commit at `:517`, owner/source release at
  `:582`; partial entry at `test_async_transactions.py:1235`.

No unresolved fixture ownership or setup question was found in source. The
runtime owner still needs to validate the proposed `engine_connect` busy-timeout
seam on the installed SQLAlchemy/SQLCipher versions and execute the candidates.
That is unverified test behavior, not a request to change the adopted observer
contract or authorize another runtime owner. If the seam needs adjustment, keep a
real competing native SQLCipher writer and actual failed `BEGIN IMMEDIATE`; do
not substitute a scripted positive transaction outcome.

- [ ] **Step 2: Observe native RED.**

Run:
```sh
.venv/bin/pytest -q tests/integration/storage/test_transaction_outcomes.py tests/integration/storage/test_async_transactions.py::test_entry_failure_retains_live_writer_when_cleanup_cannot_close --tb=short -m 'not live_cloud and not reachy_hardware'
```
Expect missing full-release observation assertions in affected tests, not broken
collection or unrelated fixture errors. Record exact command, nodes and terminal
output before changing production. No protocol import at test module collection
may require the still-absent API.

- [ ] **Step 3: Add the two read-only declarations.**

Insert after TransactionOutcomeSource in protocols.py:
```python
@runtime_checkable
class AsyncUnitOfWorkReleaseSource(Protocol):
    """Observation of complete native original release, not write authority."""

    @property
    def terminal_release_complete(self) -> bool: ...
```

Insert next to AsyncUnitOfWork.transaction_outcome:
```python
@property
def terminal_release_complete(self) -> bool:
    """Whether this original has completed every native release stage."""
    return self._terminal_release_complete
```

Do not add new state or change writes to the existing bit. No setter, early
transaction ID, changed general protocol, search consumer, migration or dependency.

- [ ] **Step 4: Verify GREEN and native regression.**

First rerun the exact RED command. Every selected test must pass; the inherited
LangChain warning must be recorded, not suppressed by weakening global filters.

Then run the full affected native pair once:
```sh
.venv/bin/pytest -q tests/integration/storage/test_transaction_outcomes.py tests/integration/storage/test_async_transactions.py --tb=short -m 'not live_cloud and not reachy_hardware'
```

Run selected consumer regression:
```sh
.venv/bin/pytest -q tests/integration/search/test_search_status_bridge_transactions.py tests/integration/search/test_search_status_route_shell.py tests/integration/search/test_search_unsent_budget_proof.py --tb=short -m 'not live_cloud and not reachy_hardware'
```
No previously held draft module is imported/collected. Unexpected failure must be
investigated; never drop selectors, fabricate recovery, or infer terminal state
from a timeout. Poll only the original live handle.

- [ ] **Step 5: Run statics and self-review.**

Run Ruff check and format --check on exactly the four owned files; mechanical
formatting is limited to them. Run:
```sh
MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/services/transactions/protocols.py apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py
```
Preserve all prior accepted search-proof bytes and unrelated dirty work. Confirm
that full-release True with unknown outcome is covered and never interpreted as
committed, and that late entry after close-before-entry still rejects.

- [ ] **Step 6: Freeze evidence and hand back.**

Write the full before-relative four-file delta to the named review path using
apply_patch; include unchanged context needed to review complete touched methods.
Record SHA-256 of before copies, all final four files, delta and report. Report
exact RED/GREEN/regression/statics commands and terminal results, any test-seam
adjustments, files changed and self-review concerns. Explicitly return all source
and runtime ownership, enumerate any live handle (none is expected), and do not
commit. Independent task review plus fresh root verification follow.

## Root self-review

Every adopted observer requirement maps to the exact code/insertion matrix and
one of the named commands. The addition preserves existing outcome and write
contracts, does not create a second state bit, and requires original-task recovery
where native ownership remains. The matrix separately tests outcome None,
not_started with a genuine ID, active partial entry, known terminal states and
unknown. The test code is source-reviewed but not yet execution evidence. Full
ordinary route/status cleanup and Phase 1 remain required, with major decisions
and external holds unchanged.

