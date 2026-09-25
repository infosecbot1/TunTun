# Independent owner-lockout fixture-custody review

2026-09-24. Source-only bounded review. No Python/imports, tests, collection, lint, Git, network, native operations or production edits. ROOT retains implementation/runtime authority. This review does not review the author's preservation/rollback appendix or expand the acceptance matrix.

## Disposition

**Hold for one remaining P1 native-custody gap.** The corrected real-original inventory, same-task release recovery, never-entered bind-negative amendment and held shutdown resolve the async-original mechanisms identified by the two earlier reviews. All seven retention cases are now routed away from the unconditional-deleting parent fixture. However, raw synchronous opens and the retention migration still escape the actual-native inventory, so the combined custody/retention plan is not yet safe to release as written.

This is a test-fixture safety finding, not a defect in the proposed retention SQL, a new product requirement or a request for more test parametrizations. The already-written synchronous applicability outline describes the necessary mechanism, but the executable retention fixture does not use it.

## Reviewed identities

Read the complete custody and retention appendices and both previous reviews; checked the affected main-plan fixture/bind test and actual async UoW, factory, synchronous UoW, native terminal, qualified connection, migration environment and installed SQLAlchemy NullPool source.

| Artifact/source | SHA-256 |
| --- | --- |
| `owner-lockout-fixture-custody-plan.md` | `06a063807cd41f303fc610fe6cdc6cfbadb623089fc9d35ba7df4a8ad98a8594` |
| `owner-lockout-challenge-retention-plan.md` | `6bb215ce5a16ea4a09570150fe89533bb0d746a6751b1301ab4163f74324d655` |
| Prior retention review | `8766ca564ba30f16192fba9c3bbbf436d2b2d80e1adeaf09b0ffd815187f4db0` |
| Prior canonical-consumer review | `bc19ca20ecee93a2715eb64979092a26d238daf7dfaf9ba2aed998043c0984ea` |
| Frozen main transaction plan | `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da` |
| `async_unit_of_work.py` | `6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963` |
| `connection.py` | `d53af3a2a6130804e4008e093052cd7bc25e9feda5c1a26ea49657d529380bb6` |
| `unit_of_work.py` | `b00ee41d8c2a8ba6f8cdd7fde7a3d1e400a38e84b6ba75f1de139c940821dec0` |
| `native_terminal.py` | `cbe3b60c4081544db6fa2c3095a1427b44e86948daa693109fc3bdcbc9f96687` |
| `engine.py` | `57b8e37817621e6234162b7bc99c49fc56a4530b08dfd1f7b2b62a50458b1f46` |
| `apps/core/migrations/env.py` | `abeb8267c5fe509a69e66501d96e4f028a7bd1d4c2cce33b7e9855e1b18f8886` |
| SQLAlchemy `pool/base.py` | `5dbe91e32ec424f1e4cfee5db84896b96cfb23c601020e291d0a6644ff50883f` |
| SQLAlchemy `pool/impl.py` | `ed1388cb028150edad2a85542d99808f819d1e7e8033bb19bf60e22ecbbb320a` |

Production paths above are under `apps/core/src/tuntun_core/adapters/sqlcipher/` unless explicit. SQLAlchemy paths are under `.venv/lib/python3.12/site-packages/sqlalchemy/`; they were read as text, not imported or executed.

## P1 — A pre-connect native failure can still pass the deletion gate

Custody plan lines 83–97 add a native connection only in the SQLAlchemy `connect` event. That event occurs after the engine's creator returns: SQLAlchemy `pool/base.py:889–915` first invokes `_invoke_creator`, then runs `connect`. Actual `engine.py:20–27` uses `open_sqlcipher` as that creator and `NullPool` as its pool.

Actual `connection.py:482–560` creates the real qualified native handle, binds its path guard, and runs keyed-read/WAL/integrity initialization before returning it. `_bind_path_guard` publishes the actual handle to `_native_capture` at lines 384–390. Initialization can fail after that binding but before SQLAlchemy's event. If its native close also fails, `SQLCipherCleanupError` retains the real handle/guard, and the registry records failed close; no `connect` event has occurred. The special initialization-failure close path calls `_close_after_initialization_failure_locked`, not the public `QualifiedSQLCipherConnection.close` patched by this fixture.

This matters in the actual proposed retention bodies, not merely in the separately staged migration suite:

- `_retention_database_at` invokes `command.upgrade` before creating/observing its engine (retention lines 74–81). Without a supplied connection, `env.py:64–69` creates an internal engine/connection not rooted by this fixture. The paths are rooted, but the actual migration engine/native objects are not.
- After the fixture creates its factory, raw seeding and observers use `database.engine.begin()/connect()` (for example retention lines 214, 228, 247, 265 and 276). The property gates previously known originals but does not capture the next native open before initialization. These raw operations do not have an `AsyncUnitOfWork`/`NativeTerminal` original to cover the missing event.

A concrete unsafe path is: factory setup succeeds; a subsequent raw seed/observer open binds its native guard; initialization and its attempted close fail; the body propagates the actual error. `close_owner_custody` stores that primary, but its native list has no entry for this failed open. Existing originals may all be released, so `require_owner_observation` succeeds; factory shutdown succeeds; disposal returns; the fixture unlinks DB/WAL/SHM while the error still retains the failed native handle. Preserving the exception alone is not a native-release gate.

`NullPool.dispose()` is literally a no-op (`pool/impl.py:323–324`). Moreover, SQLAlchemy `_close_connection` (`pool/base.py:363–383`) logs and suppresses ordinary `Exception` close failures, and its record drops the DBAPI reference afterward (`base.py:878–887`). A migration/connection context or disposal returning therefore cannot fill the gap. The current close observer correctly detects such failures **for handles already registered**, but cannot detect an unregistered handle.

### Narrow required correction

Apply the custody plan's existing lines 405–409 mechanism to the retention fixture's own setup and every raw open, not just as an outline for another test module:

- Root the real engine/pool/SQLAlchemy connection/native handle before the relevant operation can escape or fail. Capture the genuine native at the existing `_native_capture` seam around synchronous opens, preserving any enclosing production capture rather than replacing its authority.
- Give Alembic its already-supported real `config.attributes["sqlalchemy_connection"]`, or provide equivalently complete custody for its actual internal objects. Preserve the current qualified-path checks and real migration transaction behavior.
- Gate subsequent observers and final unlink on affirmative closure of every captured native/guard plus the corresponding wrappers. Handle genuine initialization-failure cleanup, which bypasses the public-close observer, without permanently labeling a successfully released original open or inventing terminal flags. Retain failed handles and the exact primary on unresolved cleanup.
- Keep the existing seven selectors and same genuine service/factory. Do not add a production wrapper, change retention SQL, clear registry/quarantine, fabricate an outcome, or weaken any denial/preservation oracle.

The async UoW path itself already uses `NativeTerminal.capture()` in `unit_of_work.py:93–95` and retains initialization errors. The reported gap is the fixture's raw synchronous path and hidden migration path; do not replace the production original-capture mechanism.

## Earlier async-custody findings: source closure checks

| Required property | Corrected source disposition |
| --- | --- |
| Actual factory retained before executor allocation | `observe_initialize` roots the same factory before forwarding its constructor; it requires exact engine identity and a single factory. Setup without a completed constructor holds resources rather than deleting. |
| Every returned actual original registered before use | `observe_make` forwards the real `__call__`, roots the returned original and allocating task before returning, and uses a pending-registration hold. The real factory still performs loop/entry guards and creates the actual original (`async_unit_of_work.py:675–692`). |
| Done task is not release proof | `_settle_worker` checks every original associated with that task before removing it; `_close_fixture` treats every retained worker, including completed workers, as a hold. Global observation separately checks all originals. |
| Lock release is not full release | Gates require `terminal_release_complete` and, when an outcome exists, `exit_complete`. This correctly detects actual `_release_terminal_ownership` failure after unlock but before final release (`async_unit_of_work.py:278–303`). |
| Same-owner close and primary preservation | `owner_original` enters, exits and invokes genuine `aclose()` on one task. It keeps a body exception as primary and records cleanup secondaries. `close_owner_original` checks the recorded task and never transfers an original to a new task. A cleanup-only error still raises. |
| Never-entered bind-negative | The amendment executes finish and the closing finally on the same tracked task. Genuine `aclose()` for an unentered original sets full release without manufacturing a transaction outcome (`async_unit_of_work.py:438–459`, 278–303). `transaction_outcome is None` remains required; all original commit-primary/readback assertions remain. |
| Shutdown hold | Factory `aclose()` is scheduled only after the release gate; its task is rooted before a ten-second `asyncio.wait`. Pending shutdown is neither cancelled nor dropped. Successful result, closed state, absent quarantine/owner/lock and repeated observation checks precede disposal/unlink. Actual factory shutdown/cancellation behavior matches `async_unit_of_work.py:762–792`. |
| Timeout honesty | The plan explicitly labels same-task `asyncio.timeout` cooperative, since terminal work drains its real worker. It does not promise a hard ten-second native deadline or delete after a timeout. |
| Main pytest primary limitation | The plan accurately distinguishes setup/operation primary preservation from pytest's separate call and teardown failures; it does not falsely claim the yield fixture receives every test-body exception. |

The old async-original failure mechanisms in reviews `8766ca56` and `bc19ca20` are therefore corrected at source level. High-level service allocations remain genuine and passively inventoried; an unresolved internally allocated original is held, not spuriously repaired from the parent task. This is not runtime evidence and does not close the new raw-native gap above.

## Seven-case routing and acceptance boundary

The three retained-family cases, three missing-table cases and existing quota control all enter `_retention_database_at` in their test bodies and none requests `migrated_database`. The context manager receives the exact body exception; successful cleanup does not replace it, while a cleanup-only failure fails. The former bare factory-finally and unconditional parent deletion are removed from these selected paths.

The retained-FK exclusion, 64-plus-one pruning, three missing-table refusal oracles, byte-preserved evidence, enabled-FK checks and unchanged quota control remain as independently reviewed; this custody review does not reopen their accepted SQL contract. The gate remains exactly 3 + 3 + 1 cases.

Once complete raw-native custody is supplied and independently reviewed, this appendix can be considered for narrow staging with its owning plans and 0026 prerequisites. There is no authorization here for native execution, no acceptance of connected Tasks 1–3, and no claim of genuine replacement-login qualification, family enablement, installed operation or full-goal readiness.
