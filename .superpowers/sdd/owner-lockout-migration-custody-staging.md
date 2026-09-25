# Native migration fixture custody staging

2026-09-24. ROOT-only test-harness correction, not production implementation or native runtime acceptance.

The six-file source staging review `03199b63` is fully read and narrowly accepted. Its native fixture hold remains until this correction is independently reviewed and exercised. Remaining-consumer/preservation review `447fd7fd` is fully read: those finite test bodies have no new P1/P2, but their shared custody dependency remains held by independent review `1385fe32` (fully read).

## Bounded correction

Only `tests/integration/storage/test_owner_lockout_migration.py` changes after its previous staged hash `a00caaa13448a1bb8a8184bc4d11abd5f3cb53b565877f429d0c0f03c4df0b90`. Exact prior source is also in the six-file staging source package; its body oracles and parameterizations remain unchanged. There are no new production APIs or fixture test selectors.

- Replace path-only `UNCLOSED` with a per-path globally strong custody root allocated before any migration/open.
- Capture genuine native handles at the existing `_native_capture` guard-binding callback, before initialization/connect events. Save exact guard objects and chain any enclosing callback.
- Retain each real engine, original pool, returned SQLAlchemy wrapper and initialization/body exception (including traceback roots for a failed constructor).
- Supply the real connection through the existing Alembic `sqlalchemy_connection` attribute. All direct migration commands in the module now route through this helper; the production migration environment and its transaction behavior remain unchanged.
- Before observers or unlink, require each native's actual guard cleared, captured guard reservation/registry/parent closed, path registry absent, returned wrapper closed, real engine disposal returned and no sticky cleanup errors. A SQLAlchemy close return or NullPool disposal alone is insufficient.
- Preserve an exact operation primary and annotate cleanup secondaries; retain all originals on unresolved cleanup. A pytest yield fixture still reports test-call and teardown failures separately; no claim that teardown receives a test-call exception.
- Only fully released successful fixture cleanup unlinks its three exact private DB/WAL/SHM paths and drops the custody root. No manual cleanup, failed-root removal, registry mutation or synthetic terminal flags.

This synchronous-only helper does not wrap async factory operations. Parent 180-second process-group guard remains the hard bound; no claim of a per-close native timeout.

ROOT fully read the independent migration-custody review, accepting the narrow source correction with no P1/P2. ROOT releases exactly one existing native selector, `test_upgrade_preserves_all_legacy_rows_fks_indexes_and_triggers`, against current missing 0026. It should genuinely migrate/seed 0025, fail requesting absent 0026, and complete guarded fixture teardown. This is a native fixture-path RED, not migration 0026 acceptance or a release of broader connected tests. Use a fresh exact scratch directory and the existing 180-second/512MiB bounded wrapper. Retain unresolved resources; no manual cleanup.

## Verification boundary

Static Ruff and formatter checks are run by ROOT. No native tests, migration imports for execution, or production changes have been released from this correction. The earlier four expected source-only REDs remain historical observations, not current migration behavior qualification. Independent review requested against this actual source, including every possible open and cleanup exit.

## Subsequent ROOT verification

Independent source review `e3d7630e` is fully read and accepted in its narrow scope. Current source-only import/check `b61fa2`/session49937 -> `21d3c2` terminated exit1: one expected missing0026 KeyError, one known LangChain warning, 0.64 seconds. That repeats a prior source selector; no additive distinct-case count.

The explicitly released single native fixture selector `6efd2e`/session65420 -> `179f7c` terminated normally with exit1: one expected missing0026 Alembic CommandError after genuine prior0025 migration, seed and snapshot, one known warning, 1.50 seconds. No fixture cleanup error was reported. Read-only scratch inspection `455e7d` found only private directories and pytest's current symlink, no DB/WAL/SHM files; successful guarded fixture teardown removed its exact synthetic files. No manual deletion, timeout, kill or failed-custody cleanup occurred. Raw commands/results are saved in `owner-lockout-migration-custody-source-red.json` and `owner-lockout-migration-custody-native-red.json`.

This confirms that particular real setup/missing-revision/normal-teardown path. It is not a full failure-injection qualification, migration0026/schema GREEN, or connected recovery acceptance. All ROOT runtime handles are terminal.
