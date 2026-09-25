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
On current schema the sidecar does not exist; on upgraded schema it removes only
the scratch operation's sidecar after authentic start, explicitly as corruption.
The existing projection reader must refuse missing linkage without mutating any
table. Expected pre-change failure is **DID NOT RAISE PermissionError at select**,
not an import, missing-table, process guard, setup or cleanup failure. Preserve raw
baseline provenance before adapting any fixture.

```python
from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest
from tuntun_core.services.context_builder import ContextBuilder
from tuntun_core.services.persona_builder import PersonaBuilder
from tuntun_core.services.personalized_turn_context import (
    PersonalizedTurnContextProvider, SessionLanguageRegistry, TranscribedTurn,
)

from tests.integration.search.test_search_process_binding_baseline import (
    _Guest, _NoNetwork, _NoProfiles, _production_case, _snapshot, route_clock,
)

__all__ = ["route_clock"]
pytestmark = pytest.mark.asyncio


async def test_genuine_preroute_current_without_subject_linkage_is_not_projectable(
    tmp_path, route_clock
):
    async with _production_case(tmp_path, route_clock) as (production, factory):
        identity, profiles, network = _Guest(route_clock), _NoProfiles(), _NoNetwork()
        runtime = production.compose_controlled_search(
            identity=identity, profiles=profiles, citation_head_transport=network,
            source_resolver=network, commitment_root=b"s" * 32,
            commitment_key_id="durable-linkage-baseline-v1",
        )
        sessions = production.session_manager
        privacy = production.privacy_post_response.authority
        privacy.reopen_after_verified_owner(privacy.observe_closed_for_verified_owner())
        provider = PersonalizedTurnContextProvider(
            sessions, identity, profiles, SessionLanguageRegistry(),
            ContextBuilder(PersonaBuilder.from_directory(Path("prompts"))), route_clock,
            search_subjects=runtime.workflow._authority_provider,
        )
        sessions.register_session_ended_handler(provider.on_session_ended)
        admission = await sessions.open(uuid4(), uuid4(), context_session_id=uuid4())
        context = await provider.prepare(admission.turn_id, TranscribedTurn("hello", "en"))
        handoff = runtime.workflow._handoff
        record = handoff.begin(admission.turn_id, provider_context=context)
        permit = handoff.status_start(record)
        assert permit._subject.kind == "guest" and permit._subject.subject_id is None
        production.core_process_lease.require_held()
        await runtime.workflow._start_status(record, ownership=permit)
        assert record.status.acknowledgment == "committed"
        key = record.status.cursor.key

        def remove_only_scratch_link_if_present(tx):
            table = tx.exec_driver_sql(
                "SELECT 1 FROM sqlite_master WHERE type='table' "
                "AND name='search_operation_subject_bindings'"
            ).first()
            if table is not None:
                # Deliberate scratch corruption, never a production erase API.
                tx.exec_driver_sql("DROP TRIGGER search_operation_subject_owned_no_delete")
                assert tx.exec_driver_sql(
                    "DELETE FROM search_operation_subject_bindings WHERE operation_id=?",
                    (key.operation_id.bytes,),
                ).rowcount == 1
            assert tx.exec_driver_sql(
                "SELECT operation_id FROM search_status_current WHERE household_id=?",
                (admission.household_id.bytes,),
            ).scalar_one() == key.operation_id.bytes

        async with factory() as original:
            await original.run_sync(remove_only_scratch_link_if_present)
            await original.commit()
        assert original.terminal_release_complete
        before = await _snapshot(factory)
        def select_for_denial(tx):
            # Custom evidence stays inside the original worker; return None.
            production._search_status_repository.select_in_uow(
                tx, household_id=admission.household_id,
            )

        async with factory() as reader:
            with pytest.raises(PermissionError, match="^search_operation_subject_unavailable$"):
                await reader.run_sync(select_for_denial)
            await reader.rollback()
        assert reader.terminal_release_complete
        assert reader.transaction_outcome.state == "rolled_back"
        assert await _snapshot(factory) == before
        production.core_process_lease.require_held()
```

ROOT wrote this standalone baseline with import/wrapping/docstring-only changes:
`tests/integration/search/test_search_durable_subject_binding_baseline.py`, SHA256
`a14a3c41486b9579a43f3191ceea02727007fa1983035e7a21121ca2bad57975`.
The actual file additionally keeps custom selection evidence inside a synchronous
worker callback returning None, as reflected below. ROOT observed genuine **TRUE
RED** at the intended select expectation: terminal248f71/session39193, exit1,
one failure/one warning in1.15s, DID NOT RAISE PermissionError. Setup, actual start
and read were reached without setup or cleanup failure. Raw provenance:
`.superpowers/sdd/search-durable-baseline-root-terminal.json`; one-file Ruffe6a1e9
and formatbab9b6 passed. This baseline result authorizes no durable activation.
The existing actual production fixture owns its lifetime-only shutdown; this test
never calls a fake search completion or changes the original baseline module.

Create `tests/integration/search/test_search_durable_subject_binding.py`:

```python
from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError
from tuntun_contracts.identity import IdentityDecision, IdentityStatus
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.adapters.sqlcipher.search_subject_bindings import SqlSearchSubjectBindings
from tuntun_core.domain.profile import Profile, ProfileClass
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.context_builder import ContextBuilder
from tuntun_core.services.persona_builder import PersonaBuilder
from tuntun_core.services.personalized_turn_context import (
    PersonalizedTurnContextProvider, SessionLanguageRegistry, TranscribedTurn,
)
from tests.identity_support import StaticTask1IdentityKeyProvider
from tests.integration.identity.test_profile_consent_migration import _insert_household
from tests.integration.search.test_search_process_binding_baseline import (
    _Guest, _NoNetwork, _NoProfiles, _production_case, _snapshot, route_clock,
)

__all__ = ["route_clock"]
pytestmark = pytest.mark.asyncio


class _Verified:
    def __init__(self, subject, clock):
        self.subject, self.clock = subject, clock

    async def require_current_for_turn(self, turn_id):
        return IdentityDecision(
            status=IdentityStatus.VERIFIED, subject_id=self.subject,
            reason_code="synthetic-trusted-identity-input",
            expires_at=self.clock.now() + timedelta(seconds=30),
        )


async def _profile(factory, clock):
    household, subject = uuid4(), uuid4()
    keys = StaticTask1IdentityKeyProvider().current_keys()
    crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
    now = clock.now()
    adult = Profile(
        id=subject, household_id=household, guardian_id=None, guardian_generation=0,
        profile_class=ProfileClass.ADULT,
        encrypted_display_label=crypto.seal_display_label(household, subject, 1, "Synthetic adult"),
        encrypted_persona_traits=None, current_consent_receipt_ids=(), active=True,
        authority_generation=1, version=1, next_reenrollment_reminder_at=None,
        created_at=now, updated_at=now, revoked_at=None,
    )
    async with factory() as original:
        await original.run_sync(lambda tx: _insert_household(tx, household, now))
        await original.profiles.insert(adult)
        await original.commit()
    return adult


@asynccontextmanager
async def _case(tmp_path, clock, *, verified=True):
    async with _production_case(tmp_path, clock) as (production, factory):
        adult = await _profile(factory, clock) if verified else None
        identity = _Verified(adult.id, clock) if adult is not None else _Guest(clock)
        profiles = production.task1_identity.identity_services.profiles if verified else _NoProfiles()
        network = _NoNetwork()
        runtime = production.compose_controlled_search(
            identity=identity, profiles=profiles, citation_head_transport=network,
            source_resolver=network, commitment_root=b"s" * 32,
            commitment_key_id="durable-search-test-v1",
        )
        sessions = production.session_manager
        privacy = production.privacy_post_response.authority
        privacy.reopen_after_verified_owner(privacy.observe_closed_for_verified_owner())
        provider = PersonalizedTurnContextProvider(
            sessions, identity, profiles, SessionLanguageRegistry(),
            ContextBuilder(PersonaBuilder.from_directory(Path("prompts"))), clock,
            search_subjects=runtime.workflow._authority_provider,
        )
        sessions.register_session_ended_handler(provider.on_session_ended)
        admission = await sessions.open(
            adult.household_id if adult is not None else uuid4(), uuid4(), context_session_id=uuid4(),
        )
        context = await provider.prepare(admission.turn_id, TranscribedTurn("hello", "en"))
        workflow = runtime.workflow
        record = workflow._handoff.begin(admission.turn_id, provider_context=context)
        permit = workflow._handoff.status_start(record)
        yield SimpleNamespace(
            production=production, factory=factory, adult=adult, workflow=workflow,
            record=record, permit=permit, admission=admission, clock=clock,
            repository=production._search_status_repository,
        )


async def _start(c):
    await c.workflow._start_status(c.record, ownership=c.permit)
    assert c.record.status.acknowledgment == "committed"
    assert c.record.status.cursor is not None


async def _binding_row(c):
    async with c.factory() as original:
        return await original.run_sync(lambda tx: tuple(tx.exec_driver_sql(
            "SELECT * FROM search_operation_subject_bindings WHERE operation_id=?",
            (c.record.status.cursor.key.operation_id.bytes,),
        ).one()))


async def _select(c):
    def select_and_assert(tx):
        # SearchStatusEvidence is not an allowed native worker result.
        evidence = c.repository.select_in_uow(tx, household_id=c.admission.household_id)
        assert evidence is not None
        assert evidence.operation_key == c.record.status.cursor.key
        assert evidence.phase == "starting"
        # Implicit None: no custom object or side-channel leaves this worker.

    async with c.factory() as original:
        await original.run_sync(select_and_assert)
        await original.rollback()
    assert original.terminal_release_complete
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete


@pytest.mark.parametrize("verified", [True, False])
async def test_actual_start_commits_authenticated_subject_current_and_watermark(
    tmp_path, route_clock, verified
):
    async with _case(tmp_path, route_clock, verified=verified) as c:
        await _start(c)
        row = await _binding_row(c)
        key = c.record.status.cursor.key
        assert row[:4] == (
            key.operation_id.bytes, key.household_id.bytes, key.admission_sequence,
            c.admission.turn_id.bytes,
        )
        assert row[4:8] == (
            ("verified", str(c.adult.id), 1, "adult") if verified else ("guest", None, None, "guest")
        )
        assert row[8] == c.permit._process_epoch.bytes
        assert len(row[11]) == 32
        await _select(c)  # Exact key/phase assertions run inside the original worker.
        async with c.factory() as original:
            pointer = await original.run_sync(lambda tx: tuple(tx.exec_driver_sql(
                "SELECT last_sequence,current_operation_id,current_sequence "
                "FROM search_status_household WHERE household_id=?", (key.household_id.bytes,),
            ).one()))
        assert pointer == (key.admission_sequence, key.operation_id.bytes, key.admission_sequence)


async def test_current_insert_failure_rolls_back_subject_and_sequence(tmp_path, route_clock):
    async with _case(tmp_path, route_clock) as c:
        async with c.factory() as original:
            await original.run_sync(lambda tx: tx.exec_driver_sql(
                "CREATE TRIGGER synthetic_current_failure BEFORE INSERT ON search_status_current "
                "BEGIN SELECT RAISE(ABORT,'synthetic current insertion failure'); END"
            ))
            await original.commit()
        before = await _snapshot(c.factory)
        with pytest.raises(IntegrityError, match="synthetic current insertion failure"):
            await c.workflow._start_status(c.record, ownership=c.permit)
        assert c.record.status.acknowledgment == "rolled_back"
        assert c.record.status.cursor is None
        assert await _snapshot(c.factory) == before


@pytest.mark.parametrize("damage", ["missing", "mac", "epoch", "turn", "key_id"])
async def test_admitted_projection_rejects_missing_or_tampered_binding(
    tmp_path, route_clock, damage
):
    async with _case(tmp_path, route_clock) as c:
        await _start(c)
        operation = c.record.status.cursor.key.operation_id.bytes

        def damage_private_database(tx):
            # Adversarial scratch-data corruption, not a repository erase path.
            if damage == "missing":
                tx.exec_driver_sql("DROP TRIGGER search_operation_subject_owned_no_delete")
                tx.exec_driver_sql(
                    "DELETE FROM search_operation_subject_bindings WHERE operation_id=?", (operation,),
                )
            else:
                tx.exec_driver_sql("DROP TRIGGER search_operation_subject_no_update")
                column, value = {
                    "mac": ("integrity_hmac", b"x" * 32),
                    "epoch": ("process_epoch", uuid4().bytes),
                    "turn": ("turn_id", uuid4().bytes),
                    "key_id": ("integrity_key_id", "unknown-test-key"),
                }[damage]
                tx.exec_driver_sql(
                    f"UPDATE search_operation_subject_bindings SET {column}=? WHERE operation_id=?",
                    (value, operation),
                )

        async with c.factory() as original:
            await original.run_sync(damage_private_database)
            await original.commit()
        before = await _snapshot(c.factory)
        with pytest.raises(PermissionError, match="search_operation_subject_unavailable"):
            await _select(c)
        assert await _snapshot(c.factory) == before


async def test_committed_readback_authenticates_history_without_renewing_identity(
    tmp_path, route_clock
):
    async with _case(tmp_path, route_clock) as c:
        await _start(c)
        binding = await _binding_row(c)
        c.clock.advance(31)
        async with c.factory() as original:
            await original.run_sync(lambda tx: tx.exec_driver_sql(
                "UPDATE subjects SET authority_generation=authority_generation+1,active=0 WHERE id=?",
                (str(c.adult.id),),
            ))
            await original.commit()
        await _select(c)  # Historical key/phase authenticated without renewing identity.
        assert await _binding_row(c) == binding
        async with c.factory() as original:
            await original.run_sync(lambda tx: c.repository.verify_started_in_uow(
                tx, key=c.record.status.cursor.key, household_id=c.admission.household_id,
                operation_id=c.record.status.cursor.key.operation_id, turn_id=c.admission.turn_id,
                context_session_id=c.admission.context_session_id,
                admitted_at=c.permit._admitted_at,
            ))


async def test_unknown_retained_mac_root_does_not_authenticate_existing_binding(
    tmp_path, route_clock
):
    async with _case(tmp_path, route_clock) as c:
        await _start(c)
        wrong = SqlSearchSubjectBindings(BudgetEvidenceService(
            b"z" * 32, c.repository._budget_evidence._key_id, route_clock,
        ))
        def require_wrong_root(tx):
            # The negative oracle must be the codec refusal, not rejection of a
            # SearchOperationSubjectBinding returned across the worker boundary.
            wrong.require(
                tx, key=c.record.status.cursor.key, turn_id=c.admission.turn_id,
                admitted_at=c.permit._admitted_at,
            )

        before = await _snapshot(c.factory)
        async with c.factory() as original:
            with pytest.raises(PermissionError, match="^search_operation_subject_unavailable$"):
                await original.run_sync(require_wrong_root)
            await original.rollback()
        assert original.terminal_release_complete
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete
        assert await _snapshot(c.factory) == before

```

These tests use genuine profile repository/crypto and trusted synthetic identity
decisions, not fabricated sidecar insertion. They do not dispatch providers or
claim durable cleanup success. The baseline context manager preserves all native
owners on fixture cleanup uncertainty; do not replace that with broad suppression.

The old duplicate alternate-factory test is removed. Preserve and select
`tests/integration/search/test_search_process_binding.py::test_same_engine_other_actual_factory_original_is_not_the_configured_original`
instead: it retains the actual foreign factory in
`database.additional_factories` before native use and the owning database proves
terminal close before disposal/lease release. The production baseline fixture is
a different custody root; do not graft a fictitious registry onto it.

Create `tests/integration/search/test_search_durable_subject_routes.py` after
ROOT's positive-fixture compatibility appendix is integrated:

```python
from __future__ import annotations

from uuid import uuid4

import pytest

from tuntun_core.services.search.status_writes import _SourceIds

from tests.fixtures.search_status_owned import _owner
from tests.integration.search.test_search_route_persistence import (
    _close_through_actual_cleanup, _real_route,
)
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot, database, route_clock,
)
from tests.integration.search.test_search_status_route_writes import (
    _adapter, _changed, _persist, _reserved_route, _seal,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


@pytest.mark.parametrize("damage", [None, "subject", "generation"])
async def test_actual_route_writer_matches_original_admitted_subject(
    database, route_clock, catalog, budget_evidence, damage
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        route = await _reserved_route(database, owner)
        if damage == "subject":
            route = _changed(route, subject_id=uuid4())
        elif damage == "generation":
            route = _changed(route, subject_authority_generation=2)
        permit = _seal(owner, route)
        adapter, originals = _adapter(database, owner)
        before = await _snapshot(database)
        try:
            if damage is None:
                await _persist(adapter, owner, route, permit)
                async with database.factory() as original:
                    observed = await original.run_sync(lambda tx: owner.repository.select_in_uow(
                        tx, household_id=route.household_id,
                    ))
                assert observed.route_authorization_id == route.route_authorization_id
            else:
                with pytest.raises(PermissionError, match="search_operation_subject_unavailable"):
                    await _persist(adapter, owner, route, permit)
                assert await _snapshot(database) == before
        finally:
            for original in originals:
                await original.aclose()


async def test_owned_route_removal_retains_binding_with_surviving_current(
    database, route_clock, catalog, budget_evidence, monkeypatch
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner, route, adapter, signals,
    ):
        before = dict(await _snapshot(database))
        assert len(before["search_operation_subject_bindings"]) == 1
        await _close_through_actual_cleanup(
            database, owner, route, route_clock, monkeypatch,
            removed_sources=_SourceIds(reservation_id=route.budget_reservation_id),
        )
        after = dict(await _snapshot(database))
        assert after["search_operation_subject_bindings"] == before["search_operation_subject_bindings"]
        assert after["search_status_route_index"] == ()
        assert len(after["search_status_current"]) == 1
        async with database.factory() as original:
            selected = await original.run_sync(lambda tx: owner.repository.select_in_uow(
                tx, household_id=route.household_id,
            ))
        assert selected.operation_key == owner.record.status.cursor.key
        assert selected.phase == "closing" and selected.route_authorization_id is None
```


### Step 6b: Complete projection-authentication reader tests (gap 7)

Create `tests/integration/search/test_search_durable_subject_projections.py` with
the complete module below after the genuine capture/shared-owner conversion.
It consumes the real `_owner` / `start_deciding` and `_real_route` writers from
the compatibility appendix, not fabricated positive status or sidecar rows.

The source boundary is precise:

- `select_in_uow` currently calls `_household` before choosing a newer retained
  admission index. Since no authentic terminal replacement writer exists, the
  conflicting newer index in the first test is explicitly negative scratch
  corruption. The SQL observer proves current linkage denies **before** that
  untrusted competing index can be considered, not that two operations are valid.
- Both `_index` and `_validate_index_owner` are exercised directly against a
  genuinely admitted route/index. The latter remains the reverse-scan owner check.
- `install_legacy_index_in_uow` is called in its existing-complete validation
  mode. Removing the canonical scratch route leaves a reverse-only index, so its
  authentication must reject before a missing-route fallback. No repair occurs.
- `_route_current_snapshot` and `_route_index_inventory` are the actual SQL
  readers called by `_route_removal_capture` at repository lines 2091–2093 in
  this checkpoint. Direct reader tests isolate both mandatory checks without
  inventing a cleanup token or claiming `capture_route_removal_in_uow` owner
  authority, source removal, terminal completion or safe deletion.

Every refusal comes from the actual repository invoked inside the real original
UoW. No test helper raises the expected PermissionError or substitutes SQL results.
Snapshots compare logical rows of every non-internal SQL table, not physical database
file bytes. Pre-damage controls authenticate the actual writer's rows. Every control and denial
callback returns None; custom evidence and parsed rows remain inside their actual
worker, never returned or placed in an escaping side-channel. The observer
is passive, and all post-denial database/cursor/custody assertions are outside the
exception expectation, so an unrelated teardown error cannot make them pass.

```python
from __future__ import annotations

from contextlib import contextmanager
from uuid import uuid4

import pytest
from sqlalchemy import event
from tuntun_core.adapters.sqlcipher.search_status_repository import _status_row

from tests.fixtures.search_status_owned import _cursor, _owner, start_deciding
from tests.integration.search.test_search_route_persistence import _real_route
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot, database, route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


@contextmanager
def _sql_reads(database):
    statements = []

    def observe(connection, cursor, statement, parameters, context, executemany):
        statements.append(" ".join(statement.upper().split()))

    event.listen(database.engine, "before_cursor_execute", observe)
    try:
        yield statements
    finally:
        event.remove(database.engine, "before_cursor_execute", observe)


def _read_only_statements(statements):
    assert statements
    assert all(statement.startswith("SELECT ") for statement in statements)


async def _read(database, owner, callback):
    before = await _snapshot(database)
    original = database.factory()
    owner.originals.append(original)  # Retain before native entry/first await.
    async with original:
        with _sql_reads(database) as statements:
            result = await original.run_sync(callback)
            assert result is None
        await original.rollback()
    assert original.terminal_release_complete
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete
    _read_only_statements(statements)
    assert await _snapshot(database) == before
    return None


async def _negative_mutation(database, owner, callback):
    # Only corruption/setup writes use this helper. It supplies no admission,
    # capture, MAC, status permit, completion or rollback evidence to production.
    original = database.factory()
    owner.originals.append(original)
    async with original:
        await original.run_sync(callback)
        await original.commit()
    assert original.terminal_release_complete
    assert original.transaction_outcome.state == "committed"
    assert original.transaction_outcome.exit_complete


def _damage_link(tx, operation, damage):
    row = tx.exec_driver_sql(
        "SELECT integrity_hmac FROM search_operation_subject_bindings "
        "WHERE operation_id=?", (operation.bytes,),
    ).one()
    digest = row[0]
    assert type(digest) is bytes and len(digest) == 32
    if damage == "missing":
        tx.exec_driver_sql("DROP TRIGGER search_operation_subject_owned_no_delete")
        assert tx.exec_driver_sql(
            "DELETE FROM search_operation_subject_bindings WHERE operation_id=?",
            (operation.bytes,),
        ).rowcount == 1
    else:
        assert damage == "mac"
        tx.exec_driver_sql("DROP TRIGGER search_operation_subject_no_update")
        changed = bytes([digest[0] ^ 1]) + digest[1:]
        assert changed != digest
        assert tx.exec_driver_sql(
            "UPDATE search_operation_subject_bindings SET integrity_hmac=? "
            "WHERE operation_id=?", (changed, operation.bytes),
        ).rowcount == 1


async def _deny_read_unchanged(database, owner, callback):
    before, cursor = await _snapshot(database), _cursor(owner)
    record, slot = owner.record, owner.record.status
    lease = record.lease
    assert lease is not None and record.cleanup is None
    assert slot.route_removal is None and owner.handoff.operations._fault is None
    original = database.factory()
    owner.originals.append(original)
    async with original:
        with _sql_reads(database) as statements:
            with pytest.raises(
                PermissionError, match="^search_operation_subject_unavailable$"
            ) as denied:
                await original.run_sync(callback)
        await original.rollback()
    assert type(denied.value) is PermissionError
    assert original.terminal_release_complete
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete
    assert original._sync is None and original._task_owner is None
    _read_only_statements(statements)
    assert any("FROM SEARCH_OPERATION_SUBJECT_BINDINGS " in sql for sql in statements)
    assert await _snapshot(database) == before
    assert _cursor(owner) == cursor
    assert record.lease is lease and record.cleanup is None
    assert slot.route_removal is None and owner.handoff.operations._fault is None
    database.process_lease.require_held()
    return statements


@pytest.mark.parametrize("damage", ["missing", "mac"])
async def test_nonselected_current_authenticates_before_newer_untrusted_index(
    database, route_clock, catalog, budget_evidence, damage
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await start_deciding(database, owner)
        key = _cursor(owner)[0]
        def current_control(tx):
            control = owner.repository.select_in_uow(tx, household_id=key.household_id)
            assert control.operation_key == key and control.route_authorization_id is None

        await _read(database, owner, current_control)
        current_before = dict(await _snapshot(database))["search_status_current"]
        competing_operation, competing_route, competing_reservation = (
            uuid4(), uuid4(), uuid4()
        )

        def corrupt(tx):
            # Schema-shape-only conflict, not an authenticated second operation.
            # No terminal phase/receipt is fabricated and no positive MAC is made.
            assert tx.exec_driver_sql(
                "UPDATE search_status_household SET last_sequence=? WHERE household_id=?",
                (key.admission_sequence + 1, key.household_id.bytes),
            ).rowcount == 1
            assert tx.exec_driver_sql(
                "INSERT INTO search_status_route_index "
                "(route_authorization_id,household_id,turn_id,reservation_id,issued_at,"
                "receipt_id,ordering_kind,operation_id,admission_sequence,revision,"
                "phase,validation_entered) "
                "SELECT ?,household_id,turn_id,?,admitted_at,NULL,'admission_sequence',"
                "?,?,0,'reserved',0 FROM search_status_current WHERE operation_id=?",
                (competing_route.bytes, competing_reservation.bytes,
                 competing_operation.bytes, key.admission_sequence + 1,
                 key.operation_id.bytes),
            ).rowcount == 1
            _damage_link(tx, key.operation_id, damage)

        await _negative_mutation(database, owner, corrupt)
        assert dict(await _snapshot(database))["search_status_current"] == current_before
        def select_for_denial(tx):
            owner.repository.select_in_uow(tx, household_id=key.household_id)

        statements = await _deny_read_unchanged(database, owner, select_for_denial)
        assert any("FROM SEARCH_STATUS_CURRENT WHERE HOUSEHOLD_ID=" in sql for sql in statements)
        assert not any("FROM SEARCH_STATUS_ROUTE_INDEX" in sql for sql in statements)


@pytest.mark.parametrize("damage", ["missing", "mac"])
@pytest.mark.parametrize("boundary", ["index", "index_owner"])
async def test_admission_index_reader_and_owner_check_authenticate_original_link(
    database, route_clock, catalog, budget_evidence, damage, boundary
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner, route, _adapter, signals,
    ):
        key = _cursor(owner)[0]
        def index_read(tx):
            indexed = owner.repository._index(
                tx, route.route_authorization_id, route_clock.now(),
            )
            assert indexed.key == key and indexed.ordering_kind == "admission_sequence"

        def index_owner_read(tx):
            # Same actual parser as the reverse inventory, inside the worker.
            # Do not first use _index: that would hide a missing owner check.
            raw = tx.exec_driver_sql(
                "SELECT * FROM search_status_route_index WHERE route_authorization_id=?",
                (route.route_authorization_id.bytes,),
            ).mappings().one()
            indexed = _status_row(raw, route_clock.now(), current=False)
            assert indexed.key == key and indexed.ordering_kind == "admission_sequence"
            owner.repository._validate_index_owner(tx, indexed, route_clock.now())

        await _read(database, owner, index_read)
        await _read(database, owner, index_owner_read)
        await _negative_mutation(
            database, owner, lambda tx: _damage_link(tx, key.operation_id, damage),
        )
        callback = index_read if boundary == "index" else index_owner_read
        statements = await _deny_read_unchanged(database, owner, callback)
        if boundary == "index":
            assert any("FROM SEARCH_STATUS_ROUTE_INDEX WHERE ROUTE_AUTHORIZATION_ID=" in sql
                       for sql in statements)
        assert signals == []


@pytest.mark.parametrize("damage", ["missing", "mac"])
async def test_reverse_inventory_authenticates_orphaned_admitted_index_before_source_lookup(
    database, route_clock, catalog, budget_evidence, damage
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner, route, _adapter, signals,
    ):
        assert await _read(
            database, owner, owner.repository.install_legacy_index_in_uow,
        ) is None
        key = _cursor(owner)[0]
        index_before = dict(await _snapshot(database))["search_status_route_index"]

        def corrupt(tx):
            assert tx.exec_driver_sql(
                "DELETE FROM runtime_settings WHERE key=?",
                (f"search.route.authorization.{route.route_authorization_id}",),
            ).rowcount == 1
            _damage_link(tx, key.operation_id, damage)

        await _negative_mutation(database, owner, corrupt)
        assert dict(await _snapshot(database))["search_status_route_index"] == index_before
        statements = await _deny_read_unchanged(
            database, owner, owner.repository.install_legacy_index_in_uow,
        )
        assert any(
            "SELECT * FROM SEARCH_STATUS_ROUTE_INDEX ORDER BY ROUTE_AUTHORIZATION_ID LIMIT 256"
            in sql for sql in statements
        )
        # Forward source traversal is empty; the real reverse scan reached the
        # admitted row and its linkage check, rather than a test-raised error.
        assert not any("SELECT VALUE_JSON FROM RUNTIME_SETTINGS WHERE KEY=" in sql
                       for sql in statements)
        assert signals == []


@pytest.mark.parametrize("damage", ["missing", "mac"])
@pytest.mark.parametrize("boundary", ["current_snapshot", "index_inventory"])
async def test_route_removal_sql_readers_authenticate_without_acquiring_cleanup_owner(
    database, route_clock, catalog, budget_evidence, damage, boundary
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner, route, _adapter, signals,
    ):
        key = _cursor(owner)[0]
        def current_read(tx):
            control = owner.repository._route_current_snapshot(
                tx, key.household_id, route_clock.now(),
            )
            assert control[1] == key.operation_id.bytes

        def index_read(tx):
            control = owner.repository._route_index_inventory(
                tx, route.turn_id, route_clock.now(),
            )
            assert len(control) == 1 and control[0][7] == key.operation_id.bytes

        callback = current_read if boundary == "current_snapshot" else index_read
        await _read(database, owner, callback)
        await _negative_mutation(
            database, owner, lambda tx: _damage_link(tx, key.operation_id, damage),
        )
        statements = await _deny_read_unchanged(database, owner, callback)
        expected = (
            "FROM SEARCH_STATUS_CURRENT WHERE HOUSEHOLD_ID="
            if boundary == "current_snapshot"
            else "FROM SEARCH_STATUS_ROUTE_INDEX WHERE TURN_ID="
        )
        assert any(expected in sql for sql in statements)
        assert signals == []
```

Proposed exact finite gate (12 parametrized cases) after source review and complete
dependencies; it is not authorized runtime and not a substitute for primary RED:

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_search_durable_subject_projections.py
```

Dependencies remain migration0025, authenticated codec/repository Step 5, capture
helper hash8dd01442 and shared-owner/route-subject compatibility conversion. All
test-created originals are retained in the owning fixture before first await and
must report terminal native release; the actual shared database custody remains
the final barrier. Setup uses its already-registered route signal before first
factory entry via `_real_route`. No new factory, lease, event loop or native cleanup
task is introduced. The tests do not begin handoff cleanup and do not change the
known five inherited completion/coverage failures or any other readiness gap.

### Step 6c: Complete local mutation-owner conversion (gap1)

SOURCE ONLY, not a module dispatch. Revalidated local mutation module SHA256
7426eb559f661304cf2ed93f88b395b51fadce5f77f7c1ae159a20bf263b297f and
implemented tests/fixtures/search_subject_capture.py SHA256
9d7893e0021d07e3e3c4c2398810fe92876d230e50ff32fdd7e423045ce00329.
Consume this implemented helper, not the earlier appendix's proposed helper.
ROOT's separate support-only acceptance does not activate durable starts.

In tests/integration/search/test_search_status_mutations.py replace the two
existing collection/context imports as shown and add the remaining imports.
Iterator and contextmanager have no remaining use after this local conversion:

~~~python
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.services.search.subject_binding import SearchSubjectSnapshot

from tests.fixtures.search_subject_capture import search_subject_capture
~~~

Replace the local _Owner and _owner bodies (current101–148) completely:

~~~python
@dataclass(frozen=True, slots=True)
class _Owner:
    handoff: _OperationHandoff
    record: _Record
    repository: SqlSearchStatusRepository
    clock: FakeClock
    start: SearchStatusStartPermit
    originals: list[AsyncUnitOfWork]
    subject: SearchSubjectSnapshot


@asynccontextmanager
async def _owner(
    database: _Database,
    budget_evidence: BudgetEvidenceService,
    *,
    household_id: UUID | None = None,
) -> AsyncIterator[_Owner]:
    admission = SessionAdmission(
        household_id or uuid4(), uuid4(),
        context_session_id=uuid4(), one_turn_context=False,
    )
    tracker = PrivacyOperationTracker(None, max_turns=2)
    clock = FakeClock(_NOW)
    bridge = _SearchStatusBridge(process_epoch=database.process_epoch, clock=clock)
    bridge._configure_process_binding(
        _SearchProcessBinding(
            lease=database.process_lease,
            factory=database.factory,
            database=database.path,
            epoch=database.process_epoch,
        )
    )
    repository = SqlSearchStatusRepository(
        budget_evidence=budget_evidence, clock=clock, status=bridge._worker_facet()
    )
    originals: list[AsyncUnitOfWork] = []
    # Inline in the test task. No manual admission or private slot reset.
    async with search_subject_capture(
        database, clock, bridge, tracker, admission, originals=originals
    ) as capture:
        assert capture.context is not None and capture.subject is not None

        def resolve(turn_id):
            active = capture.sessions.active
            return active if active is not None and active.turn_id == turn_id else None

        handoff = _OperationHandoff(
            tracker, resolve, _UnusedResources(), _UnusedResources(),
            status=bridge, uow_factory=_forbidden_receipt_factory,
            status_repository=repository,
        )
        record = handoff.begin(admission.turn_id, provider_context=capture.context)
        capture.record = record
        yield _Owner(
            handoff, record, repository, clock, handoff.status_start(record),
            originals, capture.subject,
        )


def _owned_original(database: _Database, owner: _Owner) -> AsyncUnitOfWork:
    original = database.factory()
    owner.originals.append(original)
    return original
~~~

The implemented helper retains setup originals separately, preserves a primary
exception and owns actual provider/session teardown. This local owner never
calls handoff.finish, produces cleanup receipts or erases a pending status slot.

Exact caller changes, restricted to this module:

- Replace "original = database.factory()" with
  "original = _owned_original(database, owner)" in _commit257, _reject295,
  _rollback432, test_worker_of_other_real_transaction_cannot_allocate510 and
  test_zero_affected_rows_rolls_back_original_attempt1060. These are all five
  existing explicit allocations bound to this owner's permit. Do not relabel the
  nested other_database.factory() original as this owner's authority.
- In _install and _assert_status, replace their
  "async with database.factory() as original:" with
  "async with _owned_original(database, owner) as original:".
  Keep real commit/row assertions unchanged.
- Standalone _snapshot(database) and adversarial SQL setup retain their actual
  factory/context paths. Factory-active-owner/lock/quarantine checks still apply
  through capture close and the shared database finalizer.

Exactly29 "with _owner(" statements contain30 owner invocations. Change only
their statement keyword to "async with", retaining arguments, nesting and every
body/assertion. Current source lines:

~~~text
387 405 449 475 491 505 541 550 571 598 630 683 702 717 747
767 786 804 844 882 893 917 939 963 1002 1044 1096 1140 1159
~~~

The sibling-owner statement becomes:

~~~python
    async with (
        _owner(database, budget_evidence) as first,
        _owner(database, budget_evidence) as owner,
    ):
~~~

Keep the same-household second owner550 nested. Its real profile is setup before
_reject takes its no-write snapshot; do not use a guest or reuse the first context.

Add this complete authenticated no-write assertion helper. Custom binding
objects never cross the native worker-result boundary:

~~~python
async def _assert_binding(database: _Database, owner: _Owner, key: SearchOperationKey) -> None:
    before = await _snapshot(database)

    def verify(tx: UnitOfWorkProtocol) -> None:
        changes = tx.exec_driver_sql("SELECT total_changes()").scalar_one()
        bound = owner.repository._subject_bindings.require(
            tx, key=key, turn_id=owner.start._turn_id,
            admitted_at=owner.start._admitted_at,
        )
        assert bound.key == key
        assert bound.turn_id == owner.subject.turn_id == owner.start._turn_id
        assert bound.kind == owner.subject.kind == "verified"
        assert bound.subject_id == owner.subject.subject_id
        assert bound.generation == owner.subject.subject_authority_generation
        assert bound.profile_class is owner.subject.profile_class
        assert bound.process_epoch == database.process_epoch
        assert bound.admitted_at == owner.start._admitted_at
        assert tx.exec_driver_sql(
            "SELECT COUNT(*) FROM search_operation_subject_bindings WHERE operation_id=?",
            (key.operation_id.bytes,),
        ).scalar_one() == 1
        assert tx.exec_driver_sql("SELECT total_changes()").scalar_one() == changes

    original = _owned_original(database, owner)
    async with original:
        await original.run_sync(verify)
        await original.commit()
    assert original.terminal_release_complete
    assert original.transaction_outcome.state == "committed"
    assert original.transaction_outcome.exit_complete
    assert await _snapshot(database) == before
~~~

Replace only the positive allocation test401–421 with this complete body. The
expected sidecar write is paired with exact authenticated new-row and no-write
read assertions. Denied/rollback cases retain their all-table equality unchanged.

~~~python
async def test_real_admitted_start_allocates_once_and_selection_is_read_only(
    database, budget_evidence,
):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        before = dict(await _snapshot(database))
        key = await _start(database, owner)
        assert key == SearchOperationKey(owner.start._household_id, owner.start._operation_id, 1)
        await _assert_status(
            database, owner, key, revision=0, phase="starting", transitioned_at=_NOW
        )
        after = dict(await _snapshot(database))
        for table in before.keys() - {
            "search_status_household", "search_status_current",
            "search_operation_subject_bindings",
        }:
            assert after[table] == before[table]
        assert before["search_operation_subject_bindings"] == ()
        assert len(after["search_operation_subject_bindings"]) == 1
        await _assert_binding(database, owner, key)
        next_permit = _mutation(owner)
        assert next_permit._key == key and next_permit._expected_revision == 0
~~~

Future finite gate under the existing180-second wrapper, only after whole-plan
adoption/migration activation; no command is authorized by this source edit:

~~~sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_search_status_mutations.py
~~~

### Step 6d: Persistent receipt-capture capability (gap2 — held)

This is the narrowly bounded **test-infrastructure API design**, not implemented
helper code or permission to turn receipt positives into missing-capture denials.
Current helper143–153 always creates a new manager/source/provider and requires
bridge._subject_source is None. Bridge _prepare_subject1095–1115 rejects a live
unretired old slot. Neither can be bypassed with a source reset or copied context.

Revalidated bridge-transaction module SHA256
ca121dd27ca9d49f97e59c5246542b7c94f63984b79b20799aac20962c94dbdd.
Six receipt functions call _receipt_owner at564,1362,1405,1434,1533,1586. Keep the
other _owner()/_deciding_cursor()/bridge_probe functions and their shared
_admit_replacement helper unchanged: they are mechanics-only, not real starts.

Required separate helper extension in tests/fixtures/search_subject_capture.py,
to be supplied and independently reviewed before receipt replacement bodies:

- A synchronous SearchCaptureSeries construction retains exactly one manager,
  tracker, bridge, production source and context provider for at most five turns
  (four real receipts plus final unstarted turn). No Task, context, subject or
  completed token is admitted by construction. Strong test custody precedes the
  first async method. A preconfigured bridge is rejected, never replaced.
- await series.open_turn(admission) creates and retains a fresh per-turn custody
  object before awaiting; seeds an actual household/profile through retained
  originals and calls that same manager.open. It does not prepare context yet.
  Synthetic upstream identity/projection ports select this persisted profile;
  actual production SQL supplies and validates its generation. New contexts and
  identity selection must not mutate any prior immutable captured snapshot.
- await series.prepare_context(turn) uses the same retained source/provider,
  actual current manager context lease and new exact ProviderTurnContext.
  It requires genuine prior bridge retirement and no original/removal owner;
  pending predecessor refusal preserves its slot, source and every SQL row.
- await series.finish_turn(turn, record=record, primary=None) is lifetime-only.
  Reuse original/native/bound-slot checks; release actual held body, retain one
  actual manager finish task before its first bounded wait and end the exact
  context session. Errors remain in shared DB custody. Never reset/reuse an old
  turn's flags/error or infer durable cleanup from manager finish.
- await series.close(primary=None) closes only the still-open actual turn.
  Remove series custody only after retained per-turn cleanup tasks succeeded.
  Any shared cleanup error holds roots. No new lease/factory/engine, private
  tracker retirement, SQL rewrite, acknowledged-permit reset or error clearing.
- Do not strongly store a caller Task or an exception-free coroutine frame
  capturing it. Actual manager cleanup tasks remain retained separately.
  Per-turn objects are fresh; source/provider/manager/process roots are stable.

The original helper API and its26 support tests remain unchanged. Factoring
common setup requires separate focused regression coverage; no production API,
public unbound switch or monkeypatched positive proof is authorized.

Exact receipt integration once the helper exists:

1. _receipt_owner158 becomes inline async lifetime ownership of one series and
   the existing repository/evidence/original_factory. _ReceiptDependencies adds
   series and current turn. Resolver reads only that actual manager's matching
   active admission. Open/prepare happen in the task that calls begin. Begin
   receives its exact turn.context and immediately records the returned _Record
   in that per-turn custody. Keep setup originals separate from operation counts.
2. _receipt_cursor332 passes current turn.subject as the shared _Owner's final
   field after originals, matching the held shared owner/route conversion.
   Preserve real receipt signing, immutable receipt assertions and original
   drainage. Receipt-bound _apply_candidate originals must be retained before
   entry, but its probe is still not durable completion authority.
3. Add receipt-only _open_replacement(dependencies, record): genuine finish of
   the previous manager turn, then new actual admission; context preparation is
   deliberately later. Do not change the mechanics-only _admit_replacement.
   Pending replacement begin may intentionally omit context, but must assert
   exact search_operation_already_used from handoff507–521 (before context use),
   original slot/permit/source identity and unchanged durable snapshot. Do not
   substitute a stale context and accidentally test a different denial.
4. test_real_finish_seals_one_completion_permit_and_acknowledgment_gates_replacement
   retains old completion rollback/retry in its actual owner task. Only after
   actual probe acknowledgment retires that slot does the already opened new
   manager turn prepare a fresh context and begin. SQL current/index/sidecar and
   receipt remain unchanged by this isolated probe retirement.
5. test_bounded_turnover_clears_retired_slot_and_never_revives_stale_permits:
   four receipt turns and final begin use those same roots, each with its real
   household/profile/admission/context. Replace the existing manual seal/drain/
   retire pair with the genuine series/manager finish and assert binding
   retirement afterward; never retire twice. Preserve every stale-permit and
   cursor-retirement oracle and all old SQL rows.
6. test_dead_weak_finish_owner_cannot_be_replaced_or_taken_over: an unstarted
   series may be constructed outside the child, but open/prepare/begin/receipt
   and manager finish run in the actual finish_owner child. Do not acknowledge
   its pending finish permit. The child Task must actually die under the existing
   weakref/delete/loop-turn/GC test. Preserve all three takeover denials. Parent
   then obtains only a genuine replacement admission, no context while the old
   slot remains pending, and still hits the exact old-slot denial.
7. The other three receipt functions1405,1434,1533 preserve _ScriptedCleanup,
   finish failure, cause-generation and missing-scope assertions. Establish their
   real manager finish outcome; where coverage blocks it use the negative
   lifetime boundary below, never substitute successful cleanup.

Extend _receipt_sources only with an authenticated read and logical sidecar row
alongside receipt/current/index. Consumers compare complete tuples, not a
three-item destructure. This must prove retention while real current/index owners
remain; bridge_probe completion cannot erase the sidecar.

Required focused helper cases before the six callsites: five real turns with
identical roots; live predecessor prepare refusal without mutation; exact source/
context and real SQL generation each turn; sixth-turn denial without admission;
wrong/closed turn rejection; original/task-construction/pending-finish failures
retained in shared DB custody; dead child Task collectible while its weak finish
permit remains unusable. Complete helper, receipt-owner and caller bodies remain
held requirements, not stubs advertised as executable code.

### Step 6e: Workflow-shell negative lifetime boundary (gap3 — held)

Revalidated shell SHA256
4f66b624e307b59f610d3fcd73875d16d908eb50077973863ac33f7330739965.
The current successful-close helper cannot honestly finalize every shell branch.
Do not suppress its refusal or claim UNKNOWN cleanup qualified.

Exact normal-path requirements: capture inline before observer monkeypatches;
one_turn_context=False for its explicit session ID; no manual tracker admission;
exact context for begin and deferred decide; assign actual handoff.current in a
finally after decide, including failure. Keep setup originals separate from
case.originals and preserve task identity, callback None and acknowledgment
ordering. Never reconstruct ports._provider_context() for a captured operation.

The existing frozen ports._AuthorityProvider checks another DTO and hard-coded
subject/generation. Replace that dependency for this shell, not the global port.
The only exercised authority hook immediately raises _AuthorityStop after its
wrapped prepare. A narrowly synthetic post-admission observation port can verify
exact captured context/turn there; it cannot manufacture cloud consent, reasoning
or route authority. Direct start/decision/read paths need no authority output.

Preserve native drainage in the actual owner task. Retain cleanup errors in the
real database's additional_cleanup_errors and annotate the first primary using
BaseException.add_note under suppression, never overridden str/repr/add_note.
Retain actual cleanup-owner tasks before bounded waits. Later capture close may
not replace the original primary or clear any unresolved status/native owner.

Specific negative oracles requiring an exact-child containment harness:

- Two UNKNOWN cases (path=start/decision) in
  test_unknown_or_incomplete_commit_stays_fenced703 retain
  record.status.attempt.original is original after physical terminal exit.
  Observe actual capture close raising search_capture_fixture_status_original_pending.
  Assert exact original/outcome=unknown, unresolved ack, same cursor, no retry/new
  permit and unchanged logical rows. SQL success is not committed acknowledgment.
  In contrast, the two incomplete_commit cases explicitly recover and acknowledge
  their original and may use the normal lifetime path.
- Three failure_at cases in
  test_public_decide_orders_real_shells_and_preserves_failed_close422 and the
  close_in_read/close_after_exit cases in
  test_read_faults_and_owner_closure_never_repair_or_mutate800 run genuinely
  failing resource cleanup. Keep its error, coverage fault and unretired slot.
  Observe the actual finish task's SafetyBlockedError/provider_operations_unproven
  where coverage is unproven; never raise a lookalike error from a helper.
  These new teardown branches have not run and are not asserted green.

The missing shell-specific child harness must follow implemented
tests/fixtures/search_capture_fault_probe.py and
tests/integration/search/test_search_subject_capture_fixture_faults.py:
execute the existing oracle body against real captured roots, retain exact
context/database custody/original factory/engine pool/lease/offending original
or cleanup task, and explicitly call the real database finalizer to observe its
same retained-error refusal. Assert no factory shutdown, disposal, unlink or lease
release. Put meaningful proof assertions outside any expected-exception boundary
that could swallow them. Normal exact-child exit/reap is containment only, not
successful in-process cleanup. Timeout/kill is failure; scratch evidence remains.

Complete normal _case replacement and exact negative child bodies/selectors are
still required before dispatch. No blanket expect_cleanup_error option, reset,
fabricated completion or replacement native owner is permitted. This checkpoint
stops at that genuine capability boundary; gaps4–5 are unchanged.

### Step 7: Migration shape, old-row preservation and legacy denial

Create `tests/integration/search/test_search_subject_binding_migration.py`:

This fixture owns one private database lifetime. Acquire the original process lease
before any native open; retain every actual async original before entry. Alembic
uses the existing `sqlalchemy_connection` contract in `apps/core/migrations/env.py`,
so it validates the qualified native/path and uses the original's active
transaction instead of creating a second engine/connection. No DBAPI cursor,
SQLAlchemy result or custom evidence crosses a `run_sync` result boundary.
Snapshots below are logical rows, not physical database bytes.

The strong custody list is test-owned resource retention, not an authority
registry. Only genuine originals/factory/native outcome checks authorize cleanup.
A cleanup error/task timeout is sticky: do not retry with another task, clear the
error, dispose/unlink, or release the lease. Successful teardown orders original
terminal checks, retained bounded factory shutdown, engine disposal, exact scratch
unlink while the original lease remains held, then lease release and custody
removal. Setup/native exceptions keep their primary traceback; a pytest body
failure and a separate fixture-teardown failure remain separate pytest reports.

```python
from __future__ import annotations

import asyncio
import os
import sys
import tomllib
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Engine
from sqlalchemy.exc import IntegrityError
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.bootstrap.lifecycle import CoreProcessLease
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.search.status_writes import _SearchStatusBridge
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
from tuntun_testing.fake_clock import FakeClock

_OLD = "0024_installation_ownership"
_NEW = "0025_search_operation_subject_binding"
_KEY = bytes(range(32))
_NOW = "2026-09-24T00:00:00.000000Z"
_HH, _OP, _TURN, _SESSION = (UUID(int=i).bytes for i in (11, 12, 13, 14))


@dataclass(eq=False)
class _Migration:
    path: Path
    lease: CoreProcessLease | None = None
    engine: Engine | None = None
    factory: AsyncUnitOfWorkFactory | None = None
    originals: list[AsyncUnitOfWork] = field(default_factory=list)
    shutdown: asyncio.Task[None] | None = None
    cleanup_errors: list[BaseException] = field(default_factory=list)


_MIGRATION_CUSTODY: list[_Migration] = []


def _require_terminal(original: AsyncUnitOfWork) -> None:
    if not (
        original.terminal_release_complete
        and original.transaction_outcome.exit_complete
        and original.transaction_outcome.state in {"committed", "rolled_back"}
    ):
        raise RuntimeError("migration_original_terminal_unproven")


async def _run(
    case: _Migration, action: Callable[[UnitOfWork], None], *, commit: bool = False
) -> None:
    if case.cleanup_errors:
        raise case.cleanup_errors[0]
    assert case.factory is not None
    assert case.lease is not None
    case.lease.require_held()
    original = case.factory()
    case.originals.append(original)  # Retain before __aenter__ or any other await.

    def invoke(tx: UnitOfWorkProtocol) -> None:
        if not isinstance(tx, UnitOfWork):
            raise TypeError("migration_original_sqlcipher_uow_required")
        action(tx)  # Discard even an accidentally returned cursor/evidence.

    try:
        async with original:
            await original.run_sync(invoke)
            if commit:
                await original.commit()
            else:
                await original.rollback()
    finally:
        primary = sys.exception()
        try:
            _require_terminal(original)
        except BaseException as cleanup:
            case.cleanup_errors.append(cleanup)
            if primary is None:
                raise
            # Retain the real failure as well as the unproven original.
            case.cleanup_errors.append(primary)
            with suppress(BaseException):
                BaseException.add_note(primary, "migration original cleanup unproven")
    assert original.transaction_outcome.state == ("committed" if commit else "rolled_back")


async def _migrate(case: _Migration, revision: str, *, downgrade: bool = False) -> None:
    def migrate(tx: UnitOfWork) -> None:
        assert tx.connection is not None and tx.active
        config = Config("apps/core/alembic.ini")
        config.attributes["sqlcipher_path"] = case.path
        config.attributes["sqlcipher_key"] = _KEY
        config.attributes["sqlalchemy_connection"] = tx.connection
        try:
            if downgrade:
                command.downgrade(config, revision)
            else:
                command.upgrade(config, revision)
        finally:
            del config.attributes["sqlalchemy_connection"]

    await _run(case, migrate, commit=True)


@asynccontextmanager
async def _migration_at(tmp_path: Path) -> AsyncIterator[_Migration]:
    private = Path(os.path.realpath(tmp_path)) / "durable-migration"
    private.mkdir(mode=0o700)
    case = _Migration(private / "state.db")
    _MIGRATION_CUSTODY.append(case)
    try:
        case.lease = CoreProcessLease.acquire(private / "core-process.lock")
        case.engine = create_sqlcipher_engine(case.path, _KEY)
        case.factory = AsyncUnitOfWorkFactory(case.engine)
        await _migrate(case, _OLD)
        yield case
    finally:
        primary = sys.exception()
        try:
            if case.cleanup_errors:
                raise case.cleanup_errors[0]
            for original in case.originals:
                _require_terminal(original)
            if case.factory is not None:
                coroutine = case.factory.aclose()
                try:
                    case.shutdown = asyncio.create_task(coroutine)
                except BaseException as error:
                    case.cleanup_errors.append(error)
                    with suppress(BaseException):
                        coroutine.close()
                    raise
                done, _ = await asyncio.wait({case.shutdown}, timeout=10)
                if case.shutdown not in done:
                    raise RuntimeError("migration_factory_shutdown_pending")
                case.shutdown.result()
                if (
                    case.factory.terminal_cleanup_quarantined
                    or case.factory._active_owner is not None
                    or case.factory._transaction_lock.locked()
                ):
                    raise RuntimeError("migration_factory_terminal_unproven")
            if case.engine is not None:
                case.engine.dispose()
            if case.lease is not None:
                case.lease.require_held()
                for candidate in (
                    case.path, Path(f"{case.path}-wal"), Path(f"{case.path}-shm")
                ):
                    candidate.unlink(missing_ok=True)
                case.lease.release_after_shutdown()
        except BaseException as cleanup:
            case.cleanup_errors.append(cleanup)
            if primary is None:
                raise
            with suppress(BaseException):
                BaseException.add_note(
                    primary, f"migration fixture cleanup: {type(cleanup).__name__}"
                )
        else:
            _MIGRATION_CUSTODY.remove(case)


@pytest_asyncio.fixture
async def migration(tmp_path: Path) -> AsyncIterator[_Migration]:
    async with _migration_at(tmp_path) as case:
        yield case


async def _rows(case: _Migration, sql: str) -> tuple[tuple[object, ...], ...]:
    rows: list[tuple[object, ...]] = []

    def read(tx: UnitOfWork) -> None:
        # Materialize only primitive cells; never retain the native result/row.
        rows.extend(tuple(row) for row in tx.exec_driver_sql(sql).fetchall())

    await _run(case, read)
    return tuple(rows)


async def _old_rows(case: _Migration) -> tuple[object, ...]:
    rows = []

    def read(tx: UnitOfWork) -> None:
        for name in (
            "search_status_household", "search_status_current", "search_status_route_index",
            "search_status_coverage", "installation_ownership",
        ):
            values = tuple(
                tuple(row) for row in tx.exec_driver_sql(f"SELECT * FROM {name} ORDER BY 1")
            )
            rows.append((name, values))

    await _run(case, read)
    return tuple(rows)


def _legacy_current(tx: UnitOfWork) -> None:
    # Schema-shape-only old projection; never authenticated guest authority.
    tx.exec_driver_sql("INSERT INTO search_status_household VALUES(?,1,?,1)", (_HH, _OP))
    tx.exec_driver_sql(
        "INSERT INTO search_status_current "
        "(household_id,operation_id,admission_sequence,turn_id,context_session_id,"
        "revision,phase,validation_entered,cleanup_complete,admitted_at,transitioned_at) "
        "VALUES(?,?,1,?,?,0,'starting',0,0,?,?)", (_HH, _OP, _TURN, _SESSION, _NOW, _NOW),
    )
    tx.exec_driver_sql(
        "UPDATE search_status_coverage SET state='complete',installed_route_count=0,"
        "installed_receipt_count=0"
    )


def _row(**changes):
    values = dict(
        operation_id=_OP, household_id=_HH, admission_sequence=1, turn_id=_TURN,
        binding_kind="guest", subject_id=None, subject_authority_generation=None,
        profile_class="guest", process_epoch=uuid4().bytes, admitted_at=_NOW,
        integrity_key_id="schema-only-key-v1", integrity_hmac=b"x" * 32,
    )
    values.update(changes)
    return values


def _insert(tx: UnitOfWork, values) -> None:
    # Fixed digest probes schema only; it is NOT authentication evidence.
    tx.exec_driver_sql(
        "INSERT INTO search_operation_subject_bindings (" + ",".join(values) + ") VALUES(" +
        ",".join("?" for _ in values) + ")", tuple(values.values()),
    )


@pytest.mark.asyncio
async def test_upgrade_preserves_old_rows_foreign_keys_and_all_old_triggers(migration):
    await _run(migration, _legacy_current, commit=True)
    before = await _old_rows(migration)
    triggers = dict(await _rows(
        migration, "SELECT name,sql FROM sqlite_master WHERE type='trigger'"
    ))
    await _migrate(migration, _NEW)
    assert await _old_rows(migration) == before
    assert await _rows(migration, "SELECT * FROM search_operation_subject_bindings") == ()
    after = dict(await _rows(
        migration, "SELECT name,sql FROM sqlite_master WHERE type='trigger'"
    ))
    assert all(after[name] == sql for name, sql in triggers.items())
    assert await _rows(migration, "PRAGMA foreign_key_check") == ()
    foreign = {(r[2], r[3], r[4], r[6]) for r in await _rows(
        migration, "PRAGMA foreign_key_list(search_operation_subject_bindings)"
    )}
    assert foreign == {
        ("subjects", "subject_id", "id", "RESTRICT"),
        ("search_status_household", "household_id", "household_id", "RESTRICT"),
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("changes", [
    {"operation_id": b"short"}, {"turn_id": b"\x00" * 16}, {"process_epoch": b"\x00" * 16},
    {"admission_sequence": 0}, {"admission_sequence": b"1"},
    {"binding_kind": "unknown"}, {"binding_kind": "verified"},
    {"subject_authority_generation": 1}, {"profile_class": "adult"},
    {"integrity_key_id": "short"}, {"integrity_hmac": b"short"},
    {"admitted_at": "not-a-time"},
])
async def test_binding_schema_rejects_invalid_stored_shape_and_null_groups(migration, changes):
    await _run(migration, _legacy_current, commit=True)
    await _migrate(migration, _NEW)

    def insert_invalid(tx: UnitOfWork) -> None:
        _insert(tx, _row(**changes))

    # SQLAlchemy wraps the genuine SQLCipher integrity failure.
    with pytest.raises(IntegrityError):
        await _run(migration, insert_invalid, commit=True)
    assert not migration.cleanup_errors
    assert migration.originals[-1].transaction_outcome.state == "rolled_back"
    assert await _rows(
        migration, "SELECT COUNT(*) FROM search_operation_subject_bindings"
    ) == ((0,),)


@pytest.mark.asyncio
async def test_immutable_owned_row_unique_sequence_and_affinity_are_honest(migration):
    await _run(migration, _legacy_current, commit=True)
    await _migrate(migration, _NEW)

    def insert_affinity(tx: UnitOfWork) -> None:
        _insert(tx, _row(admission_sequence="1"))

    await _run(migration, insert_affinity, commit=True)
    assert await _rows(
        migration, "SELECT typeof(admission_sequence) FROM search_operation_subject_bindings"
    ) == (("integer",),)
    # SQLite canonicalizes bound text under INTEGER affinity; no input-type claim.
    for sql in (
        "UPDATE search_operation_subject_bindings SET integrity_hmac=integrity_hmac",
        "DELETE FROM search_operation_subject_bindings",
    ):
        def forbidden(tx: UnitOfWork) -> None:
            tx.exec_driver_sql(sql)

        with pytest.raises(IntegrityError):
            await _run(migration, forbidden, commit=True)
        assert not migration.cleanup_errors
        assert migration.originals[-1].transaction_outcome.state == "rolled_back"

    def duplicate_sequence(tx: UnitOfWork) -> None:
        _insert(tx, _row(operation_id=uuid4().bytes))

    with pytest.raises(IntegrityError):
        await _run(migration, duplicate_sequence, commit=True)
    assert not migration.cleanup_errors
    assert migration.originals[-1].transaction_outcome.state == "rolled_back"


@pytest.mark.asyncio
async def test_empty_downgrade_preserves_old_rows_but_binding_evidence_refuses(migration):
    await _run(migration, _legacy_current, commit=True)
    before = await _old_rows(migration)
    await _migrate(migration, _NEW)
    await _migrate(migration, _OLD, downgrade=True)
    assert await _old_rows(migration) == before
    await _migrate(migration, _NEW)

    def insert_shape_only(tx: UnitOfWork) -> None:
        _insert(tx, _row())

    await _run(migration, insert_shape_only, commit=True)
    bound = await _rows(migration, "SELECT * FROM search_operation_subject_bindings")
    with pytest.raises(RuntimeError, match="^search_operation_subject_downgrade_has_evidence$"):
        await _migrate(migration, _OLD, downgrade=True)
    assert not migration.cleanup_errors
    assert migration.originals[-1].transaction_outcome.state == "rolled_back"
    assert await _rows(migration, "SELECT version_num FROM alembic_version") == ((_NEW,),)
    assert await _old_rows(migration) == before
    assert await _rows(migration, "SELECT * FROM search_operation_subject_bindings") == bound


@pytest.mark.asyncio
async def test_upgrade_does_not_adopt_unresolved_legacy_preroute_projection(migration):
    await _run(migration, _legacy_current, commit=True)
    await _migrate(migration, _NEW)
    before = await _old_rows(migration)
    clock = FakeClock(datetime(2026, 9, 24, tzinfo=UTC))
    repository = SqlSearchStatusRepository(
        budget_evidence=BudgetEvidenceService(b"e" * 32, "legacy-denial-key", clock),
        clock=clock,
        status=_SearchStatusBridge(process_epoch=uuid4(), clock=clock)._worker_facet(),
    )

    def select_for_denial(tx: UnitOfWork) -> None:
        repository.select_in_uow(tx, household_id=UUID(bytes=_HH))

    # Read-only legacy denial: no start, fabricated capture, or process permission.
    with pytest.raises(PermissionError, match="^search_operation_subject_unavailable$"):
        await _run(migration, select_for_denial)
    assert not migration.cleanup_errors
    assert migration.originals[-1].transaction_outcome.state == "rolled_back"
    assert await _old_rows(migration) == before
    assert await _rows(migration, "SELECT * FROM search_operation_subject_bindings") == ()


def test_single_packaged_head_and_source_smoke_assertions():
    config = Config("apps/core/alembic.ini")
    assert ScriptDirectory.from_config(config).get_heads() == [_NEW]
    packaging = tomllib.loads(Path("apps/core/pyproject.toml").read_text())
    includes = packaging["tool"]["hatch"]["build"]["targets"]["wheel"]["force-include"]
    assert includes["migrations/versions/0025_search_operation_subject_binding.py"] == (
        "tuntun_core/_migration_assets/migrations/versions/"
        "0025_search_operation_subject_binding.py"
    )
    recipe = Path("Makefile").read_text().split("core-wheel-smoke:\n", 1)[1]
    recipe = recipe.split("\ncheck:", 1)[0]
    commands = [
        line for line in recipe.splitlines()
        if line.startswith("\tTUNTUN_CORE_WHEEL_DB=")
        and "migration_module.upgrade_encrypted(db_path, key, None)" in line
    ]
    assert len(commands) == 1
    smoke = commands[0]
    asset = (
        'assert (config_path.parent / "migrations" / "versions" / '
        '"0025_search_operation_subject_binding.py").is_file();'
    )
    empty = (
        'assert db.execute("SELECT COUNT(*) FROM search_operation_subject_bindings")'
        '.fetchone() == (0,);'
    )
    member = 'assert "search_operation_subject_bindings" in lifecycle_tables;'
    assert asset in smoke
    assert 'fetchall() == [("0025_search_operation_subject_binding",)];' in smoke
    assert smoke.index(asset) < smoke.index("migration_module.upgrade_encrypted(")
    assert smoke.index("db = open_sqlcipher(") < smoke.index(empty) < smoke.index("db.close()")
    assert smoke.index("lifecycle_tables = ") < smoke.index(member) < smoke.index("db.close()")
    assert (
        'if name.startswith("search_status_")} == {"search_status_coverage", '
        '"search_status_household", "search_status_current", "search_status_route_index"};'
    ) in smoke
```

The single-head assertion is valid only for this explicitly sequenced0025 task;
the later owner0026 author updates it when that separate migration is dispatched.

## Rebase checkpoint: remaining activation work and exact gate inventory

This revision is a **source-only rebase, not an executable activation handoff**.
It preserves the full durable goal and does not reinterpret the implemented
process guard as authenticated persistence. ROOT fresh post-format verification
observed 76 passes and the same five inherited cleanup failures (39910e);
Ruff/format and strict type checks passed. Guard verification is not full-gate
acceptance. All durable tests below are proposed, not observed results.

### Existing fixture work to preserve versus remaining subject conversion

The capture appendix was read in full at SHA256
8dd014420576a83cef84c3a56934a3d419401f5e7b4f70400edcbf0a6db8b206:
`docs/superpowers/plans/2026-09-24-search-subject-capture-fixture.md`.
The compatibility appendix was read at SHA256
f9199a6568fac3b9ffa7be12ece221e2383b73c15890d72db7c5f951f1a9bb55:
`docs/superpowers/plans/2026-09-24-search-subject-fixture-compatibility.md`.

Their process-root and four factory-alias changes are already implemented. Do not
reapply compatibility Task 1 or Task 4's imports/factory aliases. Task 4's coherent
caller-supplied admission change is still required where a random explicit context
ID coexists with one_turn_context=True. Preserve the existing shared additional
factory/task/error custody, explicit database path and single acquired lease/epoch.

Remaining authored shared recipe:

- Consume the now-implemented `tests/fixtures/search_subject_capture.py`, whose
  current source hash is recorded in Step6c. ROOT's separate support acceptance
  covers its retained setup/cleanup failures; do not recreate the helper from
  an older proposal or infer durable activation from support-only verification.
- Modify `tests/fixtures/search_status_owned.py::_owner` using compatibility
  Task 2: inline async capture, real manager admission and exact returned context,
  then actual handoff begin. Its final `_Owner.subject` field and ten-field yield
  are authoritative over the earlier helper appendix's illustrative nine-field
  yield. Preserve the factory-observation wrapper and no-proof resources.
- Compatibility Task 3's exact thirteen files still need their shared-owner
  calls converted from `with _owner` to `async with _owner`:
  `test_search_status_budget_writes.py`, `test_search_status_budget_shell.py`,
  `test_search_status_route_writes.py`, `test_search_status_route_shell.py`,
  `test_search_status_route_policy.py`, `test_search_status_validation_transitions.py`,
  `test_search_status_start_replay.py`, `test_search_route_persistence.py`,
  `test_search_owned_route_empty_released.py`, `test_search_owned_route_entry_faults.py`,
  `test_search_accounting_verification.py`, `test_search_budget.py`
  (all beneath `tests/integration/search/`), and
  `tests/unit/budget/test_boundaries.py`. No broad text replacement outside them.
- Compatibility Task 5 still binds route inputs to the actual captured subject
  in `_reserved_route`, accounting `source_case.build`, and route-policy
  `_case`. Its two-authentic-household mixed-selection change preserves the
  unowned-selection/zero-financial-write oracle, not deletion authority.
- `tests/integration/data_lifecycle/test_profile_search_integrity.py::_source_chain`
  already uses the genuine passed leased database and shared owner. Its inline
  shared-owner call must also become async; it is an additional caller beyond the
  appendix's thirteen-file list. Preserve all eleven source-chain invocations,
  actual engine observer, real routes, and whole-database equality checks.

### Concrete unresolved code gaps — activation must remain held

Items2–5 and8 remain **not supplied as complete replacement bodies by this
revision**. They are required before dispatch; they are not permission to improvise
fixture authority or to omit compatibility. Items1 and6–7 record bounded source-plan
completion of local mutation capture, migration custody and reader tests only.

1. Step6c supplies the local mutation _Owner/_owner replacement, all29 context
   statement changes, five bound-original allocation changes, retained install/
   reader originals and exact authenticated positive-sidecar assertions. The
   malformed-permit, foreign-original, rollback/retry and current-CAS oracles
   remain intact. This is source-only/unrun, not the shared owner's different
   constructor/return layout and not permission for partial activation.
2. `tests/integration/search/test_search_status_bridge_transactions.py::_receipt_owner`
   uses real repository starts and needs the held same-source series capability
   specified in Step6d, not repeated calls to the single-turn helper. Its actual
   six receipt callers and `_receipt_cursor` need complete replacement bodies. The
   separate `_owner()`/bridge_probe tests intentionally exercise mechanism-only
   candidates without real repository start: leave `_deciding_cursor` and those
   probes unbound; no sidecar is fabricated for probe completion.
3. `tests/integration/search/test_search_status_workflow_shell.py::_case` has both
   `begin=True` and deferred public-decide paths, plus reused frozen
   `ports._provider_context()`. A full replacement must prepare once, transfer the
   exact original context at either actual begin, and retain its own original
   cancellation/fault/unknown-commit checks. Step6e records exact UNKNOWN and
   real failed-cleanup custody/refusal requirements; normal replacement plus
   process-contained negative harness bodies are still needed. No optional
   missing-context start or suppressed cleanup failure.
4. `tests/fixtures/search_answer_path.py::answer_fixture` still supplies a synthetic
   authority without a source capture. Its positive answer/route recipes require
   authentic captured subject/generation. This cannot merely prebind a source:
   `tests/integration/search/test_search_subject_binding.py::binding_case`
   deliberately retires the original empty fixture admission and configures its
   own real production source on the unused bridge. The final helper/caller design
   must preserve that tested exact-source boundary rather than silently replace it
   or clear a live capture. Complete bodies are not present here.
5. `tests/integration/search/test_controlled_search_workflow_composition.py::_workflow_fixture`
   and actual starts in `test_search_operation_handoff.py::_dependencies` still use
   synthetic contexts. Their real-start positives, the budget-drain harness and
   global/transport search callers need capture that respects each existing actual
   session/tracker. Do not replace an active native manager with the shared
   helper's independent manager or reopen a passed closed privacy authority.
6. Step7 now supplies the complete private migration lifetime: a genuine acquired
   lease before first native open, one engine/factory, every retained original,
   Alembic's existing supplied-connection transaction, and a retained shutdown
   task with a ten-second non-cancelling wait. Sticky cleanup errors preserve
   custody; disposal and exact private unlink require proven original/factory
   termination and precede lease release. Migration/probe callbacks return None;
   legacy denial uses this same factory, not an unmanaged second connection.
   This source-only recipe remains unimplemented/unrun and needs the proposed
   migration/reader activation and final scoped gates; it grants no runtime or
   restart authority. No foreign registry, reset, or completion token is used.
7. Step6b now supplies complete bodies for nonselected-current precedence over
   a negative conflicting index, both actual admission-index reader paths, real
   reverse scanning and both route-removal SQL readers (12 parametrized cases).
   They preserve logical all-table row snapshots and genuine original custody;
   they do not fabricate two valid operations or a cleanup capability. These
   supporting tests remain unimplemented/unrun and depend on the complete capture
   and route recipe conversion. Direct removal-reader coverage does not qualify
   the separately held cleanup-owner/completion boundary in item5.
8. Step1 now supplies the exact packaging and existing Makefile physical-line100
   source hunk. The migration source test parses the correct TOML force-include
   table and locates the single migration smoke command, asserting statement
   ordering after upgrade/table enumeration and before close. Neither hunk nor
   test has been applied/executed. Final production import/type checks, schema
   boundary review, selected fixture bodies, final scoped path manifest and
   per-group test counts still need freeze.

The five inherited cancellation/privacy failures retain their assertions and
faults. They cannot become positive cleanup qualification through this sidecar.
Either the unchanged known failure is explicitly retained as diagnostic evidence
with ROOT acceptance still held, or a separately authorized genuine completion
task resolves it. No xfail, expected-error conversion, status/native-original
discard or manufactured completion is part of this plan.

### Finite proposed commands

ROOT owns all runtime. The sole independently specified next diagnostic is the
standalone existing-interface durable RED above; source-audit its exact new file
before one execution. No full durable activation is authorized by these commands.

Every launched command uses the existing .venv and this same bounded process-group
wrapper. Check available storage before each group and stop below 512 MiB or on
ENOSPC; do not delete data to continue.

```sh
bounded() {
  .venv/bin/python -c '
import os, signal, subprocess, sys
def interrupted(signum, frame):
    raise KeyboardInterrupt
signal.signal(signal.SIGTERM, interrupted)
child_env = dict(os.environ, TMPDIR="/private/tmp", PYTHONDONTWRITEBYTECODE="1")
child = subprocess.Popen(sys.argv[1:], start_new_session=True, env=child_env)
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

Before durable production changes, run only the new behavioral regression:

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_search_durable_subject_binding_baseline.py::test_genuine_preroute_current_without_subject_linkage_is_not_projectable
```

Expected before-change result: the select-in-UoW exception expectation fails.
After implementation, the same assertion must pass with a terminal rolled-back
reader and exact unchanged post-corruption database snapshot.

Preserve the already-green process compatibility and custody cases:

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_search_process_binding_baseline.py \
  tests/integration/search/test_search_process_binding.py \
  tests/integration/search/test_search_status_mutations.py::test_actual_start_requires_configured_process_guard_before_sql_mutation \
  tests/integration/search/test_search_status_mutations.py::test_live_process_guard_cannot_be_reconfigured_by_current_owner
```

Only after all code gaps above are filled and source reviewed, proposed durable
positive/negative and migration gates are:

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_search_durable_subject_binding_baseline.py \
  tests/integration/search/test_search_durable_subject_binding.py \
  tests/integration/search/test_search_durable_subject_routes.py
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_search_subject_binding_migration.py \
  tests/integration/search/test_search_status_schema.py
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/unit/budget/test_boundaries.py::test_web_search_budget_requires_exact_current_provider_review_purpose \
  tests/unit/budget/test_boundaries.py::test_web_search_budget_uses_real_provider_review_price_and_inserts_reservation \
  tests/integration/search/test_search_budget.py::test_search_call_count_is_server_issued_and_exactly_one \
  tests/integration/search/test_search_status_budget_writes.py::test_malformed_actual_ownership_rejects_before_any_source_insert \
  tests/integration/search/test_search_status_route_writes.py::test_wrong_authentic_owner_or_forged_capability_rejects_without_source_write \
  tests/integration/search/test_search_status_start_replay.py::test_exact_record_and_start_identity_rejects_without_read \
  tests/integration/search/test_search_accounting_verification.py::test_real_success_reopens_in_caller_uow_without_writes \
  tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_mixed_selected_set_rejects_before_first_financial_mutation
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_search_status_mutations.py::test_real_admitted_start_allocates_once_and_selection_is_read_only \
  tests/integration/search/test_search_status_mutations.py::test_start_rollback_same_permit_retry_allocates_sequence_one \
  tests/integration/search/test_search_status_workflow_shell.py::test_real_start_then_decision_originals_and_acknowledged_rows \
  tests/integration/search/test_search_status_bridge_transactions.py::test_receipt_preserved_and_late_close_generation_needs_own_ack \
  tests/integration/search/test_search_subject_binding.py \
  tests/integration/data_lifecycle/test_profile_search_integrity.py
```

These are exact named proposals, not a claim of exhaustive projection/cancellation
coverage. Step6b adds the exact projection module gate; its capture/route
dependencies and final finite answer/route/shell gates must be completed before freeze. Preserve the exact five
known-failing cancellation/privacy selectors from process-first as a separate
before/after diagnostic group, not included in an all-green count:

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q --tb=short \
  tests/integration/search/test_search_operation_budget_drain.py::test_actual_wrapper_joins_search_reserve_worker_before_reconciliation \
  tests/integration/search/test_search_operation_budget_drain.py::test_unregistered_search_drain_covers_late_reserve_commit \
  tests/integration/search/test_search_operation_budget_drain.py::test_unregistered_search_drain_covers_queued_reserve_before_claim \
  tests/integration/privacy/test_global_reconciliation_runtime.py::test_controlled_search_pending_handoff_is_covered_before_budget_scan \
  tests/integration/privacy/test_transport_reconciliation.py::test_adapter_cancellation_closes_real_controlled_search_owner
```

No migration or runtime was executed during this rebase. Migration sequencing
remains search0025 after actual0024 and owner-lockout0026 after search0025.
