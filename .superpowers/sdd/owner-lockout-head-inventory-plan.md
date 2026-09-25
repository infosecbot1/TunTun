# Owner Lockout Head and Historical Inventory Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans only after ROOT dispatch. This appendix grants no execution authority. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Reconcile current-head fixture/package expectations with implemented 0025 and proposed 0026 while retaining exact historical 0023/0024 coverage.

**Architecture:** Keep immutable per-revision inventory sets and derive current head by explicit additions. Update only named current-head consumers; pin the ownership historical test to its actual revision. Account explicitly for 0026's intended schema changes in the one search test that calls the head-upgrade/backup API.

**Tech Stack:** Existing Python, pytest, Alembic/SQLCipher, TOML and Makefile; no dependencies.

## Global constraints

- Worktree/cwd: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
- Only this Markdown was written. No Python/source edits, imports/runtime/tests/lint/Git/network/build/install/native or installed-state operations. Main plan remains frozen at `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da`.
- This resolves the P2 fixture reconciliation only; it does not implement 0026, its readers, challenge retention, or recovery producers. Missing 0026 is an explicit implementation dependency.
- No global revision substitution. Exact changes below are confined to seven named files. Leave historical migration sources, `_HEAD=0023`, `_PREVIOUS=0022`, old-release fixtures and explicit downgrade targets untouched.
- Use apply_patch for eventual source edits. The Makefile contains a single long smoke-command line; its exact one-occurrence substring changes below specify complete replacement text without reproducing unrelated command bytes. Do not run the Make target.

## Current checkpoint and contribution accounting

Already implemented: 0025 → 0024; package force-include, Makefile packaged-file assertion, Makefile current head 0025 and empty subject-binding assertion. Do not duplicate/remove them. Existing storage/package/timer/deploy test literals and storage inventories still reflect 0024; that is inherited fixture drift, not new 0026 behavior.

New 0026 contributions: six tables and seven triggers, nullable markers on grants/proposals/preparations, canonical challenge rebuild, one package entry and updated current-head assertion.

| Checkpoint | Tables including alembic_version | Triggers |
| --- | ---: | ---: |
| historical 0023 | 64 | 10 |
| historical 0024 | 65 | 13 |
| implemented 0025 | 66 | 15 |
| proposed 0026 | 72 | 22 |

SHA-256 checkpoints: storage test `82671f8fbd2baf897ac99427c1a1698a5ceccff643387935a0452dcbce774fee`; package test `9ce36e64eea68718903b7c998abc855ef5911738f482e0afe3d69b8d65893770`; search schema test `348637fc4535fc91b3f0afca27b4d7719bd9fa2658190ebb5078fb8b1d0c7243`; timer test `dd0de95971a1a2e08f13b27ba0f3157ea1e1246b0c752a1328c91d8867202a4f`; deploy test `3360148f682cc348155d4c9c377d811026818a6b5b698086896712878dccbfce`; pyproject `b8643b0e32fc152a7ef48a9336faacb2addfa7365a97c389339bbe92564b3af3`; Makefile `474110a54996574ed856e5ac1f4f139bc13ec14789e8c39b70b2d7d3907244c6`.

## Task 1: Exact fixture inventory and current-head assertions

**Modify:** `tests/integration/storage/test_migrations.py`, `tests/integration/timers/test_timer_migration.py`, `tests/integration/deploy/test_core_macos_lifecycle.py`, `tests/integration/search/test_search_status_schema.py`, `tests/unit/test_package_smoke.py`.

**Consumes:** real head migration graph and existing test fixtures; no new helper/API dependency. **Produces:** exact head/historical inventories and tests which discriminate the intended revision rather than silently accepting an arbitrary newer head.

- [ ] In storage test, replace the current `EXPECTED_HEAD_TRIGGERS` assignment at lines 51–63 with the complete following block. Keep `EXPECTED_TRIGGERS` and the later existing table-family definitions unchanged.

```python
CURRENT_HEAD = "0026_owner_lockout_transaction"
INSTALLATION_OWNERSHIP_TRIGGERS = {
    "installation_ownership_no_delete",
    "installation_ownership_no_reinsert",
    "installation_ownership_transition",
}
EXPECTED_0023_TRIGGERS = EXPECTED_TRIGGERS | {
    "action_proposals_admin_session_binding",
    "action_proposals_session_binding_immutable",
    "admin_sessions_action_binding_immutable",
    "memory_record_child_authorities_no_update",
    "action_approval_request_evidence_no_update",
    "action_approval_event_evidence_no_update",
    "memory_approval_request_evidence_no_update",
    "memory_approval_event_evidence_no_update",
}
EXPECTED_0024_TRIGGERS = EXPECTED_0023_TRIGGERS | INSTALLATION_OWNERSHIP_TRIGGERS
SEARCH_SUBJECT_BINDING_TRIGGERS = {
    "search_operation_subject_no_update",
    "search_operation_subject_owned_no_delete",
}
OWNER_LOCKOUT_TRIGGERS = {
    "owner_lockout_retirement_snapshots_no_update",
    "owner_lockout_retirement_snapshots_no_delete",
    "owner_lockout_retirement_receipts_no_update",
    "owner_lockout_retirement_receipts_no_delete",
    "owner_lockout_login_evidence_no_update",
    "owner_lockout_qualifications_no_update",
    "owner_lockout_qualifications_no_delete",
}
EXPECTED_0025_TRIGGERS = EXPECTED_0024_TRIGGERS | SEARCH_SUBJECT_BINDING_TRIGGERS
EXPECTED_HEAD_TRIGGERS = EXPECTED_0025_TRIGGERS | OWNER_LOCKOUT_TRIGGERS
```

- [ ] Replace the storage `EXPECTED_HEAD_TABLES` expression with this complete block. Replace the existing `assert len(EXPECTED_HEAD_TABLES) == 65` with the assertions following it; retain `MAX_QUOTE_MICROS_SGD` and `assert len(EXPECTED_TABLES) == 17` unchanged.

```python
EXPECTED_0023_TABLES = (
    EXPECTED_TABLES
    | TASK1_TABLES
    | MEMORY_TABLES
    | APPROVAL_EVIDENCE_TABLES
    | PRIVACY_TABLES
    | OWNER_AUTH_TABLES
    | LIFECYCLE_TABLES
    | WEBAUTHN_TABLES
    | LOCAL_PRESENCE_TABLES
    | BACKUP_TABLES
    | SEARCH_STATUS_TABLES
)
EXPECTED_0024_TABLES = EXPECTED_0023_TABLES | {"installation_ownership"}
EXPECTED_0025_TABLES = EXPECTED_0024_TABLES | {"search_operation_subject_bindings"}
OWNER_LOCKOUT_TABLES = {
    "owner_admin_recovery_epochs",
    "owner_lockout_runs",
    "owner_lockout_retirement_snapshots",
    "owner_lockout_retirement_receipts",
    "owner_lockout_login_evidence",
    "owner_lockout_qualifications",
}
EXPECTED_HEAD_TABLES = EXPECTED_0025_TABLES | OWNER_LOCKOUT_TABLES
```

```python
assert len(EXPECTED_0023_TABLES) == 64
assert len(EXPECTED_0024_TABLES) == 65
assert len(EXPECTED_0025_TABLES) == 66
assert len(EXPECTED_HEAD_TABLES) == 72
assert len(EXPECTED_0023_TRIGGERS) == 10
assert len(EXPECTED_0024_TRIGGERS) == 13
assert len(EXPECTED_0025_TRIGGERS) == 15
assert len(EXPECTED_HEAD_TRIGGERS) == 22
```

- [ ] Apply these function-anchored storage patches. Hunks without line numbers use exact source context, not a broad replacement.

```diff
@@ def test_release_migration_graph_has_single_search_status_lifecycle_head(
-    assert script.get_heads() == ["0024_installation_ownership"]
+    assert script.get_heads() == [CURRENT_HEAD]
+    assert script.get_revision(CURRENT_HEAD).down_revision == (
+        "0025_search_operation_subject_binding"
+    )
+    assert script.get_revision("0025_search_operation_subject_binding").down_revision == (
+        "0024_installation_ownership"
+    )
     assert script.get_revision("0024_installation_ownership").down_revision == (
@@ def test_upgrade_from_old_0010_rebuilds_webauthn_challenge_restore_checks(
         assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-            ("0024_installation_ownership",)
+            (CURRENT_HEAD,)
         ]
@@
-def test_installation_ownership_current_head_cannot_be_downgraded(tmp_path: Path) -> None:
+def test_installation_ownership_0024_cannot_be_downgraded(tmp_path: Path) -> None:
     path = _private_path(tmp_path, "ownership-downgrade.db")
     config = _config(path)
-    command.upgrade(config, "head")
+    command.upgrade(config, "0024_installation_ownership")
@@
         assert db.execute("SELECT state FROM installation_ownership").fetchall() == [
             ("unavailable",)
         ]
+        assert _non_sqlite_tables(db) == EXPECTED_0024_TABLES
+        assert _triggers(db) == EXPECTED_0024_TRIGGERS
@@ def test_downgrade_ddl_is_atomic_when_revision_fails(
-    assert _non_sqlite_tables(db) == EXPECTED_HEAD_TABLES - {"installation_ownership"}
-    assert _triggers(db) == EXPECTED_HEAD_TRIGGERS - {
-        "installation_ownership_no_delete",
-        "installation_ownership_no_reinsert",
-        "installation_ownership_transition",
-    }
+    assert _non_sqlite_tables(db) == EXPECTED_0023_TABLES
+    assert _triggers(db) == EXPECTED_0023_TRIGGERS
@@ def test_enrollment_template_binding_columns_are_migrated(
     assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-        ("0024_installation_ownership",)
+        (CURRENT_HEAD,)
     ]
```

The ownership rename makes the now-explicit historical scope visible. Its expected 0024 version stays unchanged. Foundation/base upgrade/downgrade setup stays unchanged; only its final head assertions now consume the new exact sets.

- [ ] In **only** these eight storage functions, replace every exact expression `"0024_installation_ownership"` with `CURRENT_HEAD` (including the two expected dictionary values). There are ten replacements total. This is the complete finite target list; all functions already create their DB using `head`. Their experimental-search namespace assertions remain unchanged.

```text
test_lifecycle_migration_state_verifier_accepts_exact_main_head_and_absent_search
test_lifecycle_migration_state_verifier_rejects_arbitrary_main_head
test_lifecycle_migration_state_verifier_rejects_arbitrary_search_namespace
test_lifecycle_migration_state_verifier_rejects_search_tables_without_namespace
test_lifecycle_migration_state_verifier_accepts_exact_search_namespace
test_lifecycle_migration_state_verifier_rejects_search_namespace_missing_table
test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_table
test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_view
```

- [ ] Apply these three single-location literal changes, leaving all other bodies untouched:

```diff
--- tests/integration/timers/test_timer_migration.py
+++ tests/integration/timers/test_timer_migration.py
@@ def test_timer_schema_is_encrypted_and_constrains_transition_shapes(tmp_path: Path) -> None:
-            ("0024_installation_ownership",)
+            ("0026_owner_lockout_transaction",)
--- tests/integration/deploy/test_core_macos_lifecycle.py
+++ tests/integration/deploy/test_core_macos_lifecycle.py
@@ def test_storage_migration_graph_accepts_packaged_current_authoritative_head() -> None:
-        == "0024_installation_ownership"
+        == "0026_owner_lockout_transaction"
--- tests/integration/search/test_search_status_schema.py
+++ tests/integration/search/test_search_status_schema.py
@@
-_CURRENT_HEAD = "0025_search_operation_subject_binding"
+_CURRENT_HEAD = "0026_owner_lockout_transaction"
```

### Necessary search-head preservation reconciliation

Main Task 1's `_CURRENT_HEAD only` direction is insufficient against actual source: this one test upgrades to head and compares exact sqlite_master SQL excluding only search/ownership. 0026 intentionally changes four legacy tables and recreates two indexes. Do not erase the unrelated-schema oracle or pin this backup/head API test to an older target. The following replacement keeps exact SQL for everything outside the enumerated intentional delta and checks legacy structural/row preservation explicitly. The dedicated lockout migration suite remains responsible for new CHECK/state/shape coverage; run its upgrade-preservation selector alongside this gate.

- [ ] Replace **only** `test_upgrade_creates_only_incomplete_schema_and_preserves_sources` with the complete body below. Other search tests, `_previous_database`, `schema_path`, `_HEAD` and `_PREVIOUS` remain unchanged.

```python
def test_upgrade_creates_only_incomplete_schema_and_preserves_sources(tmp_path: Path) -> None:
    sidecar_table = "search_operation_subject_bindings"
    lockout_tables = {
        "owner_admin_recovery_epochs", "owner_lockout_runs",
        "owner_lockout_retirement_snapshots", "owner_lockout_retirement_receipts",
        "owner_lockout_login_evidence", "owner_lockout_qualifications",
    }
    markers = {
        "authentication_grants": "revoked_at",
        "prepared_mutations": "authority_retired_at",
        "action_proposals": "authority_retired_at",
    }
    changed_tables = set(markers) | {"webauthn_challenges"}
    changed_objects = {("table", name) for name in changed_tables} | {
        ("index", "ix_webauthn_challenges_expiry"),
        ("index", "ix_webauthn_challenges_subject"),
    }

    def structure(
        db: sqlcipher3.Connection, table: str
    ) -> tuple[
        list[tuple[object, ...]],
        list[tuple[object, ...]],
        list[tuple[bool, tuple[object, ...], bool]],
    ]:
        return (
            db.execute(f"PRAGMA table_xinfo({table})").fetchall(),
            sorted(tuple(row[2:]) for row in db.execute(f"PRAGMA foreign_key_list({table})")),
            sorted(
                (bool(row[2]), tuple(part[2] for part in db.execute(
                    f"PRAGMA index_info('{row[1]}')"
                )), bool(row[4]))
                for row in db.execute(f"PRAGMA index_list({table})")
            ),
        )

    path = _previous_database(tmp_path)
    connection = open_sqlcipher(path, _KEY)
    try:
        before_rows = _source_rows(connection)
        before_schema = _schema(connection)
        before_structure = {table: structure(connection, table) for table in changed_tables}
        before_legacy_rows = {
            table: connection.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()
            for table in changed_tables
        }
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone() == (
            _PREVIOUS,
        )
    finally:
        connection.close()
    backup = path.with_name("before-search-status.db")
    upgrade_encrypted(path, _KEY, backup)
    connection = open_sqlcipher(path, _KEY)
    try:
        after_schema = _schema(connection)
        names = {row[1] for row in after_schema if row[0] == "table"}
        assert set(_TABLES) <= names
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone() == (
            _CURRENT_HEAD,
        )
        assert _source_rows(connection) == before_rows
        added_tables = set(_TABLES) | {"installation_ownership", sidecar_table} | lockout_tables
        assert names == {row[1] for row in before_schema if row[0] == "table"} | added_tables
        assert [
            row for row in after_schema
            if row[2] not in added_tables and (row[0], row[1]) not in changed_objects
        ] == [row for row in before_schema if (row[0], row[1]) not in changed_objects]
        for table in changed_tables:
            columns, foreign_keys, indexes = structure(connection, table)
            old_columns, old_foreign_keys, old_indexes = before_structure[table]
            assert foreign_keys == old_foreign_keys
            assert indexes == old_indexes
            if table in markers:
                assert columns[:-1] == old_columns
                assert columns[-1] == (len(old_columns), markers[table], "TEXT", 0, None, 0, 0)
                assert connection.execute(
                    f"SELECT COUNT(*) FROM {table} WHERE {markers[table]} IS NOT NULL"
                ).fetchone() == (0,)
            else:
                assert columns == old_columns
            selected = ",".join('"' + str(row[1]) + '"' for row in old_columns)
            assert connection.execute(
                f"SELECT {selected} FROM {table} ORDER BY id"
            ).fetchall() == before_legacy_rows[table]
        assert {
            (row[0], row[1], row[2]) for row in after_schema if row[2] == sidecar_table
        } == {
            ("table", sidecar_table, sidecar_table),
            ("index", "sqlite_autoindex_search_operation_subject_bindings_1", sidecar_table),
            ("index", "sqlite_autoindex_search_operation_subject_bindings_2", sidecar_table),
            ("index", "search_operation_subject_target", sidecar_table),
            ("trigger", "search_operation_subject_no_update", sidecar_table),
            ("trigger", "search_operation_subject_owned_no_delete", sidecar_table),
        }
        for table in lockout_tables:
            assert connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (0,)
        assert connection.execute("SELECT * FROM search_status_coverage").fetchall() == [
            (1, 1, 1, "incomplete", 0, None, None)
        ]
        for table in _TABLES[1:]:
            assert connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (0,)
        assert connection.execute(
            "SELECT COUNT(*) FROM search_operation_subject_bindings"
        ).fetchone() == (0,)
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        connection.close()
    copied = open_sqlcipher(backup, _KEY)
    try:
        assert _source_rows(copied) == before_rows
        assert _schema(copied) == before_schema
        assert copied.execute("SELECT version_num FROM alembic_version").fetchone() == (_PREVIOUS,)
    finally:
        copied.close()
```

- [ ] In `tests/unit/test_package_smoke.py::test_core_wheel_smoke_assertions_track_packaged_migration_head`, replace only the current-head assertion suffix `'== [("0024_installation_ownership",)]'` with `'== [("0026_owner_lockout_transaction",)]'`. After the existing 0024 file-existence assertion, insert this exact code; keep every older package/search/resource assertion intact:

```python
    for revision in (
        "0025_search_operation_subject_binding",
        "0026_owner_lockout_transaction",
    ):
        name = revision + ".py"
        assert force_include["migrations/versions/" + name] == (
            "tuntun_core/_migration_assets/migrations/versions/" + name
        )
        assert (
            'assert (config_path.parent / "migrations" / "versions" / '
            f'"{name}").is_file()'
        ) in makefile
    for table in (
        "search_operation_subject_bindings",
        "owner_lockout_runs",
        "owner_lockout_qualifications",
    ):
        assert f'assert db.execute("SELECT COUNT(*) FROM {table}").fetchone() == (0,)' in makefile
    assert 'assert "revoked_at" in {row[1] for row in db.execute("PRAGMA table_info(authentication_grants)")}' in makefile
    assert 'assert "authority_retired_at" in {row[1] for row in db.execute("PRAGMA table_info(action_proposals)")}' in makefile
    assert 'assert "authority_retired_at" in prepared_columns' in makefile
    assert 'assert {"owner_admin_recovery_epochs", "owner_lockout_runs", "owner_lockout_retirement_snapshots", "owner_lockout_retirement_receipts", "owner_lockout_login_evidence", "owner_lockout_qualifications"} <= lifecycle_tables' in makefile
```

## Task 2: Exact package/Makefile additions

**Modify:** `apps/core/pyproject.toml`, repository `Makefile`. **Consumes:** separately implemented 0026 migration. **Produces:** matching packaged migration and current-head source assertions. No wheel build/install invocation.

- [ ] Add this one line directly after the existing 0025 force-include mapping:

```toml
"migrations/versions/0026_owner_lockout_transaction.py" = "tuntun_core/_migration_assets/migrations/versions/0026_owner_lockout_transaction.py"
```

- [ ] In the single Makefile wheel-smoke Python command at line 100, apply exactly these three one-occurrence replacements. Do not replace revisions elsewhere in Makefile. Each OLD and NEW block is complete literal inline command text (NEW retains its OLD prerequisite where appropriate).

OLD:
```text
assert (config_path.parent / "migrations" / "versions" / "0025_search_operation_subject_binding.py").is_file();
```
NEW:
```text
assert (config_path.parent / "migrations" / "versions" / "0025_search_operation_subject_binding.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0026_owner_lockout_transaction.py").is_file();
```

OLD:
```text
assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [("0025_search_operation_subject_binding",)];
```
NEW:
```text
assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [("0026_owner_lockout_transaction",)];
```

OLD:
```text
assert "search_operation_subject_bindings" in lifecycle_tables;
```
NEW:
```text
assert "search_operation_subject_bindings" in lifecycle_tables; assert {"owner_admin_recovery_epochs", "owner_lockout_runs", "owner_lockout_retirement_snapshots", "owner_lockout_retirement_receipts", "owner_lockout_login_evidence", "owner_lockout_qualifications"} <= lifecycle_tables; assert "revoked_at" in {row[1] for row in db.execute("PRAGMA table_info(authentication_grants)")}; assert "authority_retired_at" in {row[1] for row in db.execute("PRAGMA table_info(action_proposals)")}; assert "authority_retired_at" in prepared_columns; assert db.execute("SELECT COUNT(*) FROM owner_lockout_runs").fetchone() == (0,); assert db.execute("SELECT COUNT(*) FROM owner_lockout_qualifications").fetchone() == (0,);
```

## Task 3: Finite ROOT-only qualification

- [ ] ROOT first stages Task 1 test changes against existing 0025/package source. Valid RED is exact expected 0026/72/22/schema/package mismatch; absence of new 0026 cannot be treated as lockout behavioral RED. If root already implemented 0026, retain that checkpoint instead and distinguish stale expectations from migration defects.
- [ ] ROOT applies/reviews Task 2 and independently supplied 0026, then runs the same relevant selectors GREEN. The new migration appendix's preservation selector is a dependency, not code copied here. Unexpected SQLCipher/fixture failures stop qualification; do not relax inventories.
- [ ] Review only the listed source edits and confirm all historical revision literals outside the exact named edits are unchanged. No Git or build target is prescribed.

Complete bounded wrapper (ROOT-owned runtime only):

```sh
bounded() {
  .venv/bin/python -c '
import os, signal, subprocess, sys
def interrupted(signum, frame):
    raise KeyboardInterrupt
signal.signal(signal.SIGTERM, interrupted)
child = subprocess.Popen(sys.argv[1:], start_new_session=True,
    env=dict(os.environ, TMPDIR="/private/tmp", PYTHONDONTWRITEBYTECODE="1"))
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

Source/package/graph gate (three cases; no wheel build):

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/unit/test_package_smoke.py::test_core_wheel_smoke_assertions_track_packaged_migration_head \
  tests/integration/storage/test_migrations.py::test_release_migration_graph_has_single_search_status_lifecycle_head \
  tests/integration/deploy/test_core_macos_lifecycle.py::test_storage_migration_graph_accepts_packaged_current_authoritative_head
```

Storage current/historical gate (five cases):

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/storage/test_migrations.py::test_foundation_upgrade_downgrade_upgrade \
  tests/integration/storage/test_migrations.py::test_installation_ownership_0024_cannot_be_downgraded \
  tests/integration/storage/test_migrations.py::test_downgrade_ddl_is_atomic_when_revision_fails \
  tests/integration/storage/test_migrations.py::test_upgrade_from_old_0010_rebuilds_webauthn_challenge_restore_checks \
  tests/integration/storage/test_migrations.py::test_enrollment_template_binding_columns_are_migrated
```

Migration-state verifier gate (ten cases; only temporary SQLCipher storage):

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/storage/test_migrations.py::test_lifecycle_migration_state_verifier_accepts_exact_main_head_and_absent_search \
  tests/integration/storage/test_migrations.py::test_lifecycle_migration_state_verifier_rejects_arbitrary_main_head \
  tests/integration/storage/test_migrations.py::test_lifecycle_migration_state_verifier_rejects_arbitrary_search_namespace \
  tests/integration/storage/test_migrations.py::test_lifecycle_migration_state_verifier_rejects_search_tables_without_namespace \
  tests/integration/storage/test_migrations.py::test_lifecycle_migration_state_verifier_accepts_exact_search_namespace \
  tests/integration/storage/test_migrations.py::test_lifecycle_migration_state_verifier_rejects_search_namespace_missing_table \
  tests/integration/storage/test_migrations.py::test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_table \
  tests/integration/storage/test_migrations.py::test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_view
```

Search/timer/dedicated migration preservation gate (four cases):

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_search_status_schema.py::test_upgrade_creates_only_incomplete_schema_and_preserves_sources \
  tests/integration/search/test_search_status_schema.py::test_downgrade_removes_only_own_schema_and_reupgrade_stays_incomplete \
  tests/integration/timers/test_timer_migration.py::test_timer_schema_is_encrypted_and_constrains_transition_shapes \
  tests/integration/storage/test_owner_lockout_migration.py::test_upgrade_preserves_all_legacy_rows_fks_indexes_and_triggers
```

Total: 22 explicit cases, no whole-module/broad discovery. Existing fixtures retain their cleanup; after timeout/unresolved handles ROOT reconciles custody before the next command. No installed lifecycle/native tests are selected. Expected final GREEN means all 22 pass on the accepted complete 0026 slice, not proof of recovery success.

## Self-review and handoff

All five main Task 1 fixture targets plus its package/Makefile targets are covered. Historic 0023/0024 sets are independent of evolving head. Search backup retains its original exact backup schema and source-byte checks, plus exact unaffected sqlite_master checks; only six named intentional legacy SQL-object changes use structural/row comparison, backed by the dedicated migration suite. Existing 0025 source/package contributions are retained, not recreated. No P1 retention change or unrelated test cleanup is included.

This is source-only writing-plans output for ROOT review, not an implementation or passing-test claim.
