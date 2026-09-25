# child-memory-approved-path incremental review record-packaging-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/migrations/versions/0020_child_memory_record_auth.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/migrations/versions/0020_child_memory_record_auth.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/migrations/versions/0020_child_memory_record_auth.py
index e69de29..553c42c 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/migrations/versions/0020_child_memory_record_auth.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/migrations/versions/0020_child_memory_record_auth.py
@@ -0,0 +1,220 @@
+from __future__ import annotations
+
+import sqlalchemy as sa
+from alembic import op
+from sqlalchemy.schema import SchemaItem
+
+revision = "0020_child_memory_record_auth"
+down_revision = "0019_child_memory_proposal_auth"
+branch_labels = None
+depends_on = None
+
+
+def _uuid_shape(value: str) -> str:
+    return " AND ".join(
+        (
+            f"typeof({value})='text'",
+            f"length({value})=36",
+            f"substr({value},1,8) NOT GLOB '*[^0-9a-f]*'",
+            f"substr({value},9,1)='-'",
+            f"substr({value},10,4) NOT GLOB '*[^0-9a-f]*'",
+            f"substr({value},14,1)='-'",
+            f"substr({value},15,4) NOT GLOB '*[^0-9a-f]*'",
+            f"substr({value},19,1)='-'",
+            f"substr({value},20,4) NOT GLOB '*[^0-9a-f]*'",
+            f"substr({value},24,1)='-'",
+            f"substr({value},25,12) NOT GLOB '*[^0-9a-f]*'",
+        )
+    )
+
+
+def _uuid_check(column: str, *, nullable: bool = False) -> sa.CheckConstraint:
+    shape = _uuid_shape(column)
+    return sa.CheckConstraint(f"{column} IS NULL OR ({shape})" if nullable else shape)
+
+
+def _utc_shape(column: str) -> str:
+    return (
+        f"typeof({column})='text' AND length({column})=27 AND {column} GLOB "
+        "'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T"
+        "[0-9][0-9]:[0-9][0-9]:[0-9][0-9]."
+        "[0-9][0-9][0-9][0-9][0-9][0-9]Z'"
+    )
+
+
+def _commitment_check(column: str) -> sa.CheckConstraint:
+    key_id = f"json_extract({column},'$.key_id')"
+    value = f"json_extract({column},'$.value_b64')"
+    canonical = (
+        '\'{"algorithm":"HMAC-SHA-256","key_id":\' || '
+        f"json_quote({key_id}) || "
+        "',\"value_b64\":' || "
+        f"json_quote({value}) || '}}'"
+    )
+    return sa.CheckConstraint(
+        " AND ".join(
+            (
+                f"typeof({column})='text'",
+                f"length({column}) BETWEEN 1 AND 512",
+                f"json_valid({column})",
+                f"json_type({column})='object'",
+                f"json_type({column},'$.algorithm')='text'",
+                f"json_extract({column},'$.algorithm')='HMAC-SHA-256'",
+                f"json_type({column},'$.key_id')='text'",
+                f"length({key_id}) BETWEEN 8 AND 128",
+                f"{key_id} NOT GLOB '*[^A-Za-z0-9_.:-]*'",
+                f"json_type({column},'$.value_b64')='text'",
+                f"length({value})=44",
+                f"substr({value},1,43) NOT GLOB '*[^A-Za-z0-9+/]*'",
+                f"substr({value},43,1) GLOB '[AEIMQUYcgkosw048]'",
+                f"substr({value},44,1)='='",
+                f"{column}={canonical}",
+            )
+        )
+    )
+
+
+def _source_receipts_check() -> sa.CheckConstraint:
+    column = "source_receipt_ids_json"
+    count = f"json_array_length({column})"
+    parts = [
+        f"typeof({column})='text'",
+        f"length({column}) BETWEEN 1 AND 512",
+        f"json_valid({column})",
+        f"json_type({column})='array'",
+        f"{count} BETWEEN 1 AND 8",
+    ]
+    for index in range(8):
+        item = f"json_extract({column},'$[{index}]')"
+        parts.append(f"({count}<={index} OR ({_uuid_shape(item)}))")
+    for left in range(8):
+        for right in range(left + 1, 8):
+            left_item = f"json_extract({column},'$[{left}]')"
+            right_item = f"json_extract({column},'$[{right}]')"
+            parts.append(f"({count}<={right} OR {left_item}<>{right_item})")
+    canonical_arrays = []
+    for length in range(1, 9):
+        items = ",".join(f"json_extract({column},'$[{index}]')" for index in range(length))
+        canonical_arrays.append(f"({count}={length} AND {column}=json_array({items}))")
+    parts.append(f"({' OR '.join(canonical_arrays)})")
+    return sa.CheckConstraint(" AND ".join(parts))
+
+
+def upgrade() -> None:
+    columns: list[SchemaItem] = [
+        sa.Column(
+            "memory_id",
+            sa.String(36),
+            sa.ForeignKey("memory_records.memory_id"),
+            nullable=False,
+        ),
+        sa.Column("memory_version", sa.Integer, nullable=False),
+        sa.Column("household_id", sa.String(36), sa.ForeignKey("households.id"), nullable=False),
+        sa.Column("subject_id", sa.String(36), sa.ForeignKey("subjects.id"), nullable=False),
+        sa.Column("child_profile_class", sa.String(16), nullable=False),
+        sa.Column("subject_authority_generation", sa.Integer, nullable=False),
+        sa.Column("guardian_id", sa.String(36), sa.ForeignKey("subjects.id"), nullable=False),
+        sa.Column("guardian_generation", sa.Integer, nullable=False),
+        sa.Column(
+            "child_consent_receipt_id",
+            sa.String(36),
+            sa.ForeignKey("consent_receipts.id"),
+            nullable=False,
+        ),
+        sa.Column("kind", sa.String(16), nullable=False),
+        sa.Column("audience", sa.String(32), nullable=False),
+        sa.Column("sensitivity", sa.String(16), nullable=False),
+        sa.Column("proposal_id", sa.String(36), nullable=False),
+        sa.Column("proposal_version", sa.Integer, nullable=False),
+        sa.Column("proposal_authority_commitment_json", sa.Text, nullable=False),
+        sa.Column(
+            "action_proposal_id",
+            sa.String(36),
+            sa.ForeignKey("action_proposals.id"),
+            nullable=False,
+        ),
+        sa.Column(
+            "approval_grant_id",
+            sa.String(36),
+            sa.ForeignKey("authentication_grants.id"),
+            nullable=False,
+        ),
+        sa.Column(
+            "child_safe_audience_approval_grant_id",
+            sa.String(36),
+            sa.ForeignKey("authentication_grants.id"),
+        ),
+        sa.Column("decision_kind", sa.String(16), nullable=False),
+        sa.Column("decision_policy_version", sa.String(128), nullable=False),
+        sa.Column("approved_at", sa.String(27), nullable=False),
+        sa.Column("valid_until", sa.String(27)),
+        sa.Column("source_receipt_ids_json", sa.Text, nullable=False),
+        sa.Column("final_claim_commitment_json", sa.Text, nullable=False),
+        sa.Column("commitment_json", sa.Text, nullable=False),
+        sa.PrimaryKeyConstraint("memory_id", "memory_version"),
+        sa.ForeignKeyConstraint(
+            ["proposal_id", "proposal_version"],
+            [
+                "memory_proposal_child_authorities.proposal_id",
+                "memory_proposal_child_authorities.proposal_version",
+            ],
+        ),
+        _uuid_check("memory_id"),
+        _uuid_check("household_id"),
+        _uuid_check("subject_id"),
+        _uuid_check("guardian_id"),
+        _uuid_check("child_consent_receipt_id"),
+        _uuid_check("proposal_id"),
+        _uuid_check("action_proposal_id"),
+        _uuid_check("approval_grant_id"),
+        _uuid_check("child_safe_audience_approval_grant_id", nullable=True),
+        sa.CheckConstraint("typeof(memory_version)='integer' AND memory_version>=1"),
+        sa.CheckConstraint(
+            "typeof(subject_authority_generation)='integer' AND subject_authority_generation>=1"
+        ),
+        sa.CheckConstraint("typeof(guardian_generation)='integer' AND guardian_generation>=1"),
+        sa.CheckConstraint("typeof(proposal_version)='integer' AND proposal_version>=1"),
+        sa.CheckConstraint("child_profile_class IN ('k2','n1')"),
+        sa.CheckConstraint(
+            "kind IN ('episodic','semantic','preference','procedural','relational','policy')"
+        ),
+        sa.CheckConstraint("audience IN ('guardian_child','household_all')"),
+        sa.CheckConstraint(
+            "sensitivity IN ('public','household','personal','sensitive','restricted')"
+        ),
+        sa.CheckConstraint("decision_kind IN ('approve','edit_approve')"),
+        sa.CheckConstraint("guardian_id<>subject_id"),
+        sa.CheckConstraint("action_proposal_id<>proposal_id"),
+        sa.CheckConstraint("length(decision_policy_version) BETWEEN 1 AND 128"),
+        sa.CheckConstraint(_utc_shape("approved_at")),
+        sa.CheckConstraint(f"valid_until IS NULL OR ({_utc_shape('valid_until')})"),
+        sa.CheckConstraint(
+            "(audience='guardian_child' "
+            "AND child_safe_audience_approval_grant_id IS NULL) OR "
+            "(audience='household_all' "
+            "AND child_safe_audience_approval_grant_id IS NOT NULL "
+            "AND child_safe_audience_approval_grant_id=approval_grant_id)"
+        ),
+        _commitment_check("proposal_authority_commitment_json"),
+        _source_receipts_check(),
+        _commitment_check("final_claim_commitment_json"),
+        _commitment_check("commitment_json"),
+    ]
+    op.create_table("memory_record_child_authorities", *columns)
+    op.execute(
+        "CREATE TRIGGER memory_record_child_authorities_no_update "
+        "BEFORE UPDATE ON memory_record_child_authorities "
+        "BEGIN SELECT RAISE(ABORT,'child memory record authority is immutable'); END"
+    )
+
+
+def downgrade() -> None:
+    connection = op.get_bind()
+    count = int(
+        connection.exec_driver_sql(
+            "SELECT count(*) FROM memory_record_child_authorities"
+        ).scalar_one()
+    )
+    if count:
+        raise RuntimeError("refusing to erase child memory record authority evidence")
+    op.drop_table("memory_record_child_authorities")

## apps/core/pyproject.toml

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/pyproject.toml b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/pyproject.toml
index 792877d..4bbf6dc 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/pyproject.toml
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/pyproject.toml
@@ -67,13 +67,14 @@ path = "hatch_build.py"
 "migrations/versions/0010_production_webauthn.py" = "tuntun_core/_migration_assets/migrations/versions/0010_production_webauthn.py"
 "migrations/versions/0011_local_presence_recovery.py" = "tuntun_core/_migration_assets/migrations/versions/0011_local_presence_recovery.py"
 "migrations/versions/0012_managed_backups.py" = "tuntun_core/_migration_assets/migrations/versions/0012_managed_backups.py"
 "migrations/versions/0013_restore_webauthn_challenge_compat.py" = "tuntun_core/_migration_assets/migrations/versions/0013_restore_webauthn_challenge_compat.py"
 "migrations/versions/0014_argon2id_human_credentials.py" = "tuntun_core/_migration_assets/migrations/versions/0014_argon2id_human_credentials.py"
 "migrations/versions/0015_owner_action_sessions.py" = "tuntun_core/_migration_assets/migrations/versions/0015_owner_action_sessions.py"
 "migrations/versions/0016_private_beta_child_trial_consent.py" = "tuntun_core/_migration_assets/migrations/versions/0016_private_beta_child_trial_consent.py"
 "migrations/versions/0017_failed_backup_creation.py" = "tuntun_core/_migration_assets/migrations/versions/0017_failed_backup_creation.py"
 "migrations/versions/0018_owner_backup_page_index.py" = "tuntun_core/_migration_assets/migrations/versions/0018_owner_backup_page_index.py"
 "migrations/versions/0019_child_memory_proposal_auth.py" = "tuntun_core/_migration_assets/migrations/versions/0019_child_memory_proposal_auth.py"
+"migrations/versions/0020_child_memory_record_auth.py" = "tuntun_core/_migration_assets/migrations/versions/0020_child_memory_record_auth.py"
 "src/tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c" = "tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c"
 "src/tuntun_core/_preflight_artifacts/native/preflight-spawn/preflight_spawn.c" = "tuntun_core/_preflight_artifacts/native/preflight-spawn/preflight_spawn.c"
 "src/tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json" = "tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json"

## Makefile

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/Makefile b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/Makefile
index 5127858..0c8af41 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/Makefile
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
-	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import importlib.util as u, json, os; from importlib.metadata import requires, version; from pathlib import Path; from uuid import UUID; assert u.find_spec("tuntun_testing") is None; from typer.testing import CliRunner; from tuntun_core.cli.main import app; import tuntun_core.cli.commands.simulate; from tuntun_core.adapters.sqlcipher import migrations as migration_module; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; from tuntun_core.adapters.sqlcipher.crypto import RecordCipher, RecordContext; assert "tuntun-contracts==0.1.0-beta.1" in (requires("tuntun-core") or []); assert version("tuntun-contracts") == "0.1.0b1"; config_path = migration_module._migration_config_path(); assert "_migration_assets" in config_path.parts; assert (config_path.parent / "migrations" / "versions" / "0003_biometric_template_enrollment_binding.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0004_authentication.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0005_memory.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0006_timers.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0007_privacy_post_response_jobs.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0008_prepared_mutations.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0009_lifecycle_action_results.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0010_production_webauthn.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0011_local_presence_recovery.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0012_managed_backups.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0013_restore_webauthn_challenge_compat.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0014_argon2id_human_credentials.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0015_owner_action_sessions.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0016_private_beta_child_trial_consent.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0017_failed_backup_creation.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0018_owner_backup_page_index.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0019_child_memory_proposal_auth.py").is_file(); key = bytes(range(32)); db_path = Path(os.environ["TUNTUN_CORE_WHEEL_DB"]); migration_module.upgrade_encrypted(db_path, key, None); db = open_sqlcipher(db_path, key); assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [("0019_child_memory_proposal_auth",)]; consent_schema = db.execute("SELECT sql FROM sqlite_master WHERE type=? AND name=?", ("table", "consent_receipts")).fetchone()[0]; assert "private_beta_child_trial" in consent_schema; assert "guardian_generation IS NOT NULL" in consent_schema; enrollment_columns = {row[1] for row in db.execute("PRAGMA table_info(enrollment_sessions)")}; template_columns = {row[1] for row in db.execute("PRAGMA table_info(biometric_templates)")}; memory_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_records)")}; proposal_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_proposals)")}; timer_columns = {row[1] for row in db.execute("PRAGMA table_info(timers)")}; privacy_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "privacy_post_response_%"))}; prepared_columns = {row[1] for row in db.execute("PRAGMA table_info(prepared_mutations)")}; lan_session_fk = {(row[2], row[3], row[4]) for row in db.execute("PRAGMA foreign_key_list(lan_admin_sessions)")}; lifecycle_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=?", ("table",))}; managed_backup_columns = {row[1] for row in db.execute("PRAGMA table_info(managed_backups)")}; assert "synthetic_template_id" in enrollment_columns; assert "enrollment_session_id" in template_columns; assert "content_json" in memory_columns; assert "confidence_micros" in proposal_columns; assert {"state", "claim_id", "announcement_receipt_id"} <= timer_columns; assert {"privacy_post_response_jobs", "privacy_post_response_component_jobs"} <= privacy_tables; assert {"admin_session_id", "owner_generation", "intent_commitment_hmac"} <= prepared_columns; assert ("admin_sessions", "admin_session_id", "id") in lan_session_fk; assert "lifecycle_action_results" in lifecycle_tables; assert "webauthn_credentials" in lifecycle_tables; assert "local_presence_receipts" in lifecycle_tables; assert "managed_backups" in lifecycle_tables; assert "managed_backup_profile_index" in lifecycle_tables; assert "backup_recovery_recipients" in lifecycle_tables; assert "content_indexed_at" in managed_backup_columns; db.close(); context = RecordContext(household_id=UUID(int=1), table="biometric_templates", row_id=UUID(int=2), purpose="voice-template", schema_version="1.0"); cipher = RecordCipher(bytes(range(32))); encrypted = cipher.encrypt(b"isolated-wheel-record-sentinel", context); assert cipher.decrypt(encrypted, context) == b"isolated-wheel-record-sentinel"; result = CliRunner().invoke(app, ["version"]); assert result.exit_code == 0 and result.stdout == "0.1.0-beta.1\n"; missing = CliRunner().invoke(app, ["simulate", "--scenario", "missing.yaml"]); assert missing.exit_code == 2 and missing.stdout == "" and missing.stderr == "simulation-extra-required\n"; models = CliRunner().invoke(app, ["models", "list"]); assert models.exit_code == 0; model_payload = json.loads(models.stdout); assert [entry["id"] for entry in model_payload] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
+	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import importlib.util as u, json, os; from importlib.metadata import requires, version; from pathlib import Path; from uuid import UUID; assert u.find_spec("tuntun_testing") is None; from typer.testing import CliRunner; from tuntun_core.cli.main import app; import tuntun_core.cli.commands.simulate; from tuntun_core.adapters.sqlcipher import migrations as migration_module; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; from tuntun_core.adapters.sqlcipher.crypto import RecordCipher, RecordContext; assert "tuntun-contracts==0.1.0-beta.1" in (requires("tuntun-core") or []); assert version("tuntun-contracts") == "0.1.0b1"; config_path = migration_module._migration_config_path(); assert "_migration_assets" in config_path.parts; assert (config_path.parent / "migrations" / "versions" / "0003_biometric_template_enrollment_binding.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0004_authentication.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0005_memory.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0006_timers.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0007_privacy_post_response_jobs.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0008_prepared_mutations.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0009_lifecycle_action_results.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0010_production_webauthn.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0011_local_presence_recovery.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0012_managed_backups.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0013_restore_webauthn_challenge_compat.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0014_argon2id_human_credentials.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0015_owner_action_sessions.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0016_private_beta_child_trial_consent.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0017_failed_backup_creation.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0018_owner_backup_page_index.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0019_child_memory_proposal_auth.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0020_child_memory_record_auth.py").is_file(); key = bytes(range(32)); db_path = Path(os.environ["TUNTUN_CORE_WHEEL_DB"]); migration_module.upgrade_encrypted(db_path, key, None); db = open_sqlcipher(db_path, key); assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [("0020_child_memory_record_auth",)]; consent_schema = db.execute("SELECT sql FROM sqlite_master WHERE type=? AND name=?", ("table", "consent_receipts")).fetchone()[0]; assert "private_beta_child_trial" in consent_schema; assert "guardian_generation IS NOT NULL" in consent_schema; enrollment_columns = {row[1] for row in db.execute("PRAGMA table_info(enrollment_sessions)")}; template_columns = {row[1] for row in db.execute("PRAGMA table_info(biometric_templates)")}; memory_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_records)")}; proposal_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_proposals)")}; timer_columns = {row[1] for row in db.execute("PRAGMA table_info(timers)")}; privacy_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "privacy_post_response_%"))}; prepared_columns = {row[1] for row in db.execute("PRAGMA table_info(prepared_mutations)")}; lan_session_fk = {(row[2], row[3], row[4]) for row in db.execute("PRAGMA foreign_key_list(lan_admin_sessions)")}; lifecycle_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=?", ("table",))}; managed_backup_columns = {row[1] for row in db.execute("PRAGMA table_info(managed_backups)")}; assert "synthetic_template_id" in enrollment_columns; assert "enrollment_session_id" in template_columns; assert "content_json" in memory_columns; assert "confidence_micros" in proposal_columns; assert {"state", "claim_id", "announcement_receipt_id"} <= timer_columns; assert {"privacy_post_response_jobs", "privacy_post_response_component_jobs"} <= privacy_tables; assert {"admin_session_id", "owner_generation", "intent_commitment_hmac"} <= prepared_columns; assert ("admin_sessions", "admin_session_id", "id") in lan_session_fk; assert "lifecycle_action_results" in lifecycle_tables; assert "webauthn_credentials" in lifecycle_tables; assert "local_presence_receipts" in lifecycle_tables; assert "managed_backups" in lifecycle_tables; assert "managed_backup_profile_index" in lifecycle_tables; assert "backup_recovery_recipients" in lifecycle_tables; assert "memory_record_child_authorities" in lifecycle_tables; assert "content_indexed_at" in managed_backup_columns; db.close(); context = RecordContext(household_id=UUID(int=1), table="biometric_templates", row_id=UUID(int=2), purpose="voice-template", schema_version="1.0"); cipher = RecordCipher(bytes(range(32))); encrypted = cipher.encrypt(b"isolated-wheel-record-sentinel", context); assert cipher.decrypt(encrypted, context) == b"isolated-wheel-record-sentinel"; result = CliRunner().invoke(app, ["version"]); assert result.exit_code == 0 and result.stdout == "0.1.0-beta.1\n"; missing = CliRunner().invoke(app, ["simulate", "--scenario", "missing.yaml"]); assert missing.exit_code == 2 and missing.stdout == "" and missing.stderr == "simulation-extra-required\n"; models = CliRunner().invoke(app, ["models", "list"]); assert models.exit_code == 0; model_payload = json.loads(models.stdout); assert [entry["id"] for entry in model_payload] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
 	env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'from datetime import UTC, datetime; from importlib.resources import files as resource_files; from tuntun_core.resources.live_cloud_bundle import load_packaged_live_cloud_poc_resource_bundle; from tuntun_core.services.policy.action_registry import ActionRegistry; policy = resource_files("tuntun_core").joinpath("_policy_assets/default.yaml"); assert policy.is_file(); assert ActionRegistry.default().version == "phase1-v1"; bundle = load_packaged_live_cloud_poc_resource_bundle(); bundle.require_current(datetime(2026, 9, 9, tzinfo=UTC)); assert bundle.resource_sha256("provider-defaults") != "0" * 64; assert bundle.provider_defaults_path.is_file(); assert bundle.resource_sha256("offline-prompt-timer-due") != "0" * 64; assert bundle.offline_prompt_manifest.ids == ("confirm", "unavailable", "timer_due"); assert bundle.offline_prompt_manifest_path.is_file(); assert [row.model for row in bundle.price_catalog.prices] == ["gpt-5.6-sol", "gpt-transcribe", "tts-1"]; assert [entry.model_id for entry in bundle.model_registry.models] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
 	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import os; from pathlib import Path; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; key = bytes(range(32)); db = open_sqlcipher(Path(os.environ["TUNTUN_CORE_WHEEL_DB"]), key); tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "action_%"))}; assert {"action_proposals", "action_execution_claims", "action_receipts"} <= tables; db.close()'
 check: lint typecheck test test-security test-contract web-test web-build verify-private-data scenario-typecheck scenario-check privacy-atomic-wheel-smoke core-wheel-smoke

## tests/integration/storage/test_child_memory_record_authority_migration.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_child_memory_record_authority_migration.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_child_memory_record_authority_migration.py
index e69de29..f8b36a6 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_child_memory_record_authority_migration.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_child_memory_record_authority_migration.py
@@ -0,0 +1,699 @@
+from __future__ import annotations
+
+import base64
+import json
+from collections.abc import Callable
+from dataclasses import dataclass
+from datetime import UTC, datetime, timedelta
+from pathlib import Path
+from uuid import UUID, uuid4
+
+import pytest
+from alembic import command
+from alembic.config import Config
+from sqlalchemy.engine import Engine
+from sqlalchemy.exc import IntegrityError
+from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
+from tuntun_core.services.storage_time import utc_storage
+
+_KEY = bytes(range(32))
+_NOW = datetime(2026, 9, 20, 9, 0, tzinfo=UTC)
+_COLUMNS = (
+    "memory_id",
+    "memory_version",
+    "household_id",
+    "subject_id",
+    "child_profile_class",
+    "subject_authority_generation",
+    "guardian_id",
+    "guardian_generation",
+    "child_consent_receipt_id",
+    "kind",
+    "audience",
+    "sensitivity",
+    "proposal_id",
+    "proposal_version",
+    "proposal_authority_commitment_json",
+    "action_proposal_id",
+    "approval_grant_id",
+    "child_safe_audience_approval_grant_id",
+    "decision_kind",
+    "decision_policy_version",
+    "approved_at",
+    "valid_until",
+    "source_receipt_ids_json",
+    "final_claim_commitment_json",
+    "commitment_json",
+)
+
+
+@dataclass(frozen=True)
+class _Ids:
+    household: UUID
+    guardian: UUID
+    child: UUID
+    consent: UUID
+    memory: UUID
+    memory_proposal: UUID
+    action_proposal: UUID
+    admin_session: UUID
+    challenge: UUID
+    grant: UUID
+    source_receipts: tuple[UUID, UUID]
+
+
+def _config(path: Path) -> Config:
+    config = Config("apps/core/alembic.ini")
+    config.attributes["sqlcipher_path"] = path
+    config.attributes["sqlcipher_key"] = _KEY
+    return config
+
+
+def _private_database(tmp_path: Path, revision: str) -> tuple[Path, Engine]:
+    private = tmp_path / "private"
+    private.mkdir(mode=0o700)
+    path = private / "migration.db"
+    command.upgrade(_config(path), revision)
+    return path, create_sqlcipher_engine(path, _KEY)
+
+
+def _commitment(seed: int) -> str:
+    return json.dumps(
+        {
+            "algorithm": "HMAC-SHA-256",
+            "key_id": f"record-authority-key-{seed}",
+            "value_b64": base64.b64encode(bytes([seed]) * 32).decode("ascii"),
+        },
+        sort_keys=True,
+        separators=(",", ":"),
+    )
+
+
+def _seed_dependencies(engine: Engine) -> _Ids:
+    ids = _Ids(
+        household=uuid4(),
+        guardian=uuid4(),
+        child=uuid4(),
+        consent=uuid4(),
+        memory=uuid4(),
+        memory_proposal=uuid4(),
+        action_proposal=uuid4(),
+        admin_session=uuid4(),
+        challenge=uuid4(),
+        grant=uuid4(),
+        source_receipts=(uuid4(), uuid4()),
+    )
+    now = utc_storage(_NOW)
+    expires = utc_storage(_NOW + timedelta(hours=1))
+    with engine.begin() as connection:
+        connection.exec_driver_sql(
+            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
+            "VALUES(?,?,?,?)",
+            (str(ids.household), b"household", "Asia/Singapore", now),
+        )
+        for subject_id, profile_class, guardian_id, guardian_generation in (
+            (ids.guardian, "owner", None, 0),
+            (ids.child, "k2", ids.guardian, 1),
+        ):
+            connection.exec_driver_sql(
+                "INSERT INTO subjects "
+                "(id,household_id,guardian_id,guardian_generation,profile_class,"
+                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
+                "active,authority_generation,version,next_reenrollment_reminder_at,"
+                "created_at,updated_at,revoked_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+                (
+                    str(subject_id),
+                    str(ids.household),
+                    None if guardian_id is None else str(guardian_id),
+                    guardian_generation,
+                    profile_class,
+                    b"profile",
+                    None,
+                    b"[]",
+                    1,
+                    1,
+                    1,
+                    None,
+                    now,
+                    now,
+                    None,
+                ),
+            )
+        connection.exec_driver_sql(
+            "INSERT INTO consent_receipts "
+            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
+            "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
+            "created_at,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(ids.consent),
+                str(ids.household),
+                str(ids.child),
+                str(ids.guardian),
+                str(ids.guardian),
+                1,
+                "child_durable_memory_v1",
+                1,
+                "phase1-v1",
+                "disclosure-v1",
+                "receipt-key-v1",
+                b"r" * 32,
+                now,
+                expires,
+            ),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO admin_sessions "
+            "(id,household_id,subject_id,auth_grant_id,owner_generation,profile_version,"
+            "session_version,access_mode,authenticated_at,idle_expires_at,"
+            "absolute_expires_at,revoked_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(ids.admin_session),
+                str(ids.household),
+                str(ids.guardian),
+                None,
+                1,
+                1,
+                1,
+                "loopback",
+                now,
+                expires,
+                expires,
+                None,
+            ),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO action_proposals "
+            "(id,household_id,subject_id,subject_authority_generation,session_id,turn_id,origin,"
+            "schema_version,action_name,resource_type,resource_id,resource_scope,draft_ciphertext,"
+            "draft_nonce,wrapped_dek,root_key_id,parameter_commitment_key_id,"
+            "parameter_commitment_hmac,draft_commitment_key_id,draft_commitment_hmac,"
+            "provenance_receipt_id,provenance_commitment_key_id,provenance_commitment_hmac,"
+            "uncertainty_micros,idempotency_key,policy_version,required_assurance,status,"
+            "execution_receipt_id,created_at,expires_at,admin_session_id) "
+            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(ids.action_proposal),
+                str(ids.household),
+                str(ids.guardian),
+                1,
+                str(ids.admin_session),
+                str(uuid4()),
+                "admin",
+                "1.0",
+                "memory.approve",
+                "memory",
+                str(ids.memory_proposal),
+                f"memory:{ids.memory_proposal}",
+                b"draft",
+                b"nonce",
+                b"wrapped",
+                "root-key-v1",
+                "parameter-key-v1",
+                b"p" * 32,
+                "draft-key-v1",
+                b"d" * 32,
+                str(uuid4()),
+                "provenance-key-v1",
+                b"v" * 32,
+                0,
+                str(uuid4()),
+                "phase1-v1",
+                "passkey_verified",
+                "pending",
+                None,
+                now,
+                expires,
+                str(ids.admin_session),
+            ),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO authentication_challenges "
+            "(id,household_id,subject_id,credential_id,binding_json,binding_hmac_key_id,"
+            "binding_hmac,requested_assurance,factor,state,issued_at,expires_at,verified_at) "
+            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(ids.challenge),
+                str(ids.household),
+                str(ids.guardian),
+                None,
+                b"{}",
+                "binding-key-v1",
+                b"b" * 32,
+                "passkey_verified",
+                "passkey",
+                "verified",
+                now,
+                expires,
+                now,
+            ),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO authentication_grants "
+            "(id,challenge_id,household_id,subject_id,binding_json,binding_hmac_key_id,"
+            "binding_hmac,assurance,assurance_source,subject_authority_generation,"
+            "issued_at,expires_at,consumed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(ids.grant),
+                str(ids.challenge),
+                str(ids.household),
+                str(ids.guardian),
+                b"{}",
+                "binding-key-v1",
+                b"b" * 32,
+                "passkey_verified",
+                "passkey",
+                1,
+                now,
+                expires,
+                now,
+            ),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO memory_proposals "
+            "(proposal_id,proposal_version,status,operation,household_id,subject_id,session_id,"
+            "turn_id,actor_subject_id,idempotency_key,target_memory_id,expected_memory_version,"
+            "kind,audience,sensitivity,content_json,confidence_micros,reason,"
+            "claim_commitment_json,source_receipt_ids_json,expires_at,created_at,decided_at,"
+            "decided_by_subject_id,decision_grant_id) "
+            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(ids.memory_proposal),
+                1,
+                "approved",
+                "create",
+                str(ids.household),
+                str(ids.child),
+                str(uuid4()),
+                str(uuid4()),
+                str(ids.child),
+                str(uuid4()),
+                None,
+                None,
+                "preference",
+                "guardian_child",
+                "personal",
+                '{"category":"food","key":"breakfast","kind":"preference",'
+                '"strength_micros":900000,"value":"idli"}',
+                900_000,
+                "asked",
+                _commitment(1),
+                json.dumps([str(value) for value in ids.source_receipts], separators=(",", ":")),
+                expires,
+                now,
+                now,
+                str(ids.guardian),
+                str(ids.grant),
+            ),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO memory_proposal_child_authorities "
+            "(proposal_id,proposal_version,household_id,subject_id,child_profile_class,"
+            "subject_authority_generation,guardian_id,guardian_generation,"
+            "child_consent_receipt_id,operation,audience,target_memory_id,"
+            "target_memory_version,captured_at,commitment_json) "
+            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(ids.memory_proposal),
+                1,
+                str(ids.household),
+                str(ids.child),
+                "k2",
+                1,
+                str(ids.guardian),
+                1,
+                str(ids.consent),
+                "create",
+                "guardian_child",
+                None,
+                None,
+                now,
+                _commitment(2),
+            ),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO memory_records "
+            "(memory_id,household_id,subject_id,version,kind,audience,sensitivity,content_json,"
+            "approved_proposal_id,source_receipt_ids_json,valid_until,created_at,updated_at,"
+            "deleted_at,deleted_by_subject_id,deleted_proposal_id) "
+            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(ids.memory),
+                str(ids.household),
+                str(ids.child),
+                1,
+                "preference",
+                "guardian_child",
+                "personal",
+                '{"category":"food","key":"breakfast","kind":"preference",'
+                '"strength_micros":900000,"value":"idli"}',
+                str(ids.memory_proposal),
+                json.dumps([str(value) for value in ids.source_receipts], separators=(",", ":")),
+                None,
+                now,
+                now,
+                None,
+                None,
+                None,
+            ),
+        )
+    return ids
+
+
+def _authority_values(ids: _Ids, *, memory_version: int = 1) -> dict[str, object]:
+    return {
+        "memory_id": str(ids.memory),
+        "memory_version": memory_version,
+        "household_id": str(ids.household),
+        "subject_id": str(ids.child),
+        "child_profile_class": "k2",
+        "subject_authority_generation": 1,
+        "guardian_id": str(ids.guardian),
+        "guardian_generation": 1,
+        "child_consent_receipt_id": str(ids.consent),
+        "kind": "preference",
+        "audience": "guardian_child",
+        "sensitivity": "personal",
+        "proposal_id": str(ids.memory_proposal),
+        "proposal_version": 1,
+        "proposal_authority_commitment_json": _commitment(2),
+        "action_proposal_id": str(ids.action_proposal),
+        "approval_grant_id": str(ids.grant),
+        "child_safe_audience_approval_grant_id": None,
+        "decision_kind": "approve",
+        "decision_policy_version": "phase1-v1",
+        "approved_at": utc_storage(_NOW),
+        "valid_until": None,
+        "source_receipt_ids_json": json.dumps(
+            [str(value) for value in ids.source_receipts], separators=(",", ":")
+        ),
+        "final_claim_commitment_json": _commitment(3),
+        "commitment_json": _commitment(4),
+    }
+
+
+def _insert_authority(engine: Engine, values: dict[str, object]) -> None:
+    placeholders = ",".join("?" for _ in _COLUMNS)
+    with engine.begin() as connection:
+        connection.exec_driver_sql(
+            f"INSERT INTO memory_record_child_authorities ({','.join(_COLUMNS)}) "
+            f"VALUES ({placeholders})",
+            tuple(values[column] for column in _COLUMNS),
+        )
+
+
+def test_0020_upgrade_preserves_prior_memory_rows_and_adds_exact_empty_schema(
+    tmp_path: Path,
+) -> None:
+    path, engine = _private_database(tmp_path, "0019_child_memory_proposal_auth")
+    _seed_dependencies(engine)
+    with engine.connect() as connection:
+        before = {
+            table: connection.exec_driver_sql(f"SELECT * FROM {table}").mappings().all()
+            for table in (
+                "memory_records",
+                "memory_proposals",
+                "memory_proposal_child_authorities",
+            )
+        }
+    engine.dispose()
+
+    command.upgrade(_config(path), "0020_child_memory_record_auth")
+
+    migrated = create_sqlcipher_engine(path, _KEY)
+    try:
+        with migrated.connect() as connection:
+            for table, rows in before.items():
+                assert connection.exec_driver_sql(f"SELECT * FROM {table}").mappings().all() == rows
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM memory_record_child_authorities"
+                ).scalar_one()
+                == 0
+            )
+            pk = {
+                row[1]: row[5]
+                for row in connection.exec_driver_sql(
+                    "PRAGMA table_info(memory_record_child_authorities)"
+                )
+                if row[5]
+            }
+            assert pk == {"memory_id": 1, "memory_version": 2}
+            foreign_keys = {
+                (row[2], row[3], row[4], row[5], row[6])
+                for row in connection.exec_driver_sql(
+                    "PRAGMA foreign_key_list(memory_record_child_authorities)"
+                )
+            }
+            assert (
+                "memory_records",
+                "memory_id",
+                "memory_id",
+                "NO ACTION",
+                "NO ACTION",
+            ) in foreign_keys
+            assert not any(
+                parent == "memory_records" and child == "memory_version"
+                for parent, child, _target, _update, _delete in foreign_keys
+            )
+            assert {
+                ("memory_proposal_child_authorities", "proposal_id", "proposal_id"),
+                (
+                    "memory_proposal_child_authorities",
+                    "proposal_version",
+                    "proposal_version",
+                ),
+                ("action_proposals", "action_proposal_id", "id"),
+                ("authentication_grants", "approval_grant_id", "id"),
+            } <= {(parent, child, target) for parent, child, target, _u, _d in foreign_keys}
+            triggers = {
+                row[0]
+                for row in connection.exec_driver_sql(
+                    "SELECT name FROM sqlite_master WHERE type='trigger' "
+                    "AND tbl_name='memory_record_child_authorities'"
+                )
+            }
+            assert triggers == {"memory_record_child_authorities_no_update"}
+    finally:
+        migrated.dispose()
+
+
+def test_0020_keeps_version_history_immutable_without_prohibiting_delete(tmp_path: Path) -> None:
+    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    first = _authority_values(ids)
+    _insert_authority(engine, first)
+    with engine.begin() as connection:
+        connection.exec_driver_sql(
+            "UPDATE memory_records SET version=2,updated_at=? WHERE memory_id=?",
+            (utc_storage(_NOW + timedelta(seconds=1)), str(ids.memory)),
+        )
+    _insert_authority(engine, _authority_values(ids, memory_version=2))
+
+    with engine.begin() as connection:
+        assert [
+            tuple(row)
+            for row in connection.exec_driver_sql(
+                "SELECT memory_version FROM memory_record_child_authorities "
+                "WHERE memory_id=? ORDER BY memory_version",
+                (str(ids.memory),),
+            )
+        ] == [(1,), (2,)]
+        assert (
+            connection.exec_driver_sql(
+                "PRAGMA foreign_key_check(memory_record_child_authorities)"
+            ).first()
+            is None
+        )
+        with pytest.raises(IntegrityError, match="authority is immutable"):
+            connection.exec_driver_sql(
+                "UPDATE memory_record_child_authorities SET decision_policy_version=? "
+                "WHERE memory_id=? AND memory_version=1",
+                ("phase1-v2", str(ids.memory)),
+            )
+        connection.exec_driver_sql(
+            "DELETE FROM memory_record_child_authorities WHERE memory_id=? AND memory_version=1",
+            (str(ids.memory),),
+        )
+        assert [
+            tuple(row)
+            for row in connection.exec_driver_sql(
+                "SELECT memory_version FROM memory_record_child_authorities"
+            )
+        ] == [(2,)]
+    engine.dispose()
+
+
+def _set(field: str, value: object) -> Callable[[dict[str, object]], None]:
+    def mutate(values: dict[str, object]) -> None:
+        values[field] = value
+
+    return mutate
+
+
+def _duplicate_sources(values: dict[str, object]) -> None:
+    source = json.loads(str(values["source_receipt_ids_json"]))[0]
+    values["source_receipt_ids_json"] = json.dumps([source, source], separators=(",", ":"))
+
+
+def _commitment_with_noncanonical_pad_bits(commitment_json: object) -> str:
+    commitment = json.loads(str(commitment_json))
+    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
+    value = commitment["value_b64"]
+    final_sextet = alphabet.index(value[-2])
+    assert final_sextet % 4 == 0
+    commitment["value_b64"] = value[:-2] + alphabet[final_sextet + 1] + "="
+    return json.dumps(commitment, sort_keys=True, separators=(",", ":"))
+
+
+@pytest.mark.parametrize(
+    "field",
+    (
+        "proposal_authority_commitment_json",
+        "final_claim_commitment_json",
+        "commitment_json",
+    ),
+)
+def test_0020_rejects_noncanonical_base64_pad_bits_in_every_commitment(
+    tmp_path: Path,
+    field: str,
+) -> None:
+    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    values = _authority_values(ids)
+    values[field] = _commitment_with_noncanonical_pad_bits(values[field])
+
+    with pytest.raises(IntegrityError, match="CHECK constraint failed"):
+        _insert_authority(engine, values)
+    engine.dispose()
+
+
+def test_0020_rejects_json_escaped_uuid_spelling_in_source_receipts(tmp_path: Path) -> None:
+    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    values = _authority_values(ids)
+    source = str(ids.source_receipts[0])
+    escaped_source = f"\\u{ord(source[0]):04x}{source[1:]}"
+    values["source_receipt_ids_json"] = f'["{escaped_source}"]'
+
+    with pytest.raises(IntegrityError, match="CHECK constraint failed"):
+        _insert_authority(engine, values)
+    engine.dispose()
+
+
+@pytest.mark.parametrize(
+    "mutate",
+    (
+        _set("memory_version", 0),
+        _set("guardian_generation", 0),
+        _set("child_profile_class", "adult"),
+        _set("kind", "working"),
+        _set("audience", "subject_private"),
+        _set("sensitivity", "secret"),
+        _set("decision_kind", "reject"),
+        _set("approved_at", "2026-09-20T09:00:00+00:00"),
+        _set("valid_until", "2026-09-21T09:00:00+00:00"),
+        _set("proposal_authority_commitment_json", " " + _commitment(2)),
+        _set(
+            "final_claim_commitment_json",
+            '{"algorithm":"SHA-256","key_id":"record-authority-key-3",'
+            '"value_b64":"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="}',
+        ),
+        _set("commitment_json", _commitment(4).replace("record-authority-key-4", "bad key")),
+        _set("source_receipt_ids_json", '[ "00000000-0000-0000-0000-000000000001" ]'),
+        _set("source_receipt_ids_json", "[1]"),
+        _set("approval_grant_id", "AAAAAAAA-AAAA-AAAA-AAAA-AAAAAAAAAAAA"),
+        _duplicate_sources,
+    ),
+)
+def test_0020_rejects_noncanonical_or_out_of_domain_authority_rows(
+    tmp_path: Path,
+    mutate: Callable[[dict[str, object]], None],
+) -> None:
+    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    values = _authority_values(ids)
+    mutate(values)
+
+    with pytest.raises(IntegrityError, match="CHECK constraint failed"):
+        _insert_authority(engine, values)
+    engine.dispose()
+
+
+@pytest.mark.parametrize(
+    "field",
+    (
+        "memory_id",
+        "child_consent_receipt_id",
+        "action_proposal_id",
+        "approval_grant_id",
+    ),
+)
+def test_0020_exact_references_reject_missing_canonical_parents(
+    tmp_path: Path,
+    field: str,
+) -> None:
+    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    values = _authority_values(ids)
+    values[field] = str(uuid4())
+
+    with pytest.raises(IntegrityError, match="FOREIGN KEY constraint failed"):
+        _insert_authority(engine, values)
+    engine.dispose()
+
+
+def test_0020_exact_proposal_capture_rejects_missing_version(tmp_path: Path) -> None:
+    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    values = _authority_values(ids)
+    values["proposal_version"] = 2
+
+    with pytest.raises(IntegrityError, match="FOREIGN KEY constraint failed"):
+        _insert_authority(engine, values)
+    engine.dispose()
+
+
+def test_0020_empty_downgrade_is_allowed(tmp_path: Path) -> None:
+    path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    engine.dispose()
+
+    command.downgrade(_config(path), "0019_child_memory_proposal_auth")
+
+    downgraded = create_sqlcipher_engine(path, _KEY)
+    try:
+        with downgraded.connect() as connection:
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM sqlite_master WHERE type='table' "
+                    "AND name='memory_record_child_authorities'"
+                ).scalar_one()
+                == 0
+            )
+    finally:
+        downgraded.dispose()
+
+
+def test_0020_populated_downgrade_refuses_evidence_loss(tmp_path: Path) -> None:
+    path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    _insert_authority(engine, _authority_values(ids))
+    engine.dispose()
+
+    with pytest.raises(RuntimeError, match="refusing to erase child memory record authority"):
+        command.downgrade(_config(path), "0019_child_memory_proposal_auth")
+
+    preserved = create_sqlcipher_engine(path, _KEY)
+    try:
+        with preserved.connect() as connection:
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM memory_record_child_authorities"
+                ).scalar_one()
+                == 1
+            )
+            assert (
+                connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
+                == "0020_child_memory_record_auth"
+            )
+    finally:
+        preserved.dispose()

## tests/integration/storage/test_migrations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_migrations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_migrations.py
index 3d0e860..70e3f9b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_migrations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_migrations.py
@@ -45,20 +45,21 @@ EXPECTED_TABLES = {
     "cost_ledger",
     "runtime_settings",
     "reachy_core_tx_sequences",
     "reachy_duplex_correlations",
 }
 EXPECTED_TRIGGERS = {"audit_receipts_no_update", "audit_receipts_no_delete"}
 EXPECTED_HEAD_TRIGGERS = EXPECTED_TRIGGERS | {
     "action_proposals_admin_session_binding",
     "action_proposals_session_binding_immutable",
     "admin_sessions_action_binding_immutable",
+    "memory_record_child_authorities_no_update",
 }
 TASK1_TABLES = {
     "subjects",
     "current_owner_authority",
     "consent_receipts",
     "guest_disclosure_challenges",
     "guest_session_consent_receipts",
     "enrollment_sessions",
     "biometric_templates",
     "subject_revocation_outbox",
@@ -69,20 +70,21 @@ TASK1_TABLES = {
     "admin_sessions",
     "action_proposals",
     "action_execution_claims",
     "action_receipts",
     "timers",
 }
 MEMORY_TABLES = {
     "memory_records",
     "memory_proposals",
     "memory_proposal_child_authorities",
+    "memory_record_child_authorities",
 }
 PRIVACY_TABLES = {
     "privacy_post_response_jobs",
     "privacy_post_response_component_jobs",
 }
 OWNER_AUTH_TABLES = {
     "prepared_mutations",
     "lan_origin_commissioning",
     "lan_admin_sessions",
     "lan_origin_cleanup_jobs",
@@ -113,21 +115,21 @@ EXPECTED_HEAD_TABLES = (
     | PRIVACY_TABLES
     | OWNER_AUTH_TABLES
     | LIFECYCLE_TABLES
     | WEBAUTHN_TABLES
     | LOCAL_PRESENCE_TABLES
     | BACKUP_TABLES
 )
 MAX_QUOTE_MICROS_SGD = 1_000_000_000_000
 
 assert len(EXPECTED_TABLES) == 17
-assert len(EXPECTED_HEAD_TABLES) == 54
+assert len(EXPECTED_HEAD_TABLES) == 55
 
 PRIVACY_ACK_NAMES = {
     "reachy",
     "stt",
     "llm",
     "tts",
     "outputs",
     "graph",
     "ephemeral",
     "identity_buffers",
@@ -264,27 +266,30 @@ def _private_path(tmp_path: Path, name: str) -> Path:
     return root / name
 
 
 def _config(path: Path, key: bytes = KEY) -> Config:
     config = Config("apps/core/alembic.ini")
     config.attributes["sqlcipher_path"] = path
     config.attributes["sqlcipher_key"] = key
     return config
 
 
-def test_release_migration_graph_has_single_child_memory_proposal_authority_head(
+def test_release_migration_graph_has_single_child_memory_record_authority_head(
     tmp_path: Path,
 ) -> None:
     config = _config(_private_path(tmp_path, "single-head.db"))
     script = ScriptDirectory.from_config(config)
 
-    assert script.get_heads() == ["0019_child_memory_proposal_auth"]
+    assert script.get_heads() == ["0020_child_memory_record_auth"]
+    assert script.get_revision("0020_child_memory_record_auth").down_revision == (
+        "0019_child_memory_proposal_auth"
+    )
     assert script.get_revision("0019_child_memory_proposal_auth").down_revision == (
         "0018_owner_backup_page_index"
     )
     assert script.get_revision("0018_owner_backup_page_index").down_revision == (
         "0017_failed_backup_creation"
     )
     assert script.get_revision("0017_failed_backup_creation").down_revision == (
         "0016_private_beta_child_trial_consent"
     )
     assert script.get_revision("0016_private_beta_child_trial_consent").down_revision == (
@@ -369,21 +374,21 @@ def test_upgrade_from_old_0010_rebuilds_webauthn_challenge_restore_checks(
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
-            ("0019_child_memory_proposal_auth",)
+            ("0020_child_memory_record_auth",)
         ]
     finally:
         db.close()
 
 
 def test_0014_argon2id_migration_preserves_legacy_verifier_rows(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "argon2-legacy-preserve.db")
     config = _config(path)
@@ -401,21 +406,21 @@ def test_0014_argon2id_migration_preserves_legacy_verifier_rows(
             digest=b"d" * 32,
         )
     finally:
         db.close()
 
     command.upgrade(config, "head")
 
     db = open_sqlcipher(path, KEY)
     try:
         assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-            ("0019_child_memory_proposal_auth",)
+            ("0020_child_memory_record_auth",)
         ]
         assert db.execute(
             "SELECT verifier_scheme,verifier_salt,verifier_hmac FROM auth_credentials WHERE id=?",
             (credential_id,),
         ).fetchone() == ("scrypt-sha256-v1", b"s" * 16, b"d" * 32)
     finally:
         db.close()
 
     command.downgrade(config, "0013_restore_webauthn_challenge_compat")
 
@@ -452,21 +457,21 @@ def test_0014_argon2id_downgrade_refuses_new_verifiers_fail_closed(
         )
     finally:
         db.close()
 
     with pytest.raises(RuntimeError, match="argon2id verifier downgrade refused"):
         command.downgrade(config, "0013_restore_webauthn_challenge_compat")
 
     db = open_sqlcipher(path, KEY)
     try:
         assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-            ("0019_child_memory_proposal_auth",)
+            ("0020_child_memory_record_auth",)
         ]
         assert db.execute(
             "SELECT verifier_scheme FROM auth_credentials WHERE id=?",
             (credential_id,),
         ).fetchone() == ("argon2id-v1$m=65536,t=3,p=1",)
     finally:
         db.close()
 
 
 def test_0014_argon2id_migration_rejects_legacy_factor_scheme_mismatch_before_rewrite(
@@ -1747,43 +1752,43 @@ def test_foundation_upgrade_downgrade_upgrade(tmp_path: Path) -> None:
 
 def test_lifecycle_migration_state_verifier_accepts_exact_main_head_and_absent_search(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-state.db")
     command.upgrade(_config(path), "head")
 
     assert storage_commands._verify_installed_migration_state(
         path,
         KEY,
-        "0019_child_memory_proposal_auth",
+        "0020_child_memory_record_auth",
     ) == {
-        "database_head": "0019_child_memory_proposal_auth",
+        "database_head": "0020_child_memory_record_auth",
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
-            "0019_child_memory_proposal_auth",
+            "0020_child_memory_record_auth",
         )
 
 
 def test_lifecycle_migration_state_verifier_rejects_arbitrary_search_namespace(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-drift.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute(
@@ -1793,39 +1798,39 @@ def test_lifecycle_migration_state_verifier_rejects_arbitrary_search_namespace(
         "INSERT INTO alembic_version_experimental_search (version_num) VALUES (?)",
         ("search_9999_backdoor",),
     )
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0019_child_memory_proposal_auth",
+            "0020_child_memory_record_auth",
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
-            "0019_child_memory_proposal_auth",
+            "0020_child_memory_record_auth",
         )
 
 
 def test_lifecycle_migration_state_verifier_accepts_exact_search_namespace(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-exact.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute(
@@ -1836,23 +1841,23 @@ def test_lifecycle_migration_state_verifier_accepts_exact_search_namespace(
         ("search_0001_experimental_search",),
     )
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.execute("CREATE TABLE experimental_search_attempts (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     assert storage_commands._verify_installed_migration_state(
         path,
         KEY,
-        "0019_child_memory_proposal_auth",
+        "0020_child_memory_record_auth",
     ) == {
-        "database_head": "0019_child_memory_proposal_auth",
+        "database_head": "0020_child_memory_record_auth",
         "search_feature": "present",
     }
 
 
 def test_lifecycle_migration_state_verifier_rejects_search_namespace_missing_table(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-missing-table.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
@@ -1864,21 +1869,21 @@ def test_lifecycle_migration_state_verifier_rejects_search_namespace_missing_tab
         ("search_0001_experimental_search",),
     )
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0019_child_memory_proposal_auth",
+            "0020_child_memory_record_auth",
         )
 
 
 @pytest.mark.parametrize(
     "extra_table",
     (
         "alembic_version_experimental_search_shadow",
         "experimental_search_shadow",
         "search_capabilities_shadow",
     ),
@@ -1900,21 +1905,21 @@ def test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_ta
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.execute("CREATE TABLE experimental_search_attempts (id TEXT PRIMARY KEY)")
     db.execute(f"CREATE TABLE {extra_table} (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0019_child_memory_proposal_auth",
+            "0020_child_memory_record_auth",
         )
 
 
 def test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_view(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-extra-view.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute(
@@ -1927,21 +1932,21 @@ def test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_vi
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.execute("CREATE TABLE experimental_search_attempts (id TEXT PRIMARY KEY)")
     db.execute("CREATE VIEW experimental_search_shadow AS SELECT id FROM search_capabilities")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0019_child_memory_proposal_auth",
+            "0020_child_memory_record_auth",
         )
 
 
 def test_revision_0001_ignores_tables_added_to_future_application_metadata(
     tmp_path: Path,
 ) -> None:
     future = Table("future_phase_table", metadata, Column("id", Integer, primary_key=True))
     try:
         path = _private_path(tmp_path, "frozen-0001.db")
         command.upgrade(_config(path), "0001_foundation")
@@ -2007,21 +2012,21 @@ def test_downgrade_ddl_is_atomic_when_revision_fails(
         raise RuntimeError("injected downgrade failure")
 
     monkeypatch.setattr(MetaData, "drop_all", drop_then_fail)
     with pytest.raises(RuntimeError, match="injected downgrade failure"):
         command.downgrade(config, "base")
 
     db = open_sqlcipher(path, KEY)
     assert _non_sqlite_tables(db) == EXPECTED_HEAD_TABLES
     assert _triggers(db) == EXPECTED_HEAD_TRIGGERS
     assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-        ("0019_child_memory_proposal_auth",)
+        ("0020_child_memory_record_auth",)
     ]
     db.close()
 
 
 def test_enrollment_template_binding_columns_are_migrated(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "biometric-template-binding.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
@@ -2084,21 +2089,21 @@ def test_enrollment_template_binding_columns_are_migrated(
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
-        ("0019_child_memory_proposal_auth",)
+        ("0020_child_memory_record_auth",)
     ]
     db.close()
 
 
 def test_0007_adds_content_minimized_privacy_post_response_jobs(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "privacy-post-response.db")
     config = _config(path)
     command.upgrade(config, "0007_privacy_post_response_jobs")

## tests/integration/storage/test_owner_action_sessions.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_owner_action_sessions.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_action_sessions.py
index 44dcfd9..29c6bfd 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_owner_action_sessions.py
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
-            == "0019_child_memory_proposal_auth"
+            == "0020_child_memory_record_auth"
         )
         assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []

## tests/integration/storage/test_durable_face_liveness.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_durable_face_liveness.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_durable_face_liveness.py
index 8359c69..9f13e9e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_durable_face_liveness.py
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
-        assert revision == "0019_child_memory_proposal_auth"
+        assert revision == "0020_child_memory_record_auth"
         assert "identity_challenges" not in tables
     finally:
         await factory.aclose()

## tests/integration/storage/test_enrolled_face_templates.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_enrolled_face_templates.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_enrolled_face_templates.py
index d87ffef..2e42bfe 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_enrolled_face_templates.py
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
-                == "0019_child_memory_proposal_auth"
+                == "0020_child_memory_record_auth"
             )
 
 
 @pytest.mark.asyncio
 @pytest.mark.parametrize("state", ("calibrating", "revoked", "expired"))
 async def test_unapproved_revoked_or_expired_template_is_not_eligible(
     migrated_database: MigratedDatabase,
     clock,
     state: str,
 ) -> None:

## tests/integration/deploy/test_core_macos_lifecycle.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/deploy/test_core_macos_lifecycle.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/deploy/test_core_macos_lifecycle.py
index 15fd094..ea05e67 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/deploy/test_core_macos_lifecycle.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/deploy/test_core_macos_lifecycle.py
@@ -667,21 +667,21 @@ def test_storage_migration_graph_rejects_non_linear_edge(tmp_path: Path) -> None
 
     with pytest.raises(InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_linear_migration_graph(versions)
 
 
 def test_storage_migration_graph_accepts_packaged_current_authoritative_head() -> None:
     root = Path(__file__).resolve().parents[3]
 
     assert (
         storage_commands._verify_linear_migration_graph(root / "apps/core/migrations/versions")
-        == "0019_child_memory_proposal_auth"
+        == "0020_child_memory_record_auth"
     )
 
 
 def test_storage_migration_graph_derives_newer_linear_authoritative_heads(tmp_path: Path) -> None:
     versions = tmp_path / "versions"
     versions.mkdir()
     previous: str | None = None
     for number in range(1, 13):
         revision = f"{number:04d}_migration"
         (versions / f"{revision}.py").write_text(

## tests/security/test_identity_negative_reachability.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/security/test_identity_negative_reachability.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_identity_negative_reachability.py
index bcc53f6..c2ed0cf 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/security/test_identity_negative_reachability.py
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
-        assert revision == "0019_child_memory_proposal_auth"
+        assert revision == "0020_child_memory_record_auth"
         tables = {row["name"] for row in schema if row["type"] == "table"}
         assert {"subjects", "biometric_templates", "enrollment_sessions"} <= tables
         assert "unknown_identity_candidates" not in tables
         _assert_no_passive_identity(schema)

## tests/security/test_scenario_guard.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/security/test_scenario_guard.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_scenario_guard.py
index c58e684..49eaea7 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/security/test_scenario_guard.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_scenario_guard.py
@@ -1388,21 +1388,22 @@ with Path(os.environ["TUNTUN_UV_LOG"]).open("a", encoding="utf-8") as handle:
     assert "0010_production_webauthn" in makefile
     assert "0011_local_presence_recovery" in makefile
     assert "0012_managed_backups" in makefile
     assert "0013_restore_webauthn_challenge_compat" in makefile
     assert "0014_argon2id_human_credentials" in makefile
     assert "0015_owner_action_sessions" in makefile
     assert "0016_private_beta_child_trial_consent" in makefile
     assert "0017_failed_backup_creation" in makefile
     assert "0018_owner_backup_page_index" in makefile
     assert "0019_child_memory_proposal_auth" in makefile
-    assert '[("0019_child_memory_proposal_auth",)]' in makefile
+    assert "0020_child_memory_record_auth" in makefile
+    assert '[("0020_child_memory_record_auth",)]' in makefile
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
@@ -1470,20 +1471,23 @@ with Path(os.environ["TUNTUN_UV_LOG"]).open("a", encoding="utf-8") as handle:
     )
     assert force_include["migrations/versions/0017_failed_backup_creation.py"] == (
         "tuntun_core/_migration_assets/migrations/versions/0017_failed_backup_creation.py"
     )
     assert force_include["migrations/versions/0018_owner_backup_page_index.py"] == (
         "tuntun_core/_migration_assets/migrations/versions/0018_owner_backup_page_index.py"
     )
     assert force_include["migrations/versions/0019_child_memory_proposal_auth.py"] == (
         "tuntun_core/_migration_assets/migrations/versions/0019_child_memory_proposal_auth.py"
     )
+    assert force_include["migrations/versions/0020_child_memory_record_auth.py"] == (
+        "tuntun_core/_migration_assets/migrations/versions/0020_child_memory_record_auth.py"
+    )
     assert all("policies/default.yaml" not in source for source in force_include)
 
 
 def test_guard_is_active_before_a_failing_yaml_import_and_error_is_content_free(
     tmp_path: Path,
 ) -> None:
     shadow = tmp_path / "shadow"
     shadow.mkdir()
     marker = tmp_path / "guard-state.txt"
     (shadow / "yaml.py").write_text(

## tests/unit/test_package_smoke.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/test_package_smoke.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/test_package_smoke.py
index 2e40552..fe4c11e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/test_package_smoke.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/test_package_smoke.py
@@ -68,23 +68,32 @@ def test_core_wheel_smoke_assertions_track_packaged_migration_head() -> None:
     ) in makefile
     assert (
         force_include["migrations/versions/0019_child_memory_proposal_auth.py"]
         == "tuntun_core/_migration_assets/migrations/versions/"
         "0019_child_memory_proposal_auth.py"
     )
     assert (
         'assert (config_path.parent / "migrations" / "versions" / '
         '"0019_child_memory_proposal_auth.py").is_file()'
     ) in makefile
+    assert (
+        force_include["migrations/versions/0020_child_memory_record_auth.py"]
+        == "tuntun_core/_migration_assets/migrations/versions/"
+        "0020_child_memory_record_auth.py"
+    )
+    assert (
+        'assert (config_path.parent / "migrations" / "versions" / '
+        '"0020_child_memory_record_auth.py").is_file()'
+    ) in makefile
     assert (
         'assert db.execute("SELECT version_num FROM alembic_version").fetchall() '
-        '== [("0019_child_memory_proposal_auth",)]'
+        '== [("0020_child_memory_record_auth",)]'
     ) in makefile
     assert "private_beta_child_trial" in makefile
     assert "guardian_generation IS NOT NULL" in makefile
     assert '"webauthn_credentials" in lifecycle_tables' in makefile
 
 
 def test_core_wheel_smoke_assertions_track_live_cloud_resource_bundle() -> None:
     makefile = (_ROOT / "Makefile").read_text()
 
     assert "load_packaged_live_cloud_poc_resource_bundle" in makefile
