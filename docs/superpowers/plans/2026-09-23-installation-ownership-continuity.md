# Installation Ownership Continuity Implementation Plan

Status: SOURCE-ONLY DRAFT undergoing complete-code self-review. Do not execute until ROOT accepts the whole document.

Task 1 is implemented and independently reviewed/accepted source-offline (456 tests pass). ROOT's `.superpowers/sdd/installation-ownership-task-1-fix-brief.md` supersedes the pre-fix store body below for containing-directory durability, repeated acknowledgement barriers, and precise historical-fixture compatibility. Use accepted source; do not recopy the historical pre-fix body. Evidence: `.superpowers/sdd/installation-ownership-task-1-root-acceptance.md`. Tasks 2–6 remain draft and held, including the separately identified native publisher terminal-lifetime prerequisite. Foundation completion alone is not connected-deliverable completion.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Connect the verified fresh installer to authenticated installation ownership provenance, and make every existing restoration, rollback and credential-insertion path preserve permanent setup denial.

**Architecture:** An immutable target-signed intent binds one consumed installation operation to one database genesis; an immutable separately signed ready receipt becomes valid only with matching committed SQL state. An installation-local permanent deny-only marker takes precedence over both, including on a fresh-Mac restore without an installed signing key. Existing migration, storage CLI, restore, credential and recovery entry points call these mechanisms; no owner HTTP or listener is adopted.

**Tech Stack:** Existing Python 3.12, SQLCipher/SQLAlchemy, Alembic, Pydantic, cryptography P-256 ECDSA, POSIX descriptor APIs and `flock`, pytest, Ruff and mypy; no new dependency.

## Global Constraints

- Governing specification: `docs/superpowers/specs/2026-09-23-installation-ownership-continuity-design.md`.
- Authority remains approved first-owner Option A boundaries 1, 5, 6 and 7 and `.superpowers/sdd/first-owner-rollback-scope-resolution.md`.
- “Only the verified, consumed fresh-install operation may prepare positive installation genesis.”
- “Generic migrations, CLI path arguments, missing databases, latest lifecycle records and row counts cannot authorize genesis.”
- “Acquisition order is installation process-shared lock before SQL writer/exclusive admission, consistently across CLI and async service processes.”
- “No native prompt, external signer operation or network I/O belongs inside the SQL writer.”
- “Unknown commits wait for original terminal release, then reconcile the exact original request; timeout/exception is not rollback evidence.”
- “No Git writes/installs/downloads/network/listeners/browser/native execution/installed DB/Keychain/credentials/clock/settings/robot/VPN.”
- ROOT owns all runtime. Every command below is a future ROOT-owned offline command, not permission for the plan author or a source-only reviewer to execute it.
- Existing `.venv` only. Preserve unrelated dirty changes. No package installation or Git commit step.
- Do not edit `create_owner_app`, `production_installed_phase1_application`, listener dispatch, Reachy transport, first-owner browser/native admission, first-pair issuers or lockout qualification in this deliverable.
- Whole-Mac replay of every trusted local store is outside the demonstrated protection. Known restoration never qualifies as first setup.

## Review gate and exact deliverable

ROOT must read this entire plan before implementation. The deliverable is complete only when actual verified installation preparation, registered `storage sqlcipher-init`, all three restoration implementations, old-child rollback, recovery resume/startup and canonical credential insertion are connected and tested together. A signed file or migration by itself is not an independently complete project.

The complete restore lifetime implementation and its executable tests are an integral part of this plan: `.superpowers/sdd/installation-ownership-projection-plan-appendix.md`. Read it completely before Tasks 3–5. Its post-finalization wrapper and quarantine bodies are authoritative; no synchronous projection inside old publication/rollback bodies is allowed. ROOT's complete foundation edge-case tests are in `.superpowers/sdd/installation-ownership-foundation-tests-plan.md`; read those before Task 1. These are source-only plan artifacts, not production helpers.

No task may report first-owner onboarding, first-pair cancellation, lockout recovery, installed capability or Phase 1 complete. This project produces and consumes installation continuity; subsequent approved ceremonies must additionally bind their own requests, browser proofs, native authentication and transactional closure.

## Source findings that determine the implementation

1. `deploy/lifecycle.py:598` consumes the verified bootstrap before creating the install journal. `_claim_bootstrap_and_consume` currently discards the native `BootstrapConsumptionClaim`. Return that exact value; do not reconstruct it from a CLI flag or the newest journal.
2. `deploy/bootstrap_preflight.py:99,121,946` supplies the exact issued-preflight registry and consuming operation. `deploy/native_bootstrap.py:520` defines `BootstrapConsumptionClaim`; its `claim_path` is not necessarily `ReleaseLayout.bootstrap_claims`.
3. `deploy/installed_authority.py:100` exposes `MacOSLocalPresenceSigner.public_key_der(TARGET_KEY_ID)` and `.sign(TARGET_KEY_ID, payload)` for the existing P-256 target key. `production_installed_approval(mode="verify-installed", home=..., container=...)` proves its currently approved target. Do not call `ensure_local_presence_target_key` from continuity code.
4. `ProductionLifecycleOps.initialize_sqlcipher` invokes registered `storage sqlcipher-init`; the command currently forwards only a path to `upgrade_encrypted`. The child can read a fixed signed intent under its actual OS-derived installation directory. No new authority-bearing flag, environment variable, bearer file or unchecked process descriptor is necessary.
5. `upgrade_encrypted` reserves a fresh destination before opening it and migrates inside an explicit writer transaction. Its fresh callback must run on that same `Connection`, after Alembic and before commit. Generic callers pass no callback and obtain `unavailable` SQL state.
6. `SqlBackupRestoreSwitcher` has an asynchronous exclusive worker boundary; acquire the installation lock outside `run_exclusive_sync`. Its final `VerifiedBackupStagedSnapshot.require_published_at` verifies the original snapshot digest: project closure only after that check.
7. `KeychainRestoreSwitcher` publishes before importing secrets. Its existing `KeychainStagedRestore.recovery_bundle.sqlcipher_db_key.root_key` supplies the already-verified database key for post-publication closure. No installed target key is required to create a deny-only marker.
8. Both rollback coordinators restore the current symlink before invoking the old release's storage command. Fence before the symlink transition and again at the parent restore/restart prerequisites. `_attempt_recovery_steps` catches errors and continues; failed fencing must suppress dependent link/database/start operations without suppressing safe cleanup.
9. Recovery skips steps already marked successful. Establish/revalidate denial at resume admission and before successful recovery completion even when the journal skips database restoration and service startup.
10. An older restored schema may lack the continuity table. Keep the external marker authoritative; verify the schema using the executing old release's `storage verify-migration-graph --database-state`. Never migrate a deliberately restored old schema from the new controller.

## Files and ownership

New production files:

- `apps/core/src/tuntun_core/services/identity/installation_ownership.py`: strict immutable provenance/receipt types and canonical serialization.
- `apps/core/src/tuntun_core/deploy/ownership_store.py`: private durable immutable-file publication, process-shared lock, permanent negative fence, target-domain signatures and verified reads.
- `apps/core/src/tuntun_core/deploy/installation_ownership.py`: exact native-issued install preparation, fixed installed CLI composition, committed-readback readiness and original-operation reconciliation.
- `apps/core/src/tuntun_core/adapters/sqlcipher/installation_ownership.py`: same-transaction genesis/closure, qualified closure projection and eligibility cross-checks.
- `apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py`: owned restore projection and qualified restore-only historical-schema denial (recovery appendix).
- `apps/core/src/tuntun_core/adapters/sqlcipher/ownership_reconciliation.py`: actual startup preservation, with no positive promotion.
- `apps/core/migrations/versions/0024_installation_ownership.py`: one linear migration; no positive provenance creation.

Existing production files modified:

- `apps/core/src/tuntun_core/deploy/lifecycle.py`: preserve consumed claim, prepare before candidate storage initialization, mandatory rollback fencing and old-child postchecks.
- `apps/core/src/tuntun_core/cli/commands/storage_probe.py`: exact-path authenticated initialization, fenced direct restoration and closure after migration.
- `apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py`: fresh callback inside the existing writer only.
- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py`: canonical `owner_admin` insertion closure in the caller's transaction.
- `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py`: fenced managed restoration and post-digest closure.
- `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py`: exact failed-original quarantine and fail-fast factory admission (recovery appendix).
- `apps/core/src/tuntun_core/services/data_lifecycle/recovery.py`: fresh-Mac deny-only fencing, post-import SQL projection, rollback and startup reconciliation.
- `apps/core/src/tuntun_core/bootstrap/action_memory.py`, `bootstrap/container.py`, and `cli/commands/backup.py`: pass the already-known database path into restore composition; do not discover a path after taking the SQL exclusive lock.
- `apps/core/src/tuntun_core/adapters/sqlcipher/models.py`, `apps/core/pyproject.toml`: metadata and explicit migration packaging.
- `Makefile`: retain old migration asset assertions, add the new packaged asset and update the packaged current-head assertion.

New tests:

- `tests/unit/deploy/test_ownership_store.py`.
- `tests/integration/storage/test_installation_ownership.py`.
- `tests/integration/deploy/test_installation_ownership_lifecycle.py`.

Existing tests extended:

- `tests/integration/storage/test_migrations.py`.
- `tests/integration/storage/test_production_owner_passkeys.py`.
- `tests/integration/deploy/test_core_macos_lifecycle.py`.
- `tests/integration/data_lifecycle/test_backup_restore.py`.
- `tests/integration/data_lifecycle/test_fresh_mac_restore.py`.
- `tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py`.
- `tests/integration/timers/test_timer_migration.py`.
- `tests/integration/search/test_search_status_schema.py`.
- `tests/unit/test_package_smoke.py`.

## Fixed state and interfaces

The fixed store for database `P` is `P.parent / "ownership-continuity"`, with `lock`, `intent.json`, `ready.json`, and `closed.json`. It is a sibling of database snapshots and recovery journals, never a member of a portable archive. Production positive composition additionally requires `P == ReleaseLayout.for_home(owner_home()).database`; negative restore fences use the already-authorized target database path, including fresh-Mac recovery's configured path.

Files are immutable. The first positive intent wins. `closed.json` is never removed, overwritten or weakened; every later operation can only observe its permanent denial. A malformed or unsafe named `closed.json` also denies eligibility, but cannot satisfy a successful durable-fence acknowledgement. A restore with no marker must create and fsync a valid one before publication. A marker is negative policy state, not evidence that restoration succeeded.

Use separate signing domains:

```python
INTENT_DOMAIN = b"tuntun:installation-ownership:intent:v1\0"
READY_DOMAIN = b"tuntun:installation-ownership:ready:v1\0"
```

SQL states are `unavailable`, `eligible`, `closed_enrolled`, `closed_restore`, and `closed_failed`. Migration creates one `unavailable` row. No runtime count or missing row can promote it. All closed states are terminal. Closed legacy rows are valid negative provenance and must not break ordinary authenticated passkey additions.

### Complete shared contracts

Create `services/identity/installation_ownership.py` with this content:

```python
from __future__ import annotations

import hashlib
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator
from tuntun_contracts.base import canonical_mapping_bytes

Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Identifier = Annotated[
    str,
    Field(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"),
]


class OwnershipIntent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    schema_version: Literal["tuntun.installation-ownership.intent.v1"]
    installation_epoch: Identifier
    database_genesis_id: Identifier
    install_record_id: Identifier
    target_id: Annotated[str, Field(pattern=r"^target:[A-Za-z0-9_-]{8,64}$")]
    target_public_key_sha256: Digest
    approved_uid: Annotated[int, Field(ge=1)]
    home_sha256: Digest
    home_device: Annotated[int, Field(ge=0)]
    home_inode: Annotated[int, Field(gt=0)]
    approval_commitment_sha256: Digest
    source_policy_sha256: Digest
    consumed_claim_sha256: Digest
    preflight_report_sha256: Digest
    candidate_manifest_sha256: Digest

    @field_validator("installation_epoch", "database_genesis_id", "install_record_id")
    @classmethod
    def non_nil_identifiers(cls, value: str) -> str:
        if UUID(value).int == 0 or str(UUID(value)) != value:
            raise ValueError("ownership identifier invalid")
        return value

    def canonical(self) -> bytes:
        return canonical_mapping_bytes(self.model_dump(mode="python"))

    def digest(self) -> str:
        return hashlib.sha256(self.canonical()).hexdigest()


class OwnershipReady(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    schema_version: Literal["tuntun.installation-ownership.ready.v1"]
    intent_sha256: Digest
    installation_epoch: Identifier
    database_genesis_id: Identifier

    @field_validator("installation_epoch", "database_genesis_id")
    @classmethod
    def non_nil_identifiers(cls, value: str) -> str:
        if UUID(value).int == 0 or str(UUID(value)) != value:
            raise ValueError("ownership identifier invalid")
        return value

    def canonical(self) -> bytes:
        return canonical_mapping_bytes(self.model_dump(mode="python"))


class OwnershipFence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    schema_version: Literal["tuntun.installation-ownership.closed.v1"]
    first_operation_id: Identifier
    reason: Literal["restore", "rollback", "failed_install", "enrolled", "inconsistent"]

    @field_validator("first_operation_id")
    @classmethod
    def non_nil_identifiers(cls, value: str) -> str:
        if UUID(value).int == 0 or str(UUID(value)) != value:
            raise ValueError("ownership identifier invalid")
        return value

    def canonical(self) -> bytes:
        return canonical_mapping_bytes(self.model_dump(mode="python"))


class SignedOwnershipRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    payload_b64: Annotated[str, Field(min_length=4, max_length=24000)]
    signature_b64: Annotated[str, Field(min_length=4, max_length=256)]

    def canonical(self) -> bytes:
        return canonical_mapping_bytes(self.model_dump(mode="python"))
```

No API or client DTO registry is changed.

### Task 1: Durable witness store connected to the SQL projection

**Files:** Create the shared contracts, `deploy/ownership_store.py`, SQL adapter, migration and new store/storage tests; modify SQL metadata, migration packaging and head assertions listed above.

**Interfaces:**

- `OwnershipStore(database: Path).locked() -> Iterator[LockedOwnershipStore]` acquires a nonblocking process-shared exclusive lock before any SQL admission.
- `LockedOwnershipStore.read(name: str) -> bytes | None`, `.publish(name: str, raw: bytes) -> None`, `.fence(reason, operation_id) -> OwnershipFence`, `.require_fenced() -> OwnershipFence`, `.require_open() -> None` operate only on the four fixed names.
- `sign_record(payload: bytes, domain: bytes, signer: MacOSLocalPresenceSigner) -> bytes` and `verify_record(raw: bytes, domain: bytes, public_der: bytes) -> bytes` never open SQL.
- `seed_genesis_in_tx(tx, intent: OwnershipIntent) -> None`; `close_ownership_in_tx(tx, *, state: str, closure_id: str, household_id: str | None = None, subject_id: str | None = None) -> bool`; `require_exact_genesis_in_tx(tx, intent) -> None` never open a second transaction.

- [x] **Step 1: Add the actual negative/default and immutable-store tests.**

```python
def test_generic_migration_never_creates_positive_scope(migrated_database):
    with migrated_database.engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT state,scope_json,scope_sha256 FROM installation_ownership WHERE singleton=1"
        ).one()
    assert tuple(row) == ("unavailable", None, None)


def test_restore_fence_survives_store_reopening(tmp_path):
    from uuid import uuid4
    from tuntun_core.deploy.ownership_store import OwnershipStore

    database = tmp_path.resolve() / "tuntun.db"
    operation = uuid4()
    with OwnershipStore(database).locked() as store:
        first = store.fence("restore", operation)
        assert store.require_fenced() == first
    with OwnershipStore(database).locked() as store:
        assert store.fence("rollback", uuid4()) == first
        with pytest.raises(PermissionError, match="ownership_closed"):
            store.require_open()


def test_second_store_cannot_enter_the_same_lock(tmp_path):
    from tuntun_core.deploy.ownership_store import OwnershipStore

    database = tmp_path.resolve() / "tuntun.db"
    with OwnershipStore(database).locked():
        with pytest.raises(PermissionError, match="ownership_busy"):
            with OwnershipStore(database).locked():
                raise AssertionError("second lock was admitted")
```

The tests import `pytest` normally. Place migration assertions in the integration storage test, where the existing `migrated_database` fixture supplies `.engine`, `.path`, `.key`; place file-only tests in the unit test.

- [x] **Step 2: ROOT runs the focused red tests.**

```bash
.venv/bin/python -m pytest -q tests/unit/deploy/test_ownership_store.py tests/integration/storage/test_installation_ownership.py --tb=short
```

Expected: missing production modules/table, not a native prompt, real Keychain read or network access.

- [x] **Step 3: Implement the store using the following complete file body.**

```python
from __future__ import annotations

import base64
import fcntl
import os
import stat
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID, uuid4

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.config.secure_paths import (
    _require_no_unsafe_acl,
    absolute_lexical_path,
    ensure_private_directory,
    open_trusted_directory,
)
from tuntun_core.deploy.host_approval import read_owner_only_fd_bounded
from tuntun_core.deploy.installed_authority import MacOSLocalPresenceSigner, TARGET_KEY_ID
from tuntun_core.services.identity.installation_ownership import (
    OwnershipFence,
    SignedOwnershipRecord,
)

INTENT_DOMAIN = b"tuntun:installation-ownership:intent:v1\0"
READY_DOMAIN = b"tuntun:installation-ownership:ready:v1\0"
_NAMES = frozenset({"intent.json", "ready.json", "closed.json"})
_MAX_BYTES = 32768


def _private(fd: int) -> None:
    row = os.fstat(fd)
    if (not stat.S_ISREG(row.st_mode) or row.st_nlink != 1
            or row.st_uid != os.geteuid() or stat.S_IMODE(row.st_mode) != 0o600):
        raise PermissionError("ownership_storage_invalid")
    _require_no_unsafe_acl(fd, "ownership_storage_invalid")


def _finish_cleanup(
    operations: tuple[tuple[str, Callable[[], None]], ...], primary: BaseException | None,
) -> None:
    failures: list[tuple[str, BaseException]] = []
    for label, operation in operations:
        try:
            operation()
        except BaseException as error:
            failures.append((label, error))
    if not failures:
        return
    if primary is not None:
        for label, _ in failures:
            primary.add_note(f"ownership cleanup failed: {label}")
        return
    label, error = failures[0]
    error.add_note(f"ownership cleanup failed: {label}")
    for secondary, _ in failures[1:]:
        error.add_note(f"ownership cleanup failed: {secondary}")
    raise error


class LockedOwnershipStore:
    def __init__(self, parent_fd: int) -> None:
        self._parent_fd = parent_fd

    def read(self, name: str) -> bytes | None:
        if name not in _NAMES:
            raise ValueError("ownership_name_invalid")
        try:
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC,
                         dir_fd=self._parent_fd)
        except FileNotFoundError:
            return None
        primary: BaseException | None = None
        try:
            _private(fd)
            before = os.fstat(fd)
            raw = read_owner_only_fd_bounded(fd, _MAX_BYTES)
            after = os.stat(name, dir_fd=self._parent_fd, follow_symlinks=False)
            if ((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns,
                 before.st_ctime_ns) !=
                    (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns,
                     after.st_ctime_ns)):
                raise PermissionError("ownership_storage_changed")
            return raw
        except BaseException as error:
            primary = error
            raise
        finally:
            _finish_cleanup((("record descriptor", lambda: os.close(fd)),), primary)

    def publish(self, name: str, raw: bytes) -> None:
        if name not in _NAMES or type(raw) is not bytes or not 0 < len(raw) <= _MAX_BYTES:
            raise ValueError("ownership_record_invalid")
        existing = self.read(name)
        if existing is not None:
            if existing != raw:
                raise PermissionError("ownership_record_conflict")
            return
        temporary = f".{name}.{uuid4().hex}.tmp"
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
                     | os.O_CLOEXEC, 0o600, dir_fd=self._parent_fd)
        published = False
        identity = os.fstat(fd)
        primary: BaseException | None = None

        def unlink_owned_temporary() -> None:
            try:
                current = os.stat(temporary, dir_fd=self._parent_fd, follow_symlinks=False)
            except FileNotFoundError:
                return
            if (current.st_dev, current.st_ino) != (identity.st_dev, identity.st_ino):
                raise PermissionError("ownership_temporary_changed")
            os.unlink(temporary, dir_fd=self._parent_fd)

        try:
            _private(fd)
            offset = 0
            while offset < len(raw):
                written = os.write(fd, raw[offset:])
                if written <= 0:
                    raise OSError("ownership_write_incomplete")
                offset += written
            os.fsync(fd)
            os.link(temporary, name, src_dir_fd=self._parent_fd,
                    dst_dir_fd=self._parent_fd, follow_symlinks=False)
            published = True
        except BaseException as error:
            primary = error
            raise
        finally:
            _finish_cleanup((
                ("temporary descriptor", lambda: os.close(fd)),
                ("owned temporary", unlink_owned_temporary),
                ("directory durability", lambda: os.fsync(self._parent_fd)),
            ), primary)
        if not published or self.read(name) != raw:
            raise PermissionError("ownership_publication_unconfirmed")

    def require_open(self) -> None:
        try:
            os.stat("closed.json", dir_fd=self._parent_fd, follow_symlinks=False)
        except FileNotFoundError:
            return
        raise PermissionError("ownership_closed")

    def require_fenced(self) -> OwnershipFence:
        raw = self.read("closed.json")
        if raw is None:
            raise PermissionError("ownership_closure_unconfirmed")
        fence = OwnershipFence.model_validate_json(raw)
        if fence.canonical() != raw:
            raise PermissionError("ownership_closure_unconfirmed")
        return fence

    def fence(self, reason: str, operation_id: UUID) -> OwnershipFence:
        existing = self.read("closed.json")
        if existing is not None:
            return self.require_fenced()
        fence = OwnershipFence.model_validate({
            "schema_version": "tuntun.installation-ownership.closed.v1",
            "first_operation_id": str(operation_id), "reason": reason,
        })
        self.publish("closed.json", fence.canonical())
        return self.require_fenced()


class OwnershipStore:
    def __init__(self, database: Path) -> None:
        self.database = absolute_lexical_path(database)
        self.root = self.database.parent / "ownership-continuity"

    @contextmanager
    def locked(self) -> Iterator[LockedOwnershipStore]:
        ensure_private_directory(self.root)
        with open_trusted_directory(self.root) as parent:
            parent.revalidate()
            fd = os.open("lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC,
                         0o600, dir_fd=parent.fd)
            acquired = False
            primary: BaseException | None = None
            try:
                _private(fd)
                named = os.stat("lock", dir_fd=parent.fd, follow_symlinks=False)
                opened = os.fstat(fd)
                if (named.st_dev, named.st_ino) != (opened.st_dev, opened.st_ino):
                    raise PermissionError("ownership_storage_changed")
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    raise PermissionError("ownership_busy") from None
                acquired = True
                after = os.stat("lock", dir_fd=parent.fd, follow_symlinks=False)
                _private(fd)
                if (after.st_dev, after.st_ino) != (opened.st_dev, opened.st_ino):
                    raise PermissionError("ownership_storage_changed")
                os.fsync(fd)
                os.fsync(parent.fd)
                parent.revalidate()
                yield LockedOwnershipStore(parent.fd)
                parent.revalidate()
            except BaseException as error:
                primary = error
                raise
            finally:
                release = (() if not acquired else
                           (("lock release", lambda: fcntl.flock(fd, fcntl.LOCK_UN)),))
                _finish_cleanup((*release, ("lock descriptor", lambda: os.close(fd))), primary)


def sign_record(payload: bytes, domain: bytes, signer: MacOSLocalPresenceSigner) -> bytes:
    if domain not in {INTENT_DOMAIN, READY_DOMAIN}:
        raise ValueError("ownership_domain_invalid")
    signature = signer.sign(TARGET_KEY_ID, domain + payload)
    return SignedOwnershipRecord(
        payload_b64=base64.b64encode(payload).decode("ascii"),
        signature_b64=base64.b64encode(signature).decode("ascii"),
    ).canonical()


def verify_record(raw: bytes, domain: bytes, public_der: bytes) -> bytes:
    if domain not in {INTENT_DOMAIN, READY_DOMAIN}:
        raise ValueError("ownership_domain_invalid")
    record = SignedOwnershipRecord.model_validate_json(raw)
    if record.canonical() != raw:
        raise PermissionError("ownership_signature_invalid")
    payload = base64.b64decode(record.payload_b64, validate=True)
    signature = base64.b64decode(record.signature_b64, validate=True)
    if (base64.b64encode(payload).decode("ascii") != record.payload_b64
            or base64.b64encode(signature).decode("ascii") != record.signature_b64):
        raise PermissionError("ownership_signature_invalid")
    public = serialization.load_der_public_key(public_der)
    if not isinstance(public, ec.EllipticCurvePublicKey) or not isinstance(public.curve, ec.SECP256R1):
        raise PermissionError("ownership_signature_invalid")
    public.verify(signature, domain + payload, ec.ECDSA(hashes.SHA256()))
    return payload
```

Keep temp-file removal after a successful `link`: removing the temp name is necessary to restore the permanent file's required single-link shape. A process crash between link and unlink leaves a two-link file and therefore denies rather than blessing uncertain publication. Cleanup is never allowed to remove `intent.json`, `ready.json`, `closed.json` or `lock`.

- [x] **Step 4: Add the complete SQL shape and transition rules.**

Create `apps/core/migrations/versions/0024_installation_ownership.py` with this complete Python body:

```python
"""Installation ownership provenance; no automatic positive genesis."""

from alembic import op

revision = "0024_installation_ownership"
down_revision = "0023_search_status_lifecycle"
branch_labels = None
depends_on = None

_CREATE_TABLE = """
CREATE TABLE installation_ownership (
 singleton INTEGER PRIMARY KEY CHECK(singleton=1),
 revision INTEGER NOT NULL CHECK(typeof(revision)='integer' AND revision>=0),
 state VARCHAR(32) NOT NULL CHECK(state IN ('unavailable','eligible','closed_enrolled','closed_restore','closed_failed')),
 scope_json VARCHAR(8192),
 scope_sha256 VARCHAR(64),
 closure_id VARCHAR(36),
 household_id VARCHAR(36),
 subject_id VARCHAR(36),
 CHECK((scope_json IS NULL AND scope_sha256 IS NULL) OR
       (typeof(scope_json)='text' AND length(CAST(scope_json AS BLOB)) BETWEEN 2 AND 8192
        AND typeof(scope_sha256)='text' AND length(scope_sha256)=64
        AND scope_sha256 NOT GLOB '*[^0-9a-f]*')),
 CHECK(closure_id IS NULL OR (typeof(closure_id)='text' AND length(closure_id)=36
       AND substr(closure_id,9,1)='-' AND substr(closure_id,14,1)='-'
       AND substr(closure_id,19,1)='-' AND substr(closure_id,24,1)='-'
       AND length(replace(closure_id,'-',''))=32
       AND replace(closure_id,'-','') NOT GLOB '*[^0-9a-f]*'
       AND replace(closure_id,'-','')<>'00000000000000000000000000000000')),
 CHECK(household_id IS NULL OR (typeof(household_id)='text' AND length(household_id)=36
       AND substr(household_id,9,1)='-' AND substr(household_id,14,1)='-'
       AND substr(household_id,19,1)='-' AND substr(household_id,24,1)='-'
       AND length(replace(household_id,'-',''))=32
       AND replace(household_id,'-','') NOT GLOB '*[^0-9a-f]*'
       AND replace(household_id,'-','')<>'00000000000000000000000000000000')),
 CHECK(subject_id IS NULL OR (typeof(subject_id)='text' AND length(subject_id)=36
       AND substr(subject_id,9,1)='-' AND substr(subject_id,14,1)='-'
       AND substr(subject_id,19,1)='-' AND substr(subject_id,24,1)='-'
       AND length(replace(subject_id,'-',''))=32
       AND replace(subject_id,'-','') NOT GLOB '*[^0-9a-f]*'
       AND replace(subject_id,'-','')<>'00000000000000000000000000000000')),
 CHECK((state='unavailable' AND revision=0 AND scope_json IS NULL AND closure_id IS NULL
        AND household_id IS NULL AND subject_id IS NULL)
    OR (state='eligible' AND revision=1 AND scope_json IS NOT NULL AND closure_id IS NULL
        AND household_id IS NULL AND subject_id IS NULL)
    OR (state='closed_enrolled' AND revision>=1 AND closure_id IS NOT NULL
        AND household_id IS NOT NULL AND subject_id IS NOT NULL)
    OR (state IN ('closed_restore','closed_failed') AND revision>=1 AND closure_id IS NOT NULL
        AND household_id IS NULL AND subject_id IS NULL))
)
"""
_NO_DELETE = """
CREATE TRIGGER installation_ownership_no_delete BEFORE DELETE ON installation_ownership
BEGIN SELECT RAISE(ABORT,'installation ownership cannot be removed'); END
"""
_NO_REINSERT = """
CREATE TRIGGER installation_ownership_no_reinsert BEFORE INSERT ON installation_ownership
WHEN EXISTS (SELECT 1 FROM installation_ownership)
BEGIN SELECT RAISE(ABORT,'installation ownership cannot be replaced'); END
"""
_TRANSITION = """
CREATE TRIGGER installation_ownership_transition BEFORE UPDATE ON installation_ownership
WHEN NEW.singleton<>OLD.singleton OR NEW.revision<>OLD.revision+1
 OR (OLD.scope_json IS NOT NULL AND
     (NEW.scope_json IS NOT OLD.scope_json OR NEW.scope_sha256 IS NOT OLD.scope_sha256))
 OR NOT ((OLD.state='unavailable' AND NEW.state IN
             ('eligible','closed_enrolled','closed_restore','closed_failed'))
         OR (OLD.state='eligible' AND NEW.state IN
             ('closed_enrolled','closed_restore','closed_failed')))
 OR (NEW.state<>'eligible' AND NEW.scope_json IS NOT OLD.scope_json)
BEGIN SELECT RAISE(ABORT,'installation ownership transition invalid'); END
"""


def upgrade() -> None:
    op.execute(_CREATE_TABLE)
    op.execute("INSERT INTO installation_ownership(singleton,revision,state) VALUES(1,0,'unavailable')")
    op.execute(_NO_DELETE)
    op.execute(_NO_REINSERT)
    op.execute(_TRANSITION)


def downgrade() -> None:
    raise RuntimeError("installation ownership downgrade forbidden")
```

Rollback is through the existing verified encrypted-snapshot process and permanent external fence. The reinsert trigger also blocks `INSERT OR REPLACE` when recursive delete triggers are disabled. Do not change foundation snapshots or older revisions. Add this complete table to `apps/core/src/tuntun_core/adapters/sqlcipher/models.py` after the existing tables:

```python
installation_ownership = Table(
    "installation_ownership", metadata,
    sa.Column("singleton", sa.Integer(), primary_key=True),
    sa.Column("revision", sa.Integer(), nullable=False),
    sa.Column("state", sa.String(32), nullable=False),
    sa.Column("scope_json", sa.String(8192)),
    sa.Column("scope_sha256", sa.String(64)),
    sa.Column("closure_id", sa.String(36)),
    sa.Column("household_id", sa.String(36)),
    sa.Column("subject_id", sa.String(36)),
    sa.CheckConstraint("singleton=1"),
    sa.CheckConstraint("typeof(revision)='integer' AND revision>=0"),
    sa.CheckConstraint("state IN ('unavailable','eligible','closed_enrolled','closed_restore','closed_failed')"),
    sa.CheckConstraint(
        "(scope_json IS NULL AND scope_sha256 IS NULL) OR "
        "(typeof(scope_json)='text' AND length(CAST(scope_json AS BLOB)) BETWEEN 2 AND 8192 "
        "AND typeof(scope_sha256)='text' AND length(scope_sha256)=64 "
        "AND scope_sha256 NOT GLOB '*[^0-9a-f]*')"
    ),
    *(sa.CheckConstraint(
        f"{name} IS NULL OR (typeof({name})='text' AND length({name})=36 "
        f"AND substr({name},9,1)='-' AND substr({name},14,1)='-' "
        f"AND substr({name},19,1)='-' AND substr({name},24,1)='-' "
        f"AND length(replace({name},'-',''))=32 "
        f"AND replace({name},'-','') NOT GLOB '*[^0-9a-f]*' "
        f"AND replace({name},'-','')<>'00000000000000000000000000000000')"
    ) for name in ("closure_id", "household_id", "subject_id")),
    sa.CheckConstraint(
        "(state='unavailable' AND revision=0 AND scope_json IS NULL AND closure_id IS NULL "
        "AND household_id IS NULL AND subject_id IS NULL) OR "
        "(state='eligible' AND revision=1 AND scope_json IS NOT NULL AND closure_id IS NULL "
        "AND household_id IS NULL AND subject_id IS NULL) OR "
        "(state='closed_enrolled' AND revision>=1 AND closure_id IS NOT NULL "
        "AND household_id IS NOT NULL AND subject_id IS NOT NULL) OR "
        "(state IN ('closed_restore','closed_failed') AND revision>=1 AND closure_id IS NOT NULL "
        "AND household_id IS NULL AND subject_id IS NULL)"
    ),
)
```

Add this exact mapping to `[tool.hatch.build.targets.wheel.force-include]` in `apps/core/pyproject.toml` beside the 0023 mapping:

```toml
"migrations/versions/0024_installation_ownership.py" = "tuntun_core/_migration_assets/migrations/versions/0024_installation_ownership.py"
```

SQL adapter body:

```python
from __future__ import annotations

import re
from typing import Any
from uuid import UUID
from tuntun_core.services.identity.installation_ownership import OwnershipIntent

_CLOSED = frozenset({"closed_enrolled", "closed_restore", "closed_failed"})
_STATES = _CLOSED | {"unavailable", "eligible"}


def _uuid(value: object) -> str:
    if (type(value) is not str or len(value) != 36
            or str(UUID(value)) != value or UUID(value).int == 0):
        raise PermissionError("ownership_projection_invalid")
    return value


def _present(tx: Any) -> bool:
    return tx.exec_driver_sql(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='installation_ownership'"
    ).fetchone() is not None


def ownership_row_in_tx(tx: Any) -> dict[str, Any]:
    if not _present(tx):
        raise PermissionError("ownership_projection_missing")
    rows = tx.exec_driver_sql(
        "SELECT singleton,revision,substr(state,1,32) AS state,length(state) AS state_length,"
        "CASE WHEN length(CAST(scope_json AS BLOB))<=8192 THEN scope_json END AS scope_json,"
        "length(CAST(scope_json AS BLOB)) AS scope_length,"
        "substr(scope_sha256,1,65) AS scope_sha256,"
        "substr(closure_id,1,37) AS closure_id,substr(household_id,1,37) AS household_id,"
        "substr(subject_id,1,37) AS subject_id FROM installation_ownership LIMIT 2"
    ).mappings().all()
    if len(rows) != 1 or rows[0]["singleton"] != 1:
        raise PermissionError("ownership_projection_invalid")
    row = dict(rows[0])
    if (type(row["singleton"]) is not int or type(row["revision"]) is not int
            or row["revision"] < 0 or type(row["state"]) is not str
            or row["state"] not in _STATES or row["state_length"] != len(row["state"])):
        raise PermissionError("ownership_projection_invalid")
    if row["scope_length"] is None:
        if row["scope_json"] is not None or row["scope_sha256"] is not None:
            raise PermissionError("ownership_projection_invalid")
    else:
        if (type(row["scope_json"]) is not str or type(row["scope_length"]) is not int
                or not 2 <= row["scope_length"] <= 8192
                or type(row["scope_sha256"]) is not str
                or re.fullmatch(r"[0-9a-f]{64}", row["scope_sha256"]) is None):
            raise PermissionError("ownership_projection_invalid")
        scope = OwnershipIntent.model_validate_json(row["scope_json"])
        if (scope.canonical().decode("utf-8") != row["scope_json"]
                or scope.digest() != row["scope_sha256"]):
            raise PermissionError("ownership_projection_invalid")
    for name in ("closure_id", "household_id", "subject_id"):
        if row[name] is not None:
            _uuid(row[name])
    if row["state"] == "unavailable":
        valid = (row["revision"] == 0 and row["scope_json"] is None
                 and all(row[name] is None for name in
                         ("closure_id", "household_id", "subject_id")))
    elif row["state"] == "eligible":
        valid = (row["revision"] == 1 and row["scope_json"] is not None
                 and all(row[name] is None for name in
                         ("closure_id", "household_id", "subject_id")))
    elif row["state"] == "closed_enrolled":
        valid = (row["revision"] >= 1 and all(row[name] is not None for name in
                                             ("closure_id", "household_id", "subject_id")))
    else:
        valid = (row["revision"] >= 1 and row["closure_id"] is not None
                 and row["household_id"] is None and row["subject_id"] is None)
    if not valid:
        raise PermissionError("ownership_projection_invalid")
    return row


def _require_no_owner_history(tx: Any) -> None:
    queries = (
        "SELECT 1 FROM subjects WHERE profile_class='owner' LIMIT 1",
        "SELECT 1 FROM current_owner_authority LIMIT 1",
        "SELECT 1 FROM webauthn_credentials WHERE capability='owner_admin' LIMIT 1",
        "SELECT 1 FROM auth_credentials WHERE capability='owner_admin' LIMIT 1",
        "SELECT 1 FROM enrollment_sessions LIMIT 1",
    )
    if any(tx.exec_driver_sql(query).fetchone() is not None for query in queries):
        raise PermissionError("ownership_history_present")


def seed_genesis_in_tx(tx: Any, intent: OwnershipIntent) -> None:
    if type(intent) is not OwnershipIntent:
        raise TypeError("ownership_intent_exact_required")
    row = ownership_row_in_tx(tx)
    if row["state"] != "unavailable" or row["scope_json"] is not None:
        raise PermissionError("ownership_genesis_unavailable")
    _require_no_owner_history(tx)
    changed = tx.exec_driver_sql(
        "UPDATE installation_ownership SET revision=revision+1,state='eligible',"
        "scope_json=?,scope_sha256=? WHERE singleton=1 AND revision=? AND state='unavailable'",
        (intent.canonical().decode("utf-8"), intent.digest(), row["revision"]),
    ).rowcount
    if changed != 1:
        raise PermissionError("ownership_genesis_changed")


def require_exact_genesis_in_tx(tx: Any, intent: OwnershipIntent) -> None:
    row = ownership_row_in_tx(tx)
    if (row["state"] != "eligible" or row["closure_id"] is not None
            or row["scope_json"] != intent.canonical().decode("utf-8")
            or row["scope_sha256"] != intent.digest()):
        raise PermissionError("ownership_genesis_unavailable")
    _require_no_owner_history(tx)


def close_ownership_in_tx(
    tx: Any, *, state: str, closure_id: str,
    household_id: str | None = None, subject_id: str | None = None,
) -> bool:
    from uuid import UUID
    for value in (closure_id, household_id, subject_id):
        if value is not None and (type(value) is not str or str(UUID(value)) != value
                                  or UUID(value).int == 0):
            raise ValueError("ownership_closure_identity_invalid")
    if state not in {"closed_enrolled", "closed_restore", "closed_failed"}:
        raise ValueError("ownership_closure_invalid")
    row = ownership_row_in_tx(tx)
    if row["state"] in _CLOSED:
        return True
    changed = tx.exec_driver_sql(
        "UPDATE installation_ownership SET revision=revision+1,state=?,closure_id=?,"
        "household_id=?,subject_id=? WHERE singleton=1 AND revision=?",
        (state, closure_id, household_id, subject_id, row["revision"]),
    ).rowcount
    if changed != 1:
        raise PermissionError("ownership_projection_changed")
    return True
```

Do not close over caller SQL strings; the only variable SQL parameters above are bound values.

- [x] **Step 5: ROOT runs the focused green tests and migration suite, then reviews the task.**

The exact head, packaging and historical-fixture edits appear in Appendix E. Add one table and three triggers (65 head tables). Preserve tests that deliberately request old revisions; the new irreversible migration must not short-circuit the old downgrade regression those tests were written to exercise. Package smoke checks the new migration and current head while retaining the 0023 asset assertion.

```bash
.venv/bin/python -m pytest -q tests/unit/deploy/test_ownership_store.py tests/integration/storage/test_installation_ownership.py tests/integration/storage/test_migrations.py tests/integration/timers/test_timer_migration.py tests/integration/search/test_search_status_schema.py --tb=short
```

Expected: pass with generic migration still unavailable. No task completion claim until the following tasks connect actual producers and consumers.

### Task 2: Verified installer preparation and actual registered storage initialization

Source/offline accepted 2026-09-24 under the superseding connected task brief and
ROOT acceptance record in .superpowers/sdd/verified-installer-continuity-task-root-acceptance.md.
Final ROOT277pass; independentv2PASS. Includes failed-install permanent-fence dependency,
durable resume history and uncaptured-prebind readback retention. Historical bodies
below are not a request to replay implementation. Other tasks remain separately scoped.

Execution hold: the exact-native terminal prerequisite described in recovery appendix section 6 must cover positive readback as well as publication. `UnitOfWork.closed` or a SQLAlchemy wrapper's second close is not by itself proof that its originally captured qualified native handle/guard released. The code below is the connected producer design, not permission to execute it before that prerequisite is concretely resolved and ROOT-reviewed. Task 1 is independent.

**Files:** `deploy/installation_ownership.py`, `deploy/lifecycle.py`, `cli/commands/storage_probe.py`, `adapters/sqlcipher/migrations.py`, and `tests/integration/deploy/test_installation_ownership_lifecycle.py`.

**Interfaces:**

- `prepare_installation_ownership(layout: ReleaseLayout, preflight: VerifiedBootstrapPreflight, claim: BootstrapConsumptionClaim, record_id: UUID) -> OwnershipIntent` accepts the native type from `deploy.bootstrap_preflight`, not the legacy offline test type.
- `initialize_installed_ownership(layout: ReleaseLayout, key: bytes) -> OwnershipIntent` reads the fixed signed intent; it does not accept a caller-supplied intent, UID, origin or target.
- `require_installed_ownership_ready(layout: ReleaseLayout, key: bytes) -> OwnershipIntent` proves the signed ready receipt and exact current SQL state, with original scope/readback.
- `upgrade_encrypted(path, key, backup, *, fresh_initializer: Callable[[Connection], None] | None = None)` invokes a trusted in-process callback only on the exact reserved fresh database.

- [x] **Step 1: Preserve and verify the actual native consumption result.**

Change `_claim_bootstrap_and_consume` to return `BootstrapConsumptionClaim | None`. In the native branch return the result of `consume_verified_bootstrap_preflight`; in the legacy offline-test branch return `None` after existing consumption. Remove the older untyped fallback `consume_verified_preflight_seal` path for positive preparation: it may remain for its existing caller behavior, but its result is not a positive continuity capability.

The new preparation function must execute this validation before any positive write:

```python
from tuntun_core.deploy.bootstrap_preflight import (
    VerifiedBootstrapPreflight,
    _is_issued_bootstrap_preflight,
)
from tuntun_core.deploy.native_bootstrap import BootstrapConsumptionClaim
from tuntun_core.deploy.host_approval import read_owner_only_nofollow_bounded
from tuntun_contracts.base import parse_bounded_json_value, canonical_mapping_bytes
from datetime import UTC

def require_consumed_install(preflight: object, claim: object) -> BootstrapConsumptionClaim:
    if (type(preflight) is not VerifiedBootstrapPreflight
            or not _is_issued_bootstrap_preflight(preflight)
            or preflight.report.ok is not True
            or preflight.verification_seal._consumed is not True
            or type(claim) is not BootstrapConsumptionClaim):
        raise PermissionError("ownership_verified_install_required")
    raw = read_owner_only_nofollow_bounded(claim.claim_path, 65536)
    body = parse_bounded_json_value(raw, max_bytes=65536, max_depth=4,
                                   max_containers=16, max_structure_tokens=256)
    if not isinstance(body, dict) or canonical_mapping_bytes(body) != raw:
        raise PermissionError("ownership_consumption_invalid")
    seal = preflight.verification_seal
    expected = {
        "schema_version": "tuntun.bootstrap-consumption-claim.v1",
        "installer_id": "installer:phase1-task2",
        "one_use_nonce": seal.one_use_nonce,
        "target_id": seal.target_id,
        "approval_commitment_sha256": seal.approval_commitment_sha256,
        "candidate_version": seal.candidate_version,
        "release_tag": seal.release_tag,
        "candidate_commit": seal.candidate_commit,
        "candidate_tree": seal.candidate_tree,
        "candidate_manifest_sha256": seal.candidate_manifest_sha256,
        "source_policy_sha256": seal.source_policy_sha256,
        "preflight_runtime_manifest_sha256": seal.preflight_runtime_manifest_sha256,
        "preflight_runtime_tar_sha256": seal.preflight_runtime_tar_sha256,
        "report_sha256": seal.report_sha256,
        "expires_at": seal.expires_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
    }
    if (body != expected
            or hashlib.sha256(raw).hexdigest() != claim.claim_sha256
            or claim.one_use_nonce != seal.one_use_nonce
            or claim.report_sha256 != seal.report_sha256
            or claim.candidate_manifest_sha256 != seal.candidate_manifest_sha256
            or claim.claim_path.parent != seal.claim_dir
            or claim.claim_path.name != _claim_filename(seal.one_use_nonce)
            or seal.one_use_nonce != preflight.approval.one_use_nonce
            or seal.target_id != preflight.approval.target_id
            or seal.approval_commitment_sha256 != preflight.approval.approval_commitment_sha256
            or seal.source_policy_sha256 != preflight.approval.source_policy_sha256
            or seal.candidate_commit != preflight.approval.candidate_commit
            or seal.candidate_tree != preflight.approval.candidate_tree
            or seal.candidate_manifest_sha256 != preflight.approval.candidate_manifest_sha256):
        raise PermissionError("ownership_consumption_invalid")
    return claim
```

Use the existing seal's exact expected `_claim_filename` output as an additional claim filename comparison. The seal is already native-issued; do not reauthorize an arbitrary dataclass or dictionary by matching its public fields. The full composition bodies in the appendix perform that check and define all production entry functions used by this task.

- [x] **Step 2: Implement fixed OS/account/approved-target binding.**

The composition function calls `owner_home()` and verifies real/effective UID equality, non-root UID, exact `layout.home`, and a no-follow trusted directory snapshot for that home. It creates `production_installed_authority_container(home)` and calls `production_installed_approval(mode="verify-installed", home=home, container=container)`. It obtains the public DER from `container.local_presence_keychain_signer.public_key_der(TARGET_KEY_ID)`. These are existing approved authority readers; offline tests replace them with synthetic readers, not real Keychain calls.

The exact identity comparison and immutable intent construction are:

```python
uid = os.getuid()
if (uid < 1 or uid != os.geteuid() or layout.home != owner_home()
        or layout.database != ReleaseLayout.for_home(owner_home()).database):
    raise PermissionError("ownership_account_invalid")
with open_trusted_directory(layout.home) as directory:
    directory.revalidate()
    home_stat = os.fstat(directory.fd)
    if home_stat.st_uid != uid:
        raise PermissionError("ownership_account_invalid")
container = production_installed_authority_container(layout.home)
approval = production_installed_approval(
    mode="verify-installed", home=layout.home, container=container,
)
signer = container.local_presence_keychain_signer
public_der = signer.public_key_der(TARGET_KEY_ID)
if (approval.target_id != preflight.approval.target_id
        or approval.approval_commitment_sha256 != preflight.approval.approval_commitment_sha256
        or approval.source_policy_sha256 != preflight.approval.source_policy_sha256
        or public_der != preflight.target_public_key_der):
    raise PermissionError("ownership_target_invalid")
intent = OwnershipIntent(
    schema_version="tuntun.installation-ownership.intent.v1",
    installation_epoch=str(uuid4()), database_genesis_id=str(uuid4()),
    install_record_id=str(record_id), target_id=approval.target_id,
    target_public_key_sha256=hashlib.sha256(public_der).hexdigest(),
    approved_uid=uid, home_sha256=hashlib.sha256(os.fsencode(layout.home)).hexdigest(),
    home_device=home_stat.st_dev, home_inode=home_stat.st_ino,
    approval_commitment_sha256=approval.approval_commitment_sha256,
    source_policy_sha256=approval.source_policy_sha256,
    consumed_claim_sha256=claim.claim_sha256, preflight_report_sha256=claim.report_sha256,
    candidate_manifest_sha256=claim.candidate_manifest_sha256,
)
```

Within `OwnershipStore(layout.database).locked()`, require no fence, no existing intent/ready, no database or sidecars, and no historical install journals other than the exact currently executing `record_id`. Any other journal entry, unknown history file or bootstrap claim in the fixed installation claim directory denies. When the native claim resides there, exclude only its exact verified name and bytes; when it is outside, require that fixed directory empty. This is a negative history consistency check in addition to the native-issued consumed capability, not a new positive admission source. Do not read `LifecycleJournal.latest()`.

Sign `intent.canonical()` outside SQL and publish `intent.json`. A later attempt encountering any intent must reconcile that exact operation or deny; it must not call `uuid4()` for a replacement epoch. The public preparation method therefore returns the existing exact request only when its original `record_id`, consumed-claim digest and every immutable scope field match and no database work has been rebound; all other reuse fails closed.

- [x] **Step 3: Join genesis to the existing fresh migration transaction.**

Import `Callable` from `collections.abc` and replace the signature with:

```python
def upgrade_encrypted(
    path: Path, key: bytes, backup: Path | None, *,
    fresh_initializer: Callable[[Connection], None] | None = None,
    retain_unreleased: Callable[[tuple[object, ...]], None] | None = None,
) -> None:
```

Immediately after the existing existing-database/backup checks and before engine creation:

```python
if fresh_initializer is not None and fresh is None:
    raise PermissionError("ownership_fresh_database_required")
```

Immediately after the existing `command.upgrade(_config(existing_path, key, connection), "head")` and before its existing `transaction.commit()`:

```python
if fresh_initializer is not None:
    fresh_initializer(connection)
```

No other migration caller supplies this parameter. Keep existing destination identity rechecks, checkpoint, cleanup and terminal-release handling intact.

Immediately before the existing `if engine is not None: engine.dispose()` cleanup block, retain the exact unresolved originals. The callback is deny-only and cannot declare release or successful initialization. The production callback first assigns original references to its lease before any fallible append. Its exception cannot cause the lease to release. Keep the original error primary:

```python
if retain_unreleased is not None and (not connection_released or initialization_guard_retained):
    originals = (engine, connection, guard, initialization_connection, fresh, error)
    try:
        retain_unreleased(originals)
    except BaseException as retention_error:
        if error is None:
            error = retention_error
        else:
            error.add_note("ownership original-resource retention callback failed")
```

The ordinary migration cleanup still runs, but strong references already exist before disposal. The ownership lease stays quarantined even if later cleanup succeeds: no callback can reset it. A normal migration return is its terminal acknowledgement; an exception never becomes positive in-process readback. Parent reconciliation is separately limited to a reaped child below.

Add `absolute_lexical_path` from `config.secure_paths` and `initialize_installed_ownership` from `deploy.installation_ownership`. Replace the complete registered handler body (retaining its decorator and annotated signature) with:

```python
key = _read_lifecycle_database_key()
try:
    current_layout = layout()
    if absolute_lexical_path(path) != current_layout.database:
        raise PermissionError("ownership_database_mismatch")
    initialize_installed_ownership(current_layout, key)
except (RuntimeError, PermissionError, OSError) as error:
    fail_closed(f"storage initialization failed: {error}")
emit_json({"ok": True}, enabled=json_output)
```

`initialize_installed_ownership` acquires the store lock, verifies the immutable intent signature against the approved installed target and exact current OS/account/home identity, requires absence of the closure marker, and calls:

```python
upgrade_encrypted(
    layout.database, key, backup=None,
    fresh_initializer=lambda tx: seed_genesis_in_tx(tx, intent),
)
```

Then open `create_sqlcipher_engine(layout.database, key)` and a readback connection, call `require_exact_genesis_in_tx(connection, intent)`, close the connection and dispose the engine. Only after affirmative readback and terminal release construct/sign/publish:

```python
ready = OwnershipReady(
    schema_version="tuntun.installation-ownership.ready.v1",
    intent_sha256=intent.digest(), installation_epoch=intent.installation_epoch,
    database_genesis_id=intent.database_genesis_id,
)
store.require_open()
store.publish("ready.json", sign_record(ready.canonical(), READY_DOMAIN, signer))
```

For existing `ready.json`, verify its signature and exact decoded ready payload and return the original result; do not compare newly generated ECDSA signature bytes for idempotence. For `intent.json` the identical rule applies: compare verified canonical payloads, not freshly randomized signatures.

`require_installed_ownership_ready` runs the same target/account checks, verifies both signatures and their cross-digests, requires no fence and calls the exact SQL readback. A missing file, missing table, `unavailable`, any closed state or owner history denies. Native signing never occurs inside the writer or readback transaction.

- [x] **Step 4: Wire preparation and require affirmative completion in the actual installer.**

In `Installer.install_verified`, assign the native consumption return to `consumed_claim`. After installed authority reopen and keychain initialization, before `sqlcipher:init`, call a new mandatory production method:

```python
self._step(
    record,
    "ownership:prepare",
    lambda: self.ops.prepare_installation_ownership(preflight, consumed_claim, record.record_id),
    inverse="ownership:close",
)
```

Add this method to `DeploymentOps` and to the existing `FakeOps` class (the latter only records test orchestration):

```python
# DeploymentOps
def prepare_installation_ownership(
    self, preflight: object, claim: object, record_id: UUID,
) -> None: ...

# tests/integration/deploy/test_core_macos_lifecycle.py::FakeOps
def prepare_installation_ownership(self, preflight, claim, record_id):
    self.events.append("ownership:prepare")
```

In `_claim_bootstrap_and_consume`, keep the existing local-test branch and change its signature return to `BootstrapConsumptionClaim | None` (import the native type only under `TYPE_CHECKING`). Replace the entire native `try` block with:

```python
try:
    from tuntun_core.deploy.bootstrap_preflight import consume_verified_bootstrap_preflight
    return consume_verified_bootstrap_preflight(preflight, installer_id="installer:phase1-task2")
except Exception as error:
    raise InstallationError("trusted bootstrap unavailable") from error
```

The local-test branch ends with `return None`; it can drive fake operations but cannot pass positive preparation. In `ProductionLifecycleOps.__init__` add `self._ownership_intent: OwnershipIntent | None = None`, importing `OwnershipIntent` from its dependency-free shared contract. Add this production body:

```python
def prepare_installation_ownership(
    self, preflight: object, claim: object, record_id: UUID,
) -> None:
    from tuntun_core.deploy.installation_ownership import prepare_installation_ownership
    from tuntun_core.deploy.bootstrap_preflight import VerifiedBootstrapPreflight as NativePreflight
    from tuntun_core.deploy.native_bootstrap import BootstrapConsumptionClaim
    if type(preflight) is not NativePreflight or type(claim) is not BootstrapConsumptionClaim:
        raise InstallationError("ownership_verified_install_required")
    self._ownership_intent = prepare_installation_ownership(self.layout, preflight, claim, record_id)
```

`ProductionLifecycleOps.initialize_sqlcipher` still calls the candidate CLI, then calls `require_installed_ownership_ready(self.layout, database_key)` using the existing database Keychain slot `(tuntun.database, root-v1)`. Appendix C supplies the complete process-terminal receipt and method body, including the exact original-run reconciliation gate. A child exit code of zero is never sufficient. Installer recovery contains `ownership:close` before removal and preserves the store permanently.

- [x] **Step 5: Add actual-dispatch and failure regressions; ROOT runs them.**

Tests must invoke real `CliRunner().invoke(app, ["storage", "sqlcipher-init", "--path", str(layout.database), "--json"])` with temporary layout and monkeypatched synthetic authority/database-key readers. A bare call without signed intent denies and leaves no database. A valid consumed-preflight producer followed by that dispatch creates exactly one SQL scope and a verifiable ready receipt. Changing path, UID, home identity, target key, claim bytes, record ID or signature denies. Existing DB, zero-byte DB, old journal, revoked historical owner and restore marker deny. Verify generic `upgrade_encrypted` still creates unavailable state.

Inject failure after intent publication, SQL callback, native commit return, checkpoint and ready publication. Wait for the existing migration's terminal cleanup before readback. On uncertain SQL outcome, use only the original `intent` and read the original exact scope; an absent/conflicting/unreadable row remains unresolved and denied. Do not remove the intent or create a fresh scope to retry. If installer failure subsequently rolls back the database, the permanent failed-install fence wins even when the SQL commit had succeeded.

```bash
.venv/bin/python -m pytest -q tests/integration/deploy/test_installation_ownership_lifecycle.py tests/integration/deploy/test_core_macos_lifecycle.py tests/integration/storage/test_installation_ownership.py tests/integration/storage/test_migrations.py --tb=short
```

Expected: synthetic complete producer-to-CLI flow passes; all invalid/missing input cases fail before positive publication; existing lifecycle events include prepare and permanent closure where applicable.

### Task 3: Canonical credential insertion and managed restore consumers

2026-09-24: Steps1–2 only are implemented and source/offline accepted; see
.superpowers/sdd/canonical-credential-ownership-task-root-acceptance.md (142-test
fresh gate, static checks and independent review). Do not repeat that two-path
consumer. Restore Steps3–5 remain held and require the reconciled native publisher
and projection integration; standalone NativeTerminal acceptance is not sufficient.

Execution hold: recovery appendix section 6 identifies the separately required exact-original native publisher lifetime implementation. The post-finalization projection code does not solve that pre-projection problem. Do not implement or claim restore acceptance until that bounded prerequisite is complete and reviewed.

**Files:** SQL ownership adapter, `owner_auth_repositories.py`, `data_lifecycle.py`, `bootstrap/action_memory.py`, `cli/commands/backup.py`, owner passkey and managed backup tests.

**Interfaces:** `close_ownership_in_tx` joins the existing credential-insertion UoW. The recovery appendix defines `run_fenced_restore` with owned asynchronous projection after existing restore finalization. `SqlBackupRestoreSwitcher` requires its known database path at composition, before acquiring SQL admission.

- [x] **Step 1: Add rollback-sensitive canonical insertion tests before changing the writer.**

Extend the real fixture-WebAuthn registration flow in `test_production_owner_passkeys.py`. After registration, assert `installation_ownership.state == "closed_enrolled"`, closure ID equals the inserted credential ID and owner/household IDs match. An insertion followed by forced UoW rollback must leave both credentials and ownership row unchanged. Existing closed legacy provenance permits ordinary authorized additional registration while retaining its original closure ID; guardian/non-owner credentials must not close eligible setup.

- [x] **Step 2: Close in the canonical existing transaction.**

Immediately after the existing credential INSERT in `_insert_webauthn_credential`, before `return record`, add:

```python
if record.capability == "owner_admin":
    closed = close_ownership_in_tx(
        tx, state="closed_enrolled", closure_id=str(record.id),
        household_id=str(record.household_id), subject_id=str(record.subject_id),
    )
    if not closed:
        raise PermissionError("ownership_projection_unavailable")
```

Import the SQL helper. Do not sign, touch Keychain, enter another UoW, change ordinary auth checks, or claim first-pair requests were cancelled. This slice preserves terminal setup state only; no first-pair request table currently exists.

- [ ] **Step 3: Add owned closure projection after publication finalization.**

Use the complete recovery appendix's owned asynchronous projection and explicit negative-only legacy verifier. A missing table without a verified supported historical schema is failure, never an eligibility fallback. A malformed existing table/row is failure. The original projection UoW must terminally release; three bounded retries retain that same original. Continued native close failure permanently quarantines its exact factory/UoW and installation lease, with explicit factory admission rejection so error handling cannot block opening a second transaction.

- [ ] **Step 4: Fence managed restore before exclusive SQL admission.**

Require `database_path: Path` in `SqlBackupRestoreSwitcher.__init__`; remove the optional discovery branch for this class. Pass `async_uow_factory._engine` only through its existing engine seam. `bootstrap/action_memory.py` gains a `database_path` keyword and forwards the existing configured database path supplied by `bootstrap/container.py`. The actual backup CLI already passes `paths.data / _DATABASE_NAME`.

Use the recovery appendix's exact `atomic_restore` body. Its publication callback runs the existing `_replace_database_sync(engine, verified)` to completion through `run_exclusive_sync`. Keep `_replace_database_sync` byte-for-byte unchanged, including its rollback/digest/identity logic. Only after that callback succeeds, project closure with an owned AsyncUnitOfWork from the same factory under the still-held installation lease. Never rewrite snapshot identities or restore journals to accommodate SQL mutation. Post-finalization projection failure leaves the permanent marker and completed restored data intact and withholds success.

- [ ] **Step 5: ROOT verifies managed restoration and credential transaction behavior.**

Add interleaving tests that hold the installation lock before the factory's exclusive admission, assert the reverse order never occurs, and cancel the caller while the existing exclusive worker remains active. The marker must exist before any database rename, remain after rollback and cancellation, and remain held until worker terminal release. Restore a snapshot containing eligible SQL and assert the result is closed; restore a deliberately old schema and assert no migration is performed and the external marker still denies setup.

```bash
.venv/bin/python -m pytest -q tests/integration/storage/test_installation_ownership.py tests/integration/storage/test_production_owner_passkeys.py tests/integration/data_lifecycle/test_backup_restore.py tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py --tb=short
```

### Task 4: Direct storage restore and previous-release rollback

Execution hold: the direct probe's original native connection is included in the same prerequisite. `probe_storage` currently closes in `finally`; failure there can leave a live handle while old file cleanup runs. The wrapper below alone is insufficient until the prerequisite supplies exact-original retention and cleanup suppression.

**Files:** `cli/commands/storage_probe.py`, `deploy/lifecycle.py`, lifecycle integration tests.

**Interfaces:** `fence_installation(database: Path, reason: str, operation_id: UUID) -> OwnershipFence` opens/locks/fences/releases without SQL or a signer; `require_installation_fenced(database: Path) -> OwnershipFence` validates the permanent marker. Parent and child do not hold the same lock across subprocess invocation.

- [ ] **Step 1: Add shared negative-only entry functions.**

```python
def fence_installation(database: Path, reason: str, operation_id: UUID) -> OwnershipFence:
    with OwnershipStore(database).locked() as store:
        return store.fence(reason, operation_id)


def require_installation_fenced(database: Path) -> OwnershipFence:
    with OwnershipStore(database).locked() as store:
        return store.require_fenced()
```

Place these in `deploy/ownership_store.py`; they do not invoke installed-authority validation and cannot authorize anything.

- [ ] **Step 2: Wrap the existing direct restore and project closure only after final source/target verification.**

Rename `_restore_verified_sqlcipher_backup`'s existing full implementation to `_restore_verified_sqlcipher_backup_locked`. Keep its existing fd/identity guards and cleanup verbatim. The public function becomes:

```python
def _restore_verified_sqlcipher_backup(backup_path: Path, database: Path, key: bytes) -> None:
    from tuntun_core.adapters.sqlcipher.restore_ownership import restore_with_sql_closure
    restore_with_sql_closure(
        database=database, key=key, operation_id=uuid4(),
        publish=lambda: _restore_verified_sqlcipher_backup_locked(backup_path, database, key),
    )
```

Closure projection failure returns failure with the marker retained; it never rolls the marker back. The existing inner function completes its file-rollback decisions before the added SQL projection, so no stale metadata from SQL modification is used to delete a newly changed file. The original verified database publication remains safe; its return is withheld until closure is projected or the table is affirmatively absent.

- [ ] **Step 3: Fence before old-link publication and enforce dependent recovery gates.**

Add `ownership:close` to install recovery intent planning before database deletion and to upgrade recovery intent planning before link restoration. More importantly, modify `_attempt_recovery_steps` to perform mandatory continuity admission independently of journal skip logic:

```python
def _attempt_recovery_steps(
    journal: LifecycleJournal,
    record: LifecycleRecord,
    steps: Sequence[tuple[str, Callable[[], None]]],
    *, verify_storage: Callable[[], None] | None = None,
) -> None:
    fence_error = None
    try:
        fence_installation(
            journal.layout.database,
            "failed_install" if record.mode == "install" else "rollback",
            record.record_id,
        )
    except BaseException as error:
        fence_error = error
        journal.mark_recovery(record, "ownership:close", ok=False, error=_public_error(error))
    else:
        journal.mark_recovery(record, "ownership:close", ok=True, error=None)
    dependent = {"link:restore", "database:restore", "database:remove", "service:start", "protocol:verify"}
    for name, operation in steps:
        if name in dependent:
            try:
                if fence_error is not None:
                    raise InstallationError("ownership recovery closure unavailable")
                require_installation_fenced(journal.layout.database)
                if name in {"service:start", "protocol:verify"} and record.mode in {"upgrade", "repair"}:
                    if verify_storage is None:
                        raise InstallationError("ownership recovery storage verification unavailable")
                    verify_storage()
            except BaseException as error:
                journal.mark_recovery(record, name, ok=False, error=_public_error(error))
                continue
        if _recovery_completed(record, name):
            continue
        try:
            operation()
        except BaseException as error:
            journal.mark_recovery(record, name, ok=False, error=_public_error(error))
        else:
            journal.mark_recovery(record, name, ok=True, error=None)
    try:
        require_installation_fenced(journal.layout.database)
        if record.mode in {"upgrade", "repair"}:
            if verify_storage is None:
                raise InstallationError("ownership recovery storage verification unavailable")
            verify_storage()
    except BaseException as error:
        journal.mark_recovery(record, "ownership:close", ok=False, error=_public_error(error))
```

Retain exact type annotations from the existing function. Do not use `raise fence_error`: that would obscure cancellation/exception ownership. Safe cleanup operations continue after fence failure, while dependent operations—including already-journalled ones—cannot make recovery appear complete.

In `ProductionLifecycleOps.restore_encrypted_backup`, call `fence_installation(self.layout.database, "rollback", uuid4())` before `_run_tuntunctl`. Release the store lock before launching the child, which may itself acquire it. After the child succeeds, require the permanent fence, invoke `_run_tuntunctl("storage", "verify-migration-graph", "--database-state", "--json")` using the current old release, and read/project closure only if its database actually contains the new table. Do not call the new migration head or migrate here.

Before recovery `service:start`, invoke the same old-release packaged-head verification in addition to the fence prerequisite. Apply this to both `UpgradeCoordinator._attempt_upgrade_recovery` and `RecoveryCoordinator._upgrade_recovery_steps`. A verification failure records recovery failure and suppresses startup. Do not add another restore attempt merely because a later verification or ready check failed.

- [ ] **Step 4: Add old-child, swallowed-error and resume regressions.**

Use the existing `FakeOps` event mechanism with a fake old storage child that asserts the permanent fence already exists and never calls new ownership code. Assert event ordering `ownership:close < link:restore < backup:restore < packaged-head:verify < service:start`. Inject fence publication failure and assert no link restoration, database restore or service start occurred, while candidate/staging cleanup is attempted. Prepopulate journal success for database restore/start and resume: denial must still be revalidated, the old child must not run twice, and missing/unsafe marker state cannot yield `recovered`.

Restore an encrypted database at the old executing release's exact head. Assert that head is unchanged, no continuity table is fabricated, and opening the new eligibility reader denies on the external marker. Simulate crash after fence but before link switch and after link switch but before child launch; resumed new-controller recovery retains denial. Document that already-distributed old parent executables cannot be retrofitted by this source change.

```bash
.venv/bin/python -m pytest -q tests/integration/deploy/test_installation_ownership_lifecycle.py tests/integration/deploy/test_core_macos_lifecycle.py tests/integration/storage/test_installation_ownership.py --tb=short
```

### Task 5: Fresh-Mac recovery and startup reconciliation

Execution hold: shared projection/native lifetime dependencies from Tasks 2–4 must be resolved before this composition executes. No claim that “callback returned,” “context exited,” or “factory admission released” proves original native closure is permitted.

**Files:** `services/data_lifecycle/recovery.py`, `bootstrap/container.py`, fresh-Mac recovery and startup tests.

**Interfaces:** `KeychainRestoreSwitcher` uses the same `OwnershipStore` solely for negative closure. The real `KeychainStagedRestore` supplies verified backup scope and SQL key. Startup reconciliation can close SQL and fence external state, but can never mint intent or ready records.

- [ ] **Step 1: Fence the actual fresh-Mac import without creating a new signer prerequisite.**

Use the recovery appendix's exact fresh-Mac wrapper and scoped factory. The public method validates the exact `KeychainStagedRestore`, obtains the installation lease and permanent restore fence, then executes the existing publication/import/finalization body unchanged. Only after successful finalization and journal deletion does a separate owned AsyncUnitOfWork project closure using `temp.recovery_bundle.sqlcipher_db_key.root_key`. Do not read target signing keys, approved installed-host records or portable backup signing keys to authorize the deny-only fence.

An error or cancellation during this post-finalization projection is marked by private typed negative status on the original exception; it must not relabel completed restoration as rolled back or trigger data rollback. `StagedRestore.activate` records `restore_closure_pending` and bypasses `_rollback_preserving` for this case, preserving the original exception; its existing final staging cleanup remains. `BackupService.restore` does not attempt catalog SQL on a quarantined factory. The recovery appendix includes both exact caller changes.

Make the existing exception cleanup call a private `_rollback_incomplete_restore_locked()` implementation, since it already holds the ownership lock. The public `rollback_incomplete_restore()` acquires that lock first and delegates. If a restore journal is present, it must ensure a permanent deny-only fence before deleting any restored database/secrets. Never reacquire the same lock recursively, and never delete the permanent fence with the temporary restore journal.

- [ ] **Step 2: Reconcile ownership before admission, without promoting incomplete state.**

Add the concrete asynchronous `InstallationOwnershipReconciler(database, uow_factory)` from Appendix D. It acquires its retained installation lease before its exact owned AsyncUnitOfWork, retires that original before the second projection admission, and invokes the recovery appendix's owned projection helper for durable negative state. Its exact decision table is:

| External state | SQL state | Required operation |
| --- | --- | --- |
| Valid closed marker | Any supported new state | Preserve marker, transactionally close SQL if not already closed |
| Valid closed marker | Older schema, no table | Preserve marker; no schema modification |
| No marker | Any terminal SQL closure | Create negative marker using existing closure ID; preserve SQL cause |
| No marker | `eligible` without both immutable signed records | Create inconsistent deny marker; close SQL, never sign ready |
| No marker | `eligible` with matching records | Verify current approved target/account and exact SQL scope; preserve only on agreement |
| No marker | `unavailable` or older schema | Leave unavailable; do not mint positive records |
| Any malformed/foreign/mismatched positive state | Any | Permanent inconsistent fence and failed-closed projection/readiness |

The matching-positive row delegates to `require_installed_ownership_ready`; factor the locked variant so reconciliation does not recursively acquire the same lock. Every signer/authority observation happens before opening its SQL writer; ordinary negative reconciliation needs no signer. If authority cannot be read, setup stays unavailable rather than inferring a fresh target.

Call this reconciliation after incomplete restore rollback/staging cleanup but before profile deletion/result cleanup in `DataLifecycleStartupReconciler.reconcile_pending`. Add a narrow `ownership_reconcile: Callable[[], Awaitable[None]] | None` constructor dependency, passed by the production `bootstrap/container.py` using the already configured database path and `sqlcipher_uow_factory`. The production composition always supplies it; in-memory fixtures may omit it and provide no setup capability. No installed owner app or listener is constructed.

`bootstrap/lifecycle.py:247` invokes this broader startup reconciliation only after robot/global safety checks. That hook is useful preservation work but cannot establish precommissioning local setup availability. `initialize_installed_ownership` and `require_installed_ownership_ready` independently inspect the exact immutable records, permanent fence and SQL state, so their authority never relies on the global hook having run. Future setup admission must do the same.

- [ ] **Step 3: Prove all fresh-Mac crash phases preserve permanent denial.**

Parameterize the existing fresh-Mac crash tests over every `_RECOVERY_JOURNAL_PHASES` value and both pre/post-secret-write crash points. Before the first database publication assert marker presence. After rollback assert marker preservation even when all staged/imported keys and database files have been removed. A subsequent verified fresh installer must reject the marker. Confirm no synthetic target signer was called; PIN/code/passkey recovery verification and prohibited-credential rejection retain their existing expectations.

Run real startup reconciliation against restored eligible SQL, closed SQL with missing external negative marker, missing ready receipt, malformed signed provenance, old schema and partially imported secrets. It must never emit `ready.json` or a new epoch. Deleting an owner, credentials or devices and uninstalling runtime must leave the store bytes intact.

```bash
.venv/bin/python -m pytest -q tests/integration/data_lifecycle/test_fresh_mac_restore.py tests/integration/data_lifecycle/test_backup_restore.py tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py tests/integration/storage/test_installation_ownership.py --tb=short
```

### Task 6: Connected acceptance, packaging and source review

**Files:** New test files, existing named regression tests and this plan's execution checkboxes only; repair production files only for observed scoped failures.

- [ ] **Step 1: ROOT exercises one actual connected temporary install lifecycle.**

Use the synthetic native-issued preflight fixture, real preparation function, actual Typer storage dispatcher, real temporary SQLCipher and real synthetic ECDSA signatures. Verify exactly one intent, one SQL genesis and one ready receipt. Exercise canonical owner registration and prove transactionally closed SQL. Take a prior eligible encrypted snapshot, restore it through each of the direct CLI, managed switcher and fresh-Mac paths, then call the same eligibility reader and require denial. No owner/household seed may substitute for proving the genesis producer; owner fixtures are used only for the separate existing-owner credential closure regression.

- [ ] **Step 2: ROOT runs the focused combined regression command.**

```bash
.venv/bin/python -m pytest -q tests/unit/deploy/test_ownership_store.py tests/integration/storage/test_installation_ownership.py tests/integration/deploy/test_installation_ownership_lifecycle.py tests/integration/storage/test_migrations.py tests/integration/storage/test_production_owner_passkeys.py tests/integration/deploy/test_core_macos_lifecycle.py tests/integration/data_lifecycle/test_backup_restore.py tests/integration/data_lifecycle/test_fresh_mac_restore.py tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py tests/integration/timers/test_timer_migration.py tests/integration/search/test_search_status_schema.py -m 'not live_cloud and not reachy_hardware' --tb=short
```

Expected: pass, with no skip standing in for native/installed acceptance. Do not run the full suite simply to inflate verification; broaden only for a changed dependency or observed regression.

- [ ] **Step 3: ROOT runs formatting, type and packaged-migration checks.**

```bash
.venv/bin/python -m ruff check apps/core/src/tuntun_core/services/identity/installation_ownership.py apps/core/src/tuntun_core/deploy/ownership_store.py apps/core/src/tuntun_core/deploy/installation_ownership.py apps/core/src/tuntun_core/adapters/sqlcipher/installation_ownership.py apps/core/src/tuntun_core/deploy/lifecycle.py apps/core/src/tuntun_core/cli/commands/storage_probe.py apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py apps/core/src/tuntun_core/services/data_lifecycle/recovery.py apps/core/src/tuntun_core/bootstrap/action_memory.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/cli/commands/backup.py apps/core/migrations/versions/0024_installation_ownership.py
.venv/bin/python -m pytest -q tests/unit/test_package_smoke.py --tb=short
env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/python -m mypy --no-incremental --cache-dir=/dev/null apps/core/src/tuntun_core/services/identity/installation_ownership.py apps/core/src/tuntun_core/deploy/ownership_store.py apps/core/src/tuntun_core/deploy/installation_ownership.py apps/core/src/tuntun_core/adapters/sqlcipher/installation_ownership.py
```

Run Ruff format `--check` on the same production paths and changed tests. Package smoke must remain offline; the named Python test source checks the existing `Makefile` literals. Update that file's explicit new-asset and new-head assertions without executing its package/install targets. Do not install into the user's runtime.

- [ ] **Step 4: Independent source review and final ROOT verification.**

Review producer authority, signature target binding, immutable-file crash states, all restore publication sites, old-child sequencing, swallowed-error gates, resume idempotence, lock order, same-UoW credential closure and startup reconciliation. ROOT reads every changed production diff and the actual terminal test outputs before marking this subproject complete. No Git writes or installed/native acceptance occurs.

## Implementation-plan self-review record

The source review maps all ten specification requirements to the tasks above and explicitly covers the separately implemented storage CLI rollback path, fresh-Mac missing-signer case, old-schema compatibility, source-generation limits and recovery skip/swallow behavior. Task 1 is frozen with complete code and concrete tests. The whole plan is NOT execution-ready: the newly identified exact-native publisher/readback terminal prerequisite remains unresolved, and dependent Tasks 2–6 stay held. The source-only author ran no tests, native code, imports, compilers, formatters, installed commands or Git operations.

**Execution status:** Not executed. ROOT review is required before source implementation. Completion of this plan remains only installation ownership continuity; full first-owner, commissioning and lockout flows remain required Phase 1 work.

## Appendix A: Complete installed composition bodies for Task 2

The following body defines `deploy/installation_ownership.py`. Keep `require_consumed_install` from Task 2 in the same file and add the indicated import of `_claim_filename`; the function below checks its exact native filename in addition to the consumed-seal/claim-body comparisons.

```python
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from types import TracebackType
from typing import Literal
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import Engine
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.connection import SQLCipherCleanupError
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.adapters.sqlcipher.installation_ownership import (
    require_exact_genesis_in_tx, seed_genesis_in_tx,
)
from tuntun_core.adapters.sqlcipher.migrations import upgrade_encrypted
from tuntun_core.config.secure_paths import open_trusted_directory
from tuntun_core.deploy.bootstrap_preflight import VerifiedBootstrapPreflight
from tuntun_core.deploy.host_approval import production_installed_approval
from tuntun_core.deploy.installed_authority import (
    TARGET_KEY_ID, MacOSLocalPresenceSigner, production_installed_authority_container,
)
from tuntun_core.deploy.lifecycle import ReleaseLayout, owner_home
from tuntun_core.deploy.native_bootstrap import BootstrapConsumptionClaim, _claim_filename
from tuntun_core.deploy.ownership_store import (
    INTENT_DOMAIN, READY_DOMAIN, LockedOwnershipStore, OwnershipStore, sign_record, verify_record,
)
from tuntun_core.services.identity.installation_ownership import OwnershipIntent, OwnershipReady


_POSITIVE_QUARANTINE: list["_PositiveLease"] = []


class _PositiveLease:
    def __init__(self, database: Path) -> None:
        self._context = OwnershipStore(database).locked()
        self._retained: tuple[object, ...] = ()

    @property
    def quarantined(self) -> bool:
        return bool(self._retained)

    def retain_unreleased(self, originals: tuple[object, ...]) -> None:
        if not originals:
            raise ValueError("ownership_original_resources_required")
        self._retained += tuple(
            original for original in originals
            if not any(existing is original for existing in self._retained)
        )

    def __enter__(self) -> LockedOwnershipStore:
        # Strong registration happens before lock acquisition or native SQL.
        # A failed append therefore cannot orphan an active native operation.
        _POSITIVE_QUARANTINE.append(self)
        try:
            return self._context.__enter__()
        except BaseException:
            _POSITIVE_QUARANTINE.remove(self)
            raise

    def __exit__(
        self, kind: type[BaseException] | None, error: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        if self.quarantined:
            if error is not None:
                error.add_note("ownership original native cleanup retained until process exit")
                return False
            raise RuntimeError("ownership_original_cleanup_incomplete")
        self._context.__exit__(kind, error, traceback)
        _POSITIVE_QUARANTINE.remove(self)
        return False


@dataclass(frozen=True, slots=True)
class InstalledOwnershipContext:
    target_id: str
    approval_sha256: str
    policy_sha256: str
    uid: int
    home_sha256: str
    home_device: int
    home_inode: int
    public_der: bytes
    signer: MacOSLocalPresenceSigner


def installed_ownership_context(layout: ReleaseLayout) -> InstalledOwnershipContext:
    uid = os.getuid()
    if (uid < 1 or uid != os.geteuid() or layout.home != owner_home()
            or layout.database != ReleaseLayout.for_home(owner_home()).database):
        raise PermissionError("ownership_account_invalid")
    with open_trusted_directory(layout.home) as home:
        home.revalidate()
        identity = os.fstat(home.fd)
        if identity.st_uid != uid:
            raise PermissionError("ownership_account_invalid")
    authority = production_installed_authority_container(layout.home)
    approval = production_installed_approval(
        mode="verify-installed", home=layout.home, container=authority,
    )
    signer = authority.local_presence_keychain_signer
    public_der = signer.public_key_der(TARGET_KEY_ID)
    return InstalledOwnershipContext(
        approval.target_id, approval.approval_commitment_sha256, approval.source_policy_sha256,
        uid, hashlib.sha256(os.fsencode(layout.home)).hexdigest(), identity.st_dev,
        identity.st_ino, public_der, signer,
    )


def require_intent_binding(intent: OwnershipIntent, context: InstalledOwnershipContext) -> None:
    expected = (
        context.target_id, hashlib.sha256(context.public_der).hexdigest(), context.uid,
        context.home_sha256, context.home_device, context.home_inode,
    )
    observed = (
        intent.target_id, intent.target_public_key_sha256, intent.approved_uid,
        intent.home_sha256, intent.home_device, intent.home_inode,
    )
    if observed != expected:
        raise PermissionError("ownership_scope_mismatch")


def read_intent_locked(
    store: LockedOwnershipStore, context: InstalledOwnershipContext,
) -> OwnershipIntent:
    store.require_open()
    raw = store.read("intent.json")
    if raw is None:
        raise PermissionError("ownership_intent_missing")
    payload = verify_record(raw, INTENT_DOMAIN, context.public_der)
    intent = OwnershipIntent.model_validate_json(payload)
    if intent.canonical() != payload:
        raise PermissionError("ownership_intent_invalid")
    require_intent_binding(intent, context)
    return intent


def require_ready_locked(
    store: LockedOwnershipStore, context: InstalledOwnershipContext, intent: OwnershipIntent,
) -> None:
    store.require_open()
    raw = store.read("ready.json")
    if raw is None:
        raise PermissionError("ownership_ready_missing")
    payload = verify_record(raw, READY_DOMAIN, context.public_der)
    ready = OwnershipReady.model_validate_json(payload)
    expected = OwnershipReady(
        schema_version="tuntun.installation-ownership.ready.v1",
        intent_sha256=intent.digest(), installation_epoch=intent.installation_epoch,
        database_genesis_id=intent.database_genesis_id,
    )
    if ready != expected or ready.canonical() != payload:
        raise PermissionError("ownership_ready_invalid")


def _require_no_prior_history(
    layout: ReleaseLayout, claim: BootstrapConsumptionClaim, record_id: UUID,
) -> None:
    with open_trusted_directory(layout.journal) as journal:
        journal.revalidate()
        if set(os.listdir(journal.fd)) != {f"{record_id}.json"}:
            raise PermissionError("ownership_prior_installation_history")
    with open_trusted_directory(layout.bootstrap_claims) as claims:
        claims.revalidate()
        allowed = {claim.claim_path.name} if claim.claim_path.parent == layout.bootstrap_claims else set()
        if set(os.listdir(claims.fd)) != allowed:
            raise PermissionError("ownership_prior_installation_history")
    for path in (layout.database, Path(f"{layout.database}-wal"), Path(f"{layout.database}-shm")):
        if os.path.lexists(path):
            raise PermissionError("ownership_database_already_exists")


def prepare_installation_ownership(
    layout: ReleaseLayout, preflight: VerifiedBootstrapPreflight,
    claim: BootstrapConsumptionClaim, record_id: UUID,
) -> OwnershipIntent:
    claim = require_consumed_install(preflight, claim)
    if (type(record_id) is not UUID or record_id.int == 0
            or claim.claim_path.name != _claim_filename(preflight.approval.one_use_nonce)):
        raise PermissionError("ownership_consumption_invalid")
    context = installed_ownership_context(layout)
    if (context.target_id != preflight.approval.target_id
            or context.approval_sha256 != preflight.approval.approval_commitment_sha256
            or context.policy_sha256 != preflight.approval.source_policy_sha256
            or context.public_der != preflight.target_public_key_der):
        raise PermissionError("ownership_target_invalid")
    with OwnershipStore(layout.database).locked() as store:
        store.require_open()
        if store.read("intent.json") is not None:
            existing = read_intent_locked(store, context)
            if (existing.install_record_id != str(record_id)
                    or existing.consumed_claim_sha256 != claim.claim_sha256
                    or existing.preflight_report_sha256 != claim.report_sha256
                    or existing.candidate_manifest_sha256 != claim.candidate_manifest_sha256
                    or existing.approval_commitment_sha256 != context.approval_sha256
                    or existing.source_policy_sha256 != context.policy_sha256):
                raise PermissionError("ownership_original_operation_required")
            return existing
        if store.read("ready.json") is not None:
            raise PermissionError("ownership_history_inconsistent")
        _require_no_prior_history(layout, claim, record_id)
        intent = OwnershipIntent(
            schema_version="tuntun.installation-ownership.intent.v1",
            installation_epoch=str(uuid4()), database_genesis_id=str(uuid4()),
            install_record_id=str(record_id), target_id=context.target_id,
            target_public_key_sha256=hashlib.sha256(context.public_der).hexdigest(),
            approved_uid=context.uid, home_sha256=context.home_sha256,
            home_device=context.home_device, home_inode=context.home_inode,
            approval_commitment_sha256=context.approval_sha256,
            source_policy_sha256=context.policy_sha256,
            consumed_claim_sha256=claim.claim_sha256, preflight_report_sha256=claim.report_sha256,
            candidate_manifest_sha256=claim.candidate_manifest_sha256,
        )
        store.publish("intent.json", sign_record(intent.canonical(), INTENT_DOMAIN, context.signer))
        return read_intent_locked(store, context)


def _readback(engine: Engine, intent: OwnershipIntent, lease: _PositiveLease) -> None:
    original = UnitOfWork(engine)
    primary: BaseException | None = None
    try:
        with original:
            require_exact_genesis_in_tx(original, intent)
    except BaseException as error:
        primary = error
        if isinstance(error, SQLCipherCleanupError):
            lease.retain_unreleased((original, engine, error.connection, error.guard))
    for _ in range(3):
        if original.closed or lease.quarantined:
            break
        try:
            original.close()
        except BaseException as cleanup_error:
            if primary is None:
                primary = cleanup_error
            else:
                primary.add_note("ownership readback original close retry failed")
    if not original.closed:
        lease.retain_unreleased((original, engine))
        if primary is None:
            primary = RuntimeError("ownership_original_cleanup_incomplete")
    if primary is not None:
        raise primary.with_traceback(primary.__traceback__)


def initialize_installed_ownership(layout: ReleaseLayout, key: bytes) -> OwnershipIntent:
    context = installed_ownership_context(layout)
    lease = _PositiveLease(layout.database)
    with lease as store:
        intent = read_intent_locked(store, context)
        if store.read("ready.json") is not None:
            require_ready_locked(store, context, intent)
            engine = create_sqlcipher_engine(layout.database, key)
            try:
                _readback(engine, intent, lease)
            finally:
                if not lease.quarantined:
                    engine.dispose()
            return intent
        if os.path.lexists(layout.database):
            raise PermissionError("ownership_initialization_requires_reconciliation")
        upgrade_encrypted(
            layout.database, key, backup=None,
            fresh_initializer=lambda tx: seed_genesis_in_tx(tx, intent),
            retain_unreleased=lease.retain_unreleased,
        )
        engine = create_sqlcipher_engine(layout.database, key)
        try:
            _readback(engine, intent, lease)
        finally:
            if not lease.quarantined:
                engine.dispose()
        current = installed_ownership_context(layout)
        require_intent_binding(intent, current)
        store.require_open()
        ready = OwnershipReady(
            schema_version="tuntun.installation-ownership.ready.v1",
            intent_sha256=intent.digest(), installation_epoch=intent.installation_epoch,
            database_genesis_id=intent.database_genesis_id,
        )
        store.publish("ready.json", sign_record(ready.canonical(), READY_DOMAIN, current.signer))
        require_ready_locked(store, current, intent)
        return intent


def require_installed_ownership_ready(layout: ReleaseLayout, key: bytes) -> OwnershipIntent:
    context = installed_ownership_context(layout)
    lease = _PositiveLease(layout.database)
    with lease as store:
        intent = read_intent_locked(store, context)
        require_ready_locked(store, context, intent)
        engine = create_sqlcipher_engine(layout.database, key)
        try:
            _readback(engine, intent, lease)
        finally:
            if not lease.quarantined:
                engine.dispose()
        return intent


def reconcile_original_installation(
    layout: ReleaseLayout, key: bytes, original: OwnershipIntent, *,
    terminal: object, invocation_id: UUID,
) -> OwnershipIntent:
    if type(original) is not OwnershipIntent:
        raise TypeError("ownership_original_operation_required")
    from tuntun_core.deploy.lifecycle import _consume_initialization_terminal
    _consume_initialization_terminal(terminal, original, layout.database, invocation_id)
    context = installed_ownership_context(layout)
    lease = _PositiveLease(layout.database)
    with lease as store:
        intent = read_intent_locked(store, context)
        if intent != original:
            raise PermissionError("ownership_original_operation_required")
        engine = create_sqlcipher_engine(layout.database, key)
        try:
            _readback(engine, original, lease)
        finally:
            if not lease.quarantined:
                engine.dispose()
        if store.read("ready.json") is not None:
            require_ready_locked(store, context, original)
            return original
        current = installed_ownership_context(layout)
        require_intent_binding(original, current)
        store.require_open()
        ready = OwnershipReady(
            schema_version="tuntun.installation-ownership.ready.v1",
            intent_sha256=original.digest(), installation_epoch=original.installation_epoch,
            database_genesis_id=original.database_genesis_id,
        )
        store.publish("ready.json", sign_record(ready.canonical(), READY_DOMAIN, current.signer))
        require_ready_locked(store, current, original)
        return original
```

Use local imports of these installed-composition functions from `deploy/lifecycle.py` to avoid a module-initialization cycle with its existing `ReleaseLayout` definition. `reconcile_original_installation` is internal and receives the exact intent retained by `ProductionLifecycleOps`; do not register a CLI “repair eligibility” command. Its caller may run only after the original candidate process has exited and every synchronous migration handle has terminally released. A timeout while the child remains alive never authorizes reconciliation; stop, reap and resolve the existing process first. An unrelated startup may deny incomplete state but cannot call this positive reconciler.

## Appendix B: Genuine producer-to-dispatch tests for Tasks 2 and 6

Create `tests/integration/deploy/test_installation_ownership_lifecycle.py` with this fixture and tests. Imported helpers construct signed synthetic authority inputs; neither issued-preflight registries nor native verification results are fabricated. Every native/installed reader is replaced explicitly. Files and SQL are confined to `tmp_path`; the signer is an in-memory synthetic P-256 key.

```python
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from typer.testing import CliRunner
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.migrations import encrypted_backup
from tuntun_core.cli.commands import storage_probe as storage_commands
from tuntun_core.cli.main import app
from tuntun_core.deploy import installation_ownership as ownership_module
from tuntun_core.deploy import lifecycle as lifecycle_module
from tuntun_core.deploy.bootstrap_preflight import (
    VerifiedBootstrapPreflight, consume_verified_bootstrap_preflight,
    production_clean_bootstrap_preflight,
)
from tuntun_core.deploy.installed_authority import TARGET_KEY_ID
from tuntun_core.deploy.lifecycle import Installer, LifecycleJournal, ReleaseLayout
from tuntun_core.deploy.native_bootstrap import test_only_verified_candidate_context
from tuntun_core.deploy.ownership_store import OwnershipStore, LockedOwnershipStore
from tests.integration.deploy.test_clean_bootstrap_preflight import (
    NOW, RELEASE_MANIFEST_TEST_PUBLIC_KEY_SHA256, _external_authority_for_kit, _kit,
)
from tests.integration.deploy.test_core_macos_lifecycle import FakeOps

KEY = bytes(range(32))


@dataclass(frozen=True)
class IssuedInstall:
    layout: ReleaseLayout
    preflight: VerifiedBootstrapPreflight
    candidate: Path


@pytest.fixture
def issued_install(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> IssuedInstall:
    class FrozenSealClock:
        @staticmethod
        def now(tz: object = None) -> datetime:
            return NOW if tz is not None else NOW.replace(tzinfo=None)

    monkeypatch.setattr(
        "tuntun_core.deploy.native_bootstrap.RELEASE_MANIFEST_SIGNER_PUBLIC_KEY_SHA256",
        RELEASE_MANIFEST_TEST_PUBLIC_KEY_SHA256,
    )
    monkeypatch.setattr("tuntun_core.deploy.bootstrap_preflight.secure_utc_now", lambda: NOW)
    monkeypatch.setattr("tuntun_core.deploy.native_bootstrap.datetime", FrozenSealClock)
    monkeypatch.setattr(
        "tests.integration.deploy.test_clean_bootstrap_preflight.datetime", FrozenSealClock,
    )
    kit = _kit(tmp_path)
    home = tmp_path.resolve() / "account"
    home.mkdir(mode=0o700)
    with (
        _external_authority_for_kit(kit) as authority,
        test_only_verified_candidate_context(kit["candidate"], external_owner_authority=authority),
    ):
        preflight = production_clean_bootstrap_preflight(
            candidate_dir=kit["candidate"], authorization_path=kit["authorization"],
            owner_trust_path=kit["owner_trust"], owner_presence_receipt_path=kit["presence"],
            home=home,
        )
    layout = ReleaseLayout.for_home(home)
    layout.ensure_owner_only_roots()

    class ExistingSyntheticSigner:
        def public_key_der(self, key_id: str) -> bytes:
            assert key_id == TARGET_KEY_ID
            return kit["target_signer"].public_key_der()

        def sign(self, key_id: str, payload: bytes) -> bytes:
            assert key_id == TARGET_KEY_ID
            return kit["target_signer"].sign(payload)

    container = SimpleNamespace(local_presence_keychain_signer=ExistingSyntheticSigner())
    monkeypatch.setattr(ownership_module, "owner_home", lambda: home)
    monkeypatch.setattr(lifecycle_module, "owner_home", lambda: home)
    monkeypatch.setattr(ownership_module, "production_installed_authority_container", lambda h: container)
    monkeypatch.setattr(
        ownership_module, "production_installed_approval",
        lambda *, mode, home, container: preflight.approval,
    )
    monkeypatch.setattr(storage_commands, "layout", lambda: layout)
    monkeypatch.setattr(storage_commands, "_read_lifecycle_database_key", lambda: KEY)
    return IssuedInstall(layout, preflight, kit["candidate"])


def _prepare(issued: IssuedInstall):
    claim = consume_verified_bootstrap_preflight(
        issued.preflight, installer_id="installer:phase1-task2",
    )
    record = LifecycleJournal(issued.layout).begin(
        mode="install", bundle=issued.candidate,
        version=issued.preflight.verification_seal.candidate_version,
        preflight=issued.preflight,
    )
    intent = ownership_module.prepare_installation_ownership(
        issued.layout, issued.preflight, claim, record.record_id,
    )
    return claim, record, intent


def _dispatch(issued: IssuedInstall):
    return CliRunner().invoke(app, [
        "storage", "sqlcipher-init", "--path", str(issued.layout.database), "--json",
    ])


def test_actual_dispatch_requires_signed_producer(issued_install):
    result = _dispatch(issued_install)
    assert result.exit_code != 0
    assert not issued_install.layout.database.exists()


def test_consumed_producer_actual_dispatch_exact_scope_and_ready(issued_install):
    claim, record, intent = _prepare(issued_install)
    result = _dispatch(issued_install)
    assert result.exit_code == 0, result.output
    assert ownership_module.require_installed_ownership_ready(issued_install.layout, KEY) == intent
    assert ownership_module.prepare_installation_ownership(
        issued_install.layout, issued_install.preflight, claim, record.record_id,
    ) == intent
    engine = create_sqlcipher_engine(issued_install.layout.database, KEY)
    try:
        with engine.connect() as connection:
            rows = connection.execute(text(
                "SELECT state,scope_json,scope_sha256 FROM installation_ownership"
            )).all()
        assert rows == [("eligible", intent.canonical().decode(), intent.digest())]
    finally:
        engine.dispose()
    assert _dispatch(issued_install).exit_code == 0


@pytest.mark.parametrize("field", (
    "schema_version", "installer_id", "one_use_nonce", "target_id",
    "approval_commitment_sha256", "candidate_version", "release_tag", "candidate_commit",
    "candidate_tree", "candidate_manifest_sha256", "source_policy_sha256",
    "preflight_runtime_manifest_sha256", "preflight_runtime_tar_sha256", "report_sha256", "expires_at",
))
def test_constructible_claim_cannot_rebind_consumed_seal(issued_install, field):
    claim = consume_verified_bootstrap_preflight(
        issued_install.preflight, installer_id="installer:phase1-task2",
    )
    body = json.loads(claim.claim_path.read_bytes())
    body[field] = "mutated:synthetic"
    raw = canonical_mapping_bytes(body)
    claim.claim_path.write_bytes(raw)
    constructed = replace(claim, claim_sha256=hashlib.sha256(raw).hexdigest())
    with pytest.raises(PermissionError, match="ownership_consumption_invalid"):
        ownership_module.require_consumed_install(issued_install.preflight, constructed)


def test_fixed_positive_path_is_enforced_outside_cli(issued_install):
    _prepare(issued_install)
    forged = replace(issued_install.layout, database=issued_install.layout.data / "other.db")
    with pytest.raises(PermissionError, match="ownership_account_invalid"):
        ownership_module.initialize_installed_ownership(forged, KEY)
    assert not forged.database.exists()


def test_ready_failure_only_exact_original_can_reconcile(issued_install, monkeypatch):
    _, _, intent = _prepare(issued_install)
    original_publish = LockedOwnershipStore.publish

    def fail_ready(self, name, raw):
        if name == "ready.json":
            raise OSError("synthetic ready publication failed")
        return original_publish(self, name, raw)

    def reaped_synthetic_child(command, **kwargs):
        with monkeypatch.context() as injection:
            injection.setattr(LockedOwnershipStore, "publish", fail_ready)
            result = _dispatch(issued_install)
        assert result.exit_code != 0
        # This test runner returns only after the real handler and every owned
        # SQL operation terminated; it replaces subprocess.run, not its receipt.
        return lifecycle_module.subprocess.CompletedProcess(command, 1, result.output, "")

    monkeypatch.setattr(lifecycle_module.subprocess, "run", reaped_synthetic_child)
    monkeypatch.setattr(
        "tuntun_core.adapters.keychain.macos.MacOSKeychainSecretProvider.get",
        lambda self, service, account: KEY,
    )
    ops = lifecycle_module.ProductionLifecycleOps(issued_install.layout)
    ops._candidate_release = issued_install.candidate
    ops._ownership_intent = intent
    ops.initialize_sqlcipher()
    assert ownership_module.require_installed_ownership_ready(issued_install.layout, KEY) == intent


def test_direct_restore_of_eligible_snapshot_permanently_denies(issued_install):
    _, _, intent = _prepare(issued_install)
    assert _dispatch(issued_install).exit_code == 0
    backup = issued_install.layout.backups / "eligible.db"
    encrypted_backup(issued_install.layout.database, backup, KEY)
    result = CliRunner().invoke(app, ["storage", "restore", "--backup", str(backup), "--json"])
    assert result.exit_code == 0, result.output
    with OwnershipStore(issued_install.layout.database).locked() as store:
        fence = store.require_fenced()
        assert fence.reason == "restore"
    with pytest.raises(PermissionError, match="ownership_closed"):
        ownership_module.require_installed_ownership_ready(issued_install.layout, KEY)
    assert _dispatch(issued_install).exit_code != 0


def test_installer_calls_real_preparation_before_actual_dispatch(issued_install, monkeypatch):
    class ConnectedOps(FakeOps):
        def prepare_installation_ownership(self, preflight, claim, record_id):
            self.events.append("ownership:prepare")
            self.intent = ownership_module.prepare_installation_ownership(
                issued_install.layout, preflight, claim, record_id,
            )

        def initialize_sqlcipher(self):
            self.events.append("sqlcipher:init")
            result = _dispatch(issued_install)
            assert result.exit_code == 0, result.output
            assert ownership_module.require_installed_ownership_ready(issued_install.layout, KEY) == self.intent

    monkeypatch.setattr(lifecycle_module, "_publish_task1_installed_authority_material", lambda *args: None)
    ops = ConnectedOps()
    installer = Installer(issued_install.layout, ops)
    installer.install_verified(
        issued_install.candidate,
        issued_install.preflight.verification_seal.candidate_version,
        issued_install.preflight,
    )
    assert ops.events.index("ownership:prepare") < ops.events.index("sqlcipher:init")
    assert ownership_module.require_installed_ownership_ready(issued_install.layout, KEY) == ops.intent
    intent_bytes = (issued_install.layout.data / "ownership-continuity/intent.json").read_bytes()
    installer.uninstall_preserving_state()
    assert (issued_install.layout.data / "ownership-continuity/intent.json").read_bytes() == intent_bytes
```

The last test substitutes only installed authority publication and external operation methods; genuine native issuance/consumption, `Installer.install_verified`, continuity preparation, registered CLI dispatch and temporary SQL remain real. Do not replace `_claim_bootstrap_and_consume`, `require_consumed_install`, genesis, ready verification, or the CLI handler with permissive fakes.

## Appendix C: Exact child-terminal acknowledgement and rollback controller bodies

In `deploy/lifecycle.py`, import `WeakSet` from `weakref`. The current bundled CPython 3.12 `subprocess.py:548–571` uses a `Popen` context, kills/waits on the POSIX `TimeoutExpired` path and exits the context before returning/raising. Neither descriptor/setup exceptions nor `KeyboardInterrupt` prove terminal release; the latter has special bounded-wait behavior in `Popen.__exit__`. The following acknowledgement is produced only after `subprocess.run` returns or its completed timeout cleanup raises `TimeoutExpired` to this caller.

```python
@dataclass(frozen=True, slots=True, eq=False, weakref_slot=True)
class _InitializationTerminal:
    invocation_id: UUID
    intent_sha256: str
    database: Path


_INITIALIZATION_TERMINALS: WeakSet[_InitializationTerminal] = WeakSet()


def _acknowledge_initialization_terminal(
    argv: Sequence[str], intent: OwnershipIntent, database: Path, invocation_id: UUID,
) -> _InitializationTerminal:
    expected = ("storage", "sqlcipher-init", "--path", str(database), "--json")
    if tuple(argv) != expected or type(invocation_id) is not UUID or invocation_id.int == 0:
        raise InstallationError("ownership_initialization_invocation_invalid")
    receipt = _InitializationTerminal(invocation_id, intent.digest(), database)
    _INITIALIZATION_TERMINALS.add(receipt)
    return receipt


def _consume_initialization_terminal(
    receipt: object, intent: OwnershipIntent, database: Path, invocation_id: UUID,
) -> None:
    if type(receipt) is not _InitializationTerminal or receipt not in _INITIALIZATION_TERMINALS:
        raise PermissionError("ownership_original_terminal_required")
    _INITIALIZATION_TERMINALS.remove(receipt)
    if (receipt.invocation_id != invocation_id or receipt.intent_sha256 != intent.digest()
            or receipt.database != database):
        raise PermissionError("ownership_original_terminal_mismatch")
```

Replace `_run_verified_runtime_command` with this body. Its existing callers use the unchanged defaults. The optional scope is internal, never a CLI flag or environment variable; the receipt does not by itself grant genesis and is accepted only alongside the exact original signed intent and exact committed SQL readback.

```python
def _run_verified_runtime_command(
    executable_fd: int, argv: Sequence[str], *, extra_fds: Sequence[int] = (),
    initialization: tuple[OwnershipIntent, Path, UUID] | None = None,
    terminal_observer: Callable[[_InitializationTerminal], None] | None = None,
) -> subprocess.CompletedProcess[str]:
    pass_fds = tuple(dict.fromkeys((executable_fd, *extra_fds)))

    def acknowledge() -> None:
        if initialization is not None:
            if terminal_observer is None:
                raise InstallationError("ownership_terminal_observer_required")
            intent, database, invocation_id = initialization
            terminal_observer(_acknowledge_initialization_terminal(
                argv, intent, database, invocation_id,
            ))

    try:
        for fd in pass_fds:
            os.set_inheritable(fd, True)
        descriptor_path = f"/dev/fd/{executable_fd}"
        command = _descriptor_execution_argv(executable_fd, descriptor_path, argv)
        try:
            result = subprocess.run(
                command, check=False, capture_output=True, text=True, timeout=30,
                pass_fds=pass_fds, env=_runtime_environment(),
            )
        except subprocess.TimeoutExpired:
            acknowledge()
            raise
        acknowledge()
        return result
    finally:
        for fd in pass_fds:
            with suppress(OSError):
                os.close(fd)
```

Extend `ProductionLifecycleOps._run_candidate_tuntunctl`'s signature and its `_run_verified_runtime_command` call with these exact keywords; all intervening candidate/descriptor verification remains unchanged:

```python
def _run_candidate_tuntunctl(
    self, *argv: str,
    initialization: tuple[OwnershipIntent, Path, UUID] | None = None,
    terminal_observer: Callable[[_InitializationTerminal], None] | None = None,
) -> None:
```

```python
result = _run_verified_runtime_command(
    executable_fd, command_argv, extra_fds=extra_fds,
    initialization=initialization, terminal_observer=terminal_observer,
)
```

Replace `ProductionLifecycleOps.initialize_sqlcipher` completely:

```python
def initialize_sqlcipher(self) -> None:
    from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider
    from tuntun_core.deploy.installation_ownership import (
        reconcile_original_installation, require_installed_ownership_ready,
    )
    original = self._ownership_intent
    if original is None:
        raise InstallationError("ownership_original_operation_required")
    invocation_id = uuid4()
    terminal: list[_InitializationTerminal] = []
    primary: BaseException | None = None
    try:
        self._run_candidate_tuntunctl(
            "storage", "sqlcipher-init", "--path", str(self.layout.database), "--json",
            initialization=(original, self.layout.database, invocation_id),
            terminal_observer=terminal.append,
        )
    except BaseException as error:
        primary = error
    if primary is not None and not isinstance(primary, Exception):
        raise primary.with_traceback(primary.__traceback__)
    if len(terminal) != 1:
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)
        raise InstallationError("ownership_original_terminal_required")
    key = MacOSKeychainSecretProvider().get("tuntun.database", "root-v1")
    if type(key) is not bytes or len(key) != 32:
        if primary is not None:
            primary.add_note("ownership database key unavailable")
            raise primary.with_traceback(primary.__traceback__)
        raise InstallationError("ownership_database_key_unavailable")
    if primary is not None:
        try:
            reconcile_original_installation(
                self.layout, key, original, terminal=terminal[0], invocation_id=invocation_id,
            )
        except BaseException:
            primary.add_note("ownership original initialization remains unresolved")
            raise primary.with_traceback(primary.__traceback__)
        return
    _consume_initialization_terminal(terminal[0], original, self.layout.database, invocation_id)
    if require_installed_ownership_ready(self.layout, key) != original:
        raise InstallationError("ownership_initialization_scope_changed")
```

An acknowledgement is one-shot even when scope mismatches. No receipt on interruption/no-ack means no parent readback; installer failure establishes permanent failed-install denial before destructive inverses. The original immutable intent is never replaced or deleted.

Add this complete synchronous boundary to `adapters/sqlcipher/restore_ownership.py`, importing `create_sqlcipher_engine` from its existing adapter. This is only called from the synchronous storage CLI/installer controller. Its `publish` callback is the actual existing synchronous publication body or, in the already-reaped parent path, a no-op after the old release completed. It is not an event-loop API:

```python
def restore_with_sql_closure(
    *, database: Path, key: bytes, operation_id: UUID, publish: Callable[[], None],
) -> None:
    async def scoped() -> None:
        engine = create_sqlcipher_engine(database, key)
        factory = AsyncUnitOfWorkFactory(engine)

        async def publication(completion: PublicationCompletion) -> None:
            publish()
            completion.mark_completed()

        async def finish_scope() -> None:
            primary: BaseException | None = None
            try:
                await factory.aclose()
            except BaseException as error:
                primary = error
            try:
                engine.dispose()
            except BaseException as error:
                primary = _preserve(primary, error)
            if primary is not None:
                raise primary

        await run_fenced_restore(
            database=database, factory=factory, operation_id=operation_id,
            publish=publication, finish_scope=finish_scope,
        )

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(scoped())
    else:
        raise RuntimeError("synchronous restore boundary cannot run inside an event loop")
```

Replace `ProductionLifecycleOps.restore_encrypted_backup` and add `verify_recovery_storage`:

```python
def restore_encrypted_backup(self, backup: Path) -> None:
    from tuntun_core.deploy.ownership_store import fence_installation
    fence_installation(self.layout.database, "rollback", uuid4())
    # The negative marker is permanent; no flock is held across this child call.
    self._run_tuntunctl("storage", "restore", "--backup", str(backup), "--json")
    self.verify_recovery_storage()

def verify_recovery_storage(self) -> None:
    from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider
    from tuntun_core.adapters.sqlcipher.restore_ownership import restore_with_sql_closure
    from tuntun_core.deploy.ownership_store import require_installation_fenced
    fence = require_installation_fenced(self.layout.database)
    # _run_tuntunctl resolves current, which now identifies the PREVIOUS release.
    # That packaged verifier binds the actual database to that release's head.
    self._run_tuntunctl("storage", "verify-migration-graph", "--database-state", "--json")
    key = MacOSKeychainSecretProvider().get("tuntun.database", "root-v1")
    if type(key) is not bytes or len(key) != 32:
        raise InstallationError("ownership_database_key_unavailable")
    restore_with_sql_closure(
        database=self.layout.database, key=key,
        operation_id=UUID(fence.first_operation_id), publish=lambda: None,
    )
    require_installation_fenced(self.layout.database)
```

Add `def verify_recovery_storage(self) -> None: ...` to `DeploymentOps`; add the following exact fake method to `FakeOps`:

```python
def verify_recovery_storage(self) -> None:
    self.events.append("recovery:storage:verify")
```

In `UpgradeCoordinator._attempt_upgrade_recovery`, replace its one call with:

```python
_attempt_recovery_steps(
    self.journal, record, steps, verify_storage=self.ops.verify_recovery_storage,
)
```

In `RecoveryCoordinator.resume`, replace its one call with:

```python
_attempt_recovery_steps(
    self.journal, record, steps,
    verify_storage=self.ops.verify_recovery_storage if record.mode in {"upgrade", "repair"} else None,
)
```

The install-recovery call remains unchanged. Add `("ownership:close", "ownership:prepare")` as the first entry in `_INSTALL_RECOVERY_INTENTS`, and `("ownership:close", "storage:migrate")` as the first entry in `_UPGRADE_RECOVERY_INTENTS`. Import `fence_installation` and `require_installation_fenced` into `lifecycle.py` from the store. Admission performs the actual fence before any current-link restoration; recorded intent is not enforcement. Verification before already-journalled restart and final completion preserves resume idempotence without a second restore.

Add these controller tests to Appendix B's test file:

```python
def test_recovery_fence_failure_suppresses_dependent_steps_but_runs_cleanup(
    issued_install, monkeypatch,
):
    _, record, _ = _prepare(issued_install)
    record.mode = "upgrade"
    journal = LifecycleJournal(issued_install.layout)
    events = []

    def fail_fence(*args):
        raise OSError("synthetic durable fence failure")

    monkeypatch.setattr(lifecycle_module, "fence_installation", fail_fence)
    steps = tuple((name, lambda name=name: events.append(name)) for name in (
        "service:stop", "link:restore", "database:restore", "candidate:remove", "service:start",
    ))
    lifecycle_module._attempt_recovery_steps(
        journal, record, steps, verify_storage=lambda: events.append("head:verify"),
    )
    assert events == ["service:stop", "candidate:remove"]
    assert lifecycle_module._recovery_failed(record)


def test_recovery_revalidates_completed_steps_without_second_restore(issued_install):
    _, record, _ = _prepare(issued_install)
    record.mode = "upgrade"
    journal = LifecycleJournal(issued_install.layout)
    for name in ("link:restore", "database:restore", "service:start"):
        journal.mark_recovery(record, name, ok=True, error=None)
    events = []

    def verified():
        with OwnershipStore(issued_install.layout.database).locked() as store:
            store.require_fenced()
        events.append("head:verify")

    steps = tuple((name, lambda name=name: events.append(name)) for name in (
        "link:restore", "database:restore", "service:start",
    ))
    lifecycle_module._attempt_recovery_steps(journal, record, steps, verify_storage=verified)
    assert events == ["head:verify", "head:verify"]
    assert not lifecycle_module._recovery_failed(record)


def test_parent_old_child_observes_fence_and_parent_verifies_afterward(issued_install, monkeypatch):
    _, _, _ = _prepare(issued_install)
    ops = lifecycle_module.ProductionLifecycleOps(issued_install.layout)
    events = []

    def old_child(*argv):
        with OwnershipStore(issued_install.layout.database).locked() as store:
            assert store.require_fenced().reason == "rollback"
        events.append(argv[:2])

    def verify():
        with OwnershipStore(issued_install.layout.database).locked() as store:
            store.require_fenced()
        events.append(("parent", "verify"))

    monkeypatch.setattr(ops, "_run_tuntunctl", old_child)
    monkeypatch.setattr(ops, "verify_recovery_storage", verify)
    ops.restore_encrypted_backup(issued_install.layout.backups / "previous.db")
    assert events == [("storage", "restore"), ("parent", "verify")]


@pytest.mark.parametrize("failure", [RuntimeError("prelaunch"), KeyboardInterrupt()])
def test_parent_without_reaped_ack_never_positive_reconciles(issued_install, monkeypatch, failure):
    _, _, intent = _prepare(issued_install)
    ops = lifecycle_module.ProductionLifecycleOps(issued_install.layout)
    ops._ownership_intent = intent

    def fail(*args, **kwargs):
        raise failure

    def forbidden(*args, **kwargs):
        raise AssertionError("unreaped child allowed positive reconciliation")

    monkeypatch.setattr(ops, "_run_candidate_tuntunctl", fail)
    monkeypatch.setattr(ownership_module, "reconcile_original_installation", forbidden)
    with pytest.raises(type(failure)) as caught:
        ops.initialize_sqlcipher()
    assert caught.value is failure
```

Add the ack-then-interruption regression; an acknowledgement permits cleanup/readback reasoning, not suppression of the original cancellation:

```python
def test_parent_preserves_interruption_even_after_exact_reaped_ack(issued_install, monkeypatch):
    _, _, intent = _prepare(issued_install)
    ops = lifecycle_module.ProductionLifecycleOps(issued_install.layout)
    ops._ownership_intent = intent
    failure = KeyboardInterrupt()

    def reaped_then_interrupted(*argv, initialization, terminal_observer):
        original, database, invocation = initialization
        terminal_observer(lifecycle_module._acknowledge_initialization_terminal(
            argv, original, database, invocation,
        ))
        raise failure

    def forbidden(*args, **kwargs):
        raise AssertionError("interruption was swallowed by positive reconciliation")

    monkeypatch.setattr(ops, "_run_candidate_tuntunctl", reaped_then_interrupted)
    monkeypatch.setattr(ownership_module, "reconcile_original_installation", forbidden)
    with pytest.raises(KeyboardInterrupt) as caught:
        ops.initialize_sqlcipher()
    assert caught.value is failure
```

## Appendix D: Startup reconciliation and all real composition changes

Create `apps/core/src/tuntun_core/adapters/sqlcipher/ownership_reconciliation.py` with the complete body below. The shared positive lease registers strongly before native work and retains exact originals on quarantine. No signer runs inside either SQL writer. A durable negative marker bridges the inspection/projection admissions; it can only remove eligibility.

```python
from __future__ import annotations

from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.installation_ownership import (
    _present, ownership_row_in_tx, require_exact_genesis_in_tx,
)
from tuntun_core.adapters.sqlcipher.restore_ownership import (
    PublicationCompletion, run_fenced_restore, require_known_legacy_negative_in_tx,
)
from tuntun_core.deploy.installation_ownership import (
    _PositiveLease, installed_ownership_context, read_intent_locked, require_ready_locked,
)
from tuntun_core.deploy.lifecycle import ReleaseLayout
from tuntun_core.deploy.ownership_store import LockedOwnershipStore
from tuntun_core.services.identity.installation_ownership import OwnershipIntent


def _observe(tx: Any, positive: OwnershipIntent | None) -> dict[str, Any] | None:
    if not _present(tx):
        require_known_legacy_negative_in_tx(tx)
        return None
    row = ownership_row_in_tx(tx)
    if row["state"] == "eligible" and positive is not None:
        require_exact_genesis_in_tx(tx, positive)
    return row


class InstallationOwnershipReconciler:
    def __init__(self, database: Path, uow_factory: AsyncUnitOfWorkFactory) -> None:
        if type(uow_factory) is not AsyncUnitOfWorkFactory:
            raise TypeError("ownership exact factory required")
        self._database = database
        self._factory = uow_factory

    async def _inspect(
        self, store: LockedOwnershipStore, lease: _PositiveLease,
        positive: OwnershipIntent | None,
    ) -> dict[str, Any] | None:
        original = self._factory()
        primary: BaseException | None = None
        row: dict[str, Any] | None = None
        try:
            await original.__aenter__()
            row = await original.run_sync(lambda tx: _observe(tx, positive))
        except BaseException as error:
            primary = error
        for _ in range(3):
            if original.terminal_release_complete:
                break
            try:
                await original.aclose()
            except BaseException as error:
                if primary is None:
                    primary = error
                else:
                    primary.add_note("ownership startup original close retry failed")
        if not original.terminal_release_complete:
            lease.retain_unreleased((original, self._factory))
            try:
                self._factory.quarantine_original_uow(original)
            except BaseException as error:
                if primary is None:
                    primary = error
                else:
                    primary.add_note("ownership startup factory quarantine incomplete")
            if primary is None:
                primary = RuntimeError("ownership_original_cleanup_incomplete")
        if primary is not None:
            try:
                store.fence("inconsistent", uuid4())
            except BaseException:
                primary.add_note("ownership startup permanent fence unavailable")
            raise primary
        return row

    async def reconcile(self) -> None:
        operation_id: UUID | None = None
        lease = _PositiveLease(self._database)
        with lease as store:
            if store.read("closed.json") is not None:
                operation_id = UUID(store.require_fenced().first_operation_id)
            else:
                intent_raw = store.read("intent.json")
                ready_raw = store.read("ready.json")
                positive: OwnershipIntent | None = None
                if intent_raw is not None or ready_raw is not None:
                    try:
                        # A positive installation always has the fixed OS-derived
                        # database path. Context validation enforces that invariant.
                        from tuntun_core.deploy.lifecycle import owner_home
                        layout = ReleaseLayout.for_home(owner_home())
                        if layout.database != self._database:
                            raise PermissionError("ownership_database_mismatch")
                        context = installed_ownership_context(layout)
                        positive = read_intent_locked(store, context)
                        require_ready_locked(store, context, positive)
                    except Exception:
                        operation_id = UUID(store.fence("inconsistent", uuid4()).first_operation_id)
                if operation_id is None:
                    row = await self._inspect(store, lease, positive)
                    if row is None or row["state"] == "unavailable":
                        if positive is not None:
                            operation_id = UUID(store.fence("inconsistent", uuid4()).first_operation_id)
                    elif row["state"] == "eligible":
                        if positive is None:
                            operation_id = UUID(store.fence("inconsistent", uuid4()).first_operation_id)
                    else:
                        reason = {
                            "closed_restore": "restore", "closed_enrolled": "enrolled",
                            "closed_failed": "failed_install",
                        }[row["state"]]
                        operation_id = UUID(store.fence(reason, UUID(row["closure_id"])).first_operation_id)
        if operation_id is None:
            return

        async def already_finalized(completion: PublicationCompletion) -> None:
            completion.mark_completed()

        await run_fenced_restore(
            database=self._database, factory=self._factory,
            operation_id=operation_id, publish=already_finalized,
        )
```

`_inspect` never returns a live connection or SQLAlchemy result; only the strict parsed primitive row crosses its terminal boundary. A malformed SQL read creates denial and fails startup rather than pretending to have projected closure. A missing/malformed positive record can only create negative state. Existing closed SQL wins permanently even if all credential rows were subsequently removed.

In `DataLifecycleStartupReconciler`, import `Awaitable` beside its existing `Callable`, add `ownership_reconcile: Callable[[], Awaitable[None]] | None = None` to the keyword-only constructor, assign `self._ownership_reconcile = ownership_reconcile`, and insert this exact block after restore-stager cleanup and before profile-deletion cleanup:

```python
if self._ownership_reconcile is not None:
    await self._ownership_reconcile()
```

In `bootstrap/container.py`, import `InstallationOwnershipReconciler` from the new module. Add this keyword to the existing actual `DataLifecycleStartupReconciler(...)` construction:

```python
ownership_reconcile=InstallationOwnershipReconciler(
    configured_state_root / _PRODUCTION_DATABASE_NAME, sqlcipher_uow_factory,
).reconcile,
```

In `KeychainRestoreSwitcher`, rename the complete existing `rollback_incomplete_restore` to `_rollback_incomplete_restore_locked` without changing its body. Its public wrapper is:

```python
async def rollback_incomplete_restore(self) -> None:
    from tuntun_core.deploy.ownership_store import OwnershipStore
    with OwnershipStore(self._database_path).locked() as store:
        if self._read_journal() is not None:
            store.fence("restore", uuid4())
        await self._rollback_incomplete_restore_locked()
```

The journal remains authenticated by the unchanged inner method before destructive cleanup. Its mere presence causes only negative denial, not permission to delete. Both real constructors (`bootstrap/container.py:2847` and `cli/commands/recovery.py:152`) already pass `database_path`; no new optional no-op dependency is introduced.

Change `SqlBackupRestoreSwitcher.__init__` to this complete body:

```python
def __init__(self, uow_factory: AsyncUnitOfWorkFactory, *, database_path: Path) -> None:
    if type(uow_factory) is not AsyncUnitOfWorkFactory:
        raise TypeError("SQL backup restore switcher requires exact unit-of-work factory")
    if not isinstance(database_path, Path) or not database_path.is_absolute():
        raise TypeError("SQL backup restore database path must be absolute")
    self._uow_factory = uow_factory
    self._engine: Engine = uow_factory._engine
    self._database_path = database_path
```

The existing `_replace_database_sync` fallback expression becomes `target = self._database_path`; do not change its file/rollback body otherwise. Remove only its now-unused `_database_path_sync` method if no other call remains. In `build_backup_external_action_provider` (not the separate lifecycle export provider), add the keyword `database_path: Path | None = None`. Replace only its `if switcher is None` block with:

```python
if switcher is None:
    if not isinstance(database_path, Path) or not database_path.is_absolute():
        raise TypeError("backup provider database composition incomplete")
    switcher = SqlBackupRestoreSwitcher(async_uow_factory, database_path=database_path)
```

In the actual `bootstrap/container.py:2959` call to `build_backup_external_action_provider`, add `database_path=configured_state_root / _PRODUCTION_DATABASE_NAME`. Existing injected in-memory backup/switcher fixtures need no database path because they grant no setup capability. The real `cli/commands/backup.py` already supplies its exact configured `paths.data / _DATABASE_NAME`; retain it unchanged. In tests constructing a real switcher, pass the test's existing target database path explicitly; no discovery is allowed after SQL admission.

Preserve an existing permanent restore fence when the registered `storage migrate` upgrades an old schema into the new ownership table. Its decorator/signature remain unchanged; replace only its body with the following after the exact-native prerequisite has been satisfied. Import `_PositiveLease` and `restore_with_sql_closure` locally, avoiding generic migration authority:

```python
from tuntun_core.deploy.installation_ownership import _PositiveLease
from tuntun_core.adapters.sqlcipher.restore_ownership import restore_with_sql_closure
key = _read_lifecycle_database_key()
current_layout = layout()
operation_id: UUID | None = None
try:
    lease = _PositiveLease(current_layout.database)
    with lease as store:
        upgrade_encrypted(
            current_layout.database, key, backup_path,
            retain_unreleased=lease.retain_unreleased,
        )
        if store.read("closed.json") is not None:
            operation_id = UUID(store.require_fenced().first_operation_id)
    if operation_id is not None:
        restore_with_sql_closure(
            database=current_layout.database, key=key,
            operation_id=operation_id, publish=lambda: None,
        )
except (RuntimeError, PermissionError, OSError) as error:
    fail_closed(f"storage migration failed: {error}")
emit_json({"ok": True}, enabled=json_output)
```

The existing fence is durable across the release/reacquire boundary; no positive records are generated by migration. Add `UUID, uuid4` to the storage command's `uuid` import. Its generic schema initialization remains unavailable, while restored old provenance becomes explicit closed SQL as soon as the supported table exists.

Add the following startup tests to Appendix B's test file:

```python
@pytest.mark.asyncio
async def test_actual_startup_hook_preserves_exact_eligible_installation(issued_install):
    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
    from tuntun_core.adapters.sqlcipher.ownership_reconciliation import InstallationOwnershipReconciler
    from tuntun_core.services.data_lifecycle.recovery import DataLifecycleStartupReconciler
    _, _, intent = _prepare(issued_install)
    assert _dispatch(issued_install).exit_code == 0
    engine = create_sqlcipher_engine(issued_install.layout.database, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    try:
        startup = DataLifecycleStartupReconciler(
            ownership_reconcile=InstallationOwnershipReconciler(
                issued_install.layout.database, factory,
            ).reconcile,
        )
        await startup.reconcile_pending()
        assert ownership_module.require_installed_ownership_ready(issued_install.layout, KEY) == intent
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("mutation", ["missing_ready", "corrupt_ready", "closed_sql"])
async def test_startup_never_recreates_positive_records(issued_install, mutation):
    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
    from tuntun_core.adapters.sqlcipher.installation_ownership import close_ownership_in_tx
    from tuntun_core.adapters.sqlcipher.ownership_reconciliation import InstallationOwnershipReconciler
    from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
    _, _, intent = _prepare(issued_install)
    assert _dispatch(issued_install).exit_code == 0
    root = issued_install.layout.data / "ownership-continuity"
    original_intent = (root / "intent.json").read_bytes()
    engine = create_sqlcipher_engine(issued_install.layout.database, KEY)
    if mutation == "missing_ready":
        (root / "ready.json").unlink()
    elif mutation == "corrupt_ready":
        (root / "ready.json").write_bytes(b"not-a-signed-ready")
    else:
        with UnitOfWork(engine) as tx:
            close_ownership_in_tx(tx, state="closed_failed", closure_id=str(uuid4()))
            tx.commit()
    ready_before = (root / "ready.json").read_bytes() if (root / "ready.json").exists() else None
    factory = AsyncUnitOfWorkFactory(engine)
    try:
        await InstallationOwnershipReconciler(issued_install.layout.database, factory).reconcile()
        assert (root / "intent.json").read_bytes() == original_intent
        ready_after = (root / "ready.json").read_bytes() if (root / "ready.json").exists() else None
        assert ready_after == ready_before
        with OwnershipStore(issued_install.layout.database).locked() as store:
            store.require_fenced()
        with pytest.raises(PermissionError, match="ownership_closed"):
            ownership_module.require_installed_ownership_ready(issued_install.layout, KEY)
    finally:
        await factory.aclose()
        engine.dispose()
```

For the actual canonical registration flow, extend `test_passkey_registration_uses_contract_reserved_credential_and_ceremony_ids` in `tests/integration/storage/test_production_owner_passkeys.py`. In its existing `with migrated_database.engine.connect() as connection` block, after `credential_row`, read:

```python
ownership_row = connection.exec_driver_sql(
    "SELECT state,closure_id,household_id,subject_id FROM installation_ownership WHERE singleton=1"
).one()
```

After its existing credential assertion, add:

```python
assert tuple(ownership_row) == (
    "closed_enrolled", str(_REGISTRATION_CREDENTIAL_ID), str(household_id), str(subject_id),
)
```

Add this rollback and already-closed ordinary registration regression to that same existing test module. The direct repository test exercises transaction atomicity, not authentication admission; the service test above retains the complete authenticated registration boundary.

```python
async def test_canonical_owner_credential_closure_rolls_back_and_keeps_first_terminal_identity(migrated_database):
    from dataclasses import replace
    from tuntun_core.adapters.sqlcipher.owner_auth_repositories import _insert_webauthn_credential
    from tuntun_core.adapters.sqlcipher.installation_ownership import ownership_row_in_tx
    from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
    from tuntun_core.services.auth.persistence import WebAuthnCredentialRecord
    private = ec.generate_private_key(ec.SECP256R1())
    household_id, subject_id = _seed_owner_and_passkey(migrated_database.engine, private)
    raw = b"synthetic-atomic-new-owner-key"
    record = WebAuthnCredentialRecord(
        id=_uuid(9980), household_id=household_id, subject_id=subject_id,
        capability="owner_admin", credential_id_bytes=raw,
        credential_id_sha256=hashlib.sha256(raw).digest(), public_key_cose=_cose_p256_public_key(private),
        user_handle=_user_handle(household_id, subject_id), sign_count=0, transports=("internal",),
        rp_id=_RP_ID, origin=_ORIGIN, owner_generation=1, profile_version=1, credential_version=1,
        aaguid="00000000-0000-0000-0000-000000000000", attestation_format="none",
        device_type="single_device", backed_up=False, created_at=_NOW, last_used_at=None, revoked_at=None,
    )
    with UnitOfWork(migrated_database.engine) as tx:
        _insert_webauthn_credential(tx, record)
        assert ownership_row_in_tx(tx)["state"] == "closed_enrolled"
    with UnitOfWork(migrated_database.engine) as tx:
        assert ownership_row_in_tx(tx)["state"] == "unavailable"
        assert tx.exec_driver_sql("SELECT 1 FROM webauthn_credentials WHERE id=?", (str(record.id),)).first() is None
        _insert_webauthn_credential(tx, record)
        tx.commit()
    raw2 = b"synthetic-atomic-second-owner-key"
    second = replace(record, id=_uuid(9981), credential_id_bytes=raw2, credential_id_sha256=hashlib.sha256(raw2).digest())
    with UnitOfWork(migrated_database.engine) as tx:
        _insert_webauthn_credential(tx, second)
        assert ownership_row_in_tx(tx)["closure_id"] == str(record.id)
        tx.commit()
```

## Appendix E: Frozen Task 1 packaging and migration regression edits

Task 1 shared interfaces are fixed by “Complete shared contracts” and Task 1 Steps 3–4. `close_ownership_in_tx` remains strict: missing schema raises, including `closed_restore` calls. The restore-only qualified legacy wrapper belongs to Task 3 and cannot weaken the canonical credential writer. No startup or quarantine module is needed to execute Task 1.

In `tests/integration/storage/test_migrations.py`, add the table to the existing `EXPECTED_HEAD_TABLES` union and the three names to `EXPECTED_HEAD_TRIGGERS`; change only the expected head-table count:

```python
# Last union term of EXPECTED_HEAD_TABLES:
| {"installation_ownership"}

# Members of EXPECTED_HEAD_TRIGGERS:
"installation_ownership_no_delete",
"installation_ownership_no_reinsert",
"installation_ownership_transition",

assert len(EXPECTED_HEAD_TABLES) == 65
```

In `test_release_migration_graph_has_single_search_status_lifecycle_head`, replace the head assertion and insert the immediate-parent assertion below, retaining every existing older-edge assertion:

```python
assert script.get_heads() == ["0024_installation_ownership"]
assert script.get_revision("0024_installation_ownership").down_revision == "0023_search_status_lifecycle"
```

Current-head literal replacements are restricted to these existing assertions/arguments:

- The current full-upgrade assertion near source line 412 becomes `("0024_installation_ownership",)`.
- All `expected_head` inputs and expected `database_head` outputs in `test_lifecycle_migration_state_verifier_*` near lines 1779–1971 become `"0024_installation_ownership"`; each such test actually calls `command.upgrade(..., "head")`. Updating negative namespace tests too prevents them passing for the unrelated wrong-main-head reason.
- The final re-upgrade assertion in `test_enrollment_template_binding_columns_are_migrated` near line 2127 becomes `("0024_installation_ownership",)`.
- `tests/integration/timers/test_timer_migration.py:22` and `test_storage_migration_graph_accepts_packaged_current_authoritative_head` in `test_core_macos_lifecycle.py:677` become `"0024_installation_ownership"`.

Freeze only the initial upgrades in the following existing downgrade-specific tests at the last pre-continuity head by replacing their `command.upgrade(config, "head")` (or `_config(path)` equivalent) with `command.upgrade(config, "0023_search_status_lifecycle")`:

- `test_0014_argon2id_migration_preserves_legacy_verifier_rows` (its upgrade immediately before the preserved-row assertions changes, while its initial 0013 setup and 0013 downgrade remain).
- `test_0014_argon2id_downgrade_refuses_new_verifiers_fail_closed`.
- `test_downgrade_ddl_is_atomic_when_revision_fails`.
- `test_enrollment_template_binding_columns_are_migrated` (only its first upgrade; keep its final re-upgrade at `head`).

The first three keep their `0023_search_status_lifecycle` result assertions. In the atomic old-DDL-downgrade test, replace only its head inventory expectations with:

```python
assert _non_sqlite_tables(db) == EXPECTED_HEAD_TABLES - {"installation_ownership"}
assert _triggers(db) == EXPECTED_HEAD_TRIGGERS - {
    "installation_ownership_no_delete", "installation_ownership_no_reinsert",
    "installation_ownership_transition",
}
```

All other deliberately pinned historical revisions stay unchanged, including search-status schema/persistence and owner-approval-evidence tests. Add this separate current-head refusal regression to `test_migrations.py`:

```python
def test_installation_ownership_current_head_cannot_be_downgraded(tmp_path: Path) -> None:
    path = _private_path(tmp_path, "ownership-downgrade.db")
    config = _config(path)
    command.upgrade(config, "head")
    with pytest.raises(RuntimeError, match="installation ownership downgrade forbidden"):
        command.downgrade(config, "0023_search_status_lifecycle")
    db = open_sqlcipher(path, KEY)
    try:
        assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
            ("0024_installation_ownership",)
        ]
        assert db.execute("SELECT state FROM installation_ownership").fetchall() == [("unavailable",)]
    finally:
        db.close()
```

The `Makefile` package smoke Python command is one long existing literal. Make these two exact textual edits only; do not execute the target:

```python
# Insert immediately after the existing 0023 file assertion, before `key = bytes(range(32))`:
assert (config_path.parent / "migrations" / "versions" / "0024_installation_ownership.py").is_file();

# Replace the existing exact version assertion:
assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [("0024_installation_ownership",)];
```

In `tests/unit/test_package_smoke.py`, preserve all 0023 asset assertions, insert these exact assertions after them, and replace its expected embedded version string from 0023 to 0024:

```python
assert (
    force_include["migrations/versions/0024_installation_ownership.py"]
    == "tuntun_core/_migration_assets/migrations/versions/0024_installation_ownership.py"
)
assert (
    'assert (config_path.parent / "migrations" / "versions" / '
    '"0024_installation_ownership.py").is_file()'
) in makefile
assert (
    'assert db.execute("SELECT version_num FROM alembic_version").fetchall() '
    '== [("0024_installation_ownership",)]'
) in makefile
```

Task 1 review/read set is finite: shared contracts, Task 1 complete store/migration/SQL bodies, this Appendix E, and ROOT's `.superpowers/sdd/installation-ownership-foundation-tests-plan.md`. Its implementation files are exactly the three new contract/store/SQL modules, migration 0024, existing models/pyproject/Makefile, new foundation tests and the named existing migration/package/head assertions. Source execution of Task 1 does not authorize or claim completion of the connected continuity project. ROOT still reviews remaining tasks before their implementation.
