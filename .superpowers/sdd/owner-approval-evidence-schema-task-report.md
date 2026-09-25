# Approval evidence schema Task2B — implementation report

## Scope and result

Implemented only the reserved `0022_owner_approval_evidence` migration, its new
private SQLCipher migration tests, and bounded existing migration-head/schema
expectations. Final covering gate: **234 passed**, with one inherited LangGraph
pending-deprecation warning. All test handles are terminal. Source is frozen for
independent review; this is not called-producer or approval-endpoint completion.

The migration adds default-zero checked source markers and exactly four evidence
tables. Action evidence references the existing action ID and requires version1;
memory evidence retains the existing composite source FK. Each event table has
one decision slot and a separate closure slot. Four no-update triggers protect
updates; deletion remains allowed and cascades from explicit parent deletion.

Payload, key, MAC, UUID and stored version checks are bounded. Canonical ASCII
text checks include byte-length equality so SQLite text length/GLOB termination
at NUL cannot hide a suffix. No payload JSON/signature/timestamp authentication
is claimed by SQL. Direct source ADD/DROP COLUMN preserves unrelated triggers
and indexes rather than rebuilding proposal tables.

## TDD and focused evidence

1. Wrote private previous-head fixture and behavioral tests before migration.

```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_evidence_migration.py::test_upgrade_preserves_legacy_rows_without_backfill_and_round_trips -q --tb=short
```

Session28325 / terminal chunkc6998b, exit1: **1 failed**, one inherited warning,
0.90s. Failure was the expected existing0021 versus required0022 head assertion;
the real previous-head fixture succeeded. No missing-import RED.

2. Added migration and ran the new module:

```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_evidence_migration.py -q --tb=short
```

Session67796 / terminal chunkc77f12, exit0: **100 passed**, one inherited warning,
41.83s. During this retained handle, root requested a bounded independent display
corrective rereview; the exact schema handle continued and was consumed, not
restarted. Display source/tests were not modified.

3. Self-review added a concrete NUL-suffix canonical-text witness before fix:

```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_evidence_migration.py -q --tb=short -k nul_suffix
```

Session14181 / terminal chunk19f9b2, exit1: **4 failed,100 deselected**, one inherited
warning,2.34s. SQLite accepted the key suffix, confirming the gap. Added BLOB-byte
length equality to the text constraints. Also added actual fault-injected
upgrade/downgrade rollback witnesses against populated private databases.

```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_evidence_migration.py -q --tb=short -k 'nul_suffix or revision_failure'
```

Session56090 / terminal chunk1ccad3, exit0: **6 passed,100 deselected**, one inherited
warning,2.27s. Every malformed field witness now requires CHECK/NOT NULL failure,
so an unrelated missing-parent FK cannot masquerade as canonical validation.

## Final verification on frozen files

From the authoritative worktree:

```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_evidence_migration.py tests/integration/storage/test_migrations.py tests/integration/storage/test_child_memory_approval_locator_migration.py -q --tb=short
.venv/bin/ruff check apps/core/migrations/versions/0022_owner_approval_evidence.py tests/integration/storage/test_owner_approval_evidence_migration.py tests/integration/storage/test_migrations.py
.venv/bin/ruff format --check apps/core/migrations/versions/0022_owner_approval_evidence.py tests/integration/storage/test_owner_approval_evidence_migration.py tests/integration/storage/test_migrations.py
.venv/bin/mypy --strict apps/core/migrations/versions/0022_owner_approval_evidence.py
```

- Pytest session15313 / terminal chunkc035eb, exit0: **234 passed,1 warning in67.21s**.
- Ruff final chunka6fbed, exit0: `All checks passed!`.
- Format check chunk62ec51, exit0: `3 files already formatted`.
- Strict mypy chunk5f3d29, exit0: success,1 source file. Existing unused-config
  note for LocalAuthentication/Quartz/Security remains disclosed.
- Earlier strict attempt session75843/chunk697a29 failed on `sa.SchemaItem` type
  export. Corrected to the actual `sqlalchemy.schema.SchemaItem` import before
  final verification; no ignore/suppression was added.
- No open test/process handles remain. No tests were killed or rediscovered.

## Preservation and self-review

- Original `test_migrations.py` beforecopy hash remains
  `b2d2ca84649292b403e665bc1d547a33f62ae1622d6803e1356ee7cad055782c`.
  Read-only `diff -u` (chunk43eef5, normal difference exit1) confirms only four
  exact table/trigger expectations,56→60 count,new0022→0021 link/head test name,
  and explicit head-version expectations changed. The historical0021→0020 link
  and all prior assertions are preserved.
- Legacy source rows retain all original values and gain only marker0; all four
  evidence tables start empty. Populated downgrade/reupgrade preserves source
  rows, unrelated schema artifacts, and restores empty evidence with marker0.
- Real SQL BEGIN/ROLLBACK protects rollback witnesses on the autocommit fixture.
  Connections are closed in finally blocks before any migration transition.
- Tests enforce all four immutable-update guards, unique request/decision slots,
  separate closure slots, exact FK shapes, missing-parent failure and explicit
  fixture parent-delete cascading. Atomic failure witnesses compare original
  schema/head/parent values and retained evidence counts after rollback.
- Stored affinity is stated honestly: numeric string `1` can become INTEGER1;
  TEXT/blob/non-integral/null invalid representations are tested. Marker/evidence
  mismatch is deliberately possible in raw SQL and must be rejected by the
  repository. Synthetic bytes demonstrate SQL does not verify signatures/JSON.
- No imports of active Task2A module/tests; no existing production/API graph,
  package initializer, source DTO, producer or schema descriptor was edited.
  No Git, network, install, listener, actual provider/robot/VPN/native or installed
  database actions were performed.
- Real profile soft-closure, called transactional signing/marker writes,
  historical verification, retention semantics and reader/HTTP installation
  remain subsequent integration gates. The parent-delete witness is schema
  compatibility only, not a deployed purge worker.

## Final SHA256

```text
9eed68e335539cb88039dcae9b945bd904829fc5b14a4841226df30b7bc6c72d  apps/core/migrations/versions/0022_owner_approval_evidence.py
63880a3e0ccb6c9a947b4f7a7435fa35d4cd584232cb197174b335ce6ef837f1  tests/integration/storage/test_owner_approval_evidence_migration.py
4e181fcbe134cbcce1a1f319dc9794666a5bc4c7b8fb7c72dfc13230783387e4  tests/integration/storage/test_migrations.py
```

Hashes recorded in chunk43eef5; no code/test edits followed. No unresolved
task-local concern was found in author self-review; independent review remains
required.
