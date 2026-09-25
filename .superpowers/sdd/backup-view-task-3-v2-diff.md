# Incremental owner-backup task 3-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty paths compared with captured turn baseline, clean paths with HEAD, new paths with empty.


## apps/core/migrations/versions/0018_owner_backup_page_index.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/migrations/versions/0018_owner_backup_page_index.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/migrations/versions/0018_owner_backup_page_index.py
index e69de29..9b2db5c 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/migrations/versions/0018_owner_backup_page_index.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/migrations/versions/0018_owner_backup_page_index.py
@@ -0,0 +1,22 @@
+from __future__ import annotations
+
+from alembic import op
+
+revision = "0018_owner_backup_page_index"
+down_revision = "0017_failed_backup_creation"
+branch_labels = None
+depends_on = None
+
+
+def upgrade() -> None:
+    op.execute(
+        "CREATE INDEX managed_backups_household_created_id "
+        "ON managed_backups (household_id, created_at DESC, backup_id DESC)"
+    )
+
+
+def downgrade() -> None:
+    op.drop_index(
+        "managed_backups_household_created_id",
+        table_name="managed_backups",
+    )

## tests/integration/storage/test_owner_backup_page_index.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_owner_backup_page_index.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_backup_page_index.py
index e69de29..1b4190c 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_owner_backup_page_index.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_backup_page_index.py
@@ -0,0 +1,253 @@
+from __future__ import annotations
+
+import os
+from pathlib import Path
+
+from alembic import command
+from alembic.config import Config
+from sqlcipher3 import dbapi2 as sqlcipher3  # type: ignore[import-untyped]
+from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
+
+KEY = bytes(range(32))
+OLD_REVISION = "0017_failed_backup_creation"
+NEW_REVISION = "0018_owner_backup_page_index"
+INDEX_NAME = "managed_backups_household_created_id"
+HOUSEHOLD_ID = "00000000-0000-0000-0000-000000000101"
+
+_INSERT_BACKUP = """INSERT INTO managed_backups
+    (backup_id,household_id,proposal_id,create_idempotency_key,recipient_key_id,path,
+     confirmation_label,manifest_json,manifest_sha256,archive_id,state,integrity_state,
+     created_at,completed_at,verified_at,content_indexed_at,restore_run_id,
+     restore_started_at,restored_at,last_error)
+    VALUES
+    (:backup_id,:household_id,:proposal_id,:create_idempotency_key,:recipient_key_id,:path,
+     :confirmation_label,:manifest_json,:manifest_sha256,:archive_id,:state,:integrity_state,
+     :created_at,:completed_at,:verified_at,:content_indexed_at,:restore_run_id,
+     :restore_started_at,:restored_at,:last_error)"""
+
+_FIRST_PAGE_QUERY = """SELECT backup_id, confirmation_label, state, integrity_state,
+    created_at, completed_at, manifest_json, manifest_sha256, archive_id
+    FROM managed_backups
+    WHERE household_id=?
+    ORDER BY created_at DESC, backup_id DESC
+    LIMIT 101"""
+
+_CURSOR_PAGE_QUERY = """SELECT backup_id, confirmation_label, state, integrity_state,
+    created_at, completed_at, manifest_json, manifest_sha256, archive_id
+    FROM managed_backups
+    WHERE household_id=? AND (created_at, backup_id) < (?, ?)
+    ORDER BY created_at DESC, backup_id DESC
+    LIMIT 101"""
+
+
+def _private_path(tmp_path: Path, name: str) -> Path:
+    root = Path(os.path.realpath(tmp_path)) / "private"
+    root.mkdir(mode=0o700, exist_ok=True)
+    root.chmod(0o700)
+    return root / name
+
+
+def _config(path: Path) -> Config:
+    config = Config("apps/core/alembic.ini")
+    config.attributes["sqlcipher_path"] = path
+    config.attributes["sqlcipher_key"] = KEY
+    return config
+
+
+def _backup_row(number: int, **overrides: object) -> dict[str, object]:
+    suffix = f"{number:012d}"
+    row: dict[str, object] = {
+        "backup_id": f"00000000-0000-0000-0000-{suffix}",
+        "household_id": HOUSEHOLD_ID,
+        "proposal_id": f"10000000-0000-0000-0000-{suffix}",
+        "create_idempotency_key": f"20000000-0000-0000-0000-{suffix}",
+        "recipient_key_id": "synthetic-recipient-v1",
+        "path": f"/synthetic/backup-{number}.tuntun",
+        "confirmation_label": "synthetic-complete",
+        "manifest_json": "{}",
+        "manifest_sha256": "a" * 64,
+        "archive_id": f"{number:032x}",
+        "state": "available",
+        "integrity_state": "not_verified",
+        "created_at": f"2026-09-20T01:02:{number:02d}.000004Z",
+        "completed_at": "2026-09-20T02:02:03.000004Z",
+        "verified_at": None,
+        "content_indexed_at": None,
+        "restore_run_id": None,
+        "restore_started_at": None,
+        "restored_at": None,
+        "last_error": None,
+    }
+    row.update(overrides)
+    return row
+
+
+def _incomplete_failed_row(number: int) -> dict[str, object]:
+    return _backup_row(
+        number,
+        confirmation_label=None,
+        manifest_json=None,
+        manifest_sha256=None,
+        archive_id=None,
+        state="failed",
+        integrity_state="failed",
+        completed_at="2026-09-20T02:02:03.000004Z",
+        last_error="synthetic creation failure",
+    )
+
+
+def _table_schema(db: sqlcipher3.Connection, table: str) -> str:
+    value = db.execute(
+        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)
+    ).fetchone()[0]
+    assert isinstance(value, str)
+    return value
+
+
+def _foreign_keys(db: sqlcipher3.Connection, table: str) -> list[tuple[object, ...]]:
+    return db.execute(f"PRAGMA foreign_key_list('{table}')").fetchall()
+
+
+def _index_sql(db: sqlcipher3.Connection) -> str | None:
+    row = db.execute(
+        "SELECT sql FROM sqlite_master WHERE type='index' AND name=?", (INDEX_NAME,)
+    ).fetchone()
+    return None if row is None else str(row[0])
+
+
+def _assert_page_plan_uses_composite_index(
+    db: sqlcipher3.Connection,
+    query: str,
+    parameters: tuple[str, ...],
+) -> None:
+    plan = db.execute("EXPLAIN QUERY PLAN " + query, parameters).fetchall()
+    plan_details = [str(row[3]) for row in plan]
+    assert any(
+        detail.startswith(f"SEARCH managed_backups USING INDEX {INDEX_NAME} ")
+        for detail in plan_details
+    )
+    assert not any("TEMP B-TREE" in detail for detail in plan_details)
+
+
+def _assert_integrity(db: sqlcipher3.Connection) -> None:
+    assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
+    assert db.execute("PRAGMA foreign_key_check").fetchall() == []
+
+
+def test_upgrade_adds_composite_index_without_changing_rows_schema_or_foreign_keys(
+    tmp_path: Path,
+) -> None:
+    path = _private_path(tmp_path, "owner-backup-page-index-upgrade.db")
+    config = _config(path)
+    command.upgrade(config, OLD_REVISION)
+    available = _backup_row(1)
+    incomplete_failed = _incomplete_failed_row(2)
+    db = open_sqlcipher(path, KEY)
+    try:
+        db.execute(_INSERT_BACKUP, available)
+        db.execute(_INSERT_BACKUP, incomplete_failed)
+        db.execute(
+            "INSERT INTO managed_backup_profile_index "
+            "(backup_id,profile_id,evidence_sha256,indexed_at) VALUES(?,?,?,?)",
+            (
+                available["backup_id"],
+                "30000000-0000-0000-0000-000000000001",
+                "b" * 64,
+                "2026-09-20T03:02:03.000004Z",
+            ),
+        )
+        db.commit()
+        rows_before = db.execute("SELECT * FROM managed_backups ORDER BY backup_id").fetchall()
+        children_before = db.execute(
+            "SELECT * FROM managed_backup_profile_index ORDER BY backup_id,profile_id"
+        ).fetchall()
+        schemas_before = {
+            table: _table_schema(db, table)
+            for table in ("managed_backups", "managed_backup_profile_index")
+        }
+        foreign_keys_before = _foreign_keys(db, "managed_backup_profile_index")
+        assert _index_sql(db) is None
+    finally:
+        db.close()
+
+    command.upgrade(config, NEW_REVISION)
+    db = open_sqlcipher(path, KEY)
+    try:
+        assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [(NEW_REVISION,)]
+        assert db.execute("SELECT * FROM managed_backups ORDER BY backup_id").fetchall() == (
+            rows_before
+        )
+        assert (
+            db.execute(
+                "SELECT * FROM managed_backup_profile_index ORDER BY backup_id,profile_id"
+            ).fetchall()
+            == children_before
+        )
+        assert {
+            table: _table_schema(db, table)
+            for table in ("managed_backups", "managed_backup_profile_index")
+        } == schemas_before
+        assert _foreign_keys(db, "managed_backup_profile_index") == foreign_keys_before
+        assert _index_sql(db) == (
+            "CREATE INDEX managed_backups_household_created_id "
+            "ON managed_backups (household_id, created_at DESC, backup_id DESC)"
+        )
+        _assert_page_plan_uses_composite_index(db, _FIRST_PAGE_QUERY, (HOUSEHOLD_ID,))
+        _assert_page_plan_uses_composite_index(
+            db,
+            _CURSOR_PAGE_QUERY,
+            (
+                HOUSEHOLD_ID,
+                str(available["created_at"]),
+                str(available["backup_id"]),
+            ),
+        )
+        _assert_integrity(db)
+    finally:
+        db.close()
+
+
+def test_downgrade_and_reupgrade_only_remove_and_restore_page_index(
+    tmp_path: Path,
+) -> None:
+    path = _private_path(tmp_path, "owner-backup-page-index-roundtrip.db")
+    config = _config(path)
+    command.upgrade(config, NEW_REVISION)
+    db = open_sqlcipher(path, KEY)
+    try:
+        db.execute(_INSERT_BACKUP, _backup_row(3))
+        db.execute(_INSERT_BACKUP, _incomplete_failed_row(4))
+        db.commit()
+        rows_before = db.execute("SELECT * FROM managed_backups ORDER BY backup_id").fetchall()
+        schema_before = _table_schema(db, "managed_backups")
+        foreign_keys_before = _foreign_keys(db, "managed_backup_profile_index")
+        assert _index_sql(db) is not None
+    finally:
+        db.close()
+
+    command.downgrade(config, OLD_REVISION)
+    db = open_sqlcipher(path, KEY)
+    try:
+        assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [(OLD_REVISION,)]
+        assert _index_sql(db) is None
+        assert db.execute("SELECT * FROM managed_backups ORDER BY backup_id").fetchall() == (
+            rows_before
+        )
+        assert _table_schema(db, "managed_backups") == schema_before
+        assert _foreign_keys(db, "managed_backup_profile_index") == foreign_keys_before
+        _assert_integrity(db)
+    finally:
+        db.close()
+
+    command.upgrade(config, NEW_REVISION)
+    db = open_sqlcipher(path, KEY)
+    try:
+        assert _index_sql(db) is not None
+        assert db.execute("SELECT * FROM managed_backups ORDER BY backup_id").fetchall() == (
+            rows_before
+        )
+        assert _table_schema(db, "managed_backups") == schema_before
+        assert _foreign_keys(db, "managed_backup_profile_index") == foreign_keys_before
+        _assert_integrity(db)
+    finally:
+        db.close()

## apps/core/pyproject.toml

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/pyproject.toml b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/pyproject.toml
index 1785124..f9f2751 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/pyproject.toml
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/pyproject.toml
@@ -65,13 +65,14 @@ path = "hatch_build.py"
 "migrations/versions/0008_prepared_mutations.py" = "tuntun_core/_migration_assets/migrations/versions/0008_prepared_mutations.py"
 "migrations/versions/0009_lifecycle_action_results.py" = "tuntun_core/_migration_assets/migrations/versions/0009_lifecycle_action_results.py"
 "migrations/versions/0010_production_webauthn.py" = "tuntun_core/_migration_assets/migrations/versions/0010_production_webauthn.py"
 "migrations/versions/0011_local_presence_recovery.py" = "tuntun_core/_migration_assets/migrations/versions/0011_local_presence_recovery.py"
 "migrations/versions/0012_managed_backups.py" = "tuntun_core/_migration_assets/migrations/versions/0012_managed_backups.py"
 "migrations/versions/0013_restore_webauthn_challenge_compat.py" = "tuntun_core/_migration_assets/migrations/versions/0013_restore_webauthn_challenge_compat.py"
 "migrations/versions/0014_argon2id_human_credentials.py" = "tuntun_core/_migration_assets/migrations/versions/0014_argon2id_human_credentials.py"
 "migrations/versions/0015_owner_action_sessions.py" = "tuntun_core/_migration_assets/migrations/versions/0015_owner_action_sessions.py"
 "migrations/versions/0016_private_beta_child_trial_consent.py" = "tuntun_core/_migration_assets/migrations/versions/0016_private_beta_child_trial_consent.py"
 "migrations/versions/0017_failed_backup_creation.py" = "tuntun_core/_migration_assets/migrations/versions/0017_failed_backup_creation.py"
+"migrations/versions/0018_owner_backup_page_index.py" = "tuntun_core/_migration_assets/migrations/versions/0018_owner_backup_page_index.py"
 "src/tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c" = "tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c"
 "src/tuntun_core/_preflight_artifacts/native/preflight-spawn/preflight_spawn.c" = "tuntun_core/_preflight_artifacts/native/preflight-spawn/preflight_spawn.c"
 "src/tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json" = "tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json"

## Makefile

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/Makefile b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/Makefile
index f230b37..d869bb4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/Makefile
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/Makefile
@@ -90,14 +90,14 @@ core-wheel-smoke:
 	export UV_CACHE_DIR="$$smoke/uv-cache"; \
 	uv build --package tuntun-contracts --wheel --out-dir "$$smoke/dist"; \
 	uv build --package tuntun-privacy-atomic --wheel --out-dir "$$smoke/dist"; \
 	uv build --package tuntun-core --out-dir "$$smoke/dist"; \
 	set -- "$$smoke"/dist/tuntun_core-*.whl; \
 	[ "$$#" -eq 1 ] && [ -f "$$1" ]; \
 	core_wheel="$$1"; \
 	uv venv --python 3.12 "$$smoke/venv"; \
 	uv pip install --resolution highest --find-links "$$smoke/dist" --python "$$smoke/venv/bin/python" "$$core_wheel"; \
 	mkdir -m 700 "$$smoke/private-db"; \
-	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import importlib.util as u, json, os; from importlib.metadata import requires, version; from pathlib import Path; from uuid import UUID; assert u.find_spec("tuntun_testing") is None; from typer.testing import CliRunner; from tuntun_core.cli.main import app; import tuntun_core.cli.commands.simulate; from tuntun_core.adapters.sqlcipher import migrations as migration_module; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; from tuntun_core.adapters.sqlcipher.crypto import RecordCipher, RecordContext; assert "tuntun-contracts==0.1.0-beta.1" in (requires("tuntun-core") or []); assert version("tuntun-contracts") == "0.1.0b1"; config_path = migration_module._migration_config_path(); assert "_migration_assets" in config_path.parts; assert (config_path.parent / "migrations" / "versions" / "0003_biometric_template_enrollment_binding.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0004_authentication.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0005_memory.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0006_timers.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0007_privacy_post_response_jobs.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0008_prepared_mutations.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0009_lifecycle_action_results.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0010_production_webauthn.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0011_local_presence_recovery.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0012_managed_backups.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0013_restore_webauthn_challenge_compat.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0014_argon2id_human_credentials.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0015_owner_action_sessions.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0016_private_beta_child_trial_consent.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0017_failed_backup_creation.py").is_file(); key = bytes(range(32)); db_path = Path(os.environ["TUNTUN_CORE_WHEEL_DB"]); migration_module.upgrade_encrypted(db_path, key, None); db = open_sqlcipher(db_path, key); assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [("0017_failed_backup_creation",)]; consent_schema = db.execute("SELECT sql FROM sqlite_master WHERE type=? AND name=?", ("table", "consent_receipts")).fetchone()[0]; assert "private_beta_child_trial" in consent_schema; assert "guardian_generation IS NOT NULL" in consent_schema; enrollment_columns = {row[1] for row in db.execute("PRAGMA table_info(enrollment_sessions)")}; template_columns = {row[1] for row in db.execute("PRAGMA table_info(biometric_templates)")}; memory_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_records)")}; proposal_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_proposals)")}; timer_columns = {row[1] for row in db.execute("PRAGMA table_info(timers)")}; privacy_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "privacy_post_response_%"))}; prepared_columns = {row[1] for row in db.execute("PRAGMA table_info(prepared_mutations)")}; lan_session_fk = {(row[2], row[3], row[4]) for row in db.execute("PRAGMA foreign_key_list(lan_admin_sessions)")}; lifecycle_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=?", ("table",))}; managed_backup_columns = {row[1] for row in db.execute("PRAGMA table_info(managed_backups)")}; assert "synthetic_template_id" in enrollment_columns; assert "enrollment_session_id" in template_columns; assert "content_json" in memory_columns; assert "confidence_micros" in proposal_columns; assert {"state", "claim_id", "announcement_receipt_id"} <= timer_columns; assert {"privacy_post_response_jobs", "privacy_post_response_component_jobs"} <= privacy_tables; assert {"admin_session_id", "owner_generation", "intent_commitment_hmac"} <= prepared_columns; assert ("admin_sessions", "admin_session_id", "id") in lan_session_fk; assert "lifecycle_action_results" in lifecycle_tables; assert "webauthn_credentials" in lifecycle_tables; assert "local_presence_receipts" in lifecycle_tables; assert "managed_backups" in lifecycle_tables; assert "managed_backup_profile_index" in lifecycle_tables; assert "backup_recovery_recipients" in lifecycle_tables; assert "content_indexed_at" in managed_backup_columns; db.close(); context = RecordContext(household_id=UUID(int=1), table="biometric_templates", row_id=UUID(int=2), purpose="voice-template", schema_version="1.0"); cipher = RecordCipher(bytes(range(32))); encrypted = cipher.encrypt(b"isolated-wheel-record-sentinel", context); assert cipher.decrypt(encrypted, context) == b"isolated-wheel-record-sentinel"; result = CliRunner().invoke(app, ["version"]); assert result.exit_code == 0 and result.stdout == "0.1.0-beta.1\n"; missing = CliRunner().invoke(app, ["simulate", "--scenario", "missing.yaml"]); assert missing.exit_code == 2 and missing.stdout == "" and missing.stderr == "simulation-extra-required\n"; models = CliRunner().invoke(app, ["models", "list"]); assert models.exit_code == 0; model_payload = json.loads(models.stdout); assert [entry["id"] for entry in model_payload] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
+	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import importlib.util as u, json, os; from importlib.metadata import requires, version; from pathlib import Path; from uuid import UUID; assert u.find_spec("tuntun_testing") is None; from typer.testing import CliRunner; from tuntun_core.cli.main import app; import tuntun_core.cli.commands.simulate; from tuntun_core.adapters.sqlcipher import migrations as migration_module; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; from tuntun_core.adapters.sqlcipher.crypto import RecordCipher, RecordContext; assert "tuntun-contracts==0.1.0-beta.1" in (requires("tuntun-core") or []); assert version("tuntun-contracts") == "0.1.0b1"; config_path = migration_module._migration_config_path(); assert "_migration_assets" in config_path.parts; assert (config_path.parent / "migrations" / "versions" / "0003_biometric_template_enrollment_binding.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0004_authentication.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0005_memory.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0006_timers.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0007_privacy_post_response_jobs.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0008_prepared_mutations.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0009_lifecycle_action_results.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0010_production_webauthn.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0011_local_presence_recovery.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0012_managed_backups.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0013_restore_webauthn_challenge_compat.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0014_argon2id_human_credentials.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0015_owner_action_sessions.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0016_private_beta_child_trial_consent.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0017_failed_backup_creation.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0018_owner_backup_page_index.py").is_file(); key = bytes(range(32)); db_path = Path(os.environ["TUNTUN_CORE_WHEEL_DB"]); migration_module.upgrade_encrypted(db_path, key, None); db = open_sqlcipher(db_path, key); assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [("0018_owner_backup_page_index",)]; consent_schema = db.execute("SELECT sql FROM sqlite_master WHERE type=? AND name=?", ("table", "consent_receipts")).fetchone()[0]; assert "private_beta_child_trial" in consent_schema; assert "guardian_generation IS NOT NULL" in consent_schema; enrollment_columns = {row[1] for row in db.execute("PRAGMA table_info(enrollment_sessions)")}; template_columns = {row[1] for row in db.execute("PRAGMA table_info(biometric_templates)")}; memory_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_records)")}; proposal_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_proposals)")}; timer_columns = {row[1] for row in db.execute("PRAGMA table_info(timers)")}; privacy_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "privacy_post_response_%"))}; prepared_columns = {row[1] for row in db.execute("PRAGMA table_info(prepared_mutations)")}; lan_session_fk = {(row[2], row[3], row[4]) for row in db.execute("PRAGMA foreign_key_list(lan_admin_sessions)")}; lifecycle_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=?", ("table",))}; managed_backup_columns = {row[1] for row in db.execute("PRAGMA table_info(managed_backups)")}; assert "synthetic_template_id" in enrollment_columns; assert "enrollment_session_id" in template_columns; assert "content_json" in memory_columns; assert "confidence_micros" in proposal_columns; assert {"state", "claim_id", "announcement_receipt_id"} <= timer_columns; assert {"privacy_post_response_jobs", "privacy_post_response_component_jobs"} <= privacy_tables; assert {"admin_session_id", "owner_generation", "intent_commitment_hmac"} <= prepared_columns; assert ("admin_sessions", "admin_session_id", "id") in lan_session_fk; assert "lifecycle_action_results" in lifecycle_tables; assert "webauthn_credentials" in lifecycle_tables; assert "local_presence_receipts" in lifecycle_tables; assert "managed_backups" in lifecycle_tables; assert "managed_backup_profile_index" in lifecycle_tables; assert "backup_recovery_recipients" in lifecycle_tables; assert "content_indexed_at" in managed_backup_columns; db.close(); context = RecordContext(household_id=UUID(int=1), table="biometric_templates", row_id=UUID(int=2), purpose="voice-template", schema_version="1.0"); cipher = RecordCipher(bytes(range(32))); encrypted = cipher.encrypt(b"isolated-wheel-record-sentinel", context); assert cipher.decrypt(encrypted, context) == b"isolated-wheel-record-sentinel"; result = CliRunner().invoke(app, ["version"]); assert result.exit_code == 0 and result.stdout == "0.1.0-beta.1\n"; missing = CliRunner().invoke(app, ["simulate", "--scenario", "missing.yaml"]); assert missing.exit_code == 2 and missing.stdout == "" and missing.stderr == "simulation-extra-required\n"; models = CliRunner().invoke(app, ["models", "list"]); assert models.exit_code == 0; model_payload = json.loads(models.stdout); assert [entry["id"] for entry in model_payload] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
 	env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'from datetime import UTC, datetime; from importlib.resources import files as resource_files; from tuntun_core.resources.live_cloud_bundle import load_packaged_live_cloud_poc_resource_bundle; from tuntun_core.services.policy.action_registry import ActionRegistry; policy = resource_files("tuntun_core").joinpath("_policy_assets/default.yaml"); assert policy.is_file(); assert ActionRegistry.default().version == "phase1-v1"; bundle = load_packaged_live_cloud_poc_resource_bundle(); bundle.require_current(datetime(2026, 9, 9, tzinfo=UTC)); assert bundle.resource_sha256("provider-defaults") != "0" * 64; assert bundle.provider_defaults_path.is_file(); assert bundle.resource_sha256("offline-prompt-timer-due") != "0" * 64; assert bundle.offline_prompt_manifest.ids == ("confirm", "unavailable", "timer_due"); assert bundle.offline_prompt_manifest_path.is_file(); assert [row.model for row in bundle.price_catalog.prices] == ["gpt-5.6-sol", "gpt-transcribe", "tts-1"]; assert [entry.model_id for entry in bundle.model_registry.models] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
 	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import os; from pathlib import Path; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; key = bytes(range(32)); db = open_sqlcipher(Path(os.environ["TUNTUN_CORE_WHEEL_DB"]), key); tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "action_%"))}; assert {"action_proposals", "action_execution_claims", "action_receipts"} <= tables; db.close()'
 check: lint typecheck test test-security test-contract web-test web-build verify-private-data scenario-typecheck scenario-check privacy-atomic-wheel-smoke core-wheel-smoke

## tests/unit/test_package_smoke.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/test_package_smoke.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/test_package_smoke.py
index aab6025..f09bae1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/test_package_smoke.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/test_package_smoke.py
@@ -51,23 +51,31 @@ def test_core_wheel_smoke_assertions_track_packaged_migration_head() -> None:
         '"0016_private_beta_child_trial_consent.py").is_file()'
     ) in makefile
     assert (
         force_include["migrations/versions/0017_failed_backup_creation.py"]
         == "tuntun_core/_migration_assets/migrations/versions/0017_failed_backup_creation.py"
     )
     assert (
         'assert (config_path.parent / "migrations" / "versions" / '
         '"0017_failed_backup_creation.py").is_file()'
     ) in makefile
+    assert (
+        force_include["migrations/versions/0018_owner_backup_page_index.py"]
+        == "tuntun_core/_migration_assets/migrations/versions/0018_owner_backup_page_index.py"
+    )
+    assert (
+        'assert (config_path.parent / "migrations" / "versions" / '
+        '"0018_owner_backup_page_index.py").is_file()'
+    ) in makefile
     assert (
         'assert db.execute("SELECT version_num FROM alembic_version").fetchall() '
-        '== [("0017_failed_backup_creation",)]'
+        '== [("0018_owner_backup_page_index",)]'
     ) in makefile
     assert "private_beta_child_trial" in makefile
     assert "guardian_generation IS NOT NULL" in makefile
     assert '"webauthn_credentials" in lifecycle_tables' in makefile
 
 
 def test_core_wheel_smoke_assertions_track_live_cloud_resource_bundle() -> None:
     makefile = (_ROOT / "Makefile").read_text()
 
     assert "load_packaged_live_cloud_poc_resource_bundle" in makefile

## tests/integration/storage/test_migrations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_migrations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_migrations.py
index 928b637..3e902be 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_migrations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_migrations.py
@@ -263,27 +263,30 @@ def _private_path(tmp_path: Path, name: str) -> Path:
     return root / name
 
 
 def _config(path: Path, key: bytes = KEY) -> Config:
     config = Config("apps/core/alembic.ini")
     config.attributes["sqlcipher_path"] = path
     config.attributes["sqlcipher_key"] = key
     return config
 
 
-def test_release_migration_graph_has_single_failed_backup_creation_head(
+def test_release_migration_graph_has_single_owner_backup_page_index_head(
     tmp_path: Path,
 ) -> None:
     config = _config(_private_path(tmp_path, "single-head.db"))
     script = ScriptDirectory.from_config(config)
 
-    assert script.get_heads() == ["0017_failed_backup_creation"]
+    assert script.get_heads() == ["0018_owner_backup_page_index"]
+    assert script.get_revision("0018_owner_backup_page_index").down_revision == (
+        "0017_failed_backup_creation"
+    )
     assert script.get_revision("0017_failed_backup_creation").down_revision == (
         "0016_private_beta_child_trial_consent"
     )
     assert script.get_revision("0016_private_beta_child_trial_consent").down_revision == (
         "0015_owner_action_sessions"
     )
     assert script.get_revision("0015_owner_action_sessions").down_revision == (
         "0014_argon2id_human_credentials"
     )
     assert script.get_revision("0014_argon2id_human_credentials").down_revision == (
@@ -362,21 +365,21 @@ def test_upgrade_from_old_0010_rebuilds_webauthn_challenge_restore_checks(
             _insert_restore_webauthn_challenge(
                 db,
                 challenge_id=_owner_auth_uuid(9703),
                 purpose="restore_admin",
             )
         assert db.execute(
             "SELECT purpose FROM webauthn_challenges WHERE id=?",
             (_owner_auth_uuid(9702),),
         ).fetchone() == ("restore",)
         assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-            ("0017_failed_backup_creation",)
+            ("0018_owner_backup_page_index",)
         ]
     finally:
         db.close()
 
 
 def test_0014_argon2id_migration_preserves_legacy_verifier_rows(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "argon2-legacy-preserve.db")
     config = _config(path)
@@ -394,21 +397,21 @@ def test_0014_argon2id_migration_preserves_legacy_verifier_rows(
             digest=b"d" * 32,
         )
     finally:
         db.close()
 
     command.upgrade(config, "head")
 
     db = open_sqlcipher(path, KEY)
     try:
         assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-            ("0017_failed_backup_creation",)
+            ("0018_owner_backup_page_index",)
         ]
         assert db.execute(
             "SELECT verifier_scheme,verifier_salt,verifier_hmac FROM auth_credentials WHERE id=?",
             (credential_id,),
         ).fetchone() == ("scrypt-sha256-v1", b"s" * 16, b"d" * 32)
     finally:
         db.close()
 
     command.downgrade(config, "0013_restore_webauthn_challenge_compat")
 
@@ -445,21 +448,21 @@ def test_0014_argon2id_downgrade_refuses_new_verifiers_fail_closed(
         )
     finally:
         db.close()
 
     with pytest.raises(RuntimeError, match="argon2id verifier downgrade refused"):
         command.downgrade(config, "0013_restore_webauthn_challenge_compat")
 
     db = open_sqlcipher(path, KEY)
     try:
         assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-            ("0017_failed_backup_creation",)
+            ("0018_owner_backup_page_index",)
         ]
         assert db.execute(
             "SELECT verifier_scheme FROM auth_credentials WHERE id=?",
             (credential_id,),
         ).fetchone() == ("argon2id-v1$m=65536,t=3,p=1",)
     finally:
         db.close()
 
 
 def test_0014_argon2id_migration_rejects_legacy_factor_scheme_mismatch_before_rewrite(
@@ -1740,43 +1743,43 @@ def test_foundation_upgrade_downgrade_upgrade(tmp_path: Path) -> None:
 
 def test_lifecycle_migration_state_verifier_accepts_exact_main_head_and_absent_search(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-state.db")
     command.upgrade(_config(path), "head")
 
     assert storage_commands._verify_installed_migration_state(
         path,
         KEY,
-        "0017_failed_backup_creation",
+        "0018_owner_backup_page_index",
     ) == {
-        "database_head": "0017_failed_backup_creation",
+        "database_head": "0018_owner_backup_page_index",
         "search_feature": "absent",
     }
 
 
 def test_lifecycle_migration_state_verifier_rejects_arbitrary_main_head(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-main-drift.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute("DELETE FROM alembic_version")
     db.execute("INSERT INTO alembic_version (version_num) VALUES (?)", ("9999_backdoor",))
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0017_failed_backup_creation",
+            "0018_owner_backup_page_index",
         )
 
 
 def test_lifecycle_migration_state_verifier_rejects_arbitrary_search_namespace(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-drift.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute(
@@ -1786,39 +1789,39 @@ def test_lifecycle_migration_state_verifier_rejects_arbitrary_search_namespace(
         "INSERT INTO alembic_version_experimental_search (version_num) VALUES (?)",
         ("search_9999_backdoor",),
     )
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0017_failed_backup_creation",
+            "0018_owner_backup_page_index",
         )
 
 
 def test_lifecycle_migration_state_verifier_rejects_search_tables_without_namespace(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-table-without-namespace.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0017_failed_backup_creation",
+            "0018_owner_backup_page_index",
         )
 
 
 def test_lifecycle_migration_state_verifier_accepts_exact_search_namespace(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-exact.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute(
@@ -1829,23 +1832,23 @@ def test_lifecycle_migration_state_verifier_accepts_exact_search_namespace(
         ("search_0001_experimental_search",),
     )
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.execute("CREATE TABLE experimental_search_attempts (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     assert storage_commands._verify_installed_migration_state(
         path,
         KEY,
-        "0017_failed_backup_creation",
+        "0018_owner_backup_page_index",
     ) == {
-        "database_head": "0017_failed_backup_creation",
+        "database_head": "0018_owner_backup_page_index",
         "search_feature": "present",
     }
 
 
 def test_lifecycle_migration_state_verifier_rejects_search_namespace_missing_table(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-missing-table.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
@@ -1857,21 +1860,21 @@ def test_lifecycle_migration_state_verifier_rejects_search_namespace_missing_tab
         ("search_0001_experimental_search",),
     )
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0017_failed_backup_creation",
+            "0018_owner_backup_page_index",
         )
 
 
 @pytest.mark.parametrize(
     "extra_table",
     (
         "alembic_version_experimental_search_shadow",
         "experimental_search_shadow",
         "search_capabilities_shadow",
     ),
@@ -1893,21 +1896,21 @@ def test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_ta
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.execute("CREATE TABLE experimental_search_attempts (id TEXT PRIMARY KEY)")
     db.execute(f"CREATE TABLE {extra_table} (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0017_failed_backup_creation",
+            "0018_owner_backup_page_index",
         )
 
 
 def test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_view(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-extra-view.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute(
@@ -1920,21 +1923,21 @@ def test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_vi
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.execute("CREATE TABLE experimental_search_attempts (id TEXT PRIMARY KEY)")
     db.execute("CREATE VIEW experimental_search_shadow AS SELECT id FROM search_capabilities")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0017_failed_backup_creation",
+            "0018_owner_backup_page_index",
         )
 
 
 def test_revision_0001_ignores_tables_added_to_future_application_metadata(
     tmp_path: Path,
 ) -> None:
     future = Table("future_phase_table", metadata, Column("id", Integer, primary_key=True))
     try:
         path = _private_path(tmp_path, "frozen-0001.db")
         command.upgrade(_config(path), "0001_foundation")
@@ -2000,21 +2003,21 @@ def test_downgrade_ddl_is_atomic_when_revision_fails(
         raise RuntimeError("injected downgrade failure")
 
     monkeypatch.setattr(MetaData, "drop_all", drop_then_fail)
     with pytest.raises(RuntimeError, match="injected downgrade failure"):
         command.downgrade(config, "base")
 
     db = open_sqlcipher(path, KEY)
     assert _non_sqlite_tables(db) == EXPECTED_HEAD_TABLES
     assert _triggers(db) == EXPECTED_HEAD_TRIGGERS
     assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-        ("0017_failed_backup_creation",)
+        ("0018_owner_backup_page_index",)
     ]
     db.close()
 
 
 def test_enrollment_template_binding_columns_are_migrated(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "biometric-template-binding.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
@@ -2077,21 +2080,21 @@ def test_enrollment_template_binding_columns_are_migrated(
     db = open_sqlcipher(path, KEY)
     reupgraded_template_columns = {
         str(row[1]): tuple(row) for row in db.execute("PRAGMA table_info('biometric_templates')")
     }
     reupgraded_enrollment_columns = {
         str(row[1]): tuple(row) for row in db.execute("PRAGMA table_info('enrollment_sessions')")
     }
     assert "enrollment_session_id" in reupgraded_template_columns
     assert "synthetic_template_id" in reupgraded_enrollment_columns
     assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-        ("0017_failed_backup_creation",)
+        ("0018_owner_backup_page_index",)
     ]
     db.close()
 
 
 def test_0007_adds_content_minimized_privacy_post_response_jobs(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "privacy-post-response.db")
     config = _config(path)
     command.upgrade(config, "0007_privacy_post_response_jobs")

## tests/integration/deploy/test_core_macos_lifecycle.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/deploy/test_core_macos_lifecycle.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/deploy/test_core_macos_lifecycle.py
index 9c09bcd..fabd0ea 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/deploy/test_core_macos_lifecycle.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/deploy/test_core_macos_lifecycle.py
@@ -667,21 +667,21 @@ def test_storage_migration_graph_rejects_non_linear_edge(tmp_path: Path) -> None
 
     with pytest.raises(InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_linear_migration_graph(versions)
 
 
 def test_storage_migration_graph_accepts_packaged_current_authoritative_head() -> None:
     root = Path(__file__).resolve().parents[3]
 
     assert (
         storage_commands._verify_linear_migration_graph(root / "apps/core/migrations/versions")
-        == "0017_failed_backup_creation"
+        == "0018_owner_backup_page_index"
     )
 
 
 def test_storage_migration_graph_derives_newer_linear_authoritative_heads(tmp_path: Path) -> None:
     versions = tmp_path / "versions"
     versions.mkdir()
     previous: str | None = None
     for number in range(1, 13):
         revision = f"{number:04d}_migration"
         (versions / f"{revision}.py").write_text(

## tests/security/test_identity_negative_reachability.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/security/test_identity_negative_reachability.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_identity_negative_reachability.py
index 71caeeb..16422f6 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/security/test_identity_negative_reachability.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_identity_negative_reachability.py
@@ -190,15 +190,15 @@ async def test_head_migrated_sqlcipher_schema_excludes_unknown_candidates(tmp_pa
                 "SELECT version_num FROM alembic_version"
             ).scalar_one()
             schema = [
                 dict(row)
                 for row in connection.exec_driver_sql(
                     "SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name"
                 ).mappings()
             ]
 
         assert isinstance(cipher_version, str) and cipher_version
-        assert revision == "0017_failed_backup_creation"
+        assert revision == "0018_owner_backup_page_index"
         tables = {row["name"] for row in schema if row["type"] == "table"}
         assert {"subjects", "biometric_templates", "enrollment_sessions"} <= tables
         assert "unknown_identity_candidates" not in tables
         _assert_no_passive_identity(schema)

## tests/security/test_scenario_guard.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/security/test_scenario_guard.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_scenario_guard.py
index d987370..1c2577b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/security/test_scenario_guard.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_scenario_guard.py
@@ -1386,21 +1386,22 @@ with Path(os.environ["TUNTUN_UV_LOG"]).open("a", encoding="utf-8") as handle:
     assert "0008_prepared_mutations" in makefile
     assert "0009_lifecycle_action_results" in makefile
     assert "0010_production_webauthn" in makefile
     assert "0011_local_presence_recovery" in makefile
     assert "0012_managed_backups" in makefile
     assert "0013_restore_webauthn_challenge_compat" in makefile
     assert "0014_argon2id_human_credentials" in makefile
     assert "0015_owner_action_sessions" in makefile
     assert "0016_private_beta_child_trial_consent" in makefile
     assert "0017_failed_backup_creation" in makefile
-    assert '[("0017_failed_backup_creation",)]' in makefile
+    assert "0018_owner_backup_page_index" in makefile
+    assert '[("0018_owner_backup_page_index",)]' in makefile
     assert "private_beta_child_trial" in makefile
     assert "guardian_generation IS NOT NULL" in makefile
     assert '"lifecycle_action_results" in lifecycle_tables' in makefile
     assert '"local_presence_receipts" in lifecycle_tables' in makefile
     assert '"managed_backups" in lifecycle_tables' in makefile
     assert '"synthetic_template_id" in enrollment_columns' in makefile
     assert '"enrollment_session_id" in template_columns' in makefile
     assert '"content_json" in memory_columns' in makefile
     assert '"confidence_micros" in proposal_columns' in makefile
     assert '{"state", "claim_id", "announcement_receipt_id"} <= timer_columns' in makefile
@@ -1462,20 +1463,23 @@ with Path(os.environ["TUNTUN_UV_LOG"]).open("a", encoding="utf-8") as handle:
     )
     assert force_include["migrations/versions/0015_owner_action_sessions.py"] == (
         "tuntun_core/_migration_assets/migrations/versions/0015_owner_action_sessions.py"
     )
     assert force_include["migrations/versions/0016_private_beta_child_trial_consent.py"] == (
         "tuntun_core/_migration_assets/migrations/versions/0016_private_beta_child_trial_consent.py"
     )
     assert force_include["migrations/versions/0017_failed_backup_creation.py"] == (
         "tuntun_core/_migration_assets/migrations/versions/0017_failed_backup_creation.py"
     )
+    assert force_include["migrations/versions/0018_owner_backup_page_index.py"] == (
+        "tuntun_core/_migration_assets/migrations/versions/0018_owner_backup_page_index.py"
+    )
     assert all("policies/default.yaml" not in source for source in force_include)
 
 
 def test_guard_is_active_before_a_failing_yaml_import_and_error_is_content_free(
     tmp_path: Path,
 ) -> None:
     shadow = tmp_path / "shadow"
     shadow.mkdir()
     marker = tmp_path / "guard-state.txt"
     (shadow / "yaml.py").write_text(

## tests/integration/storage/test_durable_face_liveness.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_durable_face_liveness.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_durable_face_liveness.py
index 73f3b5d..0522ae3 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_durable_face_liveness.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_durable_face_liveness.py
@@ -629,14 +629,14 @@ async def test_storage_and_public_audit_retain_no_observations_or_raw_binding(
             supplied.proposal_id,
             supplied.turn_id,
             supplied.idempotency_key,
             supplied.session_id,
             supplied.subject_id,
         ):
             assert raw_id is not None
             assert str(raw_id) not in retained
         assert '"steps"' not in retained
         assert "blink" not in retained
-        assert revision == "0017_failed_backup_creation"
+        assert revision == "0018_owner_backup_page_index"
         assert "identity_challenges" not in tables
     finally:
         await factory.aclose()

## tests/integration/storage/test_owner_action_sessions.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_owner_action_sessions.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_action_sessions.py
index d351489..83c84c2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_owner_action_sessions.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_action_sessions.py
@@ -259,13 +259,13 @@ def test_downgrade_refuses_admin_backed_proposals(migrated_database):
     with migrated_database.engine.begin() as connection:
         _insert_raw(connection, values)
     with pytest.raises(RuntimeError, match="admin-backed action proposal downgrade refused"):
         command.downgrade(_config(migrated_database.path), "0014_argon2id_human_credentials")
     with migrated_database.engine.connect() as connection:
         assert connection.exec_driver_sql(
             "SELECT admin_session_id FROM action_proposals"
         ).scalar_one() == _owner_auth_uuid(9103)
         assert (
             connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
-            == "0017_failed_backup_creation"
+            == "0018_owner_backup_page_index"
         )
         assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []

## tests/integration/storage/test_enrolled_face_templates.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_enrolled_face_templates.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_enrolled_face_templates.py
index a0c298c..0930356 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/storage/test_enrolled_face_templates.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_enrolled_face_templates.py
@@ -372,21 +372,21 @@ async def test_reader_scope_filters_and_operations_do_not_write(
             )
             assert result.templates == ()
         assert await enrolled.reader.revalidate(enrolled.snapshot) == enrolled.snapshot
         assert _counts(migrated_database) == before
         assert not any(
             hasattr(enrolled.reader, name) for name in ("insert", "update", "delete", "decrypt")
         )
         with migrated_database.engine.connect() as connection:
             assert (
                 connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
-                == "0017_failed_backup_creation"
+                == "0018_owner_backup_page_index"
             )
 
 
 @pytest.mark.asyncio
 @pytest.mark.parametrize("state", ("calibrating", "revoked", "expired"))
 async def test_unapproved_revoked_or_expired_template_is_not_eligible(
     migrated_database: MigratedDatabase,
     clock,
     state: str,
 ) -> None:
