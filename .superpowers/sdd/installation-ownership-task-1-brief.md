# ROOT dispatch contract — frozen foundation only

Read this first: these are the implementation requirements. Working directory is
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
This brief contains the exact frozen Task 1 code. Also read the following frozen
requirements, which are part of this task (not the later draft tasks):

- `docs/superpowers/plans/2026-09-23-installation-ownership-continuity.md`:
  Global Constraints, Fixed state and interfaces, Complete shared contracts,
  and Appendix E. Do not execute Tasks 2–6 or their integration appendices.
- `.superpowers/sdd/installation-ownership-foundation-tests-plan.md`, complete.

ROOT accepts only this foundation for independent execution. It does not complete
the connected installation-continuity deliverable or Phase 1. Existing worktree
HEAD is f779ee813929fdcf142d4adc681d2704c83f3a09 and has many unrelated dirty changes.
Beforeimages of the seven existing files are saved under
`.superpowers/sdd/installation-ownership-task-1-before/`.

## Exact edit scope

Create only these production/test paths:

- `apps/core/src/tuntun_core/services/identity/installation_ownership.py`
- `apps/core/src/tuntun_core/deploy/ownership_store.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/installation_ownership.py`
- `apps/core/migrations/versions/0024_installation_ownership.py`
- `tests/unit/deploy/test_ownership_store.py`
- `tests/integration/storage/test_installation_ownership.py`

Modify only the Appendix E edits plus metadata/packaging in:

- `apps/core/src/tuntun_core/adapters/sqlcipher/models.py`
- `apps/core/pyproject.toml`
- `Makefile`
- `tests/integration/storage/test_migrations.py`
- `tests/integration/timers/test_timer_migration.py`
- `tests/integration/deploy/test_core_macos_lifecycle.py`
- `tests/unit/test_package_smoke.py`

Use apply_patch for edits. Preserve unrelated modifications. Do not change the
main plan, ledger, foundation supplement, or other agents' artifacts.

## Runtime handoff and verification

ROOT delegates ALL runtime to the implementer until explicit terminal handback;
this overrides references below to future ROOT commands. Only the existing
`.venv/bin/python` and existing Ruff/mypy may be used. Audit test fixtures before
execution; run only offline temporary/synthetic tests. No installed/home/native
authentication, Keychain, clocks/settings, external network, listener, provider,
browser, robot/VPN, package install/download/sync, Git writes or commits. Never run
the Makefile package-smoke target; its source assertions are tested offline.

Read and follow test-driven-development. Write the real tests first, capture RED,
then implement and capture GREEN. Adapt imports/formatting and concrete existing
fixture APIs as needed without weakening contracts. Run focused tests during
iteration; once green run the full finite Task 1 command below plus
`tests/unit/test_package_smoke.py` and only
`tests/integration/deploy/test_core_macos_lifecycle.py::test_storage_migration_graph_accepts_packaged_current_authoritative_head`.
Do not run the full deployment suite. Run Ruff check/format-check on changed
Python files and strict mypy on the three production modules using:

`env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/python -m mypy --strict --no-incremental --cache-dir=/dev/null PATHS`

No runtime command may remain live at handback. Report all command exits and
session handles. Do not expand scope for unrelated failures; report evidence.
There are no commit steps. The SQL helper must reject a missing ownership table,
including restore closure calls; legacy restoration is a separate held task.

## Report

### ROOT compatibility correction after actual finite-gate failures

The implementer accidentally edited `tests/integration/search/test_search_status_schema.py`
outside the original brief. ROOT confirmed the three reported failures have the
same new-head cause. Authorize only the following bounded test corrections:

- Keep historical `_HEAD = "0023_search_status_lifecycle"` and pin schema_path,
  historical downgrade/reupgrade and injected revision-failure setups to `_HEAD`.
- Add `_CURRENT_HEAD = "0024_installation_ownership"` only for the actual
  `upgrade_encrypted` current-release assertion. That real migration must still
  prove source rows/schema preserved, excluding only the new ownership table and
  its triggers from the unrelated source inventory comparison.
- No change to migration0023, search runtime or search assertions otherwise.

The search beforeimage is reconstructed from the implementer's exact four-edit
account and ROOT's pre-dispatch source observations, not a Git HEAD baseline.
It is labelled here so review does not mistake it for a pre-dispatch file copy.
The historical owner-action temporary engine must be disposed in `finally`, as
the original brief required, including assertion failures.

### ROOT source-audit supplement: one additional historical migration caller

The edit scope also includes `tests/integration/storage/test_owner_action_sessions.py`;
its beforeimage is saved alongside the other seven. The new irreversible head
must not preempt its existing historical downgrade checks:

- In `test_upgrade_and_downgrade_preserve_legacy_and_incoming_rows`, pin only the
  post-0014 initial upgrade to `0023_search_status_lifecycle`, not current `head`.
- In `test_downgrade_refuses_admin_backed_proposals`, use a local temporary database
  fixture migrated explicitly to `0021_child_memory_locators` (the test's existing
  expected revision), not the global current-head `migrated_database`. Use real
  SQLCipher and existing `MigratedDatabase`/`create_sqlcipher_engine`, close/dispose
  in fixture finally. Keep the expected admin-backed downgrade rejection and row
  preservation assertions unchanged. Other tests keep the head fixture.
- First reproduce these two failures after adding 0024, then make these targeted
  historical-fixture corrections and run this test file in the finite final gate.

This is a small test-fixture compatibility correction, not permission to change
old migration code, downgrade production ownership, or weaken assertions.

Write `.superpowers/sdd/installation-ownership-task-1-report.md` with implementation,
exact changed paths, RED/GREEN commands/output/exits, checks, self-review, concerns,
and explicit ALL-runtime terminal handback. Return only concise status and report
path. Ask ROOT for genuine ambiguity; small corrections are delegated.

### Task 1: Durable witness store connected to the SQL projection

**Files:** Create the shared contracts, `deploy/ownership_store.py`, SQL adapter, migration and new store/storage tests; modify SQL metadata, migration packaging and head assertions listed above.

**Interfaces:**

- `OwnershipStore(database: Path).locked() -> Iterator[LockedOwnershipStore]` acquires a nonblocking process-shared exclusive lock before any SQL admission.
- `LockedOwnershipStore.read(name: str) -> bytes | None`, `.publish(name: str, raw: bytes) -> None`, `.fence(reason, operation_id) -> OwnershipFence`, `.require_fenced() -> OwnershipFence`, `.require_open() -> None` operate only on the four fixed names.
- `sign_record(payload: bytes, domain: bytes, signer: MacOSLocalPresenceSigner) -> bytes` and `verify_record(raw: bytes, domain: bytes, public_der: bytes) -> bytes` never open SQL.
- `seed_genesis_in_tx(tx, intent: OwnershipIntent) -> None`; `close_ownership_in_tx(tx, *, state: str, closure_id: str, household_id: str | None = None, subject_id: str | None = None) -> bool`; `require_exact_genesis_in_tx(tx, intent) -> None` never open a second transaction.

- [ ] **Step 1: Add the actual negative/default and immutable-store tests.**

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

- [ ] **Step 2: ROOT runs the focused red tests.**

```bash
.venv/bin/python -m pytest -q tests/unit/deploy/test_ownership_store.py tests/integration/storage/test_installation_ownership.py --tb=short
```

Expected: missing production modules/table, not a native prompt, real Keychain read or network access.

- [ ] **Step 3: Implement the store using the following complete file body.**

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

- [ ] **Step 4: Add the complete SQL shape and transition rules.**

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

- [ ] **Step 5: ROOT runs the focused green tests and migration suite, then reviews the task.**

The exact head, packaging and historical-fixture edits appear in Appendix E. Add one table and three triggers (65 head tables). Preserve tests that deliberately request old revisions; the new irreversible migration must not short-circuit the old downgrade regression those tests were written to exercise. Package smoke checks the new migration and current head while retaining the 0023 asset assertion.

```bash
.venv/bin/python -m pytest -q tests/unit/deploy/test_ownership_store.py tests/integration/storage/test_installation_ownership.py tests/integration/storage/test_migrations.py tests/integration/timers/test_timer_migration.py tests/integration/search/test_search_status_schema.py --tb=short
```

Expected: pass with generic migration still unavailable. No task completion claim until the following tasks connect actual producers and consumers.
