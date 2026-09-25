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

## Findings (v2)

No Critical, Important, or Minor findings remain in the current source.

The v1 Important pre-bind finding is resolved. In the current `upgrade_encrypted` cleanup branch, an `initialization_connection` that is not the captured `original.native` is treated as an uncaptured pre-bind native: `initialization_released` is set to `False` without an outer `_close_connection` attempt ([migrations.py:591-602](apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py:591)). The exception-owned native and still-local guard therefore remain retained and are quarantined with the direct `BaseException.add_note(...)` path. The captured original branch still delegates only to `NativeTerminal.complete`.

The added pre-bind regression test exercises the real opener failure and verifies the primary error/cause, exact exception-owned connection and guard references, exactly one opener close attempt, retained guard, and finite original-owner cleanup ([test_migration_native_terminal.py:150-196](tests/integration/storage/test_migration_native_terminal.py:150)).

## Positive review observations

- The normal migration path now captures the exact native from `engine.connect()` and attaches its SQLAlchemy wrapper; a different qualified native is recorded with `retain_rejected` and is not closed by the migration ([migrations.py:507-519](apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py:507)).
- `NativeTerminal.close_once()` is used for the original wrapper/native pair; its `complete` result gates `fresh.remove(error)` ([migrations.py:582-627](apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py:582)). This preserves the conservative rule that a failed fresh database is removed only after affirmative terminal completion.
- Cleanup note additions changed in this diff call `BaseException.add_note(...)` directly, bypassing an overridden primary-error `add_note` hook ([migrations.py:570-609](apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py:570)).
- The migration’s backup, identity, transaction, checkpoint, and writer sequence remains in the same order: source identity, backup, `BEGIN IMMEDIATE`, Alembic upgrade, commit, WAL checkpoint, then fresh binding ([migrations.py:520-561](apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py:520)).
- The new tests preserve the first primary error/cause assertions and ensure a live original pathname/inode remains when native close fails ([test_migration_native_terminal.py:19-91](tests/integration/storage/test_migration_native_terminal.py:19)). The rejected-native test verifies no close attempt against the unknown returned native ([test_migration_native_terminal.py:94-147](tests/integration/storage/test_migration_native_terminal.py:94)).

## Verdict (v2)

PASS — no Critical, Important, or Minor findings. The current source satisfies exact native capture/attach, rejected-native retention, no unknown-owner close, actual-terminal-only fresh removal, first-error identity/cause preservation, direct note-hook bypass, and retention of the uncaptured pre-bind native/guard. The existing backup, identity, transaction, checkpoint, and writer flow remains unchanged. This was a source-only review; no runtime commands were executed.
