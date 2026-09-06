# Phase 1 Backup Recovery Repair Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Repair the rejected Phase 1 backup/recovery slice on `integration/phase1-backup-repair` so it can receive a fresh independent re-review.

**Architecture:** Build on the approved `feat/phase1-integration` production WebAuthn stack and keep backup/recovery as an ordered extension. Recovery must be fail-closed: every mutable restore effect is owned by a restore id, guarded by one install lock, journaled with closed phases and path/secret identity checks, and rollback never deletes unowned state.

**Tech Stack:** Python 3.12, SQLCipher, Alembic, py_webauthn, Typer CLI, pytest, Ruff, mypy.

## Global Constraints

- Preserve user README and unrelated work.
- Use TDD for repair behavior: write a failing test first, watch it fail, then implement.
- Keep production passkey verification on the maintained `webauthn` package; do not reintroduce custom Ed25519 passkey recovery.
- Recovery passkey challenges must be fresh, one-use, and bound to restore id, archive id, manifest digest, device, activation phase, RP ID, origin, user handle, and owner capability.
- PIN plus recovery-code activation must atomically mark the restored recovery code consumed and reject replay.
- Managed backup migration must be after `0010_production_webauthn` with force-includes, wheel smoke checks, and migration tests updated.
- Restore activation and rollback must be protected by a process-crash-safe exclusive recovery lock spanning empty-check, staging, factor verification, import, activation, and rollback.
- Rollback may delete only journal-proven resources created by the same restore id and phase, with path ownership and inode/identity rechecks.
- Production recovery-key local-presence must consume a real signed/atomic local-presence source if available; otherwise it must fail closed.
- Managed backup deletion reconciliation must delete matching managed backups and create an idempotent verified post-deletion record without resurrecting deleted profiles.
- Secret FD handling must preserve argv/log redaction and reject inherited/same descriptor hazards.

---

### Task 1: Linearize Managed Backup Migration

**Files:**
- Move: `apps/core/migrations/versions/0010_managed_backups.py` to `apps/core/migrations/versions/0012_managed_backups.py`
- Modify: `apps/core/pyproject.toml`
- Modify: `Makefile`
- Modify: `tests/integration/storage/test_migrations.py`
- Modify: `tests/security/test_scenario_guard.py`

**Interfaces:**
- Consumes: approved `0010_production_webauthn`
- Produces: single Alembic head `0012_managed_backups`

- [ ] Write a failing migration test that asserts `command.upgrade(..., "head")` has a single final version of `0012_managed_backups` and includes both WebAuthn and backup tables.
- [ ] Run `pytest tests/integration/storage/test_migrations.py -q` and confirm the current failure is multiple Alembic heads or old `0010_managed_backups` expectations.
- [ ] Rename the migration, set `revision = "0012_managed_backups"` and `down_revision = "0010_production_webauthn"`.
- [ ] Update package force-includes, Makefile wheel smoke, and scenario guard expectations.
- [ ] Run the focused migration tests and confirm green.

### Task 2: Replace Replayable Restored Passkey Flow

**Files:**
- Modify: `apps/core/src/tuntun_core/services/data_lifecycle/recovery.py`
- Modify: `apps/core/src/tuntun_core/cli/commands/recovery.py`
- Modify: `tests/integration/data_lifecycle/test_fresh_mac_restore.py`
- Modify: `tests/unit/test_cli.py`

**Interfaces:**
- Consumes: `WebAuthnCeremonyVerifier`, `StoredWebAuthnCredential`, restored DB `webauthn_credentials`
- Produces: `RestoredPasskey` containing WebAuthn assertion material and restore-bound expected challenge

- [ ] Add failing tests for software Ed25519-only rejection, wrong RP/origin, wrong user handle, cloned counter, stale/wrong restore binding, and captured assertion replay.
- [ ] Run each new test and confirm it fails for the rejected behavior.
- [ ] Implement restore passkey verification using the production WebAuthn verifier and restored credential schema.
- [ ] Bind and atomically consume a restore challenge inside the restored database.
- [ ] Update sign count with CAS and reject replay/counter regression.
- [ ] Run focused fresh-Mac restore passkey tests.

### Task 3: Make PIN Recovery Code Single-Use

**Files:**
- Modify: `apps/core/src/tuntun_core/services/data_lifecycle/recovery.py`
- Modify: `tests/integration/data_lifecycle/test_fresh_mac_restore.py`

**Interfaces:**
- Consumes: restored DB `owner_recovery_factors`
- Produces: atomic `recovery_code_used=1` transition for the exact matched row

- [ ] Add failing replay tests showing the same PIN+code cannot activate twice.
- [ ] Implement one transaction that checks PIN/code HMACs and updates `recovery_code_used=1` only from `0`.
- [ ] Run the focused PIN+code tests.

### Task 4: Close Restore Journal, Ownership, and Locking

**Files:**
- Modify: `apps/core/src/tuntun_core/services/data_lifecycle/recovery.py`
- Modify: `tests/integration/data_lifecycle/test_fresh_mac_restore.py`

**Interfaces:**
- Consumes: `KeychainStagedRestore`
- Produces: closed restore journal with restore id, backup id/archive id, manifest digest, owned staging path, imported secret targets, target database identity, and terminal rollback state

- [ ] Add failing tests for invalid phase, wrong restore id, wrong manifest/archive, journal replay, arbitrary path substitution, staged secret substitution, imported secret substitution, and foreign DB/secret preservation.
- [ ] Add failing concurrent stage/activation tests proving one exclusive restore lock spans empty-check through activation/rollback.
- [ ] Add a crash injection test between hardlink publication and journal phase update that requires inode-bound cleanup.
- [ ] Implement a restore lock acquired at `stage()` and released only after activation or rollback.
- [ ] Replace open journal parsing with closed phase validation and identity/MAC-equivalent ownership checks.
- [ ] Record target DB identity immediately after publication, then fail safely on crash/restart.
- [ ] Run focused restore journal/lock tests.

### Task 5: Bind Managed Backup Restore State and Reconciliation

**Files:**
- Modify: `apps/core/migrations/versions/0012_managed_backups.py`
- Modify: `apps/core/src/tuntun_core/services/data_lifecycle/backup.py`
- Modify: `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py`
- Modify: `tests/integration/data_lifecycle/test_backup_restore.py`
- Modify: `tests/integration/data_lifecycle/test_export_delete.py`

**Interfaces:**
- Consumes: `BackupRestoreCommand.idempotency_key`
- Produces: CAS-bound restore state and deployable deletion reconciliation

- [ ] Add failing tests for concurrent normal restores and terminal-state ownership by restore id.
- [ ] Add failing SQL deletion reconciliation tests where backups whose manifests contain a deleted profile are marked failed/deleted and post-deletion backup creation is idempotent.
- [ ] Add migration columns needed for restore run id and deleted-profile reconciliation.
- [ ] Implement CAS transitions: eligible -> `restore_running` with restore id, same restore id -> `restored` or restore failure, conflicting restore id rejected.
- [ ] Implement manifest-indexed profile containment reconciliation and idempotent post-deletion backup records.
- [ ] Run focused backup restore and export-delete tests.

### Task 6: Local-Presence and CLI FD Hardening

**Files:**
- Modify: `apps/core/src/tuntun_core/services/data_lifecycle/backup.py`
- Modify: `apps/core/src/tuntun_core/bootstrap/action_memory.py`
- Modify: `apps/core/src/tuntun_core/cli/commands/backup.py`
- Modify: `apps/core/src/tuntun_core/cli/commands/recovery.py`
- Modify: `tests/security/test_backup_encryption.py`
- Modify: `tests/unit/test_backup_cli.py`
- Modify: `tests/unit/test_cli.py`

**Interfaces:**
- Consumes: production local-presence authority if available; otherwise fail-closed source
- Produces: no fabricated CLI/local-presence receipts; no inherited or duplicate secret FDs

- [ ] Add failing tests that env/CLI-fabricated local presence is rejected in production composition.
- [ ] Add failing tests for same FD rejection and close-on-exec on caller-provided secret descriptors.
- [ ] Wire production composition to a real signed/atomic presence authority if present; otherwise make the provider fail closed.
- [ ] Set original secret descriptors non-inheritable after validation and reject same descriptor use.
- [ ] Run backup CLI and recovery CLI tests.

### Task 7: Package, Scan, and Re-Review Evidence

**Files:**
- Modify: packaging metadata and tests only as needed.

**Interfaces:**
- Consumes: all repaired behavior
- Produces: committed repair branch with evidence for independent re-review

- [ ] Run focused backup/recovery/passkey/migration/composition/security tests.
- [ ] Run Ruff format/check, mypy, OpenAPI/schema/package checks, private-data scan, wheel smoke, and merge compatibility checks where locally available.
- [ ] Commit coherent fixes with clear messages.
- [ ] Record exact verification evidence and residual physical gates in the final handoff.
