# Restore Projection Target Binding Implementation Plan

> **For agentic workers:** Use `superpowers:executing-plans` only after ROOT approves this scope and explicitly dispatches it. This plan grants no implementation or runtime authority. The fresh-Mac producer currently owns all runtime and its eight paths; do not change them or run any command from this plan before transfer.

**Goal:** Every accepted restore SQL projection must verify that its exact captured native connection targets the same database whose permanent ownership fence the helper holds.

**Architecture:** Add a private read-only worker-side path checker and a mandatory projection wrapper in `restore_ownership.py`, called inside the existing original `run_sync` immediately before SQL closure. Use the original UnitOfWork's captured native, existing qualified path revalidation, and `PRAGMA database_list`; keep the factory, native lifetime, publication, cleanup, and classification contracts unchanged. A later startup adapter can reuse the private checker for its own exact original without changing this accepted helper again.

**Tech Stack:** Existing Python 3.12, SQLAlchemy/SQLCipher, exact AsyncUnitOfWorkFactory, OwnershipStore, pytest with migrated temporary databases and fixed synthetic keys.

## Global constraints and custody

- Only this plan artifact may change during this source-only planning turn. ROOT decides the final implementation scope after reading it.
- No external/installed database, native authentication, real credentials, Keychain, signing/approval, network, listeners, provider/device/Reachy/VPN actions, clock/settings operations, dependency installation, Git writes, or additional agents.
- Preserve accepted `NativeTerminal`, `UnitOfWork`, `AsyncUnitOfWork`, factory quarantine, original-thread cleanup, repeated cancellation, failure classification, `finish_scope`, and diagnostic exception precedence entirely.
- No second probe, alternate engine/factory, native adoption, borrowed-handle close, engine-creator introspection, cached earlier-inspection proof, optional validation callback, or security-bypass argument.
- Validate on the original projection connection after publication. A mismatch can occur after an already completed publication: preserve the permanent fence, propagate the exact failure, classify it as requiring reconciliation, and do not roll back already-published data or secrets.
- This binds SQL projection only. It does not prove the publish callback's effects, make restore exactly once, create setup authority, change old-schema acceptance, or address the separate startup positive-lease diagnostic fix.
- Startup reconciliation remains a later task. No current fresh-Mac producer changes are incorporated until ROOT accepts its frozen delta and transfers runtime custody.

## Source finding and exact edit surface

Confirmed gap: `create_sqlcipher_engine` (`engine.py:14`) uses `sqlite://` with a creator closure. `open_sqlcipher` (`connection.py:525`) checks the physical `main` path against its own `DatabasePathGuard.path`; it does not know which database a restore caller requested. `run_fenced_restore` (`restore_ownership.py:129`) fences `database` but obtains projection SQL from independent `factory`. Therefore a well-qualified factory for B can currently close B while the helper fences A and returns success.

The check can remain entirely in `restore_ownership.py`:

- `UnitOfWork.connection` is a SQLAlchemy Connection (`unit_of_work.py:58`). `connection.connection.driver_connection` is the existing native; obtaining it does not create a connection.
- `UnitOfWork._native_terminal` already captured the exact native, wrapper, and guard before SQL (`unit_of_work.py:86`; `native_terminal.py:57`). Checking those identities grants no new capture or close authority.
- `QualifiedSQLCipherConnection.revalidate_storage_path()` (`connection.py:392`) revalidates the existing guard and filesystem identities. The same original `tx.exec_driver_sql` can obtain `PRAGMA database_list` as primitive rows.
- `absolute_lexical_path` (`config/secure_paths.py:94`) is already the normalizer used by OwnershipStore. Reuse it; do not resolve symlinks to make two unsafe/different path spellings appear equivalent. The native opener has compatible lexical rejection rules.

Implementation-owned files, after dispatch:

1. `apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py`: imports, private read-only target checker and mandatory projection wrapper, one normalization assignment, one replaced `run_sync` callback.
2. `tests/integration/data_lifecycle/test_restore_target_binding.py` (new): the two-database regression and matching/dynamic-creator cases below.

No existing test body needs modification. Existing managed/direct/fresh tests are compatibility inputs only. `UnitOfWorkProtocol` does not advertise the native connection; this concrete SQLCipher adapter may use a private helper accepting `Any` plus an exact `UnitOfWork` runtime check, matching its existing projection helper style. Do not broaden the service protocol or introduce a generic factory target registry.

## Interfaces

Keep both public signatures unchanged:

```python
async def run_fenced_restore[ResultT](
    *, database: Path, factory: AsyncUnitOfWorkFactory, operation_id: UUID,
    publish: Callable[[PublicationCompletion, PublisherLease], Awaitable[ResultT]],
    finish_scope: Callable[[], Awaitable[None]] | None = None,
) -> ResultT: ...

def restore_with_sql_closure(
    *, database: Path, key: bytes, operation_id: UUID,
    publish: Callable[[], None],
) -> None: ...
```

Keep `project_restore_closure_in_tx(tx, *, fence)` unchanged: direct low-level callers retain their current strict SQL/legacy semantics. The accepted orchestration helper gets a mandatory checked wrapper; callers cannot opt out.

ROOT approved factoring `_require_restore_database_in_tx(tx: Any, *, database: Path) -> None` as a private reusable adapter helper within this same two-path task. It checks only the passed exact captured original and returns no resource. Both the mandatory projection wrapper and the later startup inspection/positive-validation callbacks must invoke it; it is not an optional hook or public capability.

## Required process bound for every planned command

Every executable command in this plan, including behavioral RED/GREEN, pytest compatibility, Ruff, and mypy, must use this exact owned-child process-group wrapper after runtime transfer. It sets temporary storage explicitly, limits each child to 180 seconds, kills only that owned process group on timeout/interruption, and reaps it. Preserve raw output/exit status and stop after a timeout; do not start another gate while a child is unresolved. Defining this function is not authorization to execute it in the planning turn.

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

## Task 1: Bind the original projection target and prove default callers

- [ ] After ROOT dispatch/custody transfer, read the producer acceptance record and save exact beforeimage of `restore_ownership.py`, plus an absent-file marker for the new test path. Freeze this bounded delta for later review; do not compare the entire dirty branch with HEAD.

- [ ] Add the following behavioral test file before changing production. It exercises the existing `run_fenced_restore` entrypoint, not a missing method/import. Two different temporary directories are essential because the ownership store is a sibling of the database and must not be shared between A and B.

```python
from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest
from tuntun_core.adapters.sqlcipher import engine as engine_module
from tuntun_core.adapters.sqlcipher import restore_ownership as projection
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.installation_ownership import seed_genesis_in_tx
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.deploy.ownership_store import OwnershipStore
from tuntun_core.services.data_lifecycle.restore_reconciliation import (
    restore_requires_reconciliation,
)

from tests.integration.data_lifecycle.test_restore_ownership_projection import _migrate
from tests.integration.storage.test_installation_ownership import fixture_intent

KEY = bytes(range(32))


def _row(path: Path):
    native = open_sqlcipher(path, KEY)
    try:
        return native.execute(
            "SELECT state,revision,scope_sha256,closure_id "
            "FROM installation_ownership WHERE singleton=1"
        ).fetchone()
    finally:
        native.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("routing", ["wrong", "switch", "matching"])
async def test_projection_binds_requested_database_on_its_original(
    tmp_path, monkeypatch, routing
):
    root = tmp_path.resolve()
    requested = root / "requested" / "a.db"
    other = root / "other" / "b.db"
    for path in (requested, other):
        _migrate(path, KEY)
    seed_engine = create_sqlcipher_engine(other, KEY)
    try:
        with UnitOfWork(seed_engine) as seed:
            seed_genesis_in_tx(seed, fixture_intent())
            seed.commit()
    finally:
        seed_engine.dispose()
    before_a, before_b = _row(requested), _row(other)
    assert before_a[0] == "unavailable" and before_b[0] == "eligible"

    selected = other if routing == "wrong" else requested
    opens = []
    real_open = engine_module.open_sqlcipher

    def routed_open(path, key):
        assert path == selected and key == KEY
        destination = other if routing == "switch" and opens else path
        opens.append(destination)
        return real_open(destination, key)

    monkeypatch.setattr(engine_module, "open_sqlcipher", routed_open)
    engine = create_sqlcipher_engine(selected, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    originals = []
    run_errors = []
    real_enter = AsyncUnitOfWork.__aenter__
    real_run_sync = AsyncUnitOfWork.run_sync

    async def observe_enter(original):
        originals.append(original)
        return await real_enter(original)

    async def observe_run_sync(original, operation):
        try:
            return await real_run_sync(original, operation)
        except BaseException as error:
            run_errors.append(error)
            raise

    published = []
    operation_id = uuid4()

    async def publication(completion, holder):
        fence = holder.ownership.require_fenced()
        assert fence.first_operation_id == str(operation_id)
        published.append("completed")
        completion.mark_completed()
        return "publication-receipt"

    try:
        if routing == "switch":
            # First open honestly targets A; later projection must independently
            # inspect its own actual connection, which this creator routes to B.
            async with factory() as prior:
                first_main = await prior.run_sync(
                    lambda tx: tuple(
                        row[2]
                        for row in tx.exec_driver_sql("PRAGMA database_list").fetchall()
                        if row[1] == "main"
                    )
                )
            assert prior.terminal_release_complete
            assert first_main == (str(requested),)
        monkeypatch.setattr(AsyncUnitOfWork, "__aenter__", observe_enter)
        monkeypatch.setattr(AsyncUnitOfWork, "run_sync", observe_run_sync)
        caught = None
        result = None
        try:
            result = await projection.run_fenced_restore(
                database=requested,
                factory=factory,
                operation_id=operation_id,
                publish=publication,
            )
        except PermissionError as error:
            caught = error
        after_a, after_b = _row(requested), _row(other)
        assert published == ["completed"]
        assert len(originals) == 1
        original = originals[0]
        assert original.terminal_release_complete
        assert original.transaction_outcome is not None
        assert original.transaction_outcome.exit_complete is True
        assert not factory.terminal_cleanup_quarantined
        assert not any(holder.factory is factory for holder in projection._PUBLISHER_LEASES)
        with OwnershipStore(requested).locked() as store:
            fence = store.require_fenced()
            assert fence.first_operation_id == str(operation_id)
            assert fence.reason == "restore"
        assert not (other.parent / "ownership-continuity" / "closed.json").exists()
        assert opens == (
            [requested, other] if routing == "switch" else [selected]
        )
        if routing == "matching":
            assert caught is None and result == "publication-receipt"
            assert after_a[0] == "closed_restore" and after_a[3] == str(operation_id)
            assert after_b == before_b
            assert original.transaction_outcome.state == "committed"
        else:
            # Baseline fails here with A unavailable, B closed_restore and a
            # successful return; this is the concrete existing-entrypoint RED.
            assert caught is not None, (
                f"restore returned {result!r}; requested row={after_a!r}; "
                f"other row={after_b!r}"
            )
            assert str(caught) == "restore_projection_database_mismatch"
            assert len(run_errors) == 1 and run_errors[0] is caught
            assert restore_requires_reconciliation(caught)
            assert after_a == before_a and after_b == before_b
            assert original.transaction_outcome.state != "committed"
    finally:
        await factory.aclose()
        engine.dispose()
```

The local `_row` function calls the directly imported real opener, so post-operation observations do not consume or alter the engine creator's route sequence. Every seed/read scope is fixture-owned and closed before helper admission or test exit. No quarantined cleanup is expected or reset in this regression; unexpected lifetime failure is a real failure to investigate, not permission to bypass quarantine.

- [ ] Run only the `wrong` node for RED after runtime transfer:

```text
bounded .venv/bin/python -m pytest -q -p no:cacheprovider 'tests/integration/data_lifecycle/test_restore_target_binding.py::test_projection_binds_requested_database_on_its_original[wrong]' --tb=short
```

Expected baseline: exactly this assertion fails, reporting successful `publication-receipt`, A still `unavailable`, B incorrectly `closed_restore`. The requested A marker is present and B has no marker. Record the complete raw terminal response; a missing import or fixture error is not acceptable RED.

- [ ] Implement the following private checker and mandatory wrapper in `restore_ownership.py`, adjacent to `project_restore_closure_in_tx`. Add imports for `QualifiedSQLCipherConnection`, `UnitOfWork`, and `absolute_lexical_path`. Existing `Path`/`Any` imports suffice.

```python
def _require_restore_database_in_tx(tx: Any, *, database: Path) -> None:
    database = absolute_lexical_path(database)
    if type(tx) is not UnitOfWork or tx.connection is None or not tx.active:
        raise RuntimeError("exact_restore_projection_original_required")
    wrapper = tx.connection
    native = wrapper.connection.driver_connection
    terminal = tx._native_terminal
    if (
        type(native) is not QualifiedSQLCipherConnection
        or terminal.native is not native
        or terminal.wrapper is not wrapper
        or terminal.guard is None
        or terminal.guard is not native._path_guard
    ):
        raise RuntimeError("exact_restore_projection_original_required")
    native.revalidate_storage_path()
    rows = tx.exec_driver_sql("PRAGMA database_list").fetchall()
    if terminal.guard.path != database or [
        row[2] for row in rows if row[1] == "main"
    ] != [str(database)]:
        raise PermissionError("restore_projection_database_mismatch")
    native.revalidate_storage_path()


def _project_restore_closure_for_database(
    tx: Any, *, database: Path, fence: OwnershipFence
) -> bool:
    _require_restore_database_in_tx(tx, database=database)
    return project_restore_closure_in_tx(tx, fence=fence)
```

This is identity/path observation on the worker, not retention/adoption. It does not call `open_sqlcipher`, attach a terminal, alter a guard, access credentials, close anything, or return a live native/result object. The factory already issued the exact UnitOfWork; mismatch is rejected before `project_restore_closure_in_tx` can read/update ownership SQL. A native guard revalidation error is propagated as its exact existing exception rather than remapped to a synthetic mismatch.

- [ ] After current argument-shape validation and the existing fail-fast factory-quarantine guard in `run_fenced_restore`, add `database = absolute_lexical_path(database)` as the first statement INSIDE the existing protected `try`, immediately before `OwnershipStore(database)`. Preserve that quarantine guard's precedence over new path normalization. Review I1 established that placing the new call outside the protected block skips the existing `finish_scope` callback on rejected lexical paths; ROOT approved this small ordering correction under the user's small-design-change authority. Replace only the existing projection `run_sync` callback:

```python
await original.run_sync(
    lambda tx: _project_restore_closure_for_database(
        tx, database=database, fence=fence
    )
)
```

The lock and comparison now use the identical normalized requested path. The next `await original.commit()` and every existing `except`/`finally` line remain unchanged. In particular, the preexisting `completion.completed()` check and original registration precede projection; mismatch uses the existing post-publication classifier. Do not place this check only in a constructor, callback preflight, or startup inspection: the switching-creator case proves such a check would be stale.

- [ ] Rerun the exact RED node for GREEN, then all three nodes in the new file. Expected three pass: fixed wrong target fails after completed publication with original exception/classification, switching creator fails on its second-open projection, matching target commits closure with a normal receipt. Neither negative case changes B's eligible row.

- [ ] Review I1 requires the focused `test_rejected_database_path_finishes_owned_scope_once` normal/delegate-then-raise regression in the same new test file. Use a real temporary factory/engine, rejected `root / "unused" / ".." / "rejected.db"`, delegated normalizer capturing the exact PermissionError, no SQL/publication, and exactly one real local cleanup callback. The secondary-failure case gives the primary hostile `__notes__=()` and must preserve that exact primary. Record meaningful RED cleanup-count failure against the outside-try version, then GREEN after the one-line relocation. Fixture finally closes its owned factory/engine if the baseline skipped cleanup. This is not a full secure-path/native matrix expansion.

## Finite compatibility and static verification

Run only after ROOT transfers runtime custody and the fresh-Mac producer is frozen/accepted. Commands use synthetic fixtures and intentionally exclude installed help subprocesses, live startup, and the full deployment/data-lifecycle suites.

```text
bounded .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/data_lifecycle/test_restore_target_binding.py --tb=short

bounded .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/data_lifecycle/test_restore_ownership_projection.py::test_managed_success_returns_only_after_sql_closure tests/integration/data_lifecycle/test_restore_ownership_projection.py::test_managed_projection_failure_preserves_completed_restore_and_original_error tests/integration/data_lifecycle/test_restore_ownership_projection.py::test_known_old_schema_stays_old_and_externally_closed tests/integration/data_lifecycle/test_restore_ownership_projection.py::test_managed_repeated_cancellation_keeps_flock_until_real_projection_terminal tests/integration/data_lifecycle/test_restore_ownership_projection.py::test_projection_snapshot_failure_retains_original_before_allocation --tb=short

bounded .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/cli/test_direct_restore_continuity.py::test_storage_restore_cli_fences_projects_and_finishes_local_scope tests/integration/cli/test_direct_restore_continuity.py::test_storage_restore_projection_failure_keeps_published_data_and_fence tests/integration/cli/test_direct_restore_continuity.py::test_direct_scope_cleanup_preserves_factory_error_before_engine_error --tb=short

bounded .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/data_lifecycle/test_fresh_mac_restore_continuity.py::test_fresh_restore_fences_before_publish_and_returns_after_closure tests/integration/data_lifecycle/test_fresh_mac_restore_continuity.py::test_fresh_completed_import_survives_projection_failure tests/integration/data_lifecycle/test_fresh_mac_restore_continuity.py::test_fresh_scope_cleanup_preserves_first_error --tb=short

bounded .venv/bin/python -m ruff check --no-cache apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py tests/integration/data_lifecycle/test_restore_target_binding.py
bounded .venv/bin/python -m ruff format --check --no-cache apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py tests/integration/data_lifecycle/test_restore_target_binding.py
bounded env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/python -m mypy --strict --no-incremental --cache-dir=/dev/null apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py
```

Expected all selected cases/statics pass. New test formatting/import order may be adjusted mechanically. Fresh-Mac node names above were discovered from its current source only; ROOT must match them to the producer's final accepted report and source-audit their frozen fixture boundaries before authorizing that compatibility command. If names or safe fixture contracts changed, update the selection from the frozen evidence rather than executing its unfinished tests. This is a dispatch precondition, not a runtime prerequisite that this planning worker can satisfy.

Managed checks cover matching real restored SQL, failure classification, old-schema no-migration, repeated cancellation, and retained-original allocation failure. Direct checks cover its real registered CLI, post-publication preservation, and local scope cleanup precedence. Fresh checks cover actual default local boundary, successful-import preservation, and finish_scope. No compatibility test is an edit target.

## Handoff and self-review

- [ ] Record raw RED, GREEN, final selected test/static tool responses, exact commands, and all terminal execution handles in `.superpowers/sdd/restore-target-binding-task-terminal.json`; record hashes and beforeimage delta in task-named artifacts.
- [ ] Source-review the final delta: only the two pinned files, no public signature change, no bypass, one original projection-native check, no new native open/close, and no cleanup/classifier/quarantine edits.
- [ ] Return all runtime custody to ROOT with every handle terminal. Supply the bounded report and review diff for independent spec/quality review and ROOT's finite rerun. No commit, installed acceptance, or startup implementation follows automatically.

Source self-review: the mandatory check is inside the existing projection original, so it covers managed/direct/fresh defaults and a creator that changes its target after an honest first inspection. Mismatch cannot authorize a closure in B, but leaves A permanently fenced and the completed publication correctly pending reconciliation. The chosen UnitOfWork/Connection surface avoids modifications to accepted native/factory machinery. The plan makes no claim that its example code or tests have executed; ROOT retains the final scope decision.
