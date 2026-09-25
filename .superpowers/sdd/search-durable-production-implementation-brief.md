# Durable production implementation — full integration in progress

2026-09-24. ROOT sequencing decision: implement the already specified complete
migration + codec + all mandatory repository reader/writer changes now, while
independent source work completes fixture lifetimes. This supersedes only the
embedded source-only/pre-dispatch sequencing hold for the six paths below.
It does NOT approve a partial activation, final acceptance, installed migration,
missing fixture compatibility, quiesce, audit lineage or a narrower end state.
The design is unchanged. Temporary worktree test failures remain visible and
must be resolved before accepting the full durable slice.

## Scope and ownership

Implement exactly these six paths; do not edit any other source:
- new apps/core/migrations/versions/0025_search_operation_subject_binding.py
- new apps/core/src/tuntun_core/adapters/sqlcipher/search_subject_bindings.py
- apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
- apps/core/pyproject.toml
- Makefile (only specified physical line100 assertion additions)
- tests/integration/search/test_search_status_schema.py (_CURRENT_HEAD only)

The full task code and exact reader map follow below, from frozen plan58147527.
ROOT owns test additions and all runtime; implementer is SOURCE-EDIT ONLY until
explicit finite test dispatch. Preserve actual beforeimages saved and verified
in .superpowers/sdd/durable-production-before/. Both proposed new files absent.
Keep original process guard unchanged; one original transaction for start,
sidecar before current, fail closed on all admitted read/removal paths, no erase
or public optional bypass. Never repair tests by fabricated subject/capture.

TDD: existing genuine missing-linkage baseline a14a3c41 has trueRED248f71
(DID NOT RAISE at projection, no setup/cleanup failure); ROOT is refreshing exact
baseline before dispatch. New comprehensive production/migration tests will be
added by ROOT, not omitted from acceptance. No final pass claimed from baseline
alone. No whole-suite run, dependency or wheel recipe execution authorized.

No Git writes, installs/sync/download, network/provider, credentials, installed
databases, listeners, native UI/authentication, robot or VPN. No unrelated edits
or cleanup/deletion. Use apply_patch. Existing worktree/dirty user state stays.
Report actual source changes, hash list, self-review, unrun gates and any
mismatches in .superpowers/sdd/search-durable-production-implementation-report.md.
Return concise source checkpoint; do not keep extending scope or run anything.

## Embedded requirements (sequencing hold overridden above; design unchanged)

# Durable Search Operation Subject Binding Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Persist and authenticate the exact admitted subject and held-process epoch in the original search start transaction, without claiming restart recovery or deletion completion.

**Architecture:** One empty-on-upgrade sidecar uses the already-retained budget commitment key under a new purpose. Mandatory admission projections authenticate that sidecar; actual start additionally checks its original async/sync transaction against the configured factory, native SQLCipher path guard and genuine acquired process lease. Existing owned route removal retains the sidecar because its current operation survives.

**Tech Stack:** Python `==3.12.*`, SQLCipher, SQLAlchemy/Alembic, existing contracts commitment framing and existing `.venv`; no dependencies added.

## Global Constraints

- SOURCE-ONLY evolving plan; not dispatch-ready until fixture/test and finite-gate sections are complete and ROOT freezes a hash.
- Required cwd: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
- Dependencies: accepted shared current-process capture/start binding16 and acquired CoreProcessLease identity, plus the actual final24 process-first implementation. Preserve that code; ROOT retains its final qualification decision (known five cleanup failures are not green). No new authority follows from this rebase.
- ROOT explicitly changed sequencing: search is `0025_search_operation_subject_binding` after actual `0024_installation_ownership`; owner lockout follows as0026. Neither proposed migration exists yet. No historical migration changes or branch-head merge workaround.
- No optional production or synthetic repository bypass; missing subject/process facts cannot start. Missing current/admission-index sidecar is unresolved, never guest/backfilled/current epoch.
- No quiesce, standalone sidecar erase, cascade delete, terminal-current writer, restart takeover, new installed identity producer or changed history retention.
- No Git writes, installs/sync/download, network/provider, credentials, installed databases, listeners, native UI/authentication, robot or VPN. ROOT owns all runtime until explicit future dispatch.
- Every proposed positive fixture uses the real shared context producer, actual handoff/start writer and actual SQLCipher original. Synthetic trusted identity inputs are declared fixture inputs, not installed recognition proof.
- Public status API remains unchanged. Persist no context/session ID, persona, identity decision, proof payload or transcript. Historical authentication does not renew identity expiry or require the subject to remain active.

---

## Task 1: One coherent durable admission slice

The activation unit is migration + authenticated repository reads/writes + exact
process/target wiring + positive fixture migration. Do not activate only the new
writer and leave read/removal paths trusting unauthenticated projections.

### Source constraints and read inventory

All status repository paths below mean
`apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py`.

- `start_in_uow`: claim actual permit; obtain exact original; validate process,
  subject expiry/current generation/deletion fence; allocate household; insert
  sidecar before current; advance original watermark. One commit/rollback.
- `verify_started_in_uow` → `_household`/`_prove`: mandatory authenticated linkage,
  no identity-expiry recheck on committed readback.
- `_household`, `_index`, `_validate_index_owner`, `_prove`: every admitted current
  and retained-index row, including a nonselected current, must authenticate.
- `bind_route_in_uow`: compare the new canonical route subject/generation to the
  admitted binding before index insertion. Later `_prove` repeats that comparison.
- `_route_current_snapshot` and `_route_index_inventory`: removal capture must
  reject missing/tampered admitted linkage, even when selection would choose a
  different route. Legacy index has no admitted operation and is not backfilled.
- `install_legacy_index_in_uow`: fresh installation requires empty sidecar too;
  existing admitted rows validate via the above paths, including reverse inventory.
- Existing owned route removal deletes its index but keeps current as `closing`.
  Sidecar therefore stays byte-for-byte unchanged. There is presently no production
  last-current deletion writer. This task adds no erase method: future real
  last-owner removal must delete sidecar in its own authentic transaction after
  exact source capture and before subject deletion, never by a cascade.

### Step 1: Add the migration and package registration

- [ ] Create `apps/core/migrations/versions/0025_search_operation_subject_binding.py`:

```python
from __future__ import annotations

from alembic import op

revision = "0025_search_operation_subject_binding"
down_revision = "0024_installation_ownership"
branch_labels = None
depends_on = None


def _blob_uuid(name: str) -> str:
    return (
        f"typeof({name})='blob' AND length({name})=16 "
        f"AND {name}<>X'00000000000000000000000000000000'"
    )


def upgrade() -> None:
    op.execute(
        "CREATE TABLE search_operation_subject_bindings ("
        "operation_id BLOB PRIMARY KEY NOT NULL,"
        "household_id BLOB NOT NULL REFERENCES search_status_household(household_id) "
        "ON DELETE RESTRICT,admission_sequence INTEGER NOT NULL,turn_id BLOB NOT NULL,"
        "binding_kind TEXT NOT NULL,subject_id TEXT REFERENCES subjects(id) ON DELETE RESTRICT,"
        "subject_authority_generation INTEGER,profile_class TEXT NOT NULL,"
        "process_epoch BLOB NOT NULL,admitted_at TEXT NOT NULL,"
        "integrity_key_id TEXT NOT NULL,integrity_hmac BLOB NOT NULL,"
        "UNIQUE(household_id,admission_sequence),"
        f"CHECK({_blob_uuid('operation_id')}),CHECK({_blob_uuid('household_id')}),"
        f"CHECK({_blob_uuid('turn_id')}),CHECK({_blob_uuid('process_epoch')}),"
        "CHECK(typeof(admission_sequence)='integer' AND admission_sequence>=1),"
        "CHECK(typeof(binding_kind)='text' AND binding_kind IN ('verified','guest')),"
        "CHECK(typeof(profile_class)='text' AND profile_class IN ('owner','adult','k2','n1','guest')),"
        "CHECK((binding_kind='guest' AND subject_id IS NULL "
        "AND subject_authority_generation IS NULL AND profile_class='guest') OR "
        "(binding_kind='verified' AND subject_id IS NOT NULL "
        "AND typeof(subject_id)='text' AND length(subject_id)=36 "
        "AND length(CAST(subject_id AS BLOB))=36 "
        "AND substr(subject_id,9,1)='-' AND substr(subject_id,14,1)='-' "
        "AND substr(subject_id,19,1)='-' AND substr(subject_id,24,1)='-' "
        "AND length(replace(subject_id,'-',''))=32 "
        "AND replace(subject_id,'-','') NOT GLOB '*[^0-9a-f]*' "
        "AND replace(subject_id,'-','')<>'00000000000000000000000000000000' "
        "AND subject_authority_generation IS NOT NULL "
        "AND typeof(subject_authority_generation)='integer' "
        "AND subject_authority_generation>=1 AND profile_class<>'guest')),"
        "CHECK(typeof(admitted_at)='text' AND length(admitted_at)=27 "
        "AND length(CAST(admitted_at AS BLOB))=27),"
        "CHECK(typeof(integrity_key_id)='text' AND length(integrity_key_id) BETWEEN 8 AND 128 "
        "AND integrity_key_id NOT GLOB '*[^A-Za-z0-9_.:-]*'),"
        "CHECK(typeof(integrity_hmac)='blob' AND length(integrity_hmac)=32))"
    )
    op.execute(
        "CREATE INDEX search_operation_subject_target ON search_operation_subject_bindings"
        "(household_id,subject_id,operation_id)"
    )
    op.execute(
        "CREATE TRIGGER search_operation_subject_no_update "
        "BEFORE UPDATE ON search_operation_subject_bindings "
        "BEGIN SELECT RAISE(ABORT,'search operation subject is immutable'); END"
    )
    op.execute(
        "CREATE TRIGGER search_operation_subject_owned_no_delete "
        "BEFORE DELETE ON search_operation_subject_bindings "
        "WHEN EXISTS(SELECT 1 FROM search_status_current WHERE operation_id=OLD.operation_id) "
        "OR EXISTS(SELECT 1 FROM search_status_route_index WHERE operation_id=OLD.operation_id) "
        "BEGIN SELECT RAISE(ABORT,'search operation subject still owned'); END"
    )


def downgrade() -> None:
    if op.get_bind().exec_driver_sql(
        "SELECT 1 FROM search_operation_subject_bindings LIMIT 1"
    ).first() is not None:
        raise RuntimeError("search_operation_subject_downgrade_has_evidence")
    op.execute("DROP TRIGGER search_operation_subject_owned_no_delete")
    op.execute("DROP TRIGGER search_operation_subject_no_update")
    op.execute("DROP INDEX search_operation_subject_target")
    op.execute("DROP TABLE search_operation_subject_bindings")
```

INTEGER checks refer to stored SQLite types, not pre-affinity Python input types.
Application parser below requires exact ints, including no bool. Migration never
marks status coverage complete or copies existing rows. Offline deployment must
separately hold its migration lease; downgrade cannot inspect a live producer.

Apply this exact source hunk only after migration0025 is authorized. The packaging
entry belongs to `[tool.hatch.build.targets.wheel.force-include]`. The Makefile
change is confined to physical line100's existing first `core-wheel-smoke`
Python command; keep its literal tab, single-quoted Python body, doubled shell
dollars and final continuation. No recipe execution or dependency operation is
authorized by this plan.

The table-membership and empty-sidecar assertions are inserted after the existing
empty-route-index assertion, which is **after** `lifecycle_tables` is populated
and **before** `db.close()`. The existing exact four-member `search_status_`
prefix set remains correct: `search_operation_subject_bindings` has a different
prefix. No coverage-complete assertion or sidecar backfill is added.

```diff
--- a/apps/core/pyproject.toml
+++ b/apps/core/pyproject.toml
@@ -79,4 +79,5 @@
 "migrations/versions/0022_owner_approval_evidence.py" = "tuntun_core/_migration_assets/migrations/versions/0022_owner_approval_evidence.py"
 "migrations/versions/0023_search_status_lifecycle.py" = "tuntun_core/_migration_assets/migrations/versions/0023_search_status_lifecycle.py"
 "migrations/versions/0024_installation_ownership.py" = "tuntun_core/_migration_assets/migrations/versions/0024_installation_ownership.py"
+"migrations/versions/0025_search_operation_subject_binding.py" = "tuntun_core/_migration_assets/migrations/versions/0025_search_operation_subject_binding.py"
 "src/tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c" = "tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c"
--- a/Makefile
+++ b/Makefile
@@ -100 +100 @@
-	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import importlib.util as u, json, os; from importlib.metadata import requires, version; from pathlib import Path; from uuid import UUID; assert u.find_spec("tuntun_testing") is None; from typer.testing import CliRunner; from tuntun_core.cli.main import app; import tuntun_core.cli.commands.simulate; from tuntun_core.adapters.sqlcipher import migrations as migration_module; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; from tuntun_core.adapters.sqlcipher.crypto import RecordCipher, RecordContext; assert "tuntun-contracts==0.1.0-beta.1" in (requires("tuntun-core") or []); assert version("tuntun-contracts") == "0.1.0b1"; config_path = migration_module._migration_config_path(); assert "_migration_assets" in config_path.parts; assert (config_path.parent / "migrations" / "versions" / "0003_biometric_template_enrollment_binding.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0004_authentication.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0005_memory.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0006_timers.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0007_privacy_post_response_jobs.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0008_prepared_mutations.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0009_lifecycle_action_results.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0010_production_webauthn.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0011_local_presence_recovery.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0012_managed_backups.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0013_restore_webauthn_challenge_compat.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0014_argon2id_human_credentials.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0015_owner_action_sessions.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0016_private_beta_child_trial_consent.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0017_failed_backup_creation.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0018_owner_backup_page_index.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0019_child_memory_proposal_auth.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0020_child_memory_record_auth.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0021_child_memory_locators.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0022_owner_approval_evidence.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0023_search_status_lifecycle.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0024_installation_ownership.py").is_file(); key = bytes(range(32)); db_path = Path(os.environ["TUNTUN_CORE_WHEEL_DB"]); migration_module.upgrade_encrypted(db_path, key, None); db = open_sqlcipher(db_path, key); assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [("0024_installation_ownership",)]; consent_schema = db.execute("SELECT sql FROM sqlite_master WHERE type=? AND name=?", ("table", "consent_receipts")).fetchone()[0]; assert "private_beta_child_trial" in consent_schema; assert "guardian_generation IS NOT NULL" in consent_schema; enrollment_columns = {row[1] for row in db.execute("PRAGMA table_info(enrollment_sessions)")}; template_columns = {row[1] for row in db.execute("PRAGMA table_info(biometric_templates)")}; memory_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_records)")}; proposal_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_proposals)")}; timer_columns = {row[1] for row in db.execute("PRAGMA table_info(timers)")}; privacy_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "privacy_post_response_%"))}; prepared_columns = {row[1] for row in db.execute("PRAGMA table_info(prepared_mutations)")}; lan_session_fk = {(row[2], row[3], row[4]) for row in db.execute("PRAGMA foreign_key_list(lan_admin_sessions)")}; lifecycle_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=?", ("table",))}; managed_backup_columns = {row[1] for row in db.execute("PRAGMA table_info(managed_backups)")}; assert "synthetic_template_id" in enrollment_columns; assert "enrollment_session_id" in template_columns; assert "content_json" in memory_columns; assert "confidence_micros" in proposal_columns; assert {"state", "claim_id", "announcement_receipt_id"} <= timer_columns; assert {"privacy_post_response_jobs", "privacy_post_response_component_jobs"} <= privacy_tables; assert {"admin_session_id", "owner_generation", "intent_commitment_hmac"} <= prepared_columns; assert ("admin_sessions", "admin_session_id", "id") in lan_session_fk; assert "lifecycle_action_results" in lifecycle_tables; assert "webauthn_credentials" in lifecycle_tables; assert "local_presence_receipts" in lifecycle_tables; assert "managed_backups" in lifecycle_tables; assert "managed_backup_profile_index" in lifecycle_tables; assert "backup_recovery_recipients" in lifecycle_tables; assert "memory_record_child_authorities" in lifecycle_tables; assert "child_memory_approval_locators" in lifecycle_tables; assert {name for name in lifecycle_tables if name.startswith("search_status_")} == {"search_status_coverage", "search_status_household", "search_status_current", "search_status_route_index"}; assert db.execute("SELECT singleton,projection_version,writer_protocol_version,state,admission_baseline,installed_route_count,installed_receipt_count FROM search_status_coverage").fetchall() == [(1, 1, 1, "incomplete", 0, None, None)]; assert db.execute("SELECT COUNT(*) FROM search_status_household").fetchone() == (0,); assert db.execute("SELECT COUNT(*) FROM search_status_current").fetchone() == (0,); assert db.execute("SELECT COUNT(*) FROM search_status_route_index").fetchone() == (0,); assert "content_indexed_at" in managed_backup_columns; db.close(); context = RecordContext(household_id=UUID(int=1), table="biometric_templates", row_id=UUID(int=2), purpose="voice-template", schema_version="1.0"); cipher = RecordCipher(bytes(range(32))); encrypted = cipher.encrypt(b"isolated-wheel-record-sentinel", context); assert cipher.decrypt(encrypted, context) == b"isolated-wheel-record-sentinel"; result = CliRunner().invoke(app, ["version"]); assert result.exit_code == 0 and result.stdout == "0.1.0-beta.1\n"; missing = CliRunner().invoke(app, ["simulate", "--scenario", "missing.yaml"]); assert missing.exit_code == 2 and missing.stdout == "" and missing.stderr == "simulation-extra-required\n"; models = CliRunner().invoke(app, ["models", "list"]); assert models.exit_code == 0; model_payload = json.loads(models.stdout); assert [entry["id"] for entry in model_payload] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
+	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import importlib.util as u, json, os; from importlib.metadata import requires, version; from pathlib import Path; from uuid import UUID; assert u.find_spec("tuntun_testing") is None; from typer.testing import CliRunner; from tuntun_core.cli.main import app; import tuntun_core.cli.commands.simulate; from tuntun_core.adapters.sqlcipher import migrations as migration_module; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; from tuntun_core.adapters.sqlcipher.crypto import RecordCipher, RecordContext; assert "tuntun-contracts==0.1.0-beta.1" in (requires("tuntun-core") or []); assert version("tuntun-contracts") == "0.1.0b1"; config_path = migration_module._migration_config_path(); assert "_migration_assets" in config_path.parts; assert (config_path.parent / "migrations" / "versions" / "0003_biometric_template_enrollment_binding.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0004_authentication.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0005_memory.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0006_timers.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0007_privacy_post_response_jobs.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0008_prepared_mutations.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0009_lifecycle_action_results.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0010_production_webauthn.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0011_local_presence_recovery.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0012_managed_backups.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0013_restore_webauthn_challenge_compat.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0014_argon2id_human_credentials.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0015_owner_action_sessions.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0016_private_beta_child_trial_consent.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0017_failed_backup_creation.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0018_owner_backup_page_index.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0019_child_memory_proposal_auth.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0020_child_memory_record_auth.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0021_child_memory_locators.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0022_owner_approval_evidence.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0023_search_status_lifecycle.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0024_installation_ownership.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0025_search_operation_subject_binding.py").is_file(); key = bytes(range(32)); db_path = Path(os.environ["TUNTUN_CORE_WHEEL_DB"]); migration_module.upgrade_encrypted(db_path, key, None); db = open_sqlcipher(db_path, key); assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [("0025_search_operation_subject_binding",)]; consent_schema = db.execute("SELECT sql FROM sqlite_master WHERE type=? AND name=?", ("table", "consent_receipts")).fetchone()[0]; assert "private_beta_child_trial" in consent_schema; assert "guardian_generation IS NOT NULL" in consent_schema; enrollment_columns = {row[1] for row in db.execute("PRAGMA table_info(enrollment_sessions)")}; template_columns = {row[1] for row in db.execute("PRAGMA table_info(biometric_templates)")}; memory_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_records)")}; proposal_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_proposals)")}; timer_columns = {row[1] for row in db.execute("PRAGMA table_info(timers)")}; privacy_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "privacy_post_response_%"))}; prepared_columns = {row[1] for row in db.execute("PRAGMA table_info(prepared_mutations)")}; lan_session_fk = {(row[2], row[3], row[4]) for row in db.execute("PRAGMA foreign_key_list(lan_admin_sessions)")}; lifecycle_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=?", ("table",))}; managed_backup_columns = {row[1] for row in db.execute("PRAGMA table_info(managed_backups)")}; assert "synthetic_template_id" in enrollment_columns; assert "enrollment_session_id" in template_columns; assert "content_json" in memory_columns; assert "confidence_micros" in proposal_columns; assert {"state", "claim_id", "announcement_receipt_id"} <= timer_columns; assert {"privacy_post_response_jobs", "privacy_post_response_component_jobs"} <= privacy_tables; assert {"admin_session_id", "owner_generation", "intent_commitment_hmac"} <= prepared_columns; assert ("admin_sessions", "admin_session_id", "id") in lan_session_fk; assert "lifecycle_action_results" in lifecycle_tables; assert "webauthn_credentials" in lifecycle_tables; assert "local_presence_receipts" in lifecycle_tables; assert "managed_backups" in lifecycle_tables; assert "managed_backup_profile_index" in lifecycle_tables; assert "backup_recovery_recipients" in lifecycle_tables; assert "memory_record_child_authorities" in lifecycle_tables; assert "child_memory_approval_locators" in lifecycle_tables; assert {name for name in lifecycle_tables if name.startswith("search_status_")} == {"search_status_coverage", "search_status_household", "search_status_current", "search_status_route_index"}; assert db.execute("SELECT singleton,projection_version,writer_protocol_version,state,admission_baseline,installed_route_count,installed_receipt_count FROM search_status_coverage").fetchall() == [(1, 1, 1, "incomplete", 0, None, None)]; assert db.execute("SELECT COUNT(*) FROM search_status_household").fetchone() == (0,); assert db.execute("SELECT COUNT(*) FROM search_status_current").fetchone() == (0,); assert db.execute("SELECT COUNT(*) FROM search_status_route_index").fetchone() == (0,); assert db.execute("SELECT COUNT(*) FROM search_operation_subject_bindings").fetchone() == (0,); assert "search_operation_subject_bindings" in lifecycle_tables; assert "content_indexed_at" in managed_backup_columns; db.close(); context = RecordContext(household_id=UUID(int=1), table="biometric_templates", row_id=UUID(int=2), purpose="voice-template", schema_version="1.0"); cipher = RecordCipher(bytes(range(32))); encrypted = cipher.encrypt(b"isolated-wheel-record-sentinel", context); assert cipher.decrypt(encrypted, context) == b"isolated-wheel-record-sentinel"; result = CliRunner().invoke(app, ["version"]); assert result.exit_code == 0 and result.stdout == "0.1.0-beta.1\n"; missing = CliRunner().invoke(app, ["simulate", "--scenario", "missing.yaml"]); assert missing.exit_code == 2 and missing.stdout == "" and missing.stderr == "simulation-extra-required\n"; models = CliRunner().invoke(app, ["models", "list"]); assert models.exit_code == 0; model_payload = json.loads(models.stdout); assert [entry["id"] for entry in model_payload] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
```

Do not execute that wheel recipe in this task. Its packaging/assertion text is
tested with source assertions, not a dependency build/install or broader release.
Update `_CURRENT_HEAD` in `tests/integration/search/test_search_status_schema.py`
to0025; keep its historical `_HEAD=0023` and0023 schema expectations unchanged.

### Step 2: Authenticated sidecar codec/repository

- [ ] Create `apps/core/src/tuntun_core/adapters/sqlcipher/search_subject_bindings.py`:

```python
from __future__ import annotations

import base64
import hmac
import re
from dataclasses import dataclass
from datetime import datetime
from typing import cast
from uuid import UUID

from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.search import SearchRouteAuthorization
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.search.status_lifecycle import SearchOperationKey
from tuntun_core.services.search.subject_binding import SearchSubjectSnapshot
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_PURPOSE = "search.operation-subject-binding.v1"
_FIELDS = (
    "operation_id", "household_id", "admission_sequence", "turn_id", "binding_kind",
    "subject_id", "subject_authority_generation", "profile_class", "process_epoch",
    "admitted_at", "integrity_key_id", "integrity_hmac",
)


def _require(ok: bool) -> None:
    if not ok:
        raise PermissionError("search_operation_subject_unavailable")


def _uuid(value: object) -> UUID:
    _require(type(value) is bytes and len(cast(bytes, value)) ==16)
    result = UUID(bytes=cast(bytes, value))
    _require(result.int !=0)
    return result


def _positive(value: object) -> int:
    _require(type(value) is int and 1 <= cast(int, value) <= (1 <<63)-1)
    return cast(int, value)


@dataclass(frozen=True, slots=True)
class SearchOperationSubjectBinding:
    key: SearchOperationKey
    turn_id: UUID
    kind: str
    subject_id: UUID | None
    generation: int | None
    profile_class: ProfileClass
    process_epoch: UUID
    admitted_at: datetime


class SqlSearchSubjectBindings:
    def __init__(self, evidence: BudgetEvidenceService) -> None:
        if type(evidence) is not BudgetEvidenceService:
            raise TypeError("exact_budget_evidence_required")
        root, key_id = evidence._root, evidence._key_id
        if (
            type(root) is not bytes or len(root) !=32 or type(key_id) is not str
            or re.fullmatch(r"[A-Za-z0-9_.:-]{8,128}", key_id) is None
        ):
            raise ValueError("search_operation_subject_key_invalid")
        self._root, self._key_id = root, key_id

    def _mac(self, values: tuple[object, ...]) -> bytes:
        # Decimal strings preserve the full signed64 range beyond JSON's safe
        # integer range. Every persisted field except the MAC is authenticated.
        body = {
            name: value.hex() if type(value) is bytes else str(value) if type(value) is int else value
            for name, value in zip(_FIELDS[:-1], values, strict=True)
        }
        commitment = commit_private(
            self._root, self._key_id, _PURPOSE, canonical_mapping_bytes(body)
        )
        return base64.b64decode(commitment.value_b64, validate=True)

    def insert(
        self, tx: UnitOfWorkProtocol, *, key: SearchOperationKey,
        subject: SearchSubjectSnapshot, epoch: UUID, admitted_at: datetime,
    ) -> None:
        _require(type(subject) is SearchSubjectSnapshot and type(epoch) is UUID and epoch.int !=0)
        _require(subject.household_id ==key.household_id)
        values: tuple[object, ...] = (
            key.operation_id.bytes, key.household_id.bytes, key.admission_sequence,
            subject.turn_id.bytes, subject.kind,
            None if subject.subject_id is None else str(subject.subject_id),
            subject.subject_authority_generation, subject.profile_class.value, epoch.bytes,
            utc_storage(admitted_at), self._key_id,
        )
        tx.exec_driver_sql(
            "INSERT INTO search_operation_subject_bindings (" + ",".join(_FIELDS) + ") "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", (*values, self._mac(values)),
        )
        self.require(tx, key=key, turn_id=subject.turn_id, admitted_at=admitted_at)

    def require(
        self, tx: UnitOfWorkProtocol, *, key: SearchOperationKey, turn_id: UUID,
        admitted_at: datetime | None, route: SearchRouteAuthorization | None = None,
    ) -> SearchOperationSubjectBinding:
        raw = tx.exec_driver_sql(
            "SELECT " + ",".join(_FIELDS) +
            " FROM search_operation_subject_bindings WHERE operation_id=?",
            (key.operation_id.bytes,),
        ).one_or_none()
        _require(raw is not None)
        assert raw is not None
        values = tuple(raw)
        try:
            operation, household = _uuid(values[0]), _uuid(values[1])
            sequence, turn = _positive(values[2]), _uuid(values[3])
            kind, subject_raw, generation = values[4:7]
            _require(type(kind) is str and kind in {"verified", "guest"})
            _require(type(values[7]) is str)
            profile_class = ProfileClass(values[7])
            epoch = _uuid(values[8])
            _require(type(values[9]) is str)
            admitted = parse_utc_storage(values[9])
            _require(utc_storage(admitted) ==values[9])
            _require(type(values[10]) is str and values[10] ==self._key_id)
            _require(type(values[11]) is bytes and len(values[11]) ==32)
            subject_id = None
            if kind =="guest":
                _require(subject_raw is None and generation is None and profile_class is ProfileClass.GUEST)
            else:
                _require(type(subject_raw) is str)
                subject_id = UUID(subject_raw)
                _require(subject_id.int !=0 and str(subject_id) ==subject_raw)
                generation = _positive(generation)
                _require(profile_class is not ProfileClass.GUEST)
            _require(hmac.compare_digest(values[11], self._mac(values[:-1])))
            observed_key = SearchOperationKey(household, operation, sequence)
            _require(observed_key ==key and turn ==turn_id)
            _require(admitted_at is None or admitted ==admitted_at)
            if route is not None:
                _require(
                    kind =="verified" and route.subject_id ==subject_id
                    and route.subject_authority_generation ==generation
                    and route.household_id ==household and route.turn_id ==turn
                    and route.issued_at >=admitted
                )
        except (ValueError, TypeError, OverflowError) as error:
            raise PermissionError("search_operation_subject_unavailable") from error
        return SearchOperationSubjectBinding(
            observed_key, turn, kind, subject_id, cast(int | None, generation),
            profile_class, epoch, admitted,
        )
```

The configured key source is the actual `BudgetEvidenceService` already retained
by the status repository before task1 keys are loaded. Copying its immutable root
bytes/key ID into the private codec freezes that configured verifier. Unknown key
ID fails closed. This does not add key rotation or discard old keys; deployments
already must retain the budget evidence key for existing accounting history.
The later caller-supplied `compose_controlled_search(commitment_root=...)` is not
the sidecar key source. There is no public signing/erase endpoint.

### Steps 3–4: Existing process-first dependency — no activation edits

These steps are already implemented by the process-first slice. Do not recreate
the protocol, guard, bridge fields/methods, container checks, fixture process
roots or native-custody lists. The exact final24 snapshot is
`.superpowers/sdd/search-process-binding-final.sha256` (manifest SHA256
efc209959e800c6dc98c01fb38709c4ab89106228c5c9eb7f5a052e19b953d64).

Consume these actual interfaces unchanged:

- `apps/core/src/tuntun_core/services/search/subject_binding.py::SearchProcessBindingPort.require_start(self, original: object, transaction: UnitOfWorkProtocol, *, epoch: UUID) -> None`.
- `apps/core/src/tuntun_core/bootstrap/search_process_binding.py::_SearchProcessBinding(*, lease: CoreProcessLease, factory: AsyncUnitOfWorkFactory, database: Path, epoch: UUID)`.
- `apps/core/src/tuntun_core/services/search/status_writes.py::_SearchStatusBridge._configure_process_binding(binding)` is one-shot before an operation slot; `_require_start_process(permit, transaction)` extracts the retained genuine original and rechecks the worker around native verification. `_WorkerFacet.require_start_process` forwards to it.
- `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py::start_in_uow` already calls `self._status.require_start_process(ownership, uow)` immediately after `subject_for_start`. Keep exactly one such call.
- `apps/core/src/tuntun_core/bootstrap/container.py` already wires the single production bridge to the actual acquired lease/factory/configured database/epoch, and checks receiving roots in composition and installation. Preserve its explicit receiver-bridge None narrowing before dereference.
- `tests/integration/search/test_search_status_budget_writes.py::_Database` owns `path`, `process_lease`, `process_epoch`, `additional_factories`, `additional_cleanup_tasks`, and `additional_cleanup_errors`. Preserve the real strong custody and terminal shutdown ordering. A capture session's cleanup must use those existing lists.

The target proof uses the original AsyncUnitOfWork, exact factory executor/lock,
UnitOfWork/native terminal/path guard and main database path, without a second
connection or engine-URL inference. Genuine acquired-instance custody is not
restart takeover, readiness or immunity to arbitrary private descriptor abuse.
There is no new registration, acquisition, process epoch or optional fallback in
this durable plan. An existing bridge-only probe that never calls the real
repository start must not be converted into fake process/subject authority.

### Step 5: Mandatory repository writes and reads

Import `SqlSearchSubjectBindings` and initialize
`self._subject_bindings = SqlSearchSubjectBindings(budget_evidence)` in the existing
repository constructor. Add this helper (with `SearchRouteAuthorization` already
imported):

```python
    def _require_subject_binding(
        self, uow: UnitOfWorkProtocol, row: _StatusRow,
        route: SearchRouteAuthorization | None = None,
    ) -> None:
        if row.key is not None:
            self._subject_bindings.require(
                uow, key=row.key, turn_id=row.turn_id,
                admitted_at=row.admitted_at, route=route,
            )
```

Immediately after the **already-existing** `require_start_process` call, before
coverage/sequence allocation, add only this mandatory missing-subject denial:

```python
        if subject is None:
            raise PermissionError("search_subject_binding_required")
```

Keep the existing same-writer subject/deletion/expiry checks intact. Add the
sidecar table to the operation-ID collision loop. After inserting a new household
when needed and immediately before inserting current, insert:

```python
        self._subject_bindings.insert(
            uow, key=key, subject=subject, epoch=ownership._process_epoch,
            admitted_at=admitted_at,
        )
```

The return candidate and all exact original acknowledgment code remain unchanged.
Failure at sidecar/current/watermark/candidate must roll back the entire original;
do not compensate with a second transaction or clear uncertain native ownership.

Apply these exact read insertions:

1. `_household`: after parsing `current = _status_row(...)`, call
   `self._require_subject_binding(uow, current)` before comparing its key/pointer.
2. `_index`: remove its `@staticmethod`, add `self` as first parameter, replace
   its return with the complete body tail below.

```python
        if raw is None:
            return None
        indexed = _status_row(raw, now, current=False)
        self._require_subject_binding(uow, indexed)
        return indexed
```

3. `_validate_index_owner`: first statement
   `self._require_subject_binding(uow, row)`.
4. `_prove`: immediately after loading optional canonical `route`, call
   `self._require_subject_binding(uow, row, route)`.
5. `bind_route_in_uow`: immediately after loading the new canonical route, call
   `self._require_subject_binding(uow, current, route)` before `_require_route_input`.
6. `_route_current_snapshot` and `_route_index_inventory`: remove `@staticmethod`
   and add `self`. Immediately after each `parsed = _status_row(...)` call, add
   `self._require_subject_binding(uow, parsed)`.
7. `install_legacy_index_in_uow`: add `"search_operation_subject_bindings"` to the
   initial empty-table loop only. Do not change coverage counts or initialize old
   sidecars in its legacy import path.

Every insertion is a validation call; no old row or evidence is rewritten.
`_prove` deliberately does not check current subject active/revocation/expiry:
the authenticated historical binding and canonical route equality are what it
proves. Missing key/sidecar, unknown MAC key, invalid null/type group, changed
MAC/epoch/turn/sequence/subject or route mismatch deny.

### Lifecycle retention boundary

Do not add a delete method. Existing `remove_route_source_in_uow` keeps current
and therefore keeps the sidecar. Its pre/post `_household`/`_prove` calls now
authenticate it; the SQL trigger additionally prevents deletion while any current
or route-index projection owns the operation. The future actual last-owner writer
must perform explicit sidecar deletion inside its authentic source-removal commit.
That future writer is not supplied or bypassed here. Safe downgrade requires zero
sidecars, even if an administrator has independently removed projections.

### Step 6: Connected production admission and authentication tests

The process baseline is now an unchanged three-case **compatibility** gate, not
durable-storage RED. Its released-lease and wrong-target cases already pass against
the process-first implementation. Do not rerun or recount their historical RED as
evidence for this new persistence requirement.

Before any durable production change, add the following standalone existing-API
regression at `tests/integration/search/test_search_durable_subject_binding_baseline.py`.
It creates a genuine current operation through actual production guest capture and
the held/configured original writer. It does not import a proposed codec/table API.
