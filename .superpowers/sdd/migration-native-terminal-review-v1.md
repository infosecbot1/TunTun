# Migration/native-terminal source review

## Scope

Reviewed only:

- `.superpowers/sdd/migration-native-terminal-review.diff`
- `.superpowers/sdd/migration-native-terminal-before/connection.py`
- `.superpowers/sdd/migration-native-terminal-before/migrations.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/connection.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py`
- `tests/integration/storage/test_migration_native_terminal.py`

No tests, imports, linters, type checks, Python/Node commands, native calls, installs, network, or Git writes were run. The surrounding dirty tree was not reviewed.

## Findings

### Important — pre-bind cleanup can still close a native handle that NativeTerminal did not capture

`connection.py` now deliberately preserves the local `guard` in `SQLCipherCleanupError` when a `QualifiedSQLCipherConnection` has no bound `_path_guard` ([connection.py:547-551](apps/core/src/tuntun_core/adapters/sqlcipher/connection.py:547)). That is the required still-local prebind identity/quarantine information.

In `upgrade_encrypted`, however, `SQLCipherCleanupError` cleanup stores only `caught.connection` as `initialization_connection` ([migrations.py:563-573](apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py:563)). The later branch treats the connection as independently closable whenever it is not object-identical to `original.native` ([migrations.py:591-600](apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py:591): `else: error, initialization_released = _close_connection(initialization_connection, error)`). If a `SQLCipherCleanupError` carries a still-local prebind `caught.guard` while the native connection was never observed by `NativeTerminal`, this closes an unknown owner instead of retaining/quarantining that guard. The same branch then marks `initialization_released=False` only after attempting that close.

This conflicts with the required “no unknown-owner close” and “retain the still-local prebind guard” boundary. The new uncaptured-native test covers the rejected engine-return path, but does not exercise a `SQLCipherCleanupError` whose `connection` is uncaptured and whose `guard` is the local prebind guard. Verdict: Important boundary gap; no Critical finding in the reviewed diff.

## Positive review observations

- The normal migration path now captures the exact native from `engine.connect()` and attaches its SQLAlchemy wrapper; a different qualified native is recorded with `retain_rejected` and is not closed by the migration ([migrations.py:507-519](apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py:507)).
- `NativeTerminal.close_once()` is used for the original wrapper/native pair; its `complete` result gates `fresh.remove(error)` ([migrations.py:582-627](apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py:582)). This preserves the conservative rule that a failed fresh database is removed only after affirmative terminal completion.
- Cleanup note additions changed in this diff call `BaseException.add_note(...)` directly, bypassing an overridden primary-error `add_note` hook ([migrations.py:570-609](apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py:570)).
- The migration’s backup, identity, transaction, checkpoint, and writer sequence remains in the same order: source identity, backup, `BEGIN IMMEDIATE`, Alembic upgrade, commit, WAL checkpoint, then fresh binding ([migrations.py:520-561](apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py:520)).
- The new tests preserve the first primary error/cause assertions and ensure a live original pathname/inode remains when native close fails ([test_migration_native_terminal.py:19-91](tests/integration/storage/test_migration_native_terminal.py:19)). The rejected-native test verifies no close attempt against the unknown returned native ([test_migration_native_terminal.py:94-147](tests/integration/storage/test_migration_native_terminal.py:94)).

## Verdict

The diff satisfies the reviewed normal-original, rejected-native, first-error, direct-note-hook, backup/identity/transaction/checkpoint, and fresh-removal gates. One Important prebind `SQLCipherCleanupError` ownership branch remains: the migration has the local guard metadata but may call `_close_connection` on an uncaptured native before quarantining it. No Critical finding was identified. ROOT retains runtime ownership and should decide the disposition of this source-only review finding.
