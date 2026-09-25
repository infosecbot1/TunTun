# child-memory-proposal-authority incremental review final-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## Makefile

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/Makefile b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/Makefile
index d869bb4..5127858 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/Makefile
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
-	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import importlib.util as u, json, os; from importlib.metadata import requires, version; from pathlib import Path; from uuid import UUID; assert u.find_spec("tuntun_testing") is None; from typer.testing import CliRunner; from tuntun_core.cli.main import app; import tuntun_core.cli.commands.simulate; from tuntun_core.adapters.sqlcipher import migrations as migration_module; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; from tuntun_core.adapters.sqlcipher.crypto import RecordCipher, RecordContext; assert "tuntun-contracts==0.1.0-beta.1" in (requires("tuntun-core") or []); assert version("tuntun-contracts") == "0.1.0b1"; config_path = migration_module._migration_config_path(); assert "_migration_assets" in config_path.parts; assert (config_path.parent / "migrations" / "versions" / "0003_biometric_template_enrollment_binding.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0004_authentication.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0005_memory.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0006_timers.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0007_privacy_post_response_jobs.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0008_prepared_mutations.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0009_lifecycle_action_results.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0010_production_webauthn.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0011_local_presence_recovery.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0012_managed_backups.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0013_restore_webauthn_challenge_compat.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0014_argon2id_human_credentials.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0015_owner_action_sessions.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0016_private_beta_child_trial_consent.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0017_failed_backup_creation.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0018_owner_backup_page_index.py").is_file(); key = bytes(range(32)); db_path = Path(os.environ["TUNTUN_CORE_WHEEL_DB"]); migration_module.upgrade_encrypted(db_path, key, None); db = open_sqlcipher(db_path, key); assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [("0018_owner_backup_page_index",)]; consent_schema = db.execute("SELECT sql FROM sqlite_master WHERE type=? AND name=?", ("table", "consent_receipts")).fetchone()[0]; assert "private_beta_child_trial" in consent_schema; assert "guardian_generation IS NOT NULL" in consent_schema; enrollment_columns = {row[1] for row in db.execute("PRAGMA table_info(enrollment_sessions)")}; template_columns = {row[1] for row in db.execute("PRAGMA table_info(biometric_templates)")}; memory_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_records)")}; proposal_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_proposals)")}; timer_columns = {row[1] for row in db.execute("PRAGMA table_info(timers)")}; privacy_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "privacy_post_response_%"))}; prepared_columns = {row[1] for row in db.execute("PRAGMA table_info(prepared_mutations)")}; lan_session_fk = {(row[2], row[3], row[4]) for row in db.execute("PRAGMA foreign_key_list(lan_admin_sessions)")}; lifecycle_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=?", ("table",))}; managed_backup_columns = {row[1] for row in db.execute("PRAGMA table_info(managed_backups)")}; assert "synthetic_template_id" in enrollment_columns; assert "enrollment_session_id" in template_columns; assert "content_json" in memory_columns; assert "confidence_micros" in proposal_columns; assert {"state", "claim_id", "announcement_receipt_id"} <= timer_columns; assert {"privacy_post_response_jobs", "privacy_post_response_component_jobs"} <= privacy_tables; assert {"admin_session_id", "owner_generation", "intent_commitment_hmac"} <= prepared_columns; assert ("admin_sessions", "admin_session_id", "id") in lan_session_fk; assert "lifecycle_action_results" in lifecycle_tables; assert "webauthn_credentials" in lifecycle_tables; assert "local_presence_receipts" in lifecycle_tables; assert "managed_backups" in lifecycle_tables; assert "managed_backup_profile_index" in lifecycle_tables; assert "backup_recovery_recipients" in lifecycle_tables; assert "content_indexed_at" in managed_backup_columns; db.close(); context = RecordContext(household_id=UUID(int=1), table="biometric_templates", row_id=UUID(int=2), purpose="voice-template", schema_version="1.0"); cipher = RecordCipher(bytes(range(32))); encrypted = cipher.encrypt(b"isolated-wheel-record-sentinel", context); assert cipher.decrypt(encrypted, context) == b"isolated-wheel-record-sentinel"; result = CliRunner().invoke(app, ["version"]); assert result.exit_code == 0 and result.stdout == "0.1.0-beta.1\n"; missing = CliRunner().invoke(app, ["simulate", "--scenario", "missing.yaml"]); assert missing.exit_code == 2 and missing.stdout == "" and missing.stderr == "simulation-extra-required\n"; models = CliRunner().invoke(app, ["models", "list"]); assert models.exit_code == 0; model_payload = json.loads(models.stdout); assert [entry["id"] for entry in model_payload] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
+	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import importlib.util as u, json, os; from importlib.metadata import requires, version; from pathlib import Path; from uuid import UUID; assert u.find_spec("tuntun_testing") is None; from typer.testing import CliRunner; from tuntun_core.cli.main import app; import tuntun_core.cli.commands.simulate; from tuntun_core.adapters.sqlcipher import migrations as migration_module; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; from tuntun_core.adapters.sqlcipher.crypto import RecordCipher, RecordContext; assert "tuntun-contracts==0.1.0-beta.1" in (requires("tuntun-core") or []); assert version("tuntun-contracts") == "0.1.0b1"; config_path = migration_module._migration_config_path(); assert "_migration_assets" in config_path.parts; assert (config_path.parent / "migrations" / "versions" / "0003_biometric_template_enrollment_binding.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0004_authentication.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0005_memory.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0006_timers.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0007_privacy_post_response_jobs.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0008_prepared_mutations.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0009_lifecycle_action_results.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0010_production_webauthn.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0011_local_presence_recovery.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0012_managed_backups.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0013_restore_webauthn_challenge_compat.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0014_argon2id_human_credentials.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0015_owner_action_sessions.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0016_private_beta_child_trial_consent.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0017_failed_backup_creation.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0018_owner_backup_page_index.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0019_child_memory_proposal_auth.py").is_file(); key = bytes(range(32)); db_path = Path(os.environ["TUNTUN_CORE_WHEEL_DB"]); migration_module.upgrade_encrypted(db_path, key, None); db = open_sqlcipher(db_path, key); assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [("0019_child_memory_proposal_auth",)]; consent_schema = db.execute("SELECT sql FROM sqlite_master WHERE type=? AND name=?", ("table", "consent_receipts")).fetchone()[0]; assert "private_beta_child_trial" in consent_schema; assert "guardian_generation IS NOT NULL" in consent_schema; enrollment_columns = {row[1] for row in db.execute("PRAGMA table_info(enrollment_sessions)")}; template_columns = {row[1] for row in db.execute("PRAGMA table_info(biometric_templates)")}; memory_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_records)")}; proposal_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_proposals)")}; timer_columns = {row[1] for row in db.execute("PRAGMA table_info(timers)")}; privacy_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "privacy_post_response_%"))}; prepared_columns = {row[1] for row in db.execute("PRAGMA table_info(prepared_mutations)")}; lan_session_fk = {(row[2], row[3], row[4]) for row in db.execute("PRAGMA foreign_key_list(lan_admin_sessions)")}; lifecycle_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=?", ("table",))}; managed_backup_columns = {row[1] for row in db.execute("PRAGMA table_info(managed_backups)")}; assert "synthetic_template_id" in enrollment_columns; assert "enrollment_session_id" in template_columns; assert "content_json" in memory_columns; assert "confidence_micros" in proposal_columns; assert {"state", "claim_id", "announcement_receipt_id"} <= timer_columns; assert {"privacy_post_response_jobs", "privacy_post_response_component_jobs"} <= privacy_tables; assert {"admin_session_id", "owner_generation", "intent_commitment_hmac"} <= prepared_columns; assert ("admin_sessions", "admin_session_id", "id") in lan_session_fk; assert "lifecycle_action_results" in lifecycle_tables; assert "webauthn_credentials" in lifecycle_tables; assert "local_presence_receipts" in lifecycle_tables; assert "managed_backups" in lifecycle_tables; assert "managed_backup_profile_index" in lifecycle_tables; assert "backup_recovery_recipients" in lifecycle_tables; assert "content_indexed_at" in managed_backup_columns; db.close(); context = RecordContext(household_id=UUID(int=1), table="biometric_templates", row_id=UUID(int=2), purpose="voice-template", schema_version="1.0"); cipher = RecordCipher(bytes(range(32))); encrypted = cipher.encrypt(b"isolated-wheel-record-sentinel", context); assert cipher.decrypt(encrypted, context) == b"isolated-wheel-record-sentinel"; result = CliRunner().invoke(app, ["version"]); assert result.exit_code == 0 and result.stdout == "0.1.0-beta.1\n"; missing = CliRunner().invoke(app, ["simulate", "--scenario", "missing.yaml"]); assert missing.exit_code == 2 and missing.stdout == "" and missing.stderr == "simulation-extra-required\n"; models = CliRunner().invoke(app, ["models", "list"]); assert models.exit_code == 0; model_payload = json.loads(models.stdout); assert [entry["id"] for entry in model_payload] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
 	env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'from datetime import UTC, datetime; from importlib.resources import files as resource_files; from tuntun_core.resources.live_cloud_bundle import load_packaged_live_cloud_poc_resource_bundle; from tuntun_core.services.policy.action_registry import ActionRegistry; policy = resource_files("tuntun_core").joinpath("_policy_assets/default.yaml"); assert policy.is_file(); assert ActionRegistry.default().version == "phase1-v1"; bundle = load_packaged_live_cloud_poc_resource_bundle(); bundle.require_current(datetime(2026, 9, 9, tzinfo=UTC)); assert bundle.resource_sha256("provider-defaults") != "0" * 64; assert bundle.provider_defaults_path.is_file(); assert bundle.resource_sha256("offline-prompt-timer-due") != "0" * 64; assert bundle.offline_prompt_manifest.ids == ("confirm", "unavailable", "timer_due"); assert bundle.offline_prompt_manifest_path.is_file(); assert [row.model for row in bundle.price_catalog.prices] == ["gpt-5.6-sol", "gpt-transcribe", "tts-1"]; assert [entry.model_id for entry in bundle.model_registry.models] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
 	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import os; from pathlib import Path; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; key = bytes(range(32)); db = open_sqlcipher(Path(os.environ["TUNTUN_CORE_WHEEL_DB"]), key); tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "action_%"))}; assert {"action_proposals", "action_execution_claims", "action_receipts"} <= tables; db.close()'
 check: lint typecheck test test-security test-contract web-test web-build verify-private-data scenario-typecheck scenario-check privacy-atomic-wheel-smoke core-wheel-smoke

## apps/core/pyproject.toml

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/apps/core/pyproject.toml b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/pyproject.toml
index f9f2751..792877d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/apps/core/pyproject.toml
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/pyproject.toml
@@ -66,13 +66,14 @@ path = "hatch_build.py"
 "migrations/versions/0009_lifecycle_action_results.py" = "tuntun_core/_migration_assets/migrations/versions/0009_lifecycle_action_results.py"
 "migrations/versions/0010_production_webauthn.py" = "tuntun_core/_migration_assets/migrations/versions/0010_production_webauthn.py"
 "migrations/versions/0011_local_presence_recovery.py" = "tuntun_core/_migration_assets/migrations/versions/0011_local_presence_recovery.py"
 "migrations/versions/0012_managed_backups.py" = "tuntun_core/_migration_assets/migrations/versions/0012_managed_backups.py"
 "migrations/versions/0013_restore_webauthn_challenge_compat.py" = "tuntun_core/_migration_assets/migrations/versions/0013_restore_webauthn_challenge_compat.py"
 "migrations/versions/0014_argon2id_human_credentials.py" = "tuntun_core/_migration_assets/migrations/versions/0014_argon2id_human_credentials.py"
 "migrations/versions/0015_owner_action_sessions.py" = "tuntun_core/_migration_assets/migrations/versions/0015_owner_action_sessions.py"
 "migrations/versions/0016_private_beta_child_trial_consent.py" = "tuntun_core/_migration_assets/migrations/versions/0016_private_beta_child_trial_consent.py"
 "migrations/versions/0017_failed_backup_creation.py" = "tuntun_core/_migration_assets/migrations/versions/0017_failed_backup_creation.py"
 "migrations/versions/0018_owner_backup_page_index.py" = "tuntun_core/_migration_assets/migrations/versions/0018_owner_backup_page_index.py"
+"migrations/versions/0019_child_memory_proposal_auth.py" = "tuntun_core/_migration_assets/migrations/versions/0019_child_memory_proposal_auth.py"
 "src/tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c" = "tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c"
 "src/tuntun_core/_preflight_artifacts/native/preflight-spawn/preflight_spawn.c" = "tuntun_core/_preflight_artifacts/native/preflight-spawn/preflight_spawn.c"
 "src/tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json" = "tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json"

## apps/core/migrations/versions/0019_child_memory_proposal_auth.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/apps/core/migrations/versions/0019_child_memory_proposal_auth.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/migrations/versions/0019_child_memory_proposal_auth.py
index e69de29..eb2ca34 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/apps/core/migrations/versions/0019_child_memory_proposal_auth.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/migrations/versions/0019_child_memory_proposal_auth.py
@@ -0,0 +1,100 @@
+from __future__ import annotations
+
+import sqlalchemy as sa
+from alembic import op
+
+revision = "0019_child_memory_proposal_auth"
+down_revision = "0018_owner_backup_page_index"
+branch_labels = None
+depends_on = None
+
+
+def _uuid_check(column: str) -> sa.CheckConstraint:
+    return sa.CheckConstraint(f"typeof({column})='text' AND length({column})=36")
+
+
+def upgrade() -> None:
+    op.create_index(
+        "uq_memory_proposals_id_version",
+        "memory_proposals",
+        ["proposal_id", "proposal_version"],
+        unique=True,
+    )
+    op.create_table(
+        "memory_proposal_child_authorities",
+        sa.Column("proposal_id", sa.String(36), nullable=False),
+        sa.Column("proposal_version", sa.Integer, nullable=False),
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
+        sa.Column("operation", sa.String(16), nullable=False),
+        sa.Column("audience", sa.String(32), nullable=False),
+        sa.Column("target_memory_id", sa.String(36)),
+        sa.Column("target_memory_version", sa.Integer),
+        sa.Column("captured_at", sa.String(27), nullable=False),
+        sa.Column("commitment_json", sa.Text, nullable=False),
+        sa.PrimaryKeyConstraint("proposal_id", "proposal_version"),
+        sa.ForeignKeyConstraint(
+            ["proposal_id", "proposal_version"],
+            ["memory_proposals.proposal_id", "memory_proposals.proposal_version"],
+        ),
+        _uuid_check("proposal_id"),
+        _uuid_check("household_id"),
+        _uuid_check("subject_id"),
+        _uuid_check("guardian_id"),
+        _uuid_check("child_consent_receipt_id"),
+        sa.CheckConstraint(
+            "target_memory_id IS NULL OR "
+            "(typeof(target_memory_id)='text' AND length(target_memory_id)=36)"
+        ),
+        sa.CheckConstraint("typeof(proposal_version)='integer' AND proposal_version>=1"),
+        sa.CheckConstraint(
+            "typeof(subject_authority_generation)='integer' AND subject_authority_generation>=1"
+        ),
+        sa.CheckConstraint("typeof(guardian_generation)='integer' AND guardian_generation>=1"),
+        sa.CheckConstraint(
+            "target_memory_version IS NULL OR "
+            "(typeof(target_memory_version)='integer' AND target_memory_version>=1)"
+        ),
+        sa.CheckConstraint("child_profile_class IN ('k2','n1')"),
+        sa.CheckConstraint("operation IN ('create','replace')"),
+        sa.CheckConstraint("audience IN ('guardian_child','household_all')"),
+        sa.CheckConstraint(
+            "(operation='create' AND target_memory_id IS NULL "
+            "AND target_memory_version IS NULL) OR "
+            "(operation='replace' AND target_memory_id IS NOT NULL "
+            "AND target_memory_version IS NOT NULL)"
+        ),
+        sa.CheckConstraint(
+            "length(captured_at)=27 AND captured_at GLOB "
+            "'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T"
+            "[0-9][0-9]:[0-9][0-9]:[0-9][0-9]."
+            "[0-9][0-9][0-9][0-9][0-9][0-9]Z'"
+        ),
+        sa.CheckConstraint(
+            "typeof(commitment_json)='text' AND length(commitment_json) BETWEEN 1 AND 1024 "
+            "AND json_valid(commitment_json)"
+        ),
+    )
+
+
+def downgrade() -> None:
+    connection = op.get_bind()
+    count = int(
+        connection.exec_driver_sql(
+            "SELECT count(*) FROM memory_proposal_child_authorities"
+        ).scalar_one()
+    )
+    if count:
+        raise RuntimeError("refusing to erase child memory proposal authority evidence")
+    op.drop_table("memory_proposal_child_authorities")
+    op.drop_index("uq_memory_proposals_id_version", table_name="memory_proposals")

## apps/core/src/tuntun_core/services/memory/child_authority.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/apps/core/src/tuntun_core/services/memory/child_authority.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/memory/child_authority.py
index e69de29..18d9a50 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/apps/core/src/tuntun_core/services/memory/child_authority.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/memory/child_authority.py
@@ -0,0 +1,103 @@
+from __future__ import annotations
+
+import hmac
+from typing import Literal, Protocol
+from uuid import UUID
+
+from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
+from tuntun_contracts.base import Commitment, canonical_mapping_bytes
+from tuntun_contracts.memory import MemoryProposalDraft, ProposalContext
+
+_PURPOSE = "memory.child.proposal.authority.v1"
+
+
+class _CommitmentService(Protocol):
+    key_id: str
+
+    def commit_private(self, purpose: str, payload: bytes) -> Commitment: ...
+
+
+class ChildMemoryProposalAuthority(BaseModel):
+    """Immutable unsigned child authority captured with one pending proposal."""
+
+    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
+
+    proposal_id: UUID
+    proposal_version: int = Field(ge=1)
+    household_id: UUID
+    subject_id: UUID
+    child_profile_class: Literal["k2", "n1"]
+    subject_authority_generation: int = Field(ge=1)
+    guardian_id: UUID
+    guardian_generation: int = Field(ge=1)
+    child_consent_receipt_id: UUID
+    operation: Literal["create", "replace"]
+    audience: Literal["guardian_child", "household_all"]
+    target_memory_id: UUID | None
+    target_memory_version: int | None = Field(default=None, ge=1)
+    captured_at: AwareDatetime
+
+
+class AuthenticatedChildMemoryProposalAuthority(ChildMemoryProposalAuthority):
+    """Signed envelope persisted at the SQL worker boundary."""
+
+    commitment: Commitment
+
+
+class MemoryChildAuthorityCommitments:
+    def __init__(self, commitments: _CommitmentService) -> None:
+        if not callable(getattr(commitments, "commit_private", None)):
+            raise TypeError("child memory authority commitment service required")
+        self._commitments = commitments
+
+    def commit_proposal(
+        self,
+        draft: MemoryProposalDraft,
+        context: ProposalContext,
+        authority: ChildMemoryProposalAuthority,
+    ) -> Commitment:
+        if type(draft) is not MemoryProposalDraft or type(context) is not ProposalContext:
+            raise TypeError("child memory authority requires exact proposal values")
+        if type(authority) is not ChildMemoryProposalAuthority:
+            raise TypeError("unsigned child memory authority required")
+        return self._commitments.commit_private(
+            _PURPOSE,
+            canonical_mapping_bytes(
+                {
+                    "draft": draft.model_dump(mode="json"),
+                    "context": context.model_dump(mode="json"),
+                    "authority": authority.model_dump(mode="json"),
+                }
+            ),
+        )
+
+    def require_proposal(
+        self,
+        draft: MemoryProposalDraft,
+        context: ProposalContext,
+        authority: AuthenticatedChildMemoryProposalAuthority,
+    ) -> ChildMemoryProposalAuthority:
+        if type(authority) is not AuthenticatedChildMemoryProposalAuthority:
+            raise PermissionError("child memory proposal authority invalid")
+        unsigned = ChildMemoryProposalAuthority.model_validate(
+            authority.model_dump(mode="python", exclude={"commitment"}),
+            strict=True,
+        )
+        expected = self.commit_proposal(draft, context, unsigned)
+        actual = authority.commitment
+        if (
+            actual.algorithm != "HMAC-SHA-256"
+            or actual.algorithm != expected.algorithm
+            or actual.key_id != self._commitments.key_id
+            or actual.key_id != expected.key_id
+            or not hmac.compare_digest(actual.value_b64, expected.value_b64)
+        ):
+            raise PermissionError("child memory proposal authority invalid")
+        return unsigned
+
+
+__all__ = [
+    "AuthenticatedChildMemoryProposalAuthority",
+    "ChildMemoryProposalAuthority",
+    "MemoryChildAuthorityCommitments",
+]

## apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
index 99df391..58a689e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
@@ -30,25 +30,32 @@ from tuntun_core.adapters.sqlcipher.memory_repository import (
     _insert_memory_record,
     _memory_content_from_json,
     _memory_content_json,
     _memory_kind,
     _memory_row_to_record,
     _optional_uuid_field,
     _receipt_ids_from_json,
     _receipt_ids_json,
     _replace_memory_record,
     _require_elevated_memory_auth,
+    _require_non_child_memory_target,
+    _require_non_child_subject,
     _sensitivity_values_up_to,
 )
 from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt, ProfileClass
 from tuntun_core.services.actions.parameter_binding import ActionParameterBindingVerifier
 from tuntun_core.services.data_lifecycle.retention import default_memory_lifecycle
+from tuntun_core.services.memory.child_authority import (
+    AuthenticatedChildMemoryProposalAuthority,
+    ChildMemoryProposalAuthority,
+    MemoryChildAuthorityCommitments,
+)
 from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
 from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
 from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol, UnitOfWorkProtocol
 
 _ProposalStatus = Literal["pending", "approved", "rejected", "expired"]
 _ProposalOperation = Literal["create", "replace", "delete"]
 _PROPOSAL_COLUMNS = (
     "proposal_id,proposal_version,status,operation,household_id,subject_id,"
     "session_id,turn_id,actor_subject_id,idempotency_key,target_memory_id,"
     "expected_memory_version,kind,audience,sensitivity,content_json,"
@@ -70,43 +77,57 @@ class _MemoryExportRecordMetadata:
     memory_id: UUID
     household_id: UUID
     subject_id: UUID
     version: int
     kind: MemoryKind
     audience: MemoryAudience
     sensitivity: Sensitivity
     valid_until: datetime | None
 
 
+@dataclass(frozen=True, slots=True)
+class _ProfileAuthority:
+    id: UUID
+    household_id: UUID
+    guardian_id: UUID | None
+    guardian_generation: int
+    profile_class: str
+    authority_generation: int
+
+
 class ChildMemoryConsentVerifierPort(Protocol):
     async def require_current_in_uow(
         self,
         uow: IdentityUnitOfWork,
         subject_id: UUID,
         purpose: ConsentPurpose,
         now: datetime,
-    ) -> object: ...
+    ) -> ConsentReceipt: ...
 
 
 class LocalMemoryProposalService:
     def __init__(
         self,
         uow_factory: AsyncUnitOfWorkFactory,
         repository: MemoryRepositoryPort,
         clock: ClockPort,
         *,
         decision_parameter_verifier: ActionParameterBindingVerifier | None = None,
+        child_memory_consents: ChildMemoryConsentVerifierPort | None = None,
+        child_authority_commitments: MemoryChildAuthorityCommitments | None = None,
     ) -> None:
         self._uow_factory = uow_factory
         self._repository = repository
         self._clock = clock
         self._decision_parameter_verifier = decision_parameter_verifier
+        self._child_memory_consents = child_memory_consents
+        self._child_authority_commitments = child_authority_commitments
 
     async def stage(
         self,
         draft: MemoryProposalDraft,
         context: ProposalContext,
     ) -> MemoryProposal:
         async with self._uow_factory() as uow:
             proposal = await self.stage_in_uow(uow, draft, context)
             await uow.commit()
         return proposal
@@ -122,33 +143,99 @@ class LocalMemoryProposalService:
         if (
             context.household_id != draft.household_id
             or context.subject_id != draft.subject_id
             or context.session_id != draft.session_id
             or context.turn_id != draft.turn_id
             or context.actor_subject_id != draft.subject_id
         ):
             raise PermissionError("memory proposal authorization denied")
         now = self._clock.now()
 
+        profile = await _load_exact_scoped_profile(
+            uow,
+            draft.household_id,
+            draft.subject_id,
+        )
+        authority: AuthenticatedChildMemoryProposalAuthority | None = None
+        if profile.profile_class in _CHILD_PROFILE_CLASSES:
+            if self._child_memory_consents is None or self._child_authority_commitments is None:
+                raise PermissionError("child memory proposal authority required")
+            _require_child_proposal_draft(draft)
+            guardian = await _load_current_active_guardian(uow, profile)
+            try:
+                receipt = await self._child_memory_consents.require_current_in_uow(
+                    cast(IdentityUnitOfWork, uow),
+                    profile.id,
+                    ConsentPurpose.CHILD_DURABLE_MEMORY,
+                    now,
+                )
+            except Exception as error:
+                raise PermissionError("child durable memory consent required") from error
+            _require_exact_child_consent(receipt, profile, guardian, now)
+            unsigned = ChildMemoryProposalAuthority(
+                proposal_id=draft.proposal_id,
+                proposal_version=1,
+                household_id=draft.household_id,
+                subject_id=draft.subject_id,
+                child_profile_class=cast(Literal["k2", "n1"], profile.profile_class),
+                subject_authority_generation=profile.authority_generation,
+                guardian_id=guardian.id,
+                guardian_generation=profile.guardian_generation,
+                child_consent_receipt_id=receipt.id,
+                operation=cast(Literal["create", "replace"], draft.operation),
+                audience=cast(
+                    Literal["guardian_child", "household_all"],
+                    cast(MemoryAudience, draft.audience).value,
+                ),
+                target_memory_id=draft.target_memory_id,
+                target_memory_version=draft.expected_version,
+                captured_at=now,
+            )
+            authority = AuthenticatedChildMemoryProposalAuthority(
+                **unsigned.model_dump(mode="python"),
+                commitment=self._child_authority_commitments.commit_proposal(
+                    draft,
+                    context,
+                    unsigned,
+                ),
+            )
+
         def stage_in_tx(tx: UnitOfWorkProtocol) -> MemoryProposal:
             _ensure_active_subject(tx, draft.household_id, draft.subject_id)
             existing = _proposal_row_by_idempotency(tx, draft)
             if existing is not None:
                 existing_draft = _proposal_draft_from_row(existing)
                 if existing_draft != draft:
                     raise PermissionError("memory proposal idempotency conflict")
+                stored_context = _proposal_context_from_row(existing)
+                if stored_context != context:
+                    raise PermissionError("memory proposal idempotency conflict")
+                if authority is not None:
+                    _require_current_stored_child_authority(
+                        tx,
+                        existing_draft,
+                        stored_context,
+                        authority,
+                        cast(MemoryChildAuthorityCommitments, self._child_authority_commitments),
+                    )
+                elif _child_proposal_authority(tx, existing_draft.proposal_id, 1) is not None:
+                    # Historical child capture cannot bypass current child
+                    # eligibility by retrying through the adult branch.
+                    raise PermissionError("child memory proposal authority changed")
                 return MemoryProposal(
                     draft=existing_draft,
                     status=cast(_ProposalStatus, str(existing["status"])),
                 )
             if draft.expires_at <= now:
                 return MemoryProposal(draft=draft, status="expired")
+            if authority is not None:
+                _require_exact_child_replacement_target(tx, draft)
             content_json = None if draft.content is None else _memory_content_json(draft.content)
             kind = None if draft.content is None else _memory_kind(draft.content).value
             tx.exec_driver_sql(
                 "INSERT INTO memory_proposals "
                 "(proposal_id,proposal_version,status,operation,household_id,subject_id,"
                 "session_id,turn_id,actor_subject_id,idempotency_key,target_memory_id,"
                 "expected_memory_version,kind,audience,sensitivity,content_json,"
                 "confidence_micros,reason,claim_commitment_json,source_receipt_ids_json,"
                 "expires_at,created_at,decided_at,decided_by_subject_id,decision_grant_id) "
                 "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
@@ -173,38 +260,43 @@ class LocalMemoryProposalService:
                     draft.reason,
                     draft.claim_commitment.model_dump_json(),
                     _receipt_ids_json(draft.source_receipt_ids),
                     utc_storage(draft.expires_at),
                     utc_storage(now),
                     None,
                     None,
                     None,
                 ),
             )
+            if authority is not None:
+                _insert_child_proposal_authority(tx, authority)
             return MemoryProposal(draft=draft, status="pending")
 
         return await uow.run_sync(stage_in_tx)
 
     async def decide(
         self,
         command: DecideMemoryProposal,
         auth: AuthContext,
     ) -> MemoryProposal:
         if type(command) is not DecideMemoryProposal or type(auth) is not AuthContext:
             raise TypeError("memory proposal decision requires exact contract values")
 
         def decide_in_tx(tx: UnitOfWorkProtocol) -> MemoryProposal:
             row = _proposal_row(tx, command.proposal_id)
             if row is None:
                 raise PermissionError("memory decision authorization denied")
             draft = _proposal_draft_from_row(row)
             _ensure_active_subject(tx, draft.household_id, draft.subject_id)
+            _require_non_child_subject(tx, draft.household_id, draft.subject_id)
+            if draft.target_memory_id is not None:
+                _require_non_child_memory_target(tx, draft.target_memory_id)
             if row["status"] != "pending":
                 raise PermissionError("memory decision authorization denied")
             action_name = _decision_action_name(command)
             parameter_commitment = _decision_parameter_commitment(
                 draft,
                 command,
                 auth,
                 action_name=action_name,
                 verifier=self._decision_parameter_verifier,
             )
@@ -691,20 +783,268 @@ def _proposal_row_by_idempotency(
     row = tx.exec_driver_sql(
         f"SELECT {_PROPOSAL_COLUMNS} FROM memory_proposals "
         "WHERE household_id=? AND subject_id=? AND idempotency_key=?",
         (str(draft.household_id), str(draft.subject_id), str(draft.idempotency_key)),
     ).fetchone()
     if row is None:
         return None
     return dict(cast(_RowMappingSource, row)._mapping)
 
 
+async def _load_exact_scoped_profile(
+    uow: AsyncUnitOfWorkProtocol,
+    household_id: UUID,
+    subject_id: UUID,
+) -> _ProfileAuthority:
+    profiles = getattr(uow, "profiles", None)
+    if profiles is not None:
+        try:
+            profile = await profiles.get_scoped(household_id, subject_id)
+        except KeyError:
+            raise PermissionError("memory proposal authorization denied") from None
+        if not profile.active or profile.revoked_at is not None:
+            raise PermissionError("memory proposal authorization denied")
+        return _ProfileAuthority(
+            id=profile.id,
+            household_id=profile.household_id,
+            guardian_id=profile.guardian_id,
+            guardian_generation=profile.guardian_generation,
+            profile_class=profile.profile_class.value,
+            authority_generation=profile.authority_generation,
+        )
+
+    def load(tx: UnitOfWorkProtocol) -> _ProfileAuthority:
+        row = tx.exec_driver_sql(
+            "SELECT id,household_id,guardian_id,guardian_generation,profile_class,"
+            "active,authority_generation,revoked_at FROM subjects "
+            "WHERE household_id=? AND id=?",
+            (str(household_id), str(subject_id)),
+        ).fetchone()
+        if row is None:
+            raise PermissionError("memory proposal authorization denied")
+        value = dict(cast(_RowMappingSource, row)._mapping)
+        if int(str(value["active"])) != 1 or value["revoked_at"] is not None:
+            raise PermissionError("memory proposal authorization denied")
+        return _ProfileAuthority(
+            id=_uuid_field(value["id"], "memory proposal subject corrupt"),
+            household_id=_uuid_field(
+                value["household_id"],
+                "memory proposal subject corrupt",
+            ),
+            guardian_id=_optional_uuid_field(
+                value["guardian_id"],
+                "memory proposal guardian corrupt",
+            ),
+            guardian_generation=int(str(value["guardian_generation"])),
+            profile_class=str(value["profile_class"]),
+            authority_generation=_positive_int_field(
+                value["authority_generation"],
+                "memory proposal authority generation corrupt",
+            ),
+        )
+
+    return await uow.run_sync(load)
+
+
+async def _load_current_active_guardian(
+    uow: AsyncUnitOfWorkProtocol,
+    child: _ProfileAuthority,
+) -> _ProfileAuthority:
+    guardian_id = child.guardian_id
+    if guardian_id is None or child.guardian_generation < 1:
+        raise PermissionError("current active child guardian required")
+    guardian = await _load_exact_scoped_profile(uow, child.household_id, guardian_id)
+    if guardian.profile_class not in _ADULT_PROFILE_CLASSES:
+        raise PermissionError("current active child guardian required")
+    return guardian
+
+
+def _require_child_proposal_draft(draft: MemoryProposalDraft) -> None:
+    if (
+        draft.operation == "delete"
+        or draft.content is None
+        or _memory_kind(draft.content) is MemoryKind.WORKING
+        or draft.audience not in {MemoryAudience.GUARDIAN_CHILD, MemoryAudience.HOUSEHOLD_ALL}
+    ):
+        raise PermissionError("child memory proposal authorization denied")
+
+
+def _require_exact_child_consent(
+    receipt: object,
+    child: _ProfileAuthority,
+    guardian: _ProfileAuthority,
+    now: datetime,
+) -> None:
+    if (
+        type(receipt) is not ConsentReceipt
+        or receipt.household_id != child.household_id
+        or receipt.subject_id != child.id
+        or receipt.purpose is not ConsentPurpose.CHILD_DURABLE_MEMORY
+        or not receipt.granted
+        or receipt.created_at > now
+        or (receipt.expires_at is not None and receipt.expires_at <= now)
+        or receipt.actor_id != guardian.id
+        or receipt.guardian_id != guardian.id
+        or receipt.guardian_generation != child.guardian_generation
+        or child.guardian_id != guardian.id
+    ):
+        raise PermissionError("child durable memory consent required")
+
+
+def _proposal_context_from_row(row: Mapping[str, object]) -> ProposalContext:
+    return ProposalContext(
+        household_id=_uuid_field(row["household_id"], "memory proposal context corrupt"),
+        subject_id=_uuid_field(row["subject_id"], "memory proposal context corrupt"),
+        actor_subject_id=_uuid_field(
+            row["actor_subject_id"],
+            "memory proposal context corrupt",
+        ),
+        session_id=_uuid_field(row["session_id"], "memory proposal context corrupt"),
+        turn_id=_uuid_field(row["turn_id"], "memory proposal context corrupt"),
+    )
+
+
+def _require_exact_child_replacement_target(
+    tx: UnitOfWorkProtocol,
+    draft: MemoryProposalDraft,
+) -> None:
+    if draft.operation != "replace":
+        return
+    row = tx.exec_driver_sql(
+        "SELECT household_id,subject_id,version FROM memory_records "
+        "WHERE memory_id=? AND deleted_at IS NULL",
+        (str(draft.target_memory_id),),
+    ).fetchone()
+    if row is None:
+        raise PermissionError("child memory replacement target invalid")
+    target = dict(cast(_RowMappingSource, row)._mapping)
+    if (
+        target["household_id"] != str(draft.household_id)
+        or target["subject_id"] != str(draft.subject_id)
+        or type(target["version"]) is not int
+        or target["version"] != draft.expected_version
+    ):
+        raise PermissionError("child memory replacement target invalid")
+
+
+def _insert_child_proposal_authority(
+    tx: UnitOfWorkProtocol,
+    authority: AuthenticatedChildMemoryProposalAuthority,
+) -> None:
+    tx.exec_driver_sql(
+        "INSERT INTO memory_proposal_child_authorities "
+        "(proposal_id,proposal_version,household_id,subject_id,child_profile_class,"
+        "subject_authority_generation,guardian_id,guardian_generation,"
+        "child_consent_receipt_id,operation,audience,target_memory_id,"
+        "target_memory_version,captured_at,commitment_json) "
+        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+        (
+            str(authority.proposal_id),
+            authority.proposal_version,
+            str(authority.household_id),
+            str(authority.subject_id),
+            authority.child_profile_class,
+            authority.subject_authority_generation,
+            str(authority.guardian_id),
+            authority.guardian_generation,
+            str(authority.child_consent_receipt_id),
+            authority.operation,
+            authority.audience,
+            None if authority.target_memory_id is None else str(authority.target_memory_id),
+            authority.target_memory_version,
+            utc_storage(authority.captured_at),
+            authority.commitment.model_dump_json(),
+        ),
+    )
+
+
+def _child_proposal_authority(
+    tx: UnitOfWorkProtocol,
+    proposal_id: UUID,
+    proposal_version: int,
+) -> AuthenticatedChildMemoryProposalAuthority | None:
+    row = tx.exec_driver_sql(
+        "SELECT * FROM memory_proposal_child_authorities "
+        "WHERE proposal_id=? AND proposal_version=?",
+        (str(proposal_id), proposal_version),
+    ).fetchone()
+    if row is None:
+        return None
+    value = dict(cast(_RowMappingSource, row)._mapping)
+    try:
+        return AuthenticatedChildMemoryProposalAuthority(
+            proposal_id=_uuid_field(value["proposal_id"], "child authority corrupt"),
+            proposal_version=_positive_int_field(
+                value["proposal_version"],
+                "child authority corrupt",
+            ),
+            household_id=_uuid_field(value["household_id"], "child authority corrupt"),
+            subject_id=_uuid_field(value["subject_id"], "child authority corrupt"),
+            child_profile_class=cast(Literal["k2", "n1"], str(value["child_profile_class"])),
+            subject_authority_generation=_positive_int_field(
+                value["subject_authority_generation"],
+                "child authority corrupt",
+            ),
+            guardian_id=_uuid_field(value["guardian_id"], "child authority corrupt"),
+            guardian_generation=_positive_int_field(
+                value["guardian_generation"],
+                "child authority corrupt",
+            ),
+            child_consent_receipt_id=_uuid_field(
+                value["child_consent_receipt_id"],
+                "child authority corrupt",
+            ),
+            operation=cast(Literal["create", "replace"], str(value["operation"])),
+            audience=cast(
+                Literal["guardian_child", "household_all"],
+                str(value["audience"]),
+            ),
+            target_memory_id=_optional_uuid_field(
+                value["target_memory_id"],
+                "child authority corrupt",
+            ),
+            target_memory_version=(
+                None
+                if value["target_memory_version"] is None
+                else _positive_int_field(value["target_memory_version"], "child authority corrupt")
+            ),
+            captured_at=parse_utc_storage(str(value["captured_at"])),
+            commitment=Commitment.model_validate_json(
+                _json_field(value["commitment_json"], "child authority corrupt"),
+                strict=True,
+            ),
+        )
+    except (TypeError, ValueError):
+        raise PermissionError("child memory proposal authority invalid") from None
+
+
+def _require_current_stored_child_authority(
+    tx: UnitOfWorkProtocol,
+    draft: MemoryProposalDraft,
+    context: ProposalContext,
+    current: AuthenticatedChildMemoryProposalAuthority,
+    commitments: MemoryChildAuthorityCommitments,
+) -> None:
+    stored = _child_proposal_authority(tx, draft.proposal_id, 1)
+    if stored is None:
+        raise PermissionError("child memory proposal authority required")
+    commitments.require_proposal(draft, context, stored)
+    # Class remains authenticated historical data; current K2/N1 membership is
+    # checked while capturing current authority, without requiring class equality.
+    ignored = {"captured_at", "commitment", "child_profile_class"}
+    if stored.model_dump(mode="python", exclude=ignored) != current.model_dump(
+        mode="python",
+        exclude=ignored,
+    ):
+        raise PermissionError("child memory proposal authority changed")
+
+
 class _RowMappingSource(Protocol):
     @property
     def _mapping(self) -> Mapping[str, object]: ...
 
 
 def _memory_export_metadata_from_record(record: MemoryRecord) -> _MemoryExportRecordMetadata:
     return _MemoryExportRecordMetadata(
         memory_id=record.memory_id,
         household_id=record.household_id,
         subject_id=record.subject_id,

## apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py
index ee72379..2ad7ef5 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py
@@ -138,20 +138,48 @@ def _ensure_active_subject(tx: UnitOfWorkProtocol, household_id: UUID, subject_i
         "SELECT subjects.id FROM subjects "
         "JOIN households ON households.id=subjects.household_id "
         "WHERE subjects.household_id=? AND subjects.id=? "
         "AND subjects.active=1 AND subjects.revoked_at IS NULL",
         (str(household_id), str(subject_id)),
     ).fetchone()
     if row is None:
         raise PermissionError("memory subject authorization denied")
 
 
+def _require_non_child_subject(
+    tx: UnitOfWorkProtocol,
+    household_id: UUID,
+    subject_id: UUID,
+) -> None:
+    row = tx.exec_driver_sql(
+        "SELECT profile_class FROM subjects WHERE household_id=? AND id=? "
+        "AND active=1 AND revoked_at IS NULL",
+        (str(household_id), str(subject_id)),
+    ).fetchone()
+    if row is None or str(row[0]) in {"k2", "n1"}:
+        raise PermissionError("child memory mutation requires action-backed approval")
+
+
+def _require_non_child_memory_target(tx: UnitOfWorkProtocol, memory_id: UUID) -> None:
+    row = tx.exec_driver_sql(
+        "SELECT records.household_id,records.subject_id,subjects.profile_class "
+        "FROM memory_records AS records JOIN subjects ON subjects.id=records.subject_id "
+        "AND subjects.household_id=records.household_id "
+        "WHERE records.memory_id=? AND records.deleted_at IS NULL",
+        (str(memory_id),),
+    ).fetchone()
+    if row is None:
+        return
+    if str(row[2]) in {"k2", "n1"}:
+        raise PermissionError("child memory mutation requires action-backed approval")
+
+
 def _memory_row_to_record(row: Mapping[str, object]) -> MemoryRecord:
     content = _memory_content_from_json(row["content_json"])
     if MemoryKind(str(row["kind"])) != _memory_kind(content):
         raise ValueError("memory kind corrupt")
     return MemoryRecord(
         memory_id=_uuid_field(row["memory_id"], "memory id corrupt"),
         household_id=_uuid_field(row["household_id"], "memory household id corrupt"),
         subject_id=_uuid_field(row["subject_id"], "memory subject id corrupt"),
         version=int(str(row["version"])),
         content=content,
@@ -311,20 +339,21 @@ def _soft_delete_memory_record(
         tx.exec_driver_sql(
             "SELECT household_id,subject_id,version FROM memory_records "
             "WHERE memory_id=? AND deleted_at IS NULL",
             (str(memory_id),),
         ).fetchone()
     )
     if row is None:
         raise PermissionError("memory record authorization denied")
     household_id = _uuid_field(row["household_id"], "memory household id corrupt")
     subject_id = _uuid_field(row["subject_id"], "memory subject id corrupt")
+    _require_non_child_subject(tx, household_id, subject_id)
     _require_elevated_memory_auth(
         auth=auth,
         household_id=household_id,
         subject_id=subject_id,
         action_name="memory.delete",
         proposal_id=approved_proposal_id,
         resource_id=memory_id,
     )
     if int(str(row["version"])) != expected_version:
         raise PermissionError("memory record authorization denied")
@@ -352,20 +381,21 @@ class SqlMemoryRepository:
     async def create(
         self,
         memory: ApprovedMemory,
         expected_absent: bool = True,
     ) -> MemoryRecord:
         if type(memory) is not ApprovedMemory or type(expected_absent) is not bool:
             raise TypeError("memory create requires exact contract values")
 
         def create_in_tx(tx: UnitOfWorkProtocol) -> MemoryRecord:
             _ensure_active_subject(tx, memory.household_id, memory.subject_id)
+            _require_non_child_subject(tx, memory.household_id, memory.subject_id)
             if expected_absent:
                 existing = tx.exec_driver_sql(
                     "SELECT 1 FROM memory_records WHERE memory_id=?",
                     (str(memory.memory_id),),
                 ).fetchone()
                 if existing is not None:
                     raise ValueError("memory already exists")
             return _insert_memory_record(tx, memory, now_text=utc_storage(self._clock.now()))
 
         async with self._uow_factory() as uow:
@@ -382,21 +412,23 @@ class SqlMemoryRepository:
         if (
             type(memory_id) is not UUID
             or type(expected_version) is not int
             or expected_version < 1
             or type(memory) is not ApprovedMemory
             or memory.memory_id != memory_id
         ):
             raise TypeError("memory replace requires exact contract values")
 
         def replace_in_tx(tx: UnitOfWorkProtocol) -> MemoryRecord:
+            _require_non_child_memory_target(tx, memory_id)
             _ensure_active_subject(tx, memory.household_id, memory.subject_id)
+            _require_non_child_subject(tx, memory.household_id, memory.subject_id)
             return _replace_memory_record(
                 tx,
                 memory_id,
                 expected_version,
                 memory,
                 now_text=utc_storage(self._clock.now()),
             )
 
         async with self._uow_factory() as uow:
             record = await uow.run_sync(replace_in_tx)

## apps/core/src/tuntun_core/bootstrap/action_memory.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/apps/core/src/tuntun_core/bootstrap/action_memory.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/action_memory.py
index 6fb6ff2..c4b8aea 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/apps/core/src/tuntun_core/bootstrap/action_memory.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/action_memory.py
@@ -103,20 +103,21 @@ from tuntun_core.services.data_lifecycle.export import (
     ProfileExportService,
     ProfileExportTtbkVerifier,
     ProfileExportTtbkWriter,
 )
 from tuntun_core.services.identity.runtime import (
     PrivateCommitmentService,
     Task1IdentityKeyBundle,
     Task1IdentityMutationServices,
 )
 from tuntun_core.services.identity.subject_revocation import SubjectAuthorityRevocationCascade
+from tuntun_core.services.memory.child_authority import MemoryChildAuthorityCommitments
 from tuntun_core.services.policy.action_registry import ActionRegistry
 from tuntun_core.services.providers.output_validator import AssistantTurn
 from tuntun_core.services.providers.proposal_staging import (
     AssistantProposalMapperFactoryPort,
     AssistantProposalStager,
     CurrentTurnProposalMapperFactory,
     ProposalStagingPort,
     ProviderResponseReceiptVerifierPort,
 )
 from tuntun_core.services.providers.response_receipts import (
@@ -659,20 +660,22 @@ def build_sqlcipher_action_memory_runtime(
         claim_audits=ActionClaimAuditMapper(ids, pseudonyms, action_commitments),
         audit=cast(Any, action_audit),
         mutation_scope=cast(Any, AtomicMutationScope(async_uow_factory)),
     )
     memory_repository = SqlMemoryRepository(async_uow_factory, clock)
     memory_proposals = LocalMemoryProposalService(
         async_uow_factory,
         memory_repository,
         clock,
         decision_parameter_verifier=parameter_verifier,
+        child_memory_consents=identity_services.consents,
+        child_authority_commitments=MemoryChildAuthorityCommitments(action_parameter_commitments),
     )
     memory_queries = LocalMemoryQueryService(
         async_uow_factory,
         clock,
         child_memory_consents=identity_services.consents,
     )
     proposal_stager = AssistantProposalStager(
         uow_factory=async_uow_factory,
         provider_receipts=cast(
             ProviderResponseReceiptVerifierPort,

## tests/integration/data_lifecycle/test_export_delete.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/integration/data_lifecycle/test_export_delete.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/data_lifecycle/test_export_delete.py
index 19b8045..2265031 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/integration/data_lifecycle/test_export_delete.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/data_lifecycle/test_export_delete.py
@@ -1127,20 +1127,84 @@ async def _create_lifecycle_memory(
                 sensitivity=Sensitivity.PERSONAL,
                 approved_proposal_id=uuid4(),
                 source_receipt_ids=(uuid4(),),
                 valid_until=None,
             )
         )
     finally:
         await factory.aclose()
 
 
+def _insert_child_lifecycle_memory_fixture_sql(
+    database: _LifecycleDatabase,
+    *,
+    household_id: UUID,
+    subject_id: UUID,
+    audience: MemoryAudience,
+    content: PolicyContent | PreferenceContent | None = None,
+) -> MemoryRecord:
+    """Seed pre-boundary child data for export tests; not an approval path."""
+    memory = ApprovedMemory(
+        memory_id=uuid4(),
+        household_id=household_id,
+        subject_id=subject_id,
+        content=content
+        or PreferenceContent(
+            category="voice",
+            key="detail",
+            value="brief",
+            strength_micros=900_000,
+        ),
+        audience=audience,
+        sensitivity=Sensitivity.PERSONAL,
+        approved_proposal_id=uuid4(),
+        source_receipt_ids=(uuid4(),),
+        valid_until=None,
+    )
+    with database.engine.begin() as connection:
+        connection.exec_driver_sql(
+            "INSERT INTO memory_records "
+            "(memory_id,household_id,subject_id,version,kind,audience,sensitivity,content_json,"
+            "approved_proposal_id,source_receipt_ids_json,valid_until,created_at,updated_at,"
+            "deleted_at,deleted_by_subject_id,deleted_proposal_id) "
+            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(memory.memory_id),
+                str(memory.household_id),
+                str(memory.subject_id),
+                1,
+                memory.content.kind,
+                memory.audience.value,
+                memory.sensitivity.value,
+                memory.content.model_dump_json(),
+                str(memory.approved_proposal_id),
+                f'["{memory.source_receipt_ids[0]}"]',
+                None,
+                utc_storage(NOW),
+                utc_storage(NOW),
+                None,
+                None,
+                None,
+            ),
+        )
+    return MemoryRecord(
+        memory_id=memory.memory_id,
+        household_id=memory.household_id,
+        subject_id=memory.subject_id,
+        version=1,
+        content=memory.content,
+        audience=memory.audience,
+        sensitivity=memory.sensitivity,
+        valid_until=None,
+    )
+
+
 def _sql_memory_export_service(
     database: _LifecycleDatabase,
     *,
     clock: _Clock | _MutableClock,
     child_memory_consents: _SqlChildMemoryConsentVerifier | None = None,
 ) -> tuple[AsyncUnitOfWorkFactory, MemoryExportService, OneTimeActionResultStore]:
     factory = AsyncUnitOfWorkFactory(database.engine)
     action_results = OneTimeActionResultStore(clock=clock, token_factory=lambda: uuid4().hex)
     service = MemoryExportService(
         memories=SqlMemoryRepository(factory, clock),
@@ -3107,21 +3171,21 @@ async def test_sql_memory_export_requires_guardian_and_child_durable_consent(
             profile_class="adult",
         )
         _insert_lifecycle_subject(
             connection,
             household_id=household_id,
             subject_id=child_id,
             profile_class="k2",
             guardian_id=guardian_id,
             guardian_generation=7,
         )
-    child_memory = await _create_lifecycle_memory(
+    child_memory = _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
         subject_id=child_id,
         audience=MemoryAudience.GUARDIAN_CHILD,
     )
     consent_verifier = _DetachedChildMemoryConsentVerifier(lifecycle_database, household_id)
     factory, service, _store = _sql_memory_export_service(
         lifecycle_database,
         clock=_Clock(),
         child_memory_consents=consent_verifier,
@@ -4774,21 +4838,21 @@ async def test_sql_profile_export_final_body_revalidation_rechecks_child_consent
             "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
             (str(household_id), str(guardian_id), utc_storage(NOW)),
         )
         _insert_child_memory_consent(
             connection,
             household_id=household_id,
             child_id=child_id,
             guardian_id=guardian_id,
             guardian_generation=1,
         )
-    memory_record = await _create_lifecycle_memory(
+    memory_record = _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
         subject_id=child_id,
         audience=MemoryAudience.GUARDIAN_CHILD,
         content=PreferenceContent(
             category="routine",
             key="bedtime",
             value="CONSENT-REVOKED-AFTER-AUTHORIZATION-MUST-NOT-EXPORT",
             strength_micros=900_000,
         ),
@@ -4883,21 +4947,21 @@ async def test_profile_export_memory_body_authorization_uses_detached_child_cons
             guardian_generation=1,
             version=3,
         )
         _insert_child_memory_consent(
             connection,
             household_id=household_id,
             child_id=child_id,
             guardian_id=guardian_id,
             guardian_generation=1,
         )
-    memory_record = await _create_lifecycle_memory(
+    memory_record = _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
         subject_id=child_id,
         audience=MemoryAudience.GUARDIAN_CHILD,
         content=PreferenceContent(
             category="routine",
             key="bedtime",
             value="DETACHED-CONSENT-BODY",
             strength_micros=900_000,
         ),
@@ -5132,21 +5196,21 @@ async def test_sql_profile_export_child_memory_requires_current_guardian_consent
             profile_class="k2",
             guardian_id=guardian_id,
             guardian_generation=1,
             version=3,
         )
         connection.exec_driver_sql(
             "INSERT INTO current_owner_authority "
             "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
             (str(household_id), str(guardian_id), utc_storage(NOW)),
         )
-    memory_record = await _create_lifecycle_memory(
+    memory_record = _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
         subject_id=child_id,
         audience=MemoryAudience.GUARDIAN_CHILD,
         content=PreferenceContent(
             category="routine",
             key="bedtime",
             value="CHILD-GUARDIAN-BODY-SENTINEL",
             strength_micros=900_000,
         ),

## tests/integration/deploy/test_core_macos_lifecycle.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/integration/deploy/test_core_macos_lifecycle.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/deploy/test_core_macos_lifecycle.py
index fabd0ea..15fd094 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/integration/deploy/test_core_macos_lifecycle.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/deploy/test_core_macos_lifecycle.py
@@ -667,21 +667,21 @@ def test_storage_migration_graph_rejects_non_linear_edge(tmp_path: Path) -> None
 
     with pytest.raises(InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_linear_migration_graph(versions)
 
 
 def test_storage_migration_graph_accepts_packaged_current_authoritative_head() -> None:
     root = Path(__file__).resolve().parents[3]
 
     assert (
         storage_commands._verify_linear_migration_graph(root / "apps/core/migrations/versions")
-        == "0018_owner_backup_page_index"
+        == "0019_child_memory_proposal_auth"
     )
 
 
 def test_storage_migration_graph_derives_newer_linear_authoritative_heads(tmp_path: Path) -> None:
     versions = tmp_path / "versions"
     versions.mkdir()
     previous: str | None = None
     for number in range(1, 13):
         revision = f"{number:04d}_migration"
         (versions / f"{revision}.py").write_text(

## tests/integration/identity/test_production_container_wiring.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/integration/identity/test_production_container_wiring.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/identity/test_production_container_wiring.py
index b192549..e0c45db 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/integration/identity/test_production_container_wiring.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/identity/test_production_container_wiring.py
@@ -1194,20 +1194,28 @@ async def test_production_container_exposes_action_memory_runtime_and_facades(
         assert mapper_factory._root == keys.action_parameters.root_key
         assert mapper_factory._key_id == keys.action_parameters.key_id
         assert (
             production.action_memory.action_provider_registry.action_names()
             == PRODUCTION_ACTION_PROVIDER_NAMES
         )
         assert (
             production.action_memory.memory_queries._child_memory_consents
             is production.task1_identity.identity_services.consents
         )
+        assert (
+            production.action_memory.memory_proposals._child_memory_consents
+            is production.task1_identity.identity_services.consents
+        )
+        assert (
+            production.action_memory.memory_proposals._child_authority_commitments._commitments.key_id
+            == keys.action_parameters.key_id
+        )
         for action_name in LIFECYCLE_ACTION_NAMES:
             provider = production.action_memory.action_provider_registry.get(action_name).provider
             assert type(provider) is LifecycleExternalActionProvider
             assert not hasattr(provider._memory_exports, "_action_results")
             assert not hasattr(provider._profile_exports, "_action_results")
             assert startup_lifecycle._profile_deletions is provider.profile_deletions
         for action_name in BACKUP_ACTION_NAMES:
             provider = production.action_memory.action_provider_registry.get(action_name).provider
             assert type(provider) is BackupExternalActionProvider
         async with async_uow_factory() as uow:

## tests/integration/memory/test_sql_memory.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/integration/memory/test_sql_memory.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_sql_memory.py
index f2dc085..44d7098 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/integration/memory/test_sql_memory.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_sql_memory.py
@@ -490,20 +490,63 @@ def _approved_memory(
         subject_id=subject_id,
         content=_content(kind, int(kind == MemoryKind.PREFERENCE)),
         audience=audience,
         sensitivity=sensitivity,
         approved_proposal_id=uuid4(),
         source_receipt_ids=(SOURCE_RECEIPT_ID,),
         valid_until=valid_until,
     )
 
 
+def _insert_child_memory_record_fixture_sql(
+    database: _MemoryDatabase,
+    memory: ApprovedMemory,
+) -> MemoryRecord:
+    """Seed pre-boundary child data for read/export tests; not an approval path."""
+    with database.engine.begin() as connection:
+        connection.exec_driver_sql(
+            "INSERT INTO memory_records "
+            "(memory_id,household_id,subject_id,version,kind,audience,sensitivity,"
+            "content_json,approved_proposal_id,source_receipt_ids_json,valid_until,"
+            "created_at,updated_at,deleted_at,deleted_by_subject_id,deleted_proposal_id) "
+            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(memory.memory_id),
+                str(memory.household_id),
+                str(memory.subject_id),
+                1,
+                memory_local._memory_kind(memory.content).value,
+                memory.audience.value,
+                memory.sensitivity.value,
+                memory.content.model_dump_json(),
+                str(memory.approved_proposal_id),
+                memory_local._receipt_ids_json(memory.source_receipt_ids),
+                None if memory.valid_until is None else utc_storage(memory.valid_until),
+                utc_storage(NOW),
+                utc_storage(NOW),
+                None,
+                None,
+                None,
+            ),
+        )
+    return MemoryRecord(
+        memory_id=memory.memory_id,
+        household_id=memory.household_id,
+        subject_id=memory.subject_id,
+        version=1,
+        content=memory.content,
+        audience=memory.audience,
+        sensitivity=memory.sensitivity,
+        valid_until=memory.valid_until,
+    )
+
+
 def _query(*, subject_id: UUID = SUBJECT_ID, limit: int = 6) -> MemoryQuery:
     return MemoryQuery(
         household_id=HOUSEHOLD_ID,
         subject_id=subject_id,
         kinds=tuple(MemoryKind),
         maximum_sensitivity=Sensitivity.RESTRICTED,
         limit=limit,
     )
 
 
@@ -1457,27 +1500,27 @@ async def test_memory_query_service_returns_empty_without_current_child_audience
 ) -> None:
     _insert_subject(memory_database, OWNER_SUBJECT_ID, profile_class="owner")
     _insert_subject(
         memory_database,
         CHILD_SUBJECT_ID,
         profile_class="k2",
         guardian_id=OWNER_SUBJECT_ID,
         guardian_generation=1,
     )
     _insert_child_durable_memory_consent(memory_database, guardian_id=OWNER_SUBJECT_ID)
-    repository = _repository(memory_database)
-    household_record = await repository.create(
+    household_record = _insert_child_memory_record_fixture_sql(
+        memory_database,
         _approved_memory(
             MemoryKind.PROCEDURAL,
             subject_id=CHILD_SUBJECT_ID,
             audience=MemoryAudience.HOUSEHOLD_ALL,
-        )
+        ),
     )
     child_consents = _ChildMemoryConsentVerifier(memory_database)
     service = memory_local.LocalMemoryQueryService(
         _uow_factory(memory_database),
         _Clock(),
         child_memory_consents=child_consents,
     )
 
     assert (
         await service.query(
@@ -1497,27 +1540,27 @@ async def test_memory_query_service_returns_empty_without_current_child_audience
 async def test_memory_query_service_rechecks_child_audience_after_consent_verification(
     memory_database: _MemoryDatabase,
 ) -> None:
     _insert_subject(
         memory_database,
         CHILD_SUBJECT_ID,
         profile_class="k2",
         guardian_id=OTHER_SUBJECT_ID,
         guardian_generation=1,
     )
-    repository = _repository(memory_database)
-    await repository.create(
+    _insert_child_memory_record_fixture_sql(
+        memory_database,
         _approved_memory(
             MemoryKind.PROCEDURAL,
             subject_id=CHILD_SUBJECT_ID,
             audience=MemoryAudience.GUARDIAN_CHILD,
-        )
+        ),
     )
     _insert_child_durable_memory_consent(memory_database)
     service = memory_local.LocalMemoryQueryService(
         _uow_factory(memory_database),
         _Clock(),
         child_memory_consents=_ReassigningGuardianInUowChildMemoryConsentVerifier(memory_database),
     )
 
     assert (
         await service.query(
@@ -1532,27 +1575,27 @@ async def test_memory_query_service_rechecks_child_audience_after_consent_verifi
 async def test_memory_record_body_authorization_rechecks_authority_and_liveness(
     memory_database: _MemoryDatabase,
 ) -> None:
     _insert_subject(
         memory_database,
         CHILD_SUBJECT_ID,
         profile_class="k2",
         guardian_id=OTHER_SUBJECT_ID,
         guardian_generation=1,
     )
-    repository = _repository(memory_database)
-    child_record = await repository.create(
+    child_record = _insert_child_memory_record_fixture_sql(
+        memory_database,
         _approved_memory(
             MemoryKind.PROCEDURAL,
             subject_id=CHILD_SUBJECT_ID,
             audience=MemoryAudience.GUARDIAN_CHILD,
-        )
+        ),
     )
     _insert_child_durable_memory_consent(memory_database)
     context = MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID)
 
     assert (
         await memory_local.LocalMemoryQueryService(
             _uow_factory(memory_database),
             _Clock(),
             child_memory_consents=_ReassigningGuardianInUowChildMemoryConsentVerifier(
                 memory_database,
@@ -2269,26 +2312,27 @@ async def test_memory_query_service_enforces_audience_and_child_consent(
         guardian_id=OTHER_SUBJECT_ID,
         guardian_generation=1,
     )
     repository = _repository(memory_database)
     private = await repository.create(
         _approved_memory(MemoryKind.SEMANTIC, audience=MemoryAudience.SUBJECT_PRIVATE)
     )
     adult_shared = await repository.create(
         _approved_memory(MemoryKind.POLICY, audience=MemoryAudience.HOUSEHOLD_ADULTS)
     )
-    child_guardian = await repository.create(
+    child_guardian = _insert_child_memory_record_fixture_sql(
+        memory_database,
         _approved_memory(
             MemoryKind.PROCEDURAL,
             subject_id=CHILD_SUBJECT_ID,
             audience=MemoryAudience.GUARDIAN_CHILD,
-        )
+        ),
     )
     child_consents = _ChildMemoryConsentVerifier(memory_database)
     service = memory_local.LocalMemoryQueryService(
         _uow_factory(memory_database),
         _Clock(),
         child_memory_consents=child_consents,
     )
     read_context = MemoryReadContext
 
     self_records = await service.query(
@@ -2332,27 +2376,27 @@ async def test_memory_query_service_enforces_audience_and_child_consent(
 async def test_memory_query_service_denies_consent_revoked_between_check_and_body_read(
     memory_database: _MemoryDatabase,
 ) -> None:
     _insert_subject(
         memory_database,
         CHILD_SUBJECT_ID,
         profile_class="k2",
         guardian_id=OTHER_SUBJECT_ID,
         guardian_generation=1,
     )
-    repository = _repository(memory_database)
-    await repository.create(
+    _insert_child_memory_record_fixture_sql(
+        memory_database,
         _approved_memory(
             MemoryKind.PROCEDURAL,
             subject_id=CHILD_SUBJECT_ID,
             audience=MemoryAudience.GUARDIAN_CHILD,
-        )
+        ),
     )
     _insert_child_durable_memory_consent(memory_database)
     child_consents = _RevokingAfterVerificationChildMemoryConsentVerifier(memory_database)
     service = memory_local.LocalMemoryQueryService(
         _uow_factory(memory_database),
         _Clock(),
         child_memory_consents=child_consents,
     )
 
     with pytest.raises(PermissionError, match="child durable memory consent required"):
@@ -2440,27 +2484,27 @@ async def test_memory_query_service_filters_disallowed_sensitivity_before_body_r
 async def test_memory_query_service_denies_tampered_child_consent_before_body_read(
     memory_database: _MemoryDatabase,
 ) -> None:
     _insert_subject(
         memory_database,
         CHILD_SUBJECT_ID,
         profile_class="k2",
         guardian_id=OTHER_SUBJECT_ID,
         guardian_generation=1,
     )
-    repository = _repository(memory_database)
-    stored = await repository.create(
+    stored = _insert_child_memory_record_fixture_sql(
+        memory_database,
         _approved_memory(
             MemoryKind.PROCEDURAL,
             subject_id=CHILD_SUBJECT_ID,
             audience=MemoryAudience.GUARDIAN_CHILD,
-        )
+        ),
     )
     _insert_child_durable_memory_consent(memory_database, tamper_hmac=True)
     with memory_database.engine.begin() as connection:
         connection.exec_driver_sql(
             "UPDATE memory_records SET content_json=? WHERE memory_id=?",
             (
                 '{"kind":"procedural","name":"broken","steps":[]}',
                 str(stored.memory_id),
             ),
         )

## tests/integration/memory/test_child_memory_proposal_authority.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/integration/memory/test_child_memory_proposal_authority.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_child_memory_proposal_authority.py
index e69de29..ce40e8c 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/integration/memory/test_child_memory_proposal_authority.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_child_memory_proposal_authority.py
@@ -0,0 +1,1209 @@
+from __future__ import annotations
+
+from collections.abc import AsyncIterator, Mapping
+from dataclasses import dataclass
+from datetime import UTC, datetime, timedelta
+from pathlib import Path
+from typing import Any, Protocol, cast
+from uuid import UUID, uuid4
+
+import pytest
+import pytest_asyncio
+from alembic import command
+from alembic.config import Config
+from pydantic import BaseModel, ValidationError
+from sqlalchemy import Engine, event
+from tuntun_contracts.actions import ActionBinding
+from tuntun_contracts.base import Commitment, Sensitivity, canonical_bytes, canonical_mapping_bytes
+from tuntun_contracts.commitments import commit_private
+from tuntun_contracts.memory import (
+    ApprovedMemory,
+    DecideMemoryProposal,
+    MemoryAudience,
+    MemoryProposal,
+    MemoryProposalDraft,
+    PreferenceContent,
+    ProposalContext,
+    WorkingContent,
+)
+from tuntun_contracts.policy import AssuranceLevel, AuthContext
+from tuntun_contracts.provider import RouteAuthorization
+from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
+from tuntun_core.adapters.sqlcipher.local_memory import _child_proposal_authority
+from tuntun_core.adapters.sqlcipher.memory_repository import SqlMemoryRepository
+from tuntun_core.bootstrap.action_memory import (
+    ActionMemoryRuntime,
+    build_sqlcipher_action_memory_runtime,
+)
+from tuntun_core.bootstrap.container import (
+    build_task1_identity_container,
+    build_task1_sqlcipher_uow_factory,
+)
+from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt, GrantConsent
+from tuntun_core.services.budget.evidence import BudgetEvidenceService
+from tuntun_core.services.identity.consent import ConsentService, _subject_consent_receipt_fields
+from tuntun_core.services.identity.runtime import HmacReceiptSigner
+from tuntun_core.services.memory.child_authority import AuthenticatedChildMemoryProposalAuthority
+from tuntun_core.services.providers.output_pipeline import OutputContext, ValidatedAssistantOutput
+from tuntun_core.services.providers.output_validator import AssistantTurn
+from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt
+from tuntun_core.services.storage_time import utc_storage
+from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
+
+from tests.identity_support import task1_test_identity_keys
+
+_DATABASE_KEY = bytes(range(32))
+_NOW = datetime(2026, 9, 20, 5, 0, tzinfo=UTC)
+
+
+class _Clock:
+    current: datetime = _NOW
+
+    def now(self) -> datetime:
+        return self.current
+
+    def monotonic(self) -> float:
+        return _NOW.timestamp()
+
+
+class _Row(Protocol):
+    @property
+    def _mapping(self) -> Mapping[str, object]: ...
+
+
+@dataclass(frozen=True, slots=True)
+class _Harness:
+    engine: Engine
+    factory: Any
+    runtime: ActionMemoryRuntime
+    household_id: UUID
+    guardian_id: UUID
+    child_id: UUID
+    current_consent_id: UUID
+    session_id: UUID
+    turn_id: UUID
+    clock: _Clock
+    consents: ConsentService
+
+
+def _migration_config(path: Path) -> Config:
+    config = Config("apps/core/alembic.ini")
+    config.attributes["sqlcipher_path"] = path
+    config.attributes["sqlcipher_key"] = _DATABASE_KEY
+    return config
+
+
+@pytest_asyncio.fixture(params=("k2", "n1"))
+async def child_runtime(tmp_path: Path, request: pytest.FixtureRequest) -> AsyncIterator[_Harness]:
+    private = tmp_path / "private"
+    private.mkdir(mode=0o700)
+    path = private / "child-authority.db"
+    command.upgrade(_migration_config(path), "head")
+    engine = create_sqlcipher_engine(path, _DATABASE_KEY)
+    keys = task1_test_identity_keys()
+    clock = _Clock()
+    household_id, guardian_id, child_id = uuid4(), uuid4(), uuid4()
+    current_consent_id, session_id, turn_id = uuid4(), uuid4(), uuid4()
+    expires_at = _NOW + timedelta(days=365)
+    signer = HmacReceiptSigner(keys.receipt.root_key, key_id=keys.receipt.key_id)
+    commitment_key_id, receipt_hmac = signer.sign_fields(
+        "subject_consent_receipt",
+        _subject_consent_receipt_fields(
+            household_id=household_id,
+            subject_id=child_id,
+            purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
+            actor_id=guardian_id,
+            guardian_id=guardian_id,
+            guardian_generation=1,
+            granted=True,
+            policy_version="phase1-v1",
+            disclosure_version="phase1-disclosure-v1",
+            created_at=_NOW,
+            expires_at=expires_at,
+        ),
+    )
+    with engine.begin() as connection:
+        connection.exec_driver_sql(
+            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
+            "VALUES(?,?,?,?)",
+            (str(household_id), b"household", "Asia/Singapore", utc_storage(_NOW)),
+        )
+        for subject_id, profile_class, parent_id, parent_generation in (
+            (guardian_id, "adult", None, 0),
+            (child_id, cast(str, request.param), guardian_id, 1),
+        ):
+            connection.exec_driver_sql(
+                "INSERT INTO subjects "
+                "(id,household_id,guardian_id,guardian_generation,profile_class,"
+                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
+                "active,authority_generation,version,next_reenrollment_reminder_at,"
+                "created_at,updated_at,revoked_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+                (
+                    str(subject_id),
+                    str(household_id),
+                    None if parent_id is None else str(parent_id),
+                    parent_generation,
+                    profile_class,
+                    b"p" * 28,
+                    None,
+                    b"[]",
+                    1,
+                    1,
+                    1,
+                    None,
+                    utc_storage(_NOW),
+                    utc_storage(_NOW),
+                    None,
+                ),
+            )
+        connection.exec_driver_sql(
+            "INSERT INTO consent_receipts "
+            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
+            "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
+            "created_at,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(current_consent_id),
+                str(household_id),
+                str(child_id),
+                str(guardian_id),
+                str(guardian_id),
+                1,
+                ConsentPurpose.CHILD_DURABLE_MEMORY.value,
+                1,
+                "phase1-v1",
+                "phase1-disclosure-v1",
+                commitment_key_id,
+                receipt_hmac,
+                utc_storage(_NOW),
+                utc_storage(expires_at),
+            ),
+        )
+        connection.exec_driver_sql(
+            "UPDATE subjects SET current_consent_receipt_ids=? WHERE id=?",
+            (f'["{current_consent_id}"]'.encode("ascii"), str(child_id)),
+        )
+    factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
+    identity = build_task1_identity_container(
+        factory,
+        clock,
+        keys,
+        action_authorities_installed=True,
+    )
+    runtime = build_sqlcipher_action_memory_runtime(
+        factory,
+        clock,
+        keys,
+        identity_services=identity.identity_services,
+        budget_evidence=BudgetEvidenceService(bytes(range(32)), "budget-evidence-v1", clock),
+    )
+    try:
+        yield _Harness(
+            engine,
+            factory,
+            runtime,
+            household_id,
+            guardian_id,
+            child_id,
+            current_consent_id,
+            session_id,
+            turn_id,
+            clock,
+            identity.identity_services.consents,
+        )
+    finally:
+        await factory.aclose()
+        engine.dispose()
+
+
+async def _actual_provider_output(
+    harness: _Harness,
+) -> tuple[ValidatedAssistantOutput, OutputContext]:
+    keys = task1_test_identity_keys()
+    route = RouteAuthorization(
+        authorization_id=uuid4(),
+        request_id=uuid4(),
+        attempt_id=uuid4(),
+        purpose="cloud_reasoning",
+        household_id=harness.household_id,
+        subject_id=harness.child_id,
+        session_id=harness.session_id,
+        turn_id=harness.turn_id,
+        provider="openai",
+        model="gpt-5.6-sol",
+        request_commitment=commit_private(
+            keys.action_parameters.root_key,
+            keys.action_parameters.key_id,
+            "test.request",
+            b"request",
+        ),
+        max_input_bytes=32_000,
+        max_input_units=8_000,
+        privacy_receipt_id=uuid4(),
+        consent_receipt_ids=(harness.current_consent_id,),
+        budget_reservation_id=uuid4(),
+        maximum_sensitivity=Sensitivity.PERSONAL,
+        expires_at=_NOW + timedelta(minutes=5),
+    )
+    turn = AssistantTurn.model_validate(
+        {
+            "answer_text": "Okay",
+            "answer_language": "en",
+            "memory_proposals": (
+                {
+                    "kind": "remember_preference",
+                    "subject_ref": "subject:current",
+                    "category": "voice",
+                    "key": "detail",
+                    "value": "brief",
+                    "confidence_micros": 900_000,
+                    "reason": "asked",
+                },
+            ),
+            "action_proposals": (),
+            "uncertainty_micros": 100_000,
+        }
+    )
+    response_commitment = commit_private(
+        keys.receipt.root_key,
+        keys.receipt.key_id,
+        "provider.response.assistant-turn.v1",
+        canonical_bytes(turn),
+    )
+    receipt = harness.runtime.provider_response_receipts._build_receipt(  # type: ignore[attr-defined]
+        route,
+        response_commitment,
+        _NOW,
+    )
+    # Provider-call persistence is outside this test's memory boundary. Seed a real,
+    # production-signed receipt while deliberately omitting the unrelated call graph.
+    raw = harness.engine.raw_connection()
+    try:
+        raw.execute("PRAGMA foreign_keys=OFF")
+        raw.execute(
+            "INSERT INTO provider_response_receipts "
+            "(id,request_id,attempt_id,authorization_id,household_id,subject_id,session_id,"
+            "turn_id,provider,model,output_schema_version,response_hmac_key_id,"
+            "response_hmac_b64,receipt_hmac_key_id,receipt_hmac_b64,produced_at) "
+            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(receipt.receipt_id),
+                str(receipt.request_id),
+                str(receipt.attempt_id),
+                str(receipt.authorization_id),
+                str(receipt.household_id),
+                str(receipt.subject_id),
+                str(receipt.session_id),
+                str(receipt.turn_id),
+                receipt.provider,
+                receipt.model,
+                receipt.output_schema_version,
+                receipt.response_commitment.key_id,
+                receipt.response_commitment.value_b64,
+                receipt.receipt_hmac_key_id,
+                receipt.receipt_hmac_b64,
+                utc_storage(receipt.produced_at),
+            ),
+        )
+        raw.commit()
+    finally:
+        raw.close()
+    return (
+        ValidatedAssistantOutput(
+            turn=turn,
+            route=route,
+            response_receipt=VerifiedProviderResponseReceipt(receipt),
+        ),
+        OutputContext(
+            household_id=harness.household_id,
+            subject_id=harness.child_id,
+            session_id=harness.session_id,
+            turn_id=harness.turn_id,
+        ),
+    )
+
+
+async def _actual_mapped_draft(
+    harness: _Harness,
+    output: ValidatedAssistantOutput,
+    context: OutputContext,
+) -> tuple[MemoryProposalDraft, ProposalContext]:
+    async with harness.factory() as uow:
+        verified = await harness.runtime.provider_response_receipts.require_exact_turn_in_uow(
+            uow,
+            output.response_receipt.receipt_id,
+            output.route,
+            output.turn,
+        )
+        mapper = await harness.runtime.proposal_stager._mapper_factory.create(  # type: ignore[attr-defined]
+            uow,
+            verified,
+            output,
+            context,
+        )
+        draft = mapper.map_memory(
+            output.turn.memory_proposals[0],
+            context.household_id,
+            context.subject_id,
+            context.session_id,
+            context.turn_id,
+            index=0,
+        )
+        await uow.rollback()
+    return draft, ProposalContext(
+        household_id=context.household_id,
+        subject_id=context.subject_id,
+        actor_subject_id=context.subject_id,
+        session_id=context.session_id,
+        turn_id=context.turn_id,
+    )
+
+
+def _read_proposal_authority_rows(tx: UnitOfWorkProtocol) -> tuple[dict[str, object], ...]:
+    return tuple(
+        dict(cast(_Row, row)._mapping)
+        for row in tx.exec_driver_sql(
+            "SELECT proposal_id,subject_id,child_consent_receipt_id,guardian_id,"
+            "guardian_generation,subject_authority_generation "
+            "FROM memory_proposal_child_authorities"
+        ).fetchall()
+    )
+
+
+def _frozen_rows(harness: _Harness) -> tuple[tuple[tuple[object, ...], ...], ...]:
+    with harness.engine.connect() as connection:
+        return tuple(
+            tuple(tuple(row) for row in connection.exec_driver_sql(f"SELECT * FROM {table}"))
+            for table in ("memory_proposals", "memory_proposal_child_authorities", "memory_records")
+        )
+
+
+def _alter_draft(draft: MemoryProposalDraft, **changes: object) -> MemoryProposalDraft:
+    return MemoryProposalDraft.model_validate(
+        {**draft.model_dump(mode="python"), **changes}, strict=True
+    )
+
+
+async def _replace_consent_through_real_service(
+    harness: _Harness, guardian_id: UUID, guardian_generation: int
+) -> ConsentReceipt:
+    keys = task1_test_identity_keys()
+    parameters = {
+        "disclosure_version": "phase1-disclosure-v1",
+        "expected_latest_receipt_id": str(harness.current_consent_id),
+        "guardian_generation": guardian_generation,
+        "policy_version": "phase1-v1",
+        "purpose": ConsentPurpose.CHILD_DURABLE_MEMORY.value,
+        "subject_id": str(harness.child_id),
+    }
+    binding = ActionBinding(
+        household_id=harness.household_id,
+        proposal_id=uuid4(),
+        turn_id=harness.turn_id,
+        idempotency_key=uuid4(),
+        action_name="consent.grant",
+        resource_type="consent",
+        resource_id=harness.child_id,
+        parameter_commitment=commit_private(
+            keys.action_parameters.root_key,
+            keys.action_parameters.key_id,
+            "action.parameters",
+            canonical_mapping_bytes(parameters),
+        ),
+        policy_version="phase1-v1",
+        session_id=harness.session_id,
+        subject_id=guardian_id,
+    )
+    command = GrantConsent(
+        subject_id=harness.child_id,
+        actor_id=guardian_id,
+        purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
+        expected_latest_receipt_id=harness.current_consent_id,
+        guardian_generation=guardian_generation,
+        action_binding=binding,
+    )
+    # Credential-boundary fixture only. Consent binding verification, HMAC signing,
+    # persistence and currentness are real; this is not child-memory approval.
+    auth = AuthContext(
+        grant_id=uuid4(),
+        subject_id=guardian_id,
+        binding=binding,
+        assurance=AssuranceLevel.PASSKEY_VERIFIED,
+        assurance_source="passkey",
+        consumed_at=harness.clock.now(),
+    )
+    receipt = await harness.consents.grant(command, auth)
+    assert type(receipt) is ConsentReceipt
+    assert receipt.id != harness.current_consent_id
+    assert (
+        await harness.consents.require_current(
+            harness.child_id, ConsentPurpose.CHILD_DURABLE_MEMORY, harness.clock.now()
+        )
+        == receipt
+    )
+    return receipt
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("authority_change", ("receipt", "guardian_generation", "guardian_id"))
+async def test_retry_with_real_replacement_consent_reaches_frozen_authority_comparison(
+    child_runtime: _Harness,
+    authority_change: str,
+) -> None:
+    output, output_context = await _actual_provider_output(child_runtime)
+    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    await child_runtime.runtime.proposal_stager.stage(output, output_context)
+    before = _frozen_rows(child_runtime)
+    child_runtime.clock.current += timedelta(minutes=1)
+    guardian_id = child_runtime.guardian_id
+    guardian_generation = 1 if authority_change == "receipt" else 2
+    with child_runtime.engine.begin() as connection:
+        if authority_change == "guardian_id":
+            guardian_id = uuid4()
+            connection.exec_driver_sql(
+                "INSERT INTO subjects SELECT ?,household_id,guardian_id,guardian_generation,"
+                "profile_class,encrypted_display_label,encrypted_persona_traits,"
+                "current_consent_receipt_ids,active,authority_generation,version,"
+                "next_reenrollment_reminder_at,created_at,updated_at,revoked_at "
+                "FROM subjects WHERE id=?",
+                (str(guardian_id), str(child_runtime.guardian_id)),
+            )
+        if authority_change != "receipt":
+            connection.exec_driver_sql(
+                "UPDATE subjects SET guardian_id=?,guardian_generation=? WHERE id=?",
+                (str(guardian_id), guardian_generation, str(child_runtime.child_id)),
+            )
+    receipt = await _replace_consent_through_real_service(
+        child_runtime, guardian_id, guardian_generation
+    )
+    assert receipt.guardian_id == guardian_id
+    assert receipt.guardian_generation == guardian_generation
+    assert _frozen_rows(child_runtime) == before
+
+    with pytest.raises(PermissionError, match="^child memory proposal authority changed$"):
+        await child_runtime.runtime.memory_proposals.stage(draft, context)
+
+    assert _frozen_rows(child_runtime) == before
+
+
+@pytest.mark.asyncio
+async def test_retry_allows_current_child_class_transition_preserving_original_envelope(
+    child_runtime: _Harness,
+) -> None:
+    output, output_context = await _actual_provider_output(child_runtime)
+    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    await child_runtime.runtime.proposal_stager.stage(output, output_context)
+    before = _frozen_rows(child_runtime)
+    with child_runtime.engine.begin() as connection:
+        connection.exec_driver_sql(
+            "UPDATE subjects SET profile_class=CASE profile_class "
+            "WHEN 'k2' THEN 'n1' ELSE 'k2' END WHERE id=?",
+            (str(child_runtime.child_id),),
+        )
+    current = await child_runtime.consents.require_current(
+        child_runtime.child_id, ConsentPurpose.CHILD_DURABLE_MEMORY, child_runtime.clock.now()
+    )
+    assert current.id == child_runtime.current_consent_id
+
+    try:
+        result = await child_runtime.runtime.memory_proposals.stage(draft, context)
+        assert result.status == "pending"
+    finally:
+        assert _frozen_rows(child_runtime) == before
+
+
+@pytest.mark.asyncio
+async def test_captured_child_retry_cannot_bypass_authority_after_current_adult_transition(
+    child_runtime: _Harness,
+) -> None:
+    output, output_context = await _actual_provider_output(child_runtime)
+    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    await child_runtime.runtime.proposal_stager.stage(output, output_context)
+    before = _frozen_rows(child_runtime)
+    with child_runtime.engine.begin() as connection:
+        connection.exec_driver_sql(
+            "UPDATE subjects SET profile_class='adult',guardian_id=NULL,guardian_generation=0 "
+            "WHERE id=?",
+            (str(child_runtime.child_id),),
+        )
+
+    with pytest.raises(PermissionError, match="^child memory proposal authority changed$"):
+        await child_runtime.runtime.memory_proposals.stage(draft, context)
+
+    assert _frozen_rows(child_runtime) == before
+
+
+@pytest.mark.asyncio
+async def test_ordinary_adult_retry_preserves_rows_without_child_authority(
+    child_runtime: _Harness,
+) -> None:
+    output, output_context = await _actual_provider_output(child_runtime)
+    mapped, child_context = await _actual_mapped_draft(child_runtime, output, output_context)
+    draft = _alter_draft(
+        mapped, subject_id=child_runtime.guardian_id, audience=MemoryAudience.SUBJECT_PRIVATE
+    )
+    context = ProposalContext.model_validate(
+        {
+            **child_context.model_dump(mode="python"),
+            "subject_id": child_runtime.guardian_id,
+            "actor_subject_id": child_runtime.guardian_id,
+        },
+        strict=True,
+    )
+    first = await child_runtime.runtime.memory_proposals.stage(draft, context)
+    before = _frozen_rows(child_runtime)
+    assert before[1] == ()
+    child_runtime.clock.current += timedelta(minutes=1)
+    retry = await child_runtime.runtime.memory_proposals.stage(draft, context)
+    assert retry == first
+    assert _frozen_rows(child_runtime) == before
+
+
+@pytest.mark.asyncio
+async def test_actual_assistant_stager_captures_exact_child_authority_without_memory_write(
+    child_runtime: _Harness,
+) -> None:
+    output, context = await _actual_provider_output(child_runtime)
+
+    result = await child_runtime.runtime.proposal_stager.stage(output, context)
+
+    (proposal_id,) = result.memory_proposal_ids
+    async with child_runtime.factory() as uow:
+        rows = await uow.run_sync(_read_proposal_authority_rows)
+        memory_count = await uow.run_sync(
+            lambda tx: int(tx.exec_driver_sql("SELECT count(*) FROM memory_records").scalar_one())
+        )
+        grant_count = await uow.run_sync(
+            lambda tx: int(
+                tx.exec_driver_sql("SELECT count(*) FROM authentication_grants").scalar_one()
+            )
+        )
+        await uow.rollback()
+    assert len(rows) == 1
+    assert rows[0]["proposal_id"] == str(proposal_id)
+    assert rows[0]["subject_id"] == str(child_runtime.child_id)
+    assert rows[0]["child_consent_receipt_id"] == str(child_runtime.current_consent_id)
+    assert rows[0]["guardian_id"] == str(child_runtime.guardian_id)
+    assert rows[0]["guardian_generation"] == 1
+    assert rows[0]["subject_authority_generation"] == 1
+    assert memory_count == 0
+    assert grant_count == 0
+
+
+@pytest.mark.asyncio
+async def test_unchanged_retry_preserves_every_stored_field_after_capture_clock_advances(
+    child_runtime: _Harness,
+) -> None:
+    output, output_context = await _actual_provider_output(child_runtime)
+    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    await child_runtime.runtime.proposal_stager.stage(output, output_context)
+    before = _frozen_rows(child_runtime)
+    child_runtime.clock.current += timedelta(minutes=1)
+    assert child_runtime.clock.now() < draft.expires_at
+    current = await child_runtime.consents.require_current(
+        child_runtime.child_id, ConsentPurpose.CHILD_DURABLE_MEMORY, child_runtime.clock.now()
+    )
+    assert current.id == child_runtime.current_consent_id
+
+    result = await child_runtime.runtime.memory_proposals.stage(draft, context)
+
+    assert result.status == "pending"
+    assert result.draft == draft
+    assert _frozen_rows(child_runtime) == before
+
+
+@pytest.mark.asyncio
+async def test_isolated_child_generation_retry_reaches_frozen_authority_comparison(
+    child_runtime: _Harness,
+) -> None:
+    output, output_context = await _actual_provider_output(child_runtime)
+    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    await child_runtime.runtime.proposal_stager.stage(output, output_context)
+    before = _frozen_rows(child_runtime)
+    with child_runtime.engine.begin() as connection:
+        connection.exec_driver_sql(
+            "UPDATE subjects SET authority_generation=2 WHERE id=?",
+            (str(child_runtime.child_id),),
+        )
+    current = await child_runtime.consents.require_current(
+        child_runtime.child_id, ConsentPurpose.CHILD_DURABLE_MEMORY, child_runtime.clock.now()
+    )
+    assert current.id == child_runtime.current_consent_id
+    assert current.guardian_generation == 1
+    with pytest.raises(PermissionError, match="^child memory proposal authority changed$"):
+        await child_runtime.runtime.memory_proposals.stage(draft, context)
+    assert _frozen_rows(child_runtime) == before
+
+
+@pytest.mark.asyncio
+async def test_production_envelope_serialization_and_stage_result_are_detached_immutable_data(
+    child_runtime: _Harness,
+) -> None:
+    output, output_context = await _actual_provider_output(child_runtime)
+    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    await child_runtime.runtime.proposal_stager.stage(output, output_context)
+
+    def read_production_envelope_json(tx: UnitOfWorkProtocol) -> str:
+        envelope = _child_proposal_authority(tx, draft.proposal_id, 1)
+        assert type(envelope) is AuthenticatedChildMemoryProposalAuthority
+        commitments = child_runtime.runtime.memory_proposals._child_authority_commitments
+        assert commitments is not None
+        commitments.require_proposal(draft, context, envelope)
+        # Internal BaseModels stay inside the worker. Only immutable serialized
+        # data crosses this boundary; the actual parser and HMAC verifier are used.
+        return envelope.model_dump_json()
+
+    async with child_runtime.factory() as uow:
+        serialized = await uow.run_sync(read_production_envelope_json)
+        staged = await child_runtime.runtime.memory_proposals.stage_in_uow(uow, draft, context)
+        await uow.rollback()
+    assert type(serialized) is str
+    envelope = AuthenticatedChildMemoryProposalAuthority.model_validate_json(
+        serialized, strict=True
+    )
+    assert type(envelope) is AuthenticatedChildMemoryProposalAuthority
+    assert type(staged) is MemoryProposal
+    assert type(staged.draft) is MemoryProposalDraft
+    assert staged.draft == draft
+
+    def require_data_only(value: object) -> None:
+        if isinstance(value, BaseModel):
+            assert type(value) in {AuthenticatedChildMemoryProposalAuthority, Commitment}
+            assert value.model_config["frozen"] is True
+            for field in type(value).model_fields:
+                require_data_only(getattr(value, field))
+        else:
+            assert type(value) in {UUID, datetime, int, str, type(None)}
+
+    require_data_only(envelope)
+    original = envelope.model_dump_json()
+    with pytest.raises(ValidationError, match="frozen_instance"):
+        envelope.guardian_generation = 2
+    with pytest.raises(ValidationError, match="frozen_instance"):
+        envelope.commitment.key_id = "changed"
+    assert envelope.model_dump_json() == original
+    assert envelope.child_consent_receipt_id == child_runtime.current_consent_id
+    with pytest.raises(ValidationError, match="frozen_instance"):
+        staged.status = "approved"
+    with pytest.raises(ValidationError, match="frozen_instance"):
+        staged.draft.reason = "changed"
+
+
+def _approved_memory(
+    harness: _Harness,
+    *,
+    memory_id: UUID | None = None,
+    subject_id: UUID | None = None,
+) -> ApprovedMemory:
+    return ApprovedMemory(
+        memory_id=memory_id or uuid4(),
+        household_id=harness.household_id,
+        subject_id=subject_id or harness.child_id,
+        content=PreferenceContent(
+            kind="preference",
+            category="voice",
+            key="detail",
+            value="brief",
+            strength_micros=900_000,
+        ),
+        audience=(
+            MemoryAudience.GUARDIAN_CHILD
+            if subject_id in {None, harness.child_id}
+            else MemoryAudience.SUBJECT_PRIVATE
+        ),
+        sensitivity=Sensitivity.PERSONAL,
+        approved_proposal_id=uuid4(),
+        source_receipt_ids=(uuid4(),),
+        valid_until=None,
+    )
+
+
+def _insert_legacy_child_memory_fixture_sql(
+    harness: _Harness,
+    memory: ApprovedMemory,
+) -> None:
+    with harness.engine.begin() as connection:
+        connection.exec_driver_sql(
+            "INSERT INTO memory_records "
+            "(memory_id,household_id,subject_id,version,kind,audience,sensitivity,content_json,"
+            "approved_proposal_id,source_receipt_ids_json,valid_until,created_at,updated_at,"
+            "deleted_at,deleted_by_subject_id,deleted_proposal_id) "
+            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(memory.memory_id),
+                str(memory.household_id),
+                str(memory.subject_id),
+                1,
+                "preference",
+                memory.audience.value,
+                memory.sensitivity.value,
+                memory.content.model_dump_json(),
+                str(memory.approved_proposal_id),
+                f'["{memory.source_receipt_ids[0]}"]',
+                None,
+                utc_storage(_NOW),
+                utc_storage(_NOW),
+                None,
+                None,
+                None,
+            ),
+        )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "target_state", ("matching", "missing", "deleted", "wrong_child", "wrong_household", "stale")
+)
+async def test_child_replacement_stage_checks_exact_target_metadata_before_body_or_writes(
+    child_runtime: _Harness,
+    target_state: str,
+) -> None:
+    output, output_context = await _actual_provider_output(child_runtime)
+    mapped, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    target = _approved_memory(child_runtime)
+    # Historical raw SQL fixture only: no successful child approval is claimed.
+    if target_state != "missing":
+        _insert_legacy_child_memory_fixture_sql(child_runtime, target)
+        with child_runtime.engine.begin() as connection:
+            if target_state == "deleted":
+                connection.exec_driver_sql(
+                    "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
+                    "deleted_proposal_id=? WHERE memory_id=?",
+                    (
+                        utc_storage(_NOW),
+                        str(child_runtime.guardian_id),
+                        str(uuid4()),
+                        str(target.memory_id),
+                    ),
+                )
+            elif target_state == "wrong_child":
+                other_child_id = uuid4()
+                connection.exec_driver_sql(
+                    "INSERT INTO subjects SELECT ?,household_id,guardian_id,guardian_generation,"
+                    "profile_class,encrypted_display_label,encrypted_persona_traits,"
+                    "current_consent_receipt_ids,active,authority_generation,version,"
+                    "next_reenrollment_reminder_at,created_at,updated_at,revoked_at "
+                    "FROM subjects WHERE id=?",
+                    (str(other_child_id), str(child_runtime.child_id)),
+                )
+                connection.exec_driver_sql(
+                    "UPDATE memory_records SET subject_id=? WHERE memory_id=?",
+                    (str(other_child_id), str(target.memory_id)),
+                )
+            elif target_state == "wrong_household":
+                other_household_id = uuid4()
+                connection.exec_driver_sql(
+                    "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
+                    "VALUES(?,?,?,?)",
+                    (str(other_household_id), b"elsewhere", "Asia/Singapore", utc_storage(_NOW)),
+                )
+                connection.exec_driver_sql(
+                    "UPDATE memory_records SET household_id=? WHERE memory_id=?",
+                    (str(other_household_id), str(target.memory_id)),
+                )
+            elif target_state == "stale":
+                connection.exec_driver_sql(
+                    "UPDATE memory_records SET version=2 WHERE memory_id=?",
+                    (str(target.memory_id),),
+                )
+    draft = _alter_draft(
+        mapped, operation="replace", target_memory_id=target.memory_id, expected_version=1
+    )
+    before = _frozen_rows(child_runtime)
+    target_reads: list[str] = []
+
+    def require_metadata_query(
+        _connection: object,
+        _cursor: object,
+        statement: str,
+        _parameters: object,
+        _execution_context: object,
+        _executemany: bool,
+    ) -> None:
+        if "FROM memory_records" in statement:
+            target_reads.append(statement)
+            assert statement == (
+                "SELECT household_id,subject_id,version FROM memory_records "
+                "WHERE memory_id=? AND deleted_at IS NULL"
+            ), "replacement staging must not access the legacy memory body"
+
+    event.listen(child_runtime.engine, "before_cursor_execute", require_metadata_query)
+    try:
+        if target_state == "matching":
+            staged = await child_runtime.runtime.memory_proposals.stage(draft, context)
+            assert staged.status == "pending"
+        else:
+            with pytest.raises(PermissionError, match="^child memory replacement target invalid$"):
+                await child_runtime.runtime.memory_proposals.stage(draft, context)
+    finally:
+        event.remove(child_runtime.engine, "before_cursor_execute", require_metadata_query)
+    assert len(target_reads) == 1
+    after = _frozen_rows(child_runtime)
+    if target_state == "matching":
+        assert len(after[0]) == len(after[1]) == 1
+        assert after[2] == before[2]
+        with child_runtime.engine.connect() as connection:
+            authority_target = connection.exec_driver_sql(
+                "SELECT target_memory_id,target_memory_version "
+                "FROM memory_proposal_child_authorities"
+            ).one()
+            assert tuple(authority_target) == (str(target.memory_id), 1)
+    else:
+        assert after == before
+
+
+def _auth(harness: _Harness, action_name: str, resource_id: UUID) -> AuthContext:
+    commitment = Commitment(
+        algorithm="HMAC-SHA-256",
+        key_id="child-negative-test-v1",
+        value_b64="A" * 43 + "=",
+    )
+    proposal_id = uuid4()
+    return AuthContext(
+        grant_id=uuid4(),
+        subject_id=harness.child_id,
+        binding=ActionBinding(
+            household_id=harness.household_id,
+            proposal_id=proposal_id,
+            turn_id=harness.turn_id,
+            idempotency_key=uuid4(),
+            action_name=action_name,
+            resource_type="memory",
+            resource_id=resource_id,
+            parameter_commitment=commitment,
+            policy_version="phase1-v1",
+            session_id=harness.session_id,
+            subject_id=harness.child_id,
+        ),
+        assurance=AssuranceLevel.CONFIRMED,
+        assurance_source="explicit_confirmation",
+        consumed_at=_NOW,
+    )
+
+
+@pytest.mark.asyncio
+async def test_public_repository_denies_child_create_replace_and_delete_without_mutation(
+    child_runtime: _Harness,
+) -> None:
+    repository = SqlMemoryRepository(child_runtime.factory, _Clock())
+    new_child = _approved_memory(child_runtime)
+    with pytest.raises(PermissionError, match="action-backed approval"):
+        await repository.create(new_child)
+
+    stored = _approved_memory(child_runtime)
+    _insert_legacy_child_memory_fixture_sql(child_runtime, stored)
+    supplied_adult = _approved_memory(
+        child_runtime,
+        memory_id=stored.memory_id,
+        subject_id=child_runtime.guardian_id,
+    )
+    with child_runtime.engine.connect() as connection:
+        before = connection.exec_driver_sql(
+            "SELECT * FROM memory_records WHERE memory_id=?",
+            (str(stored.memory_id),),
+        ).one()
+    with pytest.raises(PermissionError, match="action-backed approval"):
+        await repository.replace(stored.memory_id, 1, supplied_adult)
+    with pytest.raises(PermissionError, match="action-backed approval"):
+        await repository.delete(
+            stored.memory_id,
+            1,
+            _auth(child_runtime, "memory.delete", stored.memory_id),
+            uuid4(),
+        )
+    with child_runtime.engine.connect() as connection:
+        after = connection.exec_driver_sql(
+            "SELECT * FROM memory_records WHERE memory_id=?",
+            (str(stored.memory_id),),
+        ).one()
+        total = connection.exec_driver_sql("SELECT count(*) FROM memory_records").scalar_one()
+    assert after == before
+    assert total == 1
+
+
+@pytest.mark.asyncio
+async def test_legacy_child_decide_denies_before_status_or_record_mutation(
+    child_runtime: _Harness,
+) -> None:
+    output, context = await _actual_provider_output(child_runtime)
+    result = await child_runtime.runtime.proposal_stager.stage(output, context)
+    (proposal_id,) = result.memory_proposal_ids
+
+    with pytest.raises(PermissionError, match="action-backed approval"):
+        await child_runtime.runtime.memory_proposals.decide(
+            DecideMemoryProposal(
+                proposal_id=proposal_id,
+                decision="approve",
+                edited_content=None,
+                expected_version=1,
+            ),
+            _auth(child_runtime, "memory.approve", proposal_id),
+        )
+
+    with child_runtime.engine.connect() as connection:
+        status = connection.exec_driver_sql(
+            "SELECT status FROM memory_proposals WHERE proposal_id=?",
+            (str(proposal_id),),
+        ).scalar_one()
+        count = connection.exec_driver_sql("SELECT count(*) FROM memory_records").scalar_one()
+    assert status == "pending"
+    assert count == 0
+
+
+@pytest.mark.asyncio
+async def test_retry_denies_changed_guardian_authority_without_rewriting_snapshot(
+    child_runtime: _Harness,
+) -> None:
+    output, context = await _actual_provider_output(child_runtime)
+    await child_runtime.runtime.proposal_stager.stage(output, context)
+    with child_runtime.engine.connect() as connection:
+        before = connection.exec_driver_sql("SELECT * FROM memory_proposal_child_authorities").one()
+    with child_runtime.engine.begin() as connection:
+        connection.exec_driver_sql(
+            "UPDATE subjects SET guardian_generation=2,authority_generation=2 WHERE id=?",
+            (str(child_runtime.child_id),),
+        )
+
+    with pytest.raises(PermissionError, match="^child durable memory consent required$"):
+        await child_runtime.runtime.proposal_stager.stage(output, context)
+
+    with child_runtime.engine.connect() as connection:
+        after = connection.exec_driver_sql("SELECT * FROM memory_proposal_child_authorities").one()
+    assert after == before
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "consent_failure",
+    (
+        "missing",
+        "expired",
+        "revoked",
+        "bad_hmac",
+        "guardian_inactive",
+        "guardian_wrong_household",
+        "guardian_ineligible",
+    ),
+)
+async def test_new_child_stage_denies_invalid_current_authority_without_writes(
+    child_runtime: _Harness,
+    consent_failure: str,
+) -> None:
+    output, context = await _actual_provider_output(child_runtime)
+    with child_runtime.engine.begin() as connection:
+        if consent_failure == "missing":
+            connection.exec_driver_sql(
+                "DELETE FROM consent_receipts WHERE id=?",
+                (str(child_runtime.current_consent_id),),
+            )
+        elif consent_failure == "expired":
+            connection.exec_driver_sql(
+                "UPDATE consent_receipts SET expires_at=? WHERE id=?",
+                (
+                    utc_storage(_NOW),
+                    str(child_runtime.current_consent_id),
+                ),
+            )
+        elif consent_failure == "revoked":
+            connection.exec_driver_sql(
+                "UPDATE consent_receipts SET granted=0 WHERE id=?",
+                (str(child_runtime.current_consent_id),),
+            )
+        elif consent_failure == "bad_hmac":
+            connection.exec_driver_sql(
+                "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?",
+                (b"x" * 32, str(child_runtime.current_consent_id)),
+            )
+        elif consent_failure == "guardian_inactive":
+            connection.exec_driver_sql(
+                "UPDATE subjects SET active=0,revoked_at=? WHERE id=?",
+                (utc_storage(_NOW), str(child_runtime.guardian_id)),
+            )
+        elif consent_failure == "guardian_wrong_household":
+            household_id = uuid4()
+            connection.exec_driver_sql(
+                "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
+                "VALUES(?,?,?,?)",
+                (str(household_id), b"elsewhere", "Asia/Singapore", utc_storage(_NOW)),
+            )
+            connection.exec_driver_sql(
+                "UPDATE subjects SET household_id=? WHERE id=?",
+                (str(household_id), str(child_runtime.guardian_id)),
+            )
+        else:
+            connection.exec_driver_sql(
+                "UPDATE subjects SET profile_class='k2',guardian_id=?,guardian_generation=1 "
+                "WHERE id=?",
+                (str(child_runtime.child_id), str(child_runtime.guardian_id)),
+            )
+
+    if consent_failure in {"guardian_wrong_household", "guardian_inactive"}:
+        denial = "^memory proposal authorization denied$"
+    elif consent_failure == "guardian_ineligible":
+        denial = "^current active child guardian required$"
+    else:
+        denial = "^child durable memory consent required$"
+    with pytest.raises(PermissionError, match=denial):
+        await child_runtime.runtime.proposal_stager.stage(output, context)
+
+    with child_runtime.engine.connect() as connection:
+        assert connection.exec_driver_sql("SELECT count(*) FROM memory_proposals").scalar_one() == 0
+        assert (
+            connection.exec_driver_sql(
+                "SELECT count(*) FROM memory_proposal_child_authorities"
+            ).scalar_one()
+            == 0
+        )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "invalid_kind",
+    ("working", "subject_private", "household_adults", "delete"),
+)
+async def test_child_draft_scope_denials_leave_no_proposal_or_authority(
+    child_runtime: _Harness,
+    invalid_kind: str,
+) -> None:
+    output, output_context = await _actual_provider_output(child_runtime)
+    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    if invalid_kind == "working":
+        draft = _alter_draft(
+            draft,
+            content=WorkingContent(
+                kind="working",
+                state_summary="transient",
+                unresolved_intents=(),
+            ),
+        )
+    elif invalid_kind == "delete":
+        draft = _alter_draft(
+            draft,
+            operation="delete",
+            content=None,
+            audience=None,
+            target_memory_id=uuid4(),
+            expected_version=1,
+        )
+    else:
+        draft = _alter_draft(draft, audience=MemoryAudience(invalid_kind))
+
+    with pytest.raises(PermissionError, match="child memory proposal authorization denied"):
+        await child_runtime.runtime.memory_proposals.stage(draft, context)
+
+    with child_runtime.engine.connect() as connection:
+        assert connection.exec_driver_sql("SELECT count(*) FROM memory_proposals").scalar_one() == 0
+        assert (
+            connection.exec_driver_sql(
+                "SELECT count(*) FROM memory_proposal_child_authorities"
+            ).scalar_one()
+            == 0
+        )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("snapshot_failure", ("missing", "commitment", "draft", "historical_class"))
+async def test_child_retry_denies_missing_tampered_or_changed_original_snapshot(
+    child_runtime: _Harness,
+    snapshot_failure: str,
+) -> None:
+    output, output_context = await _actual_provider_output(child_runtime)
+    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    await child_runtime.runtime.proposal_stager.stage(output, output_context)
+    with child_runtime.engine.connect() as connection:
+        before_proposal = connection.exec_driver_sql("SELECT * FROM memory_proposals").one()
+    if snapshot_failure == "missing":
+        with child_runtime.engine.begin() as connection:
+            connection.exec_driver_sql("DELETE FROM memory_proposal_child_authorities")
+    elif snapshot_failure == "commitment":
+        with child_runtime.engine.begin() as connection:
+            commitment = Commitment(
+                algorithm="HMAC-SHA-256",
+                key_id=task1_test_identity_keys().action_parameters.key_id,
+                value_b64="A" * 43 + "=",
+            )
+            connection.exec_driver_sql(
+                "UPDATE memory_proposal_child_authorities SET commitment_json=?",
+                (commitment.model_dump_json(),),
+            )
+    elif snapshot_failure == "historical_class":
+        with child_runtime.engine.begin() as connection:
+            connection.exec_driver_sql(
+                "UPDATE memory_proposal_child_authorities SET child_profile_class="
+                "CASE child_profile_class WHEN 'k2' THEN 'n1' ELSE 'k2' END"
+            )
+    else:
+        draft = _alter_draft(draft, reason="modified provider claim")
+    before_attempt = _frozen_rows(child_runtime)
+
+    message = (
+        "^child memory proposal authority invalid$"
+        if snapshot_failure == "historical_class"
+        else None
+    )
+    with pytest.raises(PermissionError, match=message):
+        await child_runtime.runtime.memory_proposals.stage(draft, context)
+    assert _frozen_rows(child_runtime) == before_attempt
+
+    with child_runtime.engine.connect() as connection:
+        after_proposal = connection.exec_driver_sql("SELECT * FROM memory_proposals").one()
+        memory_count = connection.exec_driver_sql(
+            "SELECT count(*) FROM memory_records"
+        ).scalar_one()
+    assert after_proposal == before_proposal
+    assert memory_count == 0
+
+
+@pytest.mark.asyncio
+async def test_expired_new_child_draft_and_caller_rollback_leave_no_rows(
+    child_runtime: _Harness,
+) -> None:
+    output, output_context = await _actual_provider_output(child_runtime)
+    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    expired = _alter_draft(draft, proposal_id=uuid4(), expires_at=_NOW)
+    proposal = await child_runtime.runtime.memory_proposals.stage(expired, context)
+    assert proposal.status == "expired"
+
+    rolled_back = _alter_draft(draft, proposal_id=uuid4(), idempotency_key=uuid4())
+    async with child_runtime.factory() as uow:
+        await child_runtime.runtime.memory_proposals.stage_in_uow(uow, rolled_back, context)
+        in_transaction = await uow.run_sync(
+            lambda tx: (
+                int(tx.exec_driver_sql("SELECT count(*) FROM memory_proposals").scalar_one()),
+                int(
+                    tx.exec_driver_sql(
+                        "SELECT count(*) FROM memory_proposal_child_authorities"
+                    ).scalar_one()
+                ),
+            )
+        )
+        await uow.rollback()
+    assert in_transaction == (1, 1)
+    with child_runtime.engine.connect() as connection:
+        assert connection.exec_driver_sql("SELECT count(*) FROM memory_proposals").scalar_one() == 0
+        assert (
+            connection.exec_driver_sql(
+                "SELECT count(*) FROM memory_proposal_child_authorities"
+            ).scalar_one()
+            == 0
+        )
+
+
+@pytest.mark.asyncio
+async def test_exception_after_both_stage_inserts_automatically_rolls_back_caller_uow(
+    child_runtime: _Harness,
+) -> None:
+    output, output_context = await _actual_provider_output(child_runtime)
+    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    before = _frozen_rows(child_runtime)
+    with pytest.raises(RuntimeError, match="caller failed after both inserts"):
+        async with child_runtime.factory() as uow:
+            await child_runtime.runtime.memory_proposals.stage_in_uow(uow, draft, context)
+            counts = await uow.run_sync(
+                lambda tx: tuple(
+                    int(tx.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar_one())
+                    for table in ("memory_proposals", "memory_proposal_child_authorities")
+                )
+            )
+            assert counts == (1, 1)
+            raise RuntimeError("caller failed after both inserts")
+    assert _frozen_rows(child_runtime) == before

## tests/integration/storage/test_child_memory_proposal_authority_migration.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/integration/storage/test_child_memory_proposal_authority_migration.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_child_memory_proposal_authority_migration.py
index e69de29..e6f647c 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/integration/storage/test_child_memory_proposal_authority_migration.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_child_memory_proposal_authority_migration.py
@@ -0,0 +1,323 @@
+from __future__ import annotations
+
+from datetime import UTC, datetime, timedelta
+from pathlib import Path
+from uuid import uuid4
+
+import pytest
+from alembic import command
+from alembic.config import Config
+from tuntun_contracts.base import Commitment
+from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
+from tuntun_core.services.storage_time import utc_storage
+
+_KEY = bytes(range(32))
+_NOW = datetime(2026, 9, 20, 5, 0, tzinfo=UTC)
+
+
+def _config(path: Path) -> Config:
+    config = Config("apps/core/alembic.ini")
+    config.attributes["sqlcipher_path"] = path
+    config.attributes["sqlcipher_key"] = _KEY
+    return config
+
+
+def _private_database(tmp_path: Path, revision: str) -> tuple[Path, object]:
+    private = tmp_path / "private"
+    private.mkdir(mode=0o700)
+    path = private / "migration.db"
+    command.upgrade(_config(path), revision)
+    return path, create_sqlcipher_engine(path, _KEY)
+
+
+def _seed_profiles(engine: object) -> tuple[object, object, object]:
+    household_id, guardian_id, child_id = uuid4(), uuid4(), uuid4()
+    with engine.begin() as connection:  # type: ignore[attr-defined]
+        connection.exec_driver_sql(
+            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
+            "VALUES(?,?,?,?)",
+            (str(household_id), b"household", "Asia/Singapore", utc_storage(_NOW)),
+        )
+        for subject_id, profile_class, parent, generation in (
+            (guardian_id, "adult", None, 0),
+            (child_id, "k2", guardian_id, 1),
+        ):
+            connection.exec_driver_sql(
+                "INSERT INTO subjects "
+                "(id,household_id,guardian_id,guardian_generation,profile_class,"
+                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
+                "active,authority_generation,version,next_reenrollment_reminder_at,"
+                "created_at,updated_at,revoked_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+                (
+                    str(subject_id),
+                    str(household_id),
+                    None if parent is None else str(parent),
+                    generation,
+                    profile_class,
+                    b"p" * 28,
+                    None,
+                    b"[]",
+                    1,
+                    1,
+                    1,
+                    None,
+                    utc_storage(_NOW),
+                    utc_storage(_NOW),
+                    None,
+                ),
+            )
+    return household_id, guardian_id, child_id
+
+
+def test_0019_upgrade_preserves_adult_and_legacy_child_data_without_inventing_authority(
+    tmp_path: Path,
+) -> None:
+    path, engine = _private_database(tmp_path, "0018_owner_backup_page_index")
+    household_id, guardian_id, child_id = _seed_profiles(engine)
+    with engine.begin() as connection:  # type: ignore[attr-defined]
+        # Legacy fixture SQL only: these records do not represent public child approval.
+        for subject_id, audience, value in (
+            (guardian_id, "subject_private", "detailed"),
+            (child_id, "guardian_child", "brief"),
+        ):
+            memory_id = uuid4()
+            content = (
+                '{"kind":"preference","category":"voice","key":"detail",'
+                f'"value":"{value}","strength_micros":900000}}'
+            )
+            receipt_ids = f'["{uuid4()}"]'
+            connection.exec_driver_sql(
+                "INSERT INTO memory_records "
+                "(memory_id,household_id,subject_id,version,kind,audience,sensitivity,content_json,"
+                "approved_proposal_id,source_receipt_ids_json,valid_until,created_at,updated_at,"
+                "deleted_at,deleted_by_subject_id,deleted_proposal_id) "
+                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+                (
+                    str(memory_id),
+                    str(household_id),
+                    str(subject_id),
+                    2,
+                    "preference",
+                    audience,
+                    "personal",
+                    content,
+                    str(uuid4()),
+                    receipt_ids,
+                    utc_storage(_NOW + timedelta(days=1)),
+                    utc_storage(_NOW - timedelta(days=1)),
+                    utc_storage(_NOW),
+                    None,
+                    None,
+                    None,
+                ),
+            )
+            connection.exec_driver_sql(
+                "INSERT INTO memory_proposals "
+                "(proposal_id,proposal_version,status,operation,household_id,subject_id,session_id,"
+                "turn_id,actor_subject_id,idempotency_key,target_memory_id,expected_memory_version,"
+                "kind,audience,sensitivity,content_json,confidence_micros,reason,"
+                "claim_commitment_json,source_receipt_ids_json,expires_at,created_at,decided_at,"
+                "decided_by_subject_id,decision_grant_id) "
+                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+                (
+                    str(uuid4()),
+                    1,
+                    "pending",
+                    "replace",
+                    str(household_id),
+                    str(subject_id),
+                    str(uuid4()),
+                    str(uuid4()),
+                    str(subject_id),
+                    str(uuid4()),
+                    str(memory_id),
+                    2,
+                    "preference",
+                    audience,
+                    "personal",
+                    content,
+                    900_000,
+                    "asked",
+                    Commitment(
+                        algorithm="HMAC-SHA-256",
+                        key_id="claim-key-v1",
+                        value_b64="A" * 43 + "=",
+                    ).model_dump_json(),
+                    receipt_ids,
+                    utc_storage(_NOW + timedelta(minutes=15)),
+                    utc_storage(_NOW),
+                    None,
+                    None,
+                    None,
+                ),
+            )
+        records_before = (
+            connection.exec_driver_sql("SELECT * FROM memory_records ORDER BY memory_id")
+            .mappings()
+            .all()
+        )
+        proposals_before = (
+            connection.exec_driver_sql("SELECT * FROM memory_proposals ORDER BY proposal_id")
+            .mappings()
+            .all()
+        )
+        for rows in (records_before, proposals_before):
+            assert len(rows) == 2
+            assert {row["subject_id"] for row in rows} == {str(guardian_id), str(child_id)}
+    engine.dispose()  # type: ignore[attr-defined]
+
+    command.upgrade(_config(path), "0019_child_memory_proposal_auth")
+
+    migrated = create_sqlcipher_engine(path, _KEY)
+    try:
+        with migrated.connect() as connection:
+            assert (
+                connection.exec_driver_sql("SELECT * FROM memory_records ORDER BY memory_id")
+                .mappings()
+                .all()
+                == records_before
+            )
+            assert (
+                connection.exec_driver_sql("SELECT * FROM memory_proposals ORDER BY proposal_id")
+                .mappings()
+                .all()
+                == proposals_before
+            )
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM memory_proposal_child_authorities"
+                ).scalar_one()
+                == 0
+            )
+    finally:
+        migrated.dispose()
+
+
+def test_0019_empty_downgrade_is_allowed(tmp_path: Path) -> None:
+    path, engine = _private_database(tmp_path, "0019_child_memory_proposal_auth")
+    engine.dispose()  # type: ignore[attr-defined]
+
+    command.downgrade(_config(path), "0018_owner_backup_page_index")
+
+    downgraded = create_sqlcipher_engine(path, _KEY)
+    try:
+        with downgraded.connect() as connection:
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM sqlite_master "
+                    "WHERE type='table' AND name='memory_proposal_child_authorities'"
+                ).scalar_one()
+                == 0
+            )
+    finally:
+        downgraded.dispose()
+
+
+def test_0019_populated_downgrade_refuses_evidence_loss(tmp_path: Path) -> None:
+    path, engine = _private_database(tmp_path, "0019_child_memory_proposal_auth")
+    household_id, guardian_id, child_id = _seed_profiles(engine)
+    proposal_id, consent_id = uuid4(), uuid4()
+    with engine.begin() as connection:  # type: ignore[attr-defined]
+        connection.exec_driver_sql(
+            "INSERT INTO consent_receipts "
+            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
+            "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
+            "created_at,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(consent_id),
+                str(household_id),
+                str(child_id),
+                str(guardian_id),
+                str(guardian_id),
+                1,
+                "child_durable_memory_v1",
+                1,
+                "phase1-v1",
+                "phase1-disclosure-v1",
+                "receipt-key-v1",
+                b"r" * 32,
+                utc_storage(_NOW),
+                utc_storage(_NOW + timedelta(days=1)),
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
+                str(proposal_id),
+                1,
+                "pending",
+                "create",
+                str(household_id),
+                str(child_id),
+                str(uuid4()),
+                str(uuid4()),
+                str(child_id),
+                str(uuid4()),
+                None,
+                None,
+                "preference",
+                "guardian_child",
+                "personal",
+                '{"kind":"preference","category":"voice","key":"detail",'
+                '"value":"brief","strength_micros":900000}',
+                900_000,
+                "asked",
+                Commitment(
+                    algorithm="HMAC-SHA-256",
+                    key_id="claim-key-v1",
+                    value_b64="A" * 43 + "=",
+                ).model_dump_json(),
+                f'["{uuid4()}"]',
+                utc_storage(_NOW + timedelta(minutes=15)),
+                utc_storage(_NOW),
+                None,
+                None,
+                None,
+            ),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO memory_proposal_child_authorities VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(proposal_id),
+                1,
+                str(household_id),
+                str(child_id),
+                "k2",
+                1,
+                str(guardian_id),
+                1,
+                str(consent_id),
+                "create",
+                "guardian_child",
+                None,
+                None,
+                utc_storage(_NOW),
+                Commitment(
+                    algorithm="HMAC-SHA-256",
+                    key_id="authority-key-v1",
+                    value_b64="A" * 43 + "=",
+                ).model_dump_json(),
+            ),
+        )
+    engine.dispose()  # type: ignore[attr-defined]
+
+    with pytest.raises(RuntimeError, match="refusing to erase"):
+        command.downgrade(_config(path), "0018_owner_backup_page_index")
+
+    preserved = create_sqlcipher_engine(path, _KEY)
+    try:
+        with preserved.connect() as connection:
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM memory_proposal_child_authorities"
+                ).scalar_one()
+                == 1
+            )
+    finally:
+        preserved.dispose()

## tests/integration/storage/test_migrations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/integration/storage/test_migrations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_migrations.py
index 3e902be..3d0e860 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/integration/storage/test_migrations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_migrations.py
@@ -68,20 +68,21 @@ TASK1_TABLES = {
     "authentication_grants",
     "admin_sessions",
     "action_proposals",
     "action_execution_claims",
     "action_receipts",
     "timers",
 }
 MEMORY_TABLES = {
     "memory_records",
     "memory_proposals",
+    "memory_proposal_child_authorities",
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
@@ -112,21 +113,21 @@ EXPECTED_HEAD_TABLES = (
     | PRIVACY_TABLES
     | OWNER_AUTH_TABLES
     | LIFECYCLE_TABLES
     | WEBAUTHN_TABLES
     | LOCAL_PRESENCE_TABLES
     | BACKUP_TABLES
 )
 MAX_QUOTE_MICROS_SGD = 1_000_000_000_000
 
 assert len(EXPECTED_TABLES) == 17
-assert len(EXPECTED_HEAD_TABLES) == 53
+assert len(EXPECTED_HEAD_TABLES) == 54
 
 PRIVACY_ACK_NAMES = {
     "reachy",
     "stt",
     "llm",
     "tts",
     "outputs",
     "graph",
     "ephemeral",
     "identity_buffers",
@@ -263,27 +264,30 @@ def _private_path(tmp_path: Path, name: str) -> Path:
     return root / name
 
 
 def _config(path: Path, key: bytes = KEY) -> Config:
     config = Config("apps/core/alembic.ini")
     config.attributes["sqlcipher_path"] = path
     config.attributes["sqlcipher_key"] = key
     return config
 
 
-def test_release_migration_graph_has_single_owner_backup_page_index_head(
+def test_release_migration_graph_has_single_child_memory_proposal_authority_head(
     tmp_path: Path,
 ) -> None:
     config = _config(_private_path(tmp_path, "single-head.db"))
     script = ScriptDirectory.from_config(config)
 
-    assert script.get_heads() == ["0018_owner_backup_page_index"]
+    assert script.get_heads() == ["0019_child_memory_proposal_auth"]
+    assert script.get_revision("0019_child_memory_proposal_auth").down_revision == (
+        "0018_owner_backup_page_index"
+    )
     assert script.get_revision("0018_owner_backup_page_index").down_revision == (
         "0017_failed_backup_creation"
     )
     assert script.get_revision("0017_failed_backup_creation").down_revision == (
         "0016_private_beta_child_trial_consent"
     )
     assert script.get_revision("0016_private_beta_child_trial_consent").down_revision == (
         "0015_owner_action_sessions"
     )
     assert script.get_revision("0015_owner_action_sessions").down_revision == (
@@ -365,21 +369,21 @@ def test_upgrade_from_old_0010_rebuilds_webauthn_challenge_restore_checks(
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
-            ("0018_owner_backup_page_index",)
+            ("0019_child_memory_proposal_auth",)
         ]
     finally:
         db.close()
 
 
 def test_0014_argon2id_migration_preserves_legacy_verifier_rows(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "argon2-legacy-preserve.db")
     config = _config(path)
@@ -397,21 +401,21 @@ def test_0014_argon2id_migration_preserves_legacy_verifier_rows(
             digest=b"d" * 32,
         )
     finally:
         db.close()
 
     command.upgrade(config, "head")
 
     db = open_sqlcipher(path, KEY)
     try:
         assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-            ("0018_owner_backup_page_index",)
+            ("0019_child_memory_proposal_auth",)
         ]
         assert db.execute(
             "SELECT verifier_scheme,verifier_salt,verifier_hmac FROM auth_credentials WHERE id=?",
             (credential_id,),
         ).fetchone() == ("scrypt-sha256-v1", b"s" * 16, b"d" * 32)
     finally:
         db.close()
 
     command.downgrade(config, "0013_restore_webauthn_challenge_compat")
 
@@ -448,21 +452,21 @@ def test_0014_argon2id_downgrade_refuses_new_verifiers_fail_closed(
         )
     finally:
         db.close()
 
     with pytest.raises(RuntimeError, match="argon2id verifier downgrade refused"):
         command.downgrade(config, "0013_restore_webauthn_challenge_compat")
 
     db = open_sqlcipher(path, KEY)
     try:
         assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-            ("0018_owner_backup_page_index",)
+            ("0019_child_memory_proposal_auth",)
         ]
         assert db.execute(
             "SELECT verifier_scheme FROM auth_credentials WHERE id=?",
             (credential_id,),
         ).fetchone() == ("argon2id-v1$m=65536,t=3,p=1",)
     finally:
         db.close()
 
 
 def test_0014_argon2id_migration_rejects_legacy_factor_scheme_mismatch_before_rewrite(
@@ -1743,43 +1747,43 @@ def test_foundation_upgrade_downgrade_upgrade(tmp_path: Path) -> None:
 
 def test_lifecycle_migration_state_verifier_accepts_exact_main_head_and_absent_search(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-state.db")
     command.upgrade(_config(path), "head")
 
     assert storage_commands._verify_installed_migration_state(
         path,
         KEY,
-        "0018_owner_backup_page_index",
+        "0019_child_memory_proposal_auth",
     ) == {
-        "database_head": "0018_owner_backup_page_index",
+        "database_head": "0019_child_memory_proposal_auth",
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
-            "0018_owner_backup_page_index",
+            "0019_child_memory_proposal_auth",
         )
 
 
 def test_lifecycle_migration_state_verifier_rejects_arbitrary_search_namespace(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-drift.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute(
@@ -1789,39 +1793,39 @@ def test_lifecycle_migration_state_verifier_rejects_arbitrary_search_namespace(
         "INSERT INTO alembic_version_experimental_search (version_num) VALUES (?)",
         ("search_9999_backdoor",),
     )
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0018_owner_backup_page_index",
+            "0019_child_memory_proposal_auth",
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
-            "0018_owner_backup_page_index",
+            "0019_child_memory_proposal_auth",
         )
 
 
 def test_lifecycle_migration_state_verifier_accepts_exact_search_namespace(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-exact.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute(
@@ -1832,23 +1836,23 @@ def test_lifecycle_migration_state_verifier_accepts_exact_search_namespace(
         ("search_0001_experimental_search",),
     )
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.execute("CREATE TABLE experimental_search_attempts (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     assert storage_commands._verify_installed_migration_state(
         path,
         KEY,
-        "0018_owner_backup_page_index",
+        "0019_child_memory_proposal_auth",
     ) == {
-        "database_head": "0018_owner_backup_page_index",
+        "database_head": "0019_child_memory_proposal_auth",
         "search_feature": "present",
     }
 
 
 def test_lifecycle_migration_state_verifier_rejects_search_namespace_missing_table(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-missing-table.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
@@ -1860,21 +1864,21 @@ def test_lifecycle_migration_state_verifier_rejects_search_namespace_missing_tab
         ("search_0001_experimental_search",),
     )
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0018_owner_backup_page_index",
+            "0019_child_memory_proposal_auth",
         )
 
 
 @pytest.mark.parametrize(
     "extra_table",
     (
         "alembic_version_experimental_search_shadow",
         "experimental_search_shadow",
         "search_capabilities_shadow",
     ),
@@ -1896,21 +1900,21 @@ def test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_ta
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.execute("CREATE TABLE experimental_search_attempts (id TEXT PRIMARY KEY)")
     db.execute(f"CREATE TABLE {extra_table} (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0018_owner_backup_page_index",
+            "0019_child_memory_proposal_auth",
         )
 
 
 def test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_view(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-extra-view.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute(
@@ -1923,21 +1927,21 @@ def test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_vi
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.execute("CREATE TABLE experimental_search_attempts (id TEXT PRIMARY KEY)")
     db.execute("CREATE VIEW experimental_search_shadow AS SELECT id FROM search_capabilities")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0018_owner_backup_page_index",
+            "0019_child_memory_proposal_auth",
         )
 
 
 def test_revision_0001_ignores_tables_added_to_future_application_metadata(
     tmp_path: Path,
 ) -> None:
     future = Table("future_phase_table", metadata, Column("id", Integer, primary_key=True))
     try:
         path = _private_path(tmp_path, "frozen-0001.db")
         command.upgrade(_config(path), "0001_foundation")
@@ -2003,21 +2007,21 @@ def test_downgrade_ddl_is_atomic_when_revision_fails(
         raise RuntimeError("injected downgrade failure")
 
     monkeypatch.setattr(MetaData, "drop_all", drop_then_fail)
     with pytest.raises(RuntimeError, match="injected downgrade failure"):
         command.downgrade(config, "base")
 
     db = open_sqlcipher(path, KEY)
     assert _non_sqlite_tables(db) == EXPECTED_HEAD_TABLES
     assert _triggers(db) == EXPECTED_HEAD_TRIGGERS
     assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-        ("0018_owner_backup_page_index",)
+        ("0019_child_memory_proposal_auth",)
     ]
     db.close()
 
 
 def test_enrollment_template_binding_columns_are_migrated(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "biometric-template-binding.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
@@ -2080,21 +2084,21 @@ def test_enrollment_template_binding_columns_are_migrated(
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
-        ("0018_owner_backup_page_index",)
+        ("0019_child_memory_proposal_auth",)
     ]
     db.close()
 
 
 def test_0007_adds_content_minimized_privacy_post_response_jobs(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "privacy-post-response.db")
     config = _config(path)
     command.upgrade(config, "0007_privacy_post_response_jobs")

## tests/security/test_scenario_guard.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/security/test_scenario_guard.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_scenario_guard.py
index 1c2577b..c58e684 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/security/test_scenario_guard.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_scenario_guard.py
@@ -1387,21 +1387,22 @@ with Path(os.environ["TUNTUN_UV_LOG"]).open("a", encoding="utf-8") as handle:
     assert "0009_lifecycle_action_results" in makefile
     assert "0010_production_webauthn" in makefile
     assert "0011_local_presence_recovery" in makefile
     assert "0012_managed_backups" in makefile
     assert "0013_restore_webauthn_challenge_compat" in makefile
     assert "0014_argon2id_human_credentials" in makefile
     assert "0015_owner_action_sessions" in makefile
     assert "0016_private_beta_child_trial_consent" in makefile
     assert "0017_failed_backup_creation" in makefile
     assert "0018_owner_backup_page_index" in makefile
-    assert '[("0018_owner_backup_page_index",)]' in makefile
+    assert "0019_child_memory_proposal_auth" in makefile
+    assert '[("0019_child_memory_proposal_auth",)]' in makefile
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
@@ -1466,20 +1467,23 @@ with Path(os.environ["TUNTUN_UV_LOG"]).open("a", encoding="utf-8") as handle:
     )
     assert force_include["migrations/versions/0016_private_beta_child_trial_consent.py"] == (
         "tuntun_core/_migration_assets/migrations/versions/0016_private_beta_child_trial_consent.py"
     )
     assert force_include["migrations/versions/0017_failed_backup_creation.py"] == (
         "tuntun_core/_migration_assets/migrations/versions/0017_failed_backup_creation.py"
     )
     assert force_include["migrations/versions/0018_owner_backup_page_index.py"] == (
         "tuntun_core/_migration_assets/migrations/versions/0018_owner_backup_page_index.py"
     )
+    assert force_include["migrations/versions/0019_child_memory_proposal_auth.py"] == (
+        "tuntun_core/_migration_assets/migrations/versions/0019_child_memory_proposal_auth.py"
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

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/unit/test_package_smoke.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/test_package_smoke.py
index f09bae1..2e40552 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/unit/test_package_smoke.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/test_package_smoke.py
@@ -59,23 +59,32 @@ def test_core_wheel_smoke_assertions_track_packaged_migration_head() -> None:
         '"0017_failed_backup_creation.py").is_file()'
     ) in makefile
     assert (
         force_include["migrations/versions/0018_owner_backup_page_index.py"]
         == "tuntun_core/_migration_assets/migrations/versions/0018_owner_backup_page_index.py"
     )
     assert (
         'assert (config_path.parent / "migrations" / "versions" / '
         '"0018_owner_backup_page_index.py").is_file()'
     ) in makefile
+    assert (
+        force_include["migrations/versions/0019_child_memory_proposal_auth.py"]
+        == "tuntun_core/_migration_assets/migrations/versions/"
+        "0019_child_memory_proposal_auth.py"
+    )
+    assert (
+        'assert (config_path.parent / "migrations" / "versions" / '
+        '"0019_child_memory_proposal_auth.py").is_file()'
+    ) in makefile
     assert (
         'assert db.execute("SELECT version_num FROM alembic_version").fetchall() '
-        '== [("0018_owner_backup_page_index",)]'
+        '== [("0019_child_memory_proposal_auth",)]'
     ) in makefile
     assert "private_beta_child_trial" in makefile
     assert "guardian_generation IS NOT NULL" in makefile
     assert '"webauthn_credentials" in lifecycle_tables' in makefile
 
 
 def test_core_wheel_smoke_assertions_track_live_cloud_resource_bundle() -> None:
     makefile = (_ROOT / "Makefile").read_text()
 
     assert "load_packaged_live_cloud_poc_resource_bundle" in makefile

## tests/integration/storage/test_durable_face_liveness.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/integration/storage/test_durable_face_liveness.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_durable_face_liveness.py
index 0522ae3..8359c69 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/integration/storage/test_durable_face_liveness.py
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
-        assert revision == "0018_owner_backup_page_index"
+        assert revision == "0019_child_memory_proposal_auth"
         assert "identity_challenges" not in tables
     finally:
         await factory.aclose()

## tests/integration/storage/test_enrolled_face_templates.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/integration/storage/test_enrolled_face_templates.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_enrolled_face_templates.py
index 0930356..d87ffef 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/integration/storage/test_enrolled_face_templates.py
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
-                == "0018_owner_backup_page_index"
+                == "0019_child_memory_proposal_auth"
             )
 
 
 @pytest.mark.asyncio
 @pytest.mark.parametrize("state", ("calibrating", "revoked", "expired"))
 async def test_unapproved_revoked_or_expired_template_is_not_eligible(
     migrated_database: MigratedDatabase,
     clock,
     state: str,
 ) -> None:

## tests/integration/storage/test_owner_action_sessions.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/integration/storage/test_owner_action_sessions.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_action_sessions.py
index 83c84c2..44dcfd9 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/integration/storage/test_owner_action_sessions.py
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
-            == "0018_owner_backup_page_index"
+            == "0019_child_memory_proposal_auth"
         )
         assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []

## tests/security/test_identity_negative_reachability.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/security/test_identity_negative_reachability.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_identity_negative_reachability.py
index 16422f6..bcc53f6 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/security/test_identity_negative_reachability.py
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
-        assert revision == "0018_owner_backup_page_index"
+        assert revision == "0019_child_memory_proposal_auth"
         tables = {row["name"] for row in schema if row["type"] == "table"}
         assert {"subjects", "biometric_templates", "enrollment_sessions"} <= tables
         assert "unknown_identity_candidates" not in tables
         _assert_no_passive_identity(schema)

## tests/unit/memory/test_child_authority.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/unit/memory/test_child_authority.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/memory/test_child_authority.py
index e69de29..9c25689 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/tests/unit/memory/test_child_authority.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/memory/test_child_authority.py
@@ -0,0 +1,396 @@
+from __future__ import annotations
+
+from collections.abc import Mapping
+from datetime import UTC, datetime, timedelta
+from typing import Any
+from uuid import UUID
+
+import pytest
+from pydantic import BaseModel
+from tuntun_contracts.base import Commitment, Sensitivity, canonical_mapping_bytes
+from tuntun_contracts.memory import (
+    MemoryAudience,
+    MemoryProposalDraft,
+    PreferenceContent,
+    ProposalContext,
+)
+from tuntun_core.services.identity.runtime import (
+    PrivateCommitmentService,
+    Task1IdentityKeyMaterial,
+)
+from tuntun_core.services.memory.child_authority import (
+    AuthenticatedChildMemoryProposalAuthority,
+    ChildMemoryProposalAuthority,
+    MemoryChildAuthorityCommitments,
+)
+
+PURPOSE = "memory.child.proposal.authority.v1"
+ROOT = bytes(range(1, 33))
+OTHER_ROOT = bytes(range(33, 65))
+KEY_ID = "child-memory-authority-test-v1"
+NOW = datetime(2026, 9, 20, 8, 15, 30, 123456, tzinfo=UTC)
+
+
+def _uuid(value: int) -> UUID:
+    return UUID(int=value)
+
+
+def _private_commitments(
+    *,
+    root: bytes = ROOT,
+    key_id: str = KEY_ID,
+) -> PrivateCommitmentService:
+    return PrivateCommitmentService(Task1IdentityKeyMaterial(root, key_id))
+
+
+def _claim_commitment(label: bytes = b"claim-one") -> Commitment:
+    return _private_commitments().commit_private("memory.claim.test.v1", label)
+
+
+def _draft() -> MemoryProposalDraft:
+    return MemoryProposalDraft(
+        proposal_id=_uuid(1),
+        schema_version="1.0",
+        operation="replace",
+        household_id=_uuid(2),
+        subject_id=_uuid(3),
+        session_id=_uuid(4),
+        turn_id=_uuid(5),
+        idempotency_key=_uuid(6),
+        content=PreferenceContent(
+            category="food",
+            key="breakfast",
+            value="mango",
+            strength_micros=800_000,
+        ),
+        audience=MemoryAudience.GUARDIAN_CHILD,
+        target_memory_id=_uuid(7),
+        expected_version=4,
+        sensitivity=Sensitivity.PERSONAL,
+        confidence_micros=900_000,
+        reason="The child stated a durable preference.",
+        claim_commitment=_claim_commitment(),
+        source_receipt_ids=(_uuid(8), _uuid(9)),
+        expires_at=NOW + timedelta(minutes=15),
+    )
+
+
+def _context() -> ProposalContext:
+    return ProposalContext(
+        household_id=_uuid(2),
+        subject_id=_uuid(3),
+        session_id=_uuid(4),
+        turn_id=_uuid(5),
+        actor_subject_id=_uuid(3),
+    )
+
+
+def _authority(
+    *,
+    child_profile_class: str = "k2",
+) -> ChildMemoryProposalAuthority:
+    return ChildMemoryProposalAuthority(
+        proposal_id=_uuid(1),
+        proposal_version=2,
+        household_id=_uuid(2),
+        subject_id=_uuid(3),
+        child_profile_class=child_profile_class,
+        subject_authority_generation=5,
+        guardian_id=_uuid(10),
+        guardian_generation=6,
+        child_consent_receipt_id=_uuid(11),
+        operation="replace",
+        audience="guardian_child",
+        target_memory_id=_uuid(7),
+        target_memory_version=4,
+        captured_at=NOW,
+    )
+
+
+def _updated(model: BaseModel, changes: Mapping[str, Any]) -> Any:
+    values = model.model_dump(mode="python")
+    values.update(changes)
+    return type(model).model_validate(values, strict=True)
+
+
+def _authenticated(
+    draft: MemoryProposalDraft,
+    context: ProposalContext,
+    authority: ChildMemoryProposalAuthority,
+    *,
+    commitment: Commitment | None = None,
+) -> AuthenticatedChildMemoryProposalAuthority:
+    signer = MemoryChildAuthorityCommitments(_private_commitments())
+    return AuthenticatedChildMemoryProposalAuthority(
+        **authority.model_dump(mode="python"),
+        commitment=commitment or signer.commit_proposal(draft, context, authority),
+    )
+
+
+def _canonical_payload(
+    draft: MemoryProposalDraft,
+    context: ProposalContext,
+    authority: ChildMemoryProposalAuthority,
+) -> bytes:
+    return canonical_mapping_bytes(
+        {
+            "draft": draft.model_dump(mode="json"),
+            "context": context.model_dump(mode="json"),
+            "authority": authority.model_dump(mode="json"),
+        }
+    )
+
+
+@pytest.mark.parametrize("child_profile_class", ("k2", "n1"))
+def test_signed_authority_round_trips_for_both_child_classes(
+    child_profile_class: str,
+) -> None:
+    draft = _draft()
+    context = _context()
+    authority = _authority(child_profile_class=child_profile_class)
+    commitments = MemoryChildAuthorityCommitments(_private_commitments())
+    signed = _authenticated(draft, context, authority)
+
+    assert commitments.require_proposal(draft, context, signed) == authority
+
+
+def test_fixed_capture_is_deterministic_and_uses_canonical_purpose_separated_hmac() -> None:
+    draft = _draft()
+    context = _context()
+    authority = _authority()
+    private = _private_commitments()
+    commitments = MemoryChildAuthorityCommitments(private)
+
+    first = commitments.commit_proposal(draft, context, authority)
+    second = commitments.commit_proposal(draft, context, authority)
+    expected = private.commit_private(PURPOSE, _canonical_payload(draft, context, authority))
+
+    assert first == second == expected
+    assert first.algorithm == "HMAC-SHA-256"
+    assert first.key_id == KEY_ID
+
+
+@pytest.mark.parametrize(
+    ("case", "changes"),
+    [
+        pytest.param("proposal-id", {"proposal_id": _uuid(101)}, id="proposal-id"),
+        pytest.param(
+            "operation",
+            {"operation": "create", "target_memory_id": None, "expected_version": None},
+            id="operation-with-valid-create-shape",
+        ),
+        pytest.param("household", {"household_id": _uuid(102)}, id="household"),
+        pytest.param("subject", {"subject_id": _uuid(103)}, id="subject"),
+        pytest.param("session", {"session_id": _uuid(104)}, id="session"),
+        pytest.param("turn", {"turn_id": _uuid(105)}, id="turn"),
+        pytest.param("idempotency", {"idempotency_key": _uuid(106)}, id="idempotency"),
+        pytest.param(
+            "content",
+            {
+                "content": PreferenceContent(
+                    category="food",
+                    key="breakfast",
+                    value="papaya",
+                    strength_micros=800_000,
+                )
+            },
+            id="content",
+        ),
+        pytest.param(
+            "audience",
+            {"audience": MemoryAudience.HOUSEHOLD_ALL},
+            id="audience",
+        ),
+        pytest.param("target", {"target_memory_id": _uuid(107)}, id="target"),
+        pytest.param("version", {"expected_version": 5}, id="version"),
+        pytest.param(
+            "sensitivity",
+            {"sensitivity": Sensitivity.SENSITIVE},
+            id="sensitivity",
+        ),
+        pytest.param("confidence", {"confidence_micros": 899_999}, id="confidence"),
+        pytest.param("reason", {"reason": "A different durable reason."}, id="reason"),
+        pytest.param(
+            "claim-commitment",
+            {"claim_commitment": _claim_commitment(b"claim-two")},
+            id="claim-commitment",
+        ),
+        pytest.param(
+            "source-order",
+            {"source_receipt_ids": (_uuid(9), _uuid(8))},
+            id="source-order",
+        ),
+        pytest.param(
+            "source-id",
+            {"source_receipt_ids": (_uuid(8), _uuid(108))},
+            id="source-id",
+        ),
+        pytest.param(
+            "expiry",
+            {"expires_at": NOW + timedelta(minutes=16)},
+            id="expiry",
+        ),
+    ],
+)
+def test_commitment_binds_each_mutable_draft_field(
+    case: str,
+    changes: Mapping[str, Any],
+) -> None:
+    del case
+    draft = _draft()
+    context = _context()
+    authority = _authority()
+    signed = _authenticated(draft, context, authority)
+    changed = _updated(draft, changes)
+
+    with pytest.raises(PermissionError, match="^child memory proposal authority invalid$"):
+        MemoryChildAuthorityCommitments(_private_commitments()).require_proposal(
+            changed,
+            context,
+            signed,
+        )
+
+
+@pytest.mark.parametrize(
+    ("case", "changes"),
+    [
+        pytest.param("household", {"household_id": _uuid(201)}, id="household"),
+        pytest.param("subject", {"subject_id": _uuid(202)}, id="subject"),
+        pytest.param("session", {"session_id": _uuid(203)}, id="session"),
+        pytest.param("turn", {"turn_id": _uuid(204)}, id="turn"),
+        pytest.param("actor", {"actor_subject_id": _uuid(205)}, id="actor"),
+    ],
+)
+def test_commitment_binds_each_context_field(
+    case: str,
+    changes: Mapping[str, Any],
+) -> None:
+    del case
+    draft = _draft()
+    context = _context()
+    authority = _authority()
+    signed = _authenticated(draft, context, authority)
+    changed = _updated(context, changes)
+
+    with pytest.raises(PermissionError, match="^child memory proposal authority invalid$"):
+        MemoryChildAuthorityCommitments(_private_commitments()).require_proposal(
+            draft,
+            changed,
+            signed,
+        )
+
+
+@pytest.mark.parametrize(
+    ("case", "changes"),
+    [
+        pytest.param("proposal-id", {"proposal_id": _uuid(301)}, id="proposal-id"),
+        pytest.param("proposal-version", {"proposal_version": 3}, id="proposal-version"),
+        pytest.param("household", {"household_id": _uuid(302)}, id="household"),
+        pytest.param("subject", {"subject_id": _uuid(303)}, id="subject"),
+        pytest.param("child-class", {"child_profile_class": "n1"}, id="child-class"),
+        pytest.param(
+            "subject-generation",
+            {"subject_authority_generation": 7},
+            id="subject-generation",
+        ),
+        pytest.param("guardian", {"guardian_id": _uuid(304)}, id="guardian"),
+        pytest.param(
+            "guardian-generation",
+            {"guardian_generation": 8},
+            id="guardian-generation",
+        ),
+        pytest.param(
+            "consent-receipt",
+            {"child_consent_receipt_id": _uuid(305)},
+            id="consent-receipt",
+        ),
+        pytest.param("operation", {"operation": "create"}, id="operation"),
+        pytest.param("audience", {"audience": "household_all"}, id="audience"),
+        pytest.param("target", {"target_memory_id": _uuid(306)}, id="target"),
+        pytest.param("target-version", {"target_memory_version": 9}, id="target-version"),
+        pytest.param(
+            "capture-time",
+            {"captured_at": NOW + timedelta(microseconds=1)},
+            id="capture-time",
+        ),
+    ],
+)
+def test_commitment_binds_each_authority_snapshot_field(
+    case: str,
+    changes: Mapping[str, Any],
+) -> None:
+    del case
+    draft = _draft()
+    context = _context()
+    authority = _authority()
+    signed = _authenticated(draft, context, authority)
+    changed = _updated(authority, changes)
+    changed_envelope = AuthenticatedChildMemoryProposalAuthority(
+        **changed.model_dump(mode="python"),
+        commitment=signed.commitment,
+    )
+
+    with pytest.raises(PermissionError, match="^child memory proposal authority invalid$"):
+        MemoryChildAuthorityCommitments(_private_commitments()).require_proposal(
+            draft,
+            context,
+            changed_envelope,
+        )
+
+
+def test_commitment_from_wrong_root_key_is_rejected_even_with_expected_key_id() -> None:
+    draft = _draft()
+    context = _context()
+    authority = _authority()
+    wrong_private = _private_commitments(root=OTHER_ROOT)
+    wrong = wrong_private.commit_private(PURPOSE, _canonical_payload(draft, context, authority))
+    signed = _authenticated(draft, context, authority, commitment=wrong)
+
+    with pytest.raises(PermissionError, match="^child memory proposal authority invalid$"):
+        MemoryChildAuthorityCommitments(_private_commitments()).require_proposal(
+            draft,
+            context,
+            signed,
+        )
+
+
+def test_commitment_from_wrong_purpose_is_rejected() -> None:
+    draft = _draft()
+    context = _context()
+    authority = _authority()
+    wrong = _private_commitments().commit_private(
+        "memory.child.proposal.authority.v2",
+        _canonical_payload(draft, context, authority),
+    )
+    signed = _authenticated(draft, context, authority, commitment=wrong)
+
+    with pytest.raises(PermissionError, match="^child memory proposal authority invalid$"):
+        MemoryChildAuthorityCommitments(_private_commitments()).require_proposal(
+            draft,
+            context,
+            signed,
+        )
+
+
+def test_hmac_value_tamper_is_rejected() -> None:
+    draft = _draft()
+    context = _context()
+    authority = _authority()
+    signed = _authenticated(draft, context, authority)
+    original = signed.commitment.value_b64
+    tampered = Commitment(
+        algorithm="HMAC-SHA-256",
+        key_id=signed.commitment.key_id,
+        value_b64=("A" if original[0] != "A" else "B") + original[1:],
+    )
+    tampered_envelope = AuthenticatedChildMemoryProposalAuthority(
+        **authority.model_dump(mode="python"),
+        commitment=tampered,
+    )
+
+    with pytest.raises(PermissionError, match="^child memory proposal authority invalid$"):
+        MemoryChildAuthorityCommitments(_private_commitments()).require_proposal(
+            draft,
+            context,
+            tampered_envelope,
+        )

## docs/superpowers/specs/2026-09-20-child-memory-proposal-authority-design.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/docs/superpowers/specs/2026-09-20-child-memory-proposal-authority-design.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-20-child-memory-proposal-authority-design.md
index e69de29..a14ef71 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/docs/superpowers/specs/2026-09-20-child-memory-proposal-authority-design.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-20-child-memory-proposal-authority-design.md
@@ -0,0 +1,157 @@
+# Child memory proposal authority capture
+
+2026-09-20. Bounded implementation increment within the accepted Phase 1
+child-memory design. The user permits small implementation/design choices without
+another approval. This does not change consent, audience, retention, or passkey policy.
+
+## Outcome and alternatives
+
+Capture the exact child consent and guardian authority in the existing production
+proposal-staging transaction. Authenticate the frozen full draft, context, and
+snapshot with purpose-separated HMAC. Retrying an old proposal must never attach
+today's guardian or consent to yesterday's claim.
+
+A column-only retrofit would overwrite historical meaning and does not preserve
+proposal/version identity. Implementing the whole approval/browser/export stack
+in one task would couple several independent verification boundaries. The chosen
+increment is a proposal-authority side table plus its actual production consumer;
+record-authority storage is added with the subsequent action-backed record writer,
+not as unused scaffolding here.
+
+This increment is complete only as **pending proposal capture**. It does not
+deliver child approval, recall/export enforcement, owner approval discovery,
+reapproval, or the whole memory feature. These remain required follow-on work.
+The first guest PTT home playtest is independent of this increment.
+
+## Existing authorities
+
+The Phase 1 anchor design sections 3 and 10.2 require exact current
+`child_durable_memory_v1` consent, current primary guardian, exact derived-claim
+approval, and no silent transfer after guardian reassignment or consent replacement.
+The identity-memory execution plan also requires pending authority to bind the
+subject's current authority generation. No new policy is introduced.
+
+The real caller is `AssistantProposalStager.stage`, which verifies the actual
+provider receipt/turn, creates a current-profile mapper, and calls
+`LocalMemoryProposalService.stage_in_uow` in one SQLCipher UoW. Keep that path.
+The existing source receipt references are not themselves a new attestation that
+an arbitrary caller-supplied draft was derived from a provider response. The HMAC
+in this increment authenticates captured persistence, not approval or provenance.
+
+## Scope and data
+
+Add forward revision `0019_child_memory_proposal_auth` after
+`0018_owner_backup_page_index`. Add only
+`memory_proposal_child_authorities`, with immutable proposal/version identity:
+
+- proposal ID and proposal version, composite primary key;
+- household, child subject, child profile class, child authority generation;
+- current guardian ID and guardian relation generation;
+- exact child durable-memory consent receipt ID;
+- operation, audience, optional target memory ID/version;
+- capture time and a complete bounded `Commitment`.
+
+The captured child class is authenticated historical data. Current revalidation
+requires K2/N1 membership and the same child authority generation, not a new
+K2-to-N1 reapproval policy.
+
+All fields needed by the HMAC are server-loaded or from the exact frozen draft.
+The full draft and `ProposalContext` are authenticated without duplicating the
+memory body in the authority table. Canonicalize with the existing canonical
+contract encoding. Reuse `PrivateCommitmentService(keys.action_parameters)` with
+purpose `memory.child.proposal.authority.v1`; introduce no key slot or dependency.
+The strict frozen internal type is not a browser/provider wire DTO.
+
+Constrain positive generations/versions, K2/N1 profile classes, non-null child
+authority, valid JSON commitment, allowed child audiences, target/version pairing,
+UUID/time storage shape, and actual proposal foreign-key ownership. No current
+receipt/guardian backfill for old rows. Existing adult proposals have no side row.
+No record-authority table or append-only deletion policy is introduced here.
+Do not prohibit future authorized privacy deletion of proposal metadata.
+
+## Staging transaction
+
+For adult owner/adult profiles, preserve the current exact draft/context,
+idempotency, expiry, and result behavior.
+
+For K2/N1:
+
+1. Require active same-household child. Load the current same-household active
+   owner/adult guardian; missing, revoked, child-class, or cross-household guardian
+   denies before insertion.
+2. Require configured child consent and commitment authorities. Never accept a
+   caller-provided consent ID, guardian snapshot, or allow-child boolean.
+3. For create/replace, require non-working content and audience
+   `guardian_child` or `household_all`. Staging household_all is not child-safe
+   approval. For replacement, require the exact existing child target/version
+   using metadata only. Child-origin delete staging is denied in this increment;
+   its separate guardian deletion ceremony is not implemented by pending capture.
+4. Call `ConsentService.require_current_in_uow` using the same UoW and current
+   clock value. Require exact typed receipt, purpose, household, child, guardian,
+   guardian generation, granted/time validity. The service performs receipt HMAC
+   verification; no mocked or independently fabricated production receipt path.
+5. Freeze the full draft/context and the current authority snapshot. Persist the
+   proposal and side row atomically without a nested UoW or commit.
+6. On idempotent retry, require exact stored draft/context, authenticated original
+   snapshot, and exact equality with current child/guardian/receipt authority.
+   Do not update the snapshot, capture timestamp, or commitment. Missing legacy
+   side rows, changed receipt/generation, malformed commitment, or modified draft
+   deny. A new proposal/idempotency key may capture newly current authority.
+7. Preserve the existing proposal expiry duration; do not reinterpret the mapper's
+   15-minute expiry as the separate planned 30-day pending retention schedule.
+   An already-expired new draft must not leave a proposal or side row.
+
+Use immutable data-only values across `run_sync`. No SQLAlchemy row, cursor,
+closure, lazy object, or connected repository may escape the worker.
+
+## Prevent an incomplete approval path
+
+Until the next action-backed writer exists, the legacy direct
+`LocalMemoryProposalService.decide` denies K2/N1. Public
+`SqlMemoryRepository.create/replace/delete` also denies child targets; a
+hand-built `ApprovedMemory` or `AuthContext` is not child approval.
+Check the actual stored target subject for replacement/deletion, not only a
+caller-selected replacement subject. Adult behavior remains unchanged.
+
+This is an interim boundary, not the completed product. The next writer must use
+the real consumed guardian passkey in the existing atomic action coordinator,
+write record plus immutable version evidence together, and then enable authorized
+child reads/reapproval through the accepted shared metadata-first policy. Do not
+add a placeholder allow-child parameter or expose this pending snapshot as proof
+of final approval.
+
+## Compatibility and verification
+
+Preserve all prior async, expiry, owner-read, and guest PTT edits. Capture and audit
+the 206-path dirty baseline. No Git writes, dependencies, installs, live listeners,
+installed databases/credentials, provider, SSH, robot, recording, or VPN actions.
+
+Use real disposable SQLCipher and the real production identity/action-memory
+composition for positive capture tests. Verify the actual provider receipt ->
+current mapper -> AssistantProposalStager -> proposal/authority commit path.
+Use real HMAC-valid consent receipts; any test fixture seeding legacy child records
+must be explicitly named as fixture SQL, not a successful public approval path.
+
+Cover both child classes, adult compatibility, invalid audiences/working/delete,
+missing/expired/revoked/corrupt consent, inactive/wrong guardian, generation drift,
+retry preservation, changed draft, exact replacement target/version, atomic
+rollback and worker-boundary safety. Assert no memory record or approval grant is
+created by staging. Negative direct writer/decision tests must leave data unchanged.
+
+Advance package migration inventory, Makefile isolated-smoke assertions and
+latest-head fixtures only where they assert the current head. Preserve historical
+migration transition tests. Verify migration from 0018 with existing adult/legacy
+child data leaves that data unchanged and creates no invented authority rows.
+The downgrade must refuse to erase populated authority evidence; an empty table
+may be removed for a disposable migration test.
+
+## Follow-on boundary
+
+The parallel persistence/prepared/projection design artifacts map the next work:
+real action-backed approval/provider, full exact structured confirmation (the
+existing 256-character summary cannot show a 2,000-character claim), opaque
+approval discovery, explicit new-claim reapproval, versioned record evidence,
+metadata-first recall/export, and exact consent-revocation cancellation. Internal
+handle encoding and constructor wiring are implementation choices, not automatic
+major product decisions. Any actual new disclosure/retention policy must still
+be brought to the user.

## docs/superpowers/plans/2026-09-20-child-memory-proposal-authority.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/docs/superpowers/plans/2026-09-20-child-memory-proposal-authority.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-20-child-memory-proposal-authority.md
index e69de29..64e381a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-proposal-authority-review-before/docs/superpowers/plans/2026-09-20-child-memory-proposal-authority.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-20-child-memory-proposal-authority.md
@@ -0,0 +1,255 @@
+# Child Memory Proposal Authority Implementation Plan
+
+> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox syntax for tracking.
+
+**Goal:** Persist current consent/guardian-bound child proposal authority through
+the actual production stager, without enabling an unproved child approval path.
+
+**Architecture:** One proposal side table and a strict internal HMAC envelope are
+consumed by the existing transaction-owned memory staging service. Existing
+production identity consent and commitment services are passed explicitly from
+the runtime builder. Legacy direct child decisions/writes remain closed until
+the subsequent action-backed writer is implemented.
+
+**Tech Stack:** Existing Python 3.12, Pydantic, SQLAlchemy/SQLCipher, Alembic, pytest.
+
+## Global Constraints
+
+- No new consent, audience, retention, passkey, or disclosure policy.
+- No Git writes, dependencies, installs, live listeners, installed databases/credentials, provider, SSH, robot, recording, or VPN actions.
+- Use existing isolated worktree and preserve its 206-path dirty baseline.
+- Use apply_patch for authored local edits; no replacement of unrelated dirty work.
+- Reuse PrivateCommitmentService(keys.action_parameters), purpose memory.child.proposal.authority.v1; introduce no key slot or dependency.
+- Revision 0019_child_memory_proposal_auth follows 0018_owner_backup_page_index.
+- Add only memory_proposal_child_authorities; no unused record-authority table.
+- Full draft, context and current child/guardian/receipt snapshot are authenticated.
+- Keep the real AssistantProposalStager -> stage_in_uow call and one caller-owned UoW.
+- No snapshot backfill or idempotent rebinding to a newer guardian/receipt.
+- Child working, subject_private, household_adults, and child-origin delete staging are denied.
+- Staging household_all is not child-safe approval.
+- Preserve existing adult behavior and accepted episodic/replace expiry behavior.
+- Pending capture is not completed child approval, recall, export, reapproval, or browser support.
+
+## Task 1: Capture authority in the production staging transaction
+
+**Files**
+
+- Create apps/core/migrations/versions/0019_child_memory_proposal_auth.py.
+- Create apps/core/src/tuntun_core/services/memory/child_authority.py
+  (add minimal package initializer only if needed by the existing layout).
+- Modify apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py.
+- Modify apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py.
+- Modify apps/core/src/tuntun_core/bootstrap/action_memory.py.
+- Create tests/integration/memory/test_child_memory_proposal_authority.py.
+- Create tests/integration/storage/test_child_memory_proposal_authority_migration.py.
+- Create tests/unit/memory/test_child_authority.py for the real keyed envelope's
+  complete-draft/context/snapshot integrity contract and purpose/key separation.
+- Modify tests/integration/memory/test_sql_memory.py only for affected fixture
+  compatibility; preserve its accepted expiry assertions.
+- Modify tests/integration/data_lifecycle/test_export_delete.py only to give the
+  four affected child read/export cases explicitly named legacy SQL fixture
+  setup; preserve adult setup through the public repository.
+- Modify tests/integration/identity/test_production_container_wiring.py to
+  assert the proposal service receives the real consent/commitment dependencies.
+- Modify apps/core/pyproject.toml and Makefile migration inventory/head assertions.
+- Modify current-head assertions in tests/unit/test_package_smoke.py,
+  tests/security/test_scenario_guard.py,
+  tests/security/test_identity_negative_reachability.py,
+  tests/integration/deploy/test_core_macos_lifecycle.py,
+  tests/integration/storage/test_owner_action_sessions.py,
+  tests/integration/storage/test_migrations.py,
+  tests/integration/storage/test_durable_face_liveness.py, and
+  tests/integration/storage/test_enrolled_face_templates.py.
+  Preserve tests specifically exercising 0018 as a historical migration.
+
+**Interfaces**
+
+Consumes existing ConsentService.require_current_in_uow, ProposalContext,
+MemoryProposalDraft, AsyncUnitOfWorkProtocol, canonical_mapping_bytes,
+PrivateCommitmentService.commit_private, current typed Profile/ConsentReceipt.
+
+Produces strict internal ChildMemoryProposalAuthority with all design fields
+and MemoryChildAuthorityCommitments with commit_proposal/require_proposal:
+
+```python
+def commit_proposal(
+    self, draft: MemoryProposalDraft, context: ProposalContext,
+    authority: ChildMemoryProposalAuthority,
+) -> Commitment:
+    # Canonical payload excludes only the authority commitment itself.
+    return self._commitments.commit_private(
+        "memory.child.proposal.authority.v1",
+        canonical_mapping_bytes({
+            "draft": draft.model_dump(mode="json"),
+            "context": context.model_dump(mode="json"),
+            "authority": authority.model_dump(mode="json", exclude={"commitment"}),
+        }),
+    )
+```
+
+The strict type may separate unsigned fields from the signed envelope so callers
+never need a dummy commitment. Keep the same canonical payload and exact public
+helper names; no placeholder/sentinel commitment. Comparison validates the exact
+key ID/purpose/algorithm and uses constant-time digest equality.
+
+Extend LocalMemoryProposalService constructor with keyword-only configured child
+consent authority and MemoryChildAuthorityCommitments. Adult-only construction
+may omit them; attempting child staging without either fails closed. Production
+build_sqlcipher_action_memory_runtime always supplies both actual instances.
+
+- [x] **Step 1: Add a focused failing production-path capture test.**
+
+Reuse actual private SQLCipher/identity composition patterns from
+tests/integration/memory/test_sql_memory.py and provider receipt fixtures.
+The positive test must execute actual AssistantProposalStager, not a fake memory
+service or fake mapper. Its essential assertions are:
+
+```python
+result = await runtime.proposal_stager.stage(output, context)
+proposal_id, = result.memory_proposal_ids
+async with factory() as uow:
+    rows = await uow.run_sync(read_proposal_authority_rows)
+assert len(rows) == 1
+assert rows[0].proposal_id == proposal_id
+assert rows[0].subject_id == child.id
+assert rows[0].child_consent_receipt_id == current_consent.id
+assert rows[0].guardian_id == child.guardian_id
+assert rows[0].guardian_generation == child.guardian_generation
+assert rows[0].subject_authority_generation == child.authority_generation
+assert await count_memory_records(factory) == 0
+```
+
+Define all helpers locally with real SQL and immutable returned values. Test
+helper names above are descriptive test-only names, not new production APIs.
+Parameterize K2/N1. Record the pre-implementation failure: absent authority table
+or missing persisted proof, not an unrelated fixture/import error.
+
+- [x] **Step 2: Run RED and implement the table/envelope/staging wiring.**
+
+Run `.venv/bin/python -m pytest -q tests/integration/memory/test_child_memory_proposal_authority.py --tb=short`.
+Then add the forward migration and minimal code using this transaction order:
+
+```python
+# Inside stage_in_uow; all reads and writes use this exact uow.
+profile = await load_active_scoped_profile(uow, draft.household_id, draft.subject_id)
+if profile.profile_class in CHILD_PROFILE_CLASSES:
+    require_child_draft_scope(draft)
+    guardian = await load_current_active_adult_guardian(uow, profile)
+    receipt = await self._child_memory_consents.require_current_in_uow(
+        uow, profile.id, ConsentPurpose.CHILD_DURABLE_MEMORY, now,
+    )
+    snapshot = capture_exact_authority(draft, profile, guardian, receipt, now)
+    # Existing retry verifies stored HMAC and current authority, without updating it.
+    # New nonexpired proposal + signed snapshot are inserted together via run_sync.
+```
+
+The helper names in the algorithm are local implementation units, not required
+cross-task APIs. Use narrow typed helpers rather than returning DB rows.
+Keep original capture time for retries. Validate stored actor/context as well
+as draft equality. For replacements, select only target metadata, compare child,
+household, live row and exact expected version before staging.
+
+DDL must enforce the design's field invariants and refer to the real proposal,
+subject, household and consent rows using compatible existing keys. Reject any
+populated-table downgrade before dropping it; test empty downgrade separately.
+Use only current typed receipt data from the real consent service.
+
+- [x] **Step 3: Add negative/idempotency/rollback tests before each guard.**
+
+```python
+before = await read_exact_proposal_and_authority(factory, proposal_id)
+await replace_current_child_consent_through_identity_service()
+with pytest.raises(PermissionError):
+    await runtime.proposal_stager.stage(output, context)
+assert await read_exact_proposal_and_authority(factory, proposal_id) == before
+```
+
+Repeat for guardian generation/ID, child authority generation, guardian active
+state, modified draft, missing legacy snapshot, invalid commitment and expired
+consent. Add atomic rollback by raising after both inserts within the caller's
+UoW, then verify neither row survives. Verify no snapshot/row for expired new
+draft. Wrong child audiences/working/delete fail without writes.
+
+Do not rely only on fake consent responses. Unit tamper tests may use strict
+data values, but positive capture/retry/race paths retain real HMAC-verified SQL
+consent and real production composition. Add a focused worker-boundary assertion
+that the envelope read returns immutable data, with no DB-connected value.
+
+- [x] **Step 4: Close the legacy direct child decision/write paths.**
+
+Write failing child create/replace/delete/decide tests first. Use
+child-owned target rows seeded explicitly as legacy fixture data where necessary.
+The public APIs must deny before mutation for either child replacement payload
+or stored child target. Preserve adult positive paths.
+
+```python
+before = await read_legacy_child_row(factory, memory_id)
+with pytest.raises(PermissionError):
+    await repository.replace(memory_id, before.version, supplied_replacement)
+assert await read_legacy_child_row(factory, memory_id) == before
+```
+
+Apply the same exact subject-class guard in the existing transaction, before
+body changes or proposal status transitions. Add no bypass flag. Do not change
+accepted expiry calculations or replacement preservation.
+
+- [x] **Step 5: Integrate migration packaging and run GREEN.**
+
+Add the new migration's force-include mapping:
+
+```toml
+"migrations/versions/0019_child_memory_proposal_auth.py" = "tuntun_core/_migration_assets/migrations/versions/0019_child_memory_proposal_auth.py"
+```
+
+Advance only latest-head literals in Makefile and named test fixtures. Keep
+historical 0018-specific migration tests intact. Check source inventory without
+running wheel installation or live subprocess tests.
+
+Run:
+
+```bash
+.venv/bin/python -m pytest -q tests/integration/memory/test_child_memory_proposal_authority.py tests/integration/memory/test_sql_memory.py tests/integration/storage/test_child_memory_proposal_authority_migration.py tests/integration/storage/test_migrations.py tests/unit/providers/test_output_validator.py --tb=short
+.venv/bin/python -m ruff check apps/core/src/tuntun_core/services/memory/child_authority.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py apps/core/src/tuntun_core/bootstrap/action_memory.py apps/core/migrations/versions/0019_child_memory_proposal_auth.py
+.venv/bin/python -m mypy --strict apps/core/src/tuntun_core/services/memory/child_authority.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py
+```
+
+Run Ruff and format check on every changed Python file, plus proportionate safe
+packaging/head/production-wiring cases. If an existing test invokes install,
+listeners, external processes or forbidden boundaries, report it and select the
+safe source-contract portion; do not silently run it. Baseline is 100 passing
+memory/output-validator tests with one inherited LangChain warning.
+
+The parallel compatibility audit identifies six child fixtures in
+test_sql_memory.py and four in test_export_delete.py. Read
+.superpowers/sdd/child-memory-proposal-authority-compatibility-audit.md for exact
+case names. Run those four export nodes, the existing production action-memory
+wiring test, the source-only package smoke module, pure memory proposal property
+tests, and the single safe packaged-head graph check. Use the installed
+`.venv/bin/python -m pytest` directly; no environment synchronization or install.
+The whole deployment lifecycle file includes subprocess bootstrap tests and
+must not be run as a broad selection for this task.
+
+- [x] **Step 6: Self-review, report and independent task gate.**
+
+Write exact RED/GREEN commands, results, changed files and concerns to
+`.superpowers/sdd/child-memory-proposal-authority-task-1-report.md`.
+Do not commit. Controller generates the baseline-relative review package and
+dispatches a fresh reviewer for spec compliance and code quality.
+
+## Task 2: Integrated acceptance and preservation audit
+
+Task 1 is accepted by the independent rereview. RED chronology is recorded for
+positive capture, packaging, class transitions and the adult retry bypass; the
+report cannot retrospectively establish test-before-guard order for every original
+negative guard. Their real-composition behavior is covered by the final tests.
+Root's first combined run had one guest timeout; unchanged isolated and same-order
+143-case prefix reruns pass. The final gate must evaluate that disclosed evidence.
+
+- [x] Review the complete increment against the bounded design and accepted
+  production caller; resolve any findings with covering tests.
+- [x] Rerun root-selected safe integration/static checks on the final hashes.
+- [x] Verify unchanged HEAD/empty index, all unaffected prior dirty files, and
+  the accepted expiry/async behavior.
+- [x] Update the checkpoint, progress ledger and outer recovery handoff. Claim
+  only pending child proposal capture; retain the complete follow-on memory work
+  and unverified installed/home readiness. No reliable calendar ETA is inferred.
