# Connected Installation Continuity Acceptance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> `superpowers:subagent-driven-development` or `superpowers:executing-plans` only
> after ROOT accepts this entire plan, accepts the restore-target-binding
> prerequisite, accepts the startup-continuity slice, and explicitly transfers
> source/runtime custody. Steps use checkbox (`- [ ]`) syntax for tracking. This
> plan grants no current implementation or runtime authority.

**Goal:** Add the minimum offline tests that carry a genuinely produced eligible
installation through every restore publication class and prove external witness
bytes survive runtime uninstall and existing owner/profile credential deletion.

**Architecture:** A new integration file consumes the accepted synthetic issued
installer fixture and actual registered CLI, managed switcher, and fresh-Mac
recovery workflows. Two existing successful deletion tests receive only a valid
external marker byte-preservation assertion. No production code, setup ceremony,
packaging source, or accepted consumer implementation changes in this task.

**Tech Stack:** Existing Python 3.12, pytest, Typer `CliRunner`, SQLCipher/
SQLAlchemy, synthetic P-256 installer authority, in-memory X25519 recovery archive,
`OwnershipStore`, and the accepted restore adapters; no new dependency.

## Global Constraints

- Governing specification:
  `docs/superpowers/specs/2026-09-23-installation-ownership-continuity-design.md`.
- Governing plan scope: Global Constraints and Task 6 in
  `docs/superpowers/plans/2026-09-23-installation-ownership-continuity.md`, plus
  Appendix B's genuine producer fixture.
- Only the verified, consumed fresh-install operation may prepare positive
  installation genesis. Generic migration, an owner/household seed, a restored
  database, or a callback result is never a substitute.
- The canonical owner-admin clause is already covered by the separately accepted
  142-case existing-owner same-UoW regression. This task does not create or imply a
  first-owner ceremony.
- Consume, do not replay, foundation456, installer277, canonical142,
  managed/search169, direct29, previous-release42 and fresh-Mac53.
- ROOT reports the target-binding final 42-case gate complete, but this plan remains
  held until ROOT records formal prerequisite acceptance. Startup is still pending
  and must be independently accepted before this task is dispatched.
- Do not edit either target-binding path, any startup-owned path, production source,
  packaging/head source, accepted reports, or ROOT's ledger.
- The only future implementation paths are exactly:
  `tests/integration/deploy/test_installation_ownership_connected_acceptance.py`
  (new),
  `tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py`, and
  `tests/integration/storage/test_production_owner_passkeys.py`.
- Existing huge dirty-tree changes belong to the user. Capture exact three-path
  beforeimages/absence marker immediately before implementation and review only
  their task delta.
- Offline temporary paths and fixed synthetic keys only. No actual installed home,
  Keychain, native prompt/authentication, credentials, network/provider, listener,
  browser, clock/settings mutation, package/install target, Reachy, VPN, device,
  Git write or commit.
- Every future executable command uses the bounded wrapper below, disables the
  pytest cache provider, and sets `TMPDIR=/private/tmp`. Every explicit Event/task/
  process wait added by a fixture is at most 10 seconds and every gate is at most
  180 seconds. These tests add no waits.
- Any observed production failure stops this three-test-path task. ROOT must source
  audit and separately scope a production repair; the implementer may not widen
  this plan implicitly.

---

## Required bounded command wrapper

Every future Python, pytest, Ruff or format command in this plan is prefixed with
`bounded`. The wrapper owns a fresh child process group, kills and reaps it on
timeout/interruption, and returns the child's exact status:

```sh
bounded() {
  .venv/bin/python -c '
import os, signal, subprocess, sys
def interrupted(signum, frame):
    raise KeyboardInterrupt
signal.signal(signal.SIGTERM, interrupted)
child_env = dict(os.environ, TMPDIR="/private/tmp")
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

On timeout, stop after reaping and report the raw result. Do not start an unbounded
or broadened replacement run.

## Files and consumed interfaces

| Path | Responsibility |
| --- | --- |
| `tests/integration/deploy/test_installation_ownership_connected_acceptance.py` | Four new genuine-producer composition tests: direct, managed, fresh-Mac and runtime uninstall. All helpers remain test-local. |
| `tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py` | Add one valid `closed.json` beforeimage/afterimage assertion to the existing successful real profile-deletion node. |
| `tests/integration/storage/test_production_owner_passkeys.py` | Add one valid `closed.json` beforeimage/afterimage assertion to the existing successful real passkey-revoke node. |

The new file consumes these exact accepted interfaces:

- `IssuedInstall`, `issued_install`, `KEY`, `_prepare`, `_dispatch`, and
  `_connect_installer` from
  `tests.integration.deploy.test_installation_ownership_lifecycle`.
- `prepare_installation_ownership` and
  `require_installed_ownership_ready(ReleaseLayout, bytes)` through
  `tuntun_core.deploy.installation_ownership`.
- `encrypted_backup(Path, Path, bytes) -> None`.
- `SqlBackupRestoreSwitcher(AsyncUnitOfWorkFactory, *, database_path=Path)` and
  its actual `atomic_restore(UUID, VerifiedBackup)`.
- `_verified_sqlcipher_backup(Path) -> VerifiedBackup` from the accepted managed
  backup test fixture.
- Actual `RecoveryBootstrap.stage`, returned `StagedRestore.activate`,
  `KeychainRestoreSwitcher`, and `SqlCipherFreshMacRestoreBoundary`.
- Existing fixed fresh-recovery `AUDIT_KEY`, `RECORD_ROOT`, `ARCHIVE_KEY`,
  `_pin_hmac`, and `_record_root_commitment` test helpers.

No fake successful restore callback, fabricated SQL result, direct closure helper,
or seeded `fixture_intent()` is allowed in the new connected file.

## Task 1: Genuine producer-to-restore and uninstall acceptance file

**Files:**

- Create:
  `tests/integration/deploy/test_installation_ownership_connected_acceptance.py`

**Interfaces:**

- Consumes the accepted interfaces listed above.
- Produces only four pytest nodes; no reusable production interface.

- [ ] **Step 1: Record the absent-file beforeimage and source-audit imported helpers.**

Require the new path to be absent. Re-read the current definitions of `_prepare`,
`_dispatch`, `_connect_installer`, `_verified_sqlcipher_backup`,
`RecoveryBootstrap.stage`, `StagedRestore.activate`, and
`SqlBackupRestoreSwitcher.atomic_restore`. Confirm the accepted helper names and
signatures have not changed after startup integration. If they differ, ROOT updates
this plan before any source edit.

- [ ] **Step 2: Create the complete helper/import surface and direct case.**

Create the file with the following complete initial content. The helper writes a
visible database probe so success proves actual snapshot publication, not merely a
returned receipt. `_produce` always uses the genuine issued/consumed producer and
registered Typer dispatcher.

```python
from __future__ import annotations

import base64
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import x25519
from typer.testing import CliRunner
from tuntun_core.adapters.keychain.provider import InMemorySecretProvider
from tuntun_core.adapters.sqlcipher import restore_ownership as projection
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlBackupRestoreSwitcher
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.fresh_mac_restore import (
    SqlCipherFreshMacRestoreBoundary,
)
from tuntun_core.adapters.sqlcipher.migrations import encrypted_backup
from tuntun_core.cli.main import app
from tuntun_core.deploy import installation_ownership as ownership_module
from tuntun_core.deploy import lifecycle as lifecycle_module
from tuntun_core.deploy import ownership_store
from tuntun_core.deploy.lifecycle import ReleaseLayout
from tuntun_core.deploy.ownership_store import LockedOwnershipStore, OwnershipStore
from tuntun_core.services.data_lifecycle.backup import (
    age_secret_key_from_private_bytes,
)
from tuntun_core.services.data_lifecycle.backup_format import (
    BackupKeyBundle,
    BackupRecipient,
    BackupWriter,
    RecoveryKeyBundle,
)
from tuntun_core.services.data_lifecycle.recovery import (
    BackupArchiveLabelVerifier,
    BackupArchiveRecoveryReader,
    FileRecoveryLock,
    InMemoryOwnerRecoveryStateRepository,
    KeychainRecoveryStager,
    KeychainRestoreSwitcher,
    MacOSEmptyInstallDetector,
    MacOSRecoveryPresenceVerifier,
    RecoveryBootstrap,
    RecoveryIntegrityVerifier,
    RecoveryPresenceReceipt,
    RecoveryRequest,
    RestoredOwnerFactorVerifier,
    RestoredPinAndCode,
)
from tuntun_core.services.identity.installation_ownership import OwnershipIntent

from tests.integration.data_lifecycle.test_backup_restore import (
    _verified_sqlcipher_backup,
)
from tests.integration.data_lifecycle.test_fresh_mac_restore import (
    ARCHIVE_KEY,
    AUDIT_KEY,
    RECORD_ROOT,
    _pin_hmac,
    _record_root_commitment,
)
from tests.integration.data_lifecycle.test_restore_ownership_projection import (
    _holder_for,
)
from tests.integration.deploy.test_installation_ownership_lifecycle import (
    KEY,
    IssuedInstall,
    _connect_installer,
    _dispatch,
    _prepare,
    issued_install as issued_install,
)


def _witness_bytes(issued: IssuedInstall) -> dict[str, bytes]:
    root = OwnershipStore(issued.layout.database).root
    return {
        name: (root / name).read_bytes()
        for name in ("intent.json", "ready.json")
    }


def _produce(issued: IssuedInstall):
    _, _, intent = _prepare(issued)
    result = _dispatch(issued)
    assert result.exit_code == 0, result.output
    assert ownership_module.require_installed_ownership_ready(issued.layout, KEY) == intent
    return intent, _witness_bytes(issued)


def _write_probe(path: Path, value: str) -> None:
    database = open_sqlcipher(path, KEY)
    try:
        database.execute(
            "CREATE TABLE IF NOT EXISTS connected_restore_probe(value TEXT NOT NULL)"
        )
        database.execute("DELETE FROM connected_restore_probe")
        database.execute(
            "INSERT INTO connected_restore_probe(value) VALUES (?)",
            (value,),
        )
        database.commit()
        database.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    finally:
        database.close()


def _read_probe_and_ownership(path: Path) -> tuple[str, str, str | None]:
    database = open_sqlcipher(path, KEY)
    try:
        probe = str(
            database.execute("SELECT value FROM connected_restore_probe").fetchone()[0]
        )
        state, closure_id = database.execute(
            "SELECT state,closure_id FROM installation_ownership WHERE singleton=1"
        ).fetchone()
        return probe, str(state), None if closure_id is None else str(closure_id)
    finally:
        database.close()


def _assert_genesis_scope(path: Path, intent: OwnershipIntent) -> None:
    database = open_sqlcipher(path, KEY)
    try:
        row = database.execute(
            "SELECT scope_json,scope_sha256 FROM installation_ownership "
            "WHERE singleton=1"
        ).fetchone()
        assert row == (intent.canonical().decode("utf-8"), intent.digest())
    finally:
        database.close()


def _eligible_snapshot(issued: IssuedInstall, name: str) -> tuple[Path, bytes]:
    _write_probe(issued.layout.database, "snapshot")
    backup = issued.layout.backups / name
    encrypted_backup(issued.layout.database, backup, KEY)
    return backup, backup.read_bytes()


def test_connected_eligible_snapshot_direct_restore_denies_ready(
    issued_install: IssuedInstall,
) -> None:
    intent, witnesses = _produce(issued_install)
    backup, backup_bytes = _eligible_snapshot(issued_install, "direct-eligible.db")
    _write_probe(issued_install.layout.database, "live")

    result = CliRunner().invoke(
        app,
        ["storage", "restore", "--backup", str(backup), "--json"],
    )

    assert result.exit_code == 0, result.output
    with OwnershipStore(issued_install.layout.database).locked() as store:
        fence = store.require_fenced()
    assert fence.reason == "restore"
    assert _read_probe_and_ownership(issued_install.layout.database) == (
        "snapshot",
        "closed_restore",
        fence.first_operation_id,
    )
    _assert_genesis_scope(issued_install.layout.database, intent)
    assert backup.read_bytes() == backup_bytes
    assert _read_probe_and_ownership(backup) == ("snapshot", "eligible", None)
    assert _witness_bytes(issued_install) == witnesses
    with pytest.raises(PermissionError, match="ownership_closed"):
        ownership_module.require_installed_ownership_ready(issued_install.layout, KEY)
```

- [ ] **Step 3: Source-audit the direct case before any execution.**

Confirm all of the following in the finished source:

- `_prepare` and `_dispatch` are the only positive genesis path.
- The registered `storage restore` Typer command is invoked.
- The restored probe changed from live to snapshot.
- Fence ID equals SQL closure ID.
- Restored scope JSON/hash still equal the genuine producer intent.
- The copied snapshot remains eligible and byte-identical.
- Both signed witness files remain byte-identical and the public readiness reader
  rejects the closed installation.

Do not execute until ROOT accepts the full plan and prerequisites.

- [ ] **Step 4: Add the actual managed-switcher case.**

Append this test. It uses the accepted `VerifiedBackup` constructor helper but calls
the actual switcher, factory exclusive publication, target verifier and owned SQL
closure. A returned callback value cannot satisfy any assertion by itself.

```python
@pytest.mark.asyncio
async def test_connected_eligible_snapshot_managed_restore_denies_ready(
    issued_install: IssuedInstall,
) -> None:
    intent, witnesses = _produce(issued_install)
    backup, backup_bytes = _eligible_snapshot(issued_install, "managed-eligible.db")
    verified = _verified_sqlcipher_backup(backup)
    _write_probe(issued_install.layout.database, "live")
    engine = create_sqlcipher_engine(issued_install.layout.database, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    leases_before = len(projection._PUBLISHER_LEASES)
    try:
        receipt = await SqlBackupRestoreSwitcher(
            factory,
            database_path=issued_install.layout.database,
        ).atomic_restore(uuid4(), verified)
        assert receipt.verified is verified
        with OwnershipStore(issued_install.layout.database).locked() as store:
            fence = store.require_fenced()
        async with factory() as uow:
            row = await uow.run_sync(
                lambda tx: tuple(
                    tx.exec_driver_sql(
                        "SELECT state,closure_id FROM installation_ownership "
                        "WHERE singleton=1"
                    ).one()
                )
            )
        assert row == ("closed_restore", fence.first_operation_id)
        assert _read_probe_and_ownership(issued_install.layout.database) == (
            "snapshot",
            "closed_restore",
            fence.first_operation_id,
        )
        _assert_genesis_scope(issued_install.layout.database, intent)
        assert backup.read_bytes() == backup_bytes
        assert _read_probe_and_ownership(backup) == ("snapshot", "eligible", None)
        assert _witness_bytes(issued_install) == witnesses
        with pytest.raises(PermissionError, match="ownership_closed"):
            ownership_module.require_installed_ownership_ready(issued_install.layout, KEY)
        assert _holder_for(factory) is None
    finally:
        await factory.aclose()
        engine.dispose()
    assert len(projection._PUBLISHER_LEASES) == leases_before
```

- [ ] **Step 5: Add the exact recovery-only database fixture helper.**

The producer database already contains the current schema, including the standard
WebAuthn and audit tables. Do not call `_write_sqlcipher_fixture`, because it is
hard-wired to another SQLCipher key and conditionally creates tables already in the
head schema. Add only the two recovery-specific tables absent from migrations:

```python
def _add_recovery_only_rows(path: Path) -> None:
    database = open_sqlcipher(path, KEY)
    try:
        database.execute(
            "CREATE TABLE recovery_record_root_commitments "
            "(name TEXT PRIMARY KEY, key_id TEXT NOT NULL, hmac_b64 TEXT NOT NULL)"
        )
        database.execute(
            "INSERT INTO recovery_record_root_commitments(name,key_id,hmac_b64) "
            "VALUES ('records.root','root-v1',?)",
            (_record_root_commitment(),),
        )
        database.execute(
            "CREATE TABLE owner_recovery_factors "
            "(kind TEXT NOT NULL, credential_id TEXT NOT NULL, challenge TEXT, "
            "public_key_b64 TEXT, salt_b64 TEXT, pin_hmac_b64 TEXT, "
            "recovery_code_hmac_b64 TEXT, recovery_code_used INTEGER NOT NULL DEFAULT 0)"
        )
        salt = b"S" * 16
        database.execute(
            "INSERT INTO owner_recovery_factors"
            "(kind,credential_id,salt_b64,pin_hmac_b64,recovery_code_hmac_b64,"
            "recovery_code_used) VALUES ('pin_recovery_code','owner-pin-v1',?,?,?,0)",
            (
                base64.b64encode(salt).decode("ascii"),
                _pin_hmac("000000", salt),
                _pin_hmac("unused-code-1", salt),
            ),
        )
        database.commit()
        database.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    finally:
        database.close()
```

The key relationships are exact and must be reviewed together:

- `RecoveryKeyBundle.single(sqlcipher_db_key=KEY, ...)` matches the genuine
  producer database.
- `audit_hmac_key=AUDIT_KEY` matches `_pin_hmac`.
- `record_encryption_root=RECORD_ROOT` with the generated names
  `records.root/root-v1` matches `_record_root_commitment`.
- `archive_data_key=ARCHIVE_KEY` equals `BackupKeyBundle.archive_key`.
- The PIN/code row is recovery verification data added after producer readiness;
  it is not owner genesis, installed authority, or a first-owner substitute.

- [ ] **Step 6: Add the actual fresh-Mac recovery case and no-installed sentinel.**

Append the test below. The no-installed sentinel is active during the real
stage/activate workflow. Only after restoration completes is context construction
replaced with the already-captured inert synthetic context so the public readiness
reader can reach the target store. `verify_record` and positive record reads remain
forbidden; the valid marker must reject first.

```python
@pytest.mark.asyncio
async def test_connected_eligible_snapshot_fresh_mac_restore_denies_ready(
    issued_install: IssuedInstall,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    intent, witnesses = _produce(issued_install)
    source_context = ownership_module.installed_ownership_context(issued_install.layout)
    _add_recovery_only_rows(issued_install.layout.database)
    assert (
        ownership_module.require_installed_ownership_ready(issued_install.layout, KEY)
        == intent
    )
    backup, backup_bytes = _eligible_snapshot(issued_install, "fresh-eligible.db")

    private = x25519.X25519PrivateKey.from_private_bytes(bytes(range(32)))
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw,
        serialization.PublicFormat.Raw,
    )
    archive = tmp_path.resolve() / "connected-fresh.ttbk"
    recovery_bundle = RecoveryKeyBundle.single(
        sqlcipher_db_key=KEY,
        audit_hmac_key=AUDIT_KEY,
        record_encryption_root=RECORD_ROOT,
        archive_data_key=ARCHIVE_KEY,
    )
    manifest = BackupWriter(archive).write(
        backup,
        (BackupRecipient.x25519("owner-recovery", "owner-recovery", public),),
        BackupKeyBundle(
            archive_key=ARCHIVE_KEY,
            recovery_bundle=recovery_bundle,
        ),
    )
    label = (
        f"backup-{uuid4().hex[:12]}-{manifest.archive_id[:12]}-"
        f"{manifest.manifest_sha256[:12]}"
    )

    fresh_layout = ReleaseLayout.for_home(tmp_path.resolve() / "fresh-account")
    fresh_layout.ensure_owner_only_roots()
    provider = InMemorySecretProvider()
    states = InMemoryOwnerRecoveryStateRepository()
    inventory = fresh_layout.data / "restore-inventory.json"
    recovery_lock = FileRecoveryLock(fresh_layout.data / "recovery.lock")
    switcher = KeychainRestoreSwitcher(
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=fresh_layout.database,
        local_backup_slot_key_source=lambda: b"L" * 32,
    )
    bootstrap = RecoveryBootstrap(
        install=MacOSEmptyInstallDetector(
            secret_provider=provider,
            database_path=fresh_layout.database,
        ),
        presence_verifier=MacOSRecoveryPresenceVerifier(
            system_name="Darwin",
            ssh_environ={},
            console_user="owner",
            filevault_status="FileVault is On.",
            os_authenticated=True,
        ),
        archive_labels=BackupArchiveLabelVerifier(),
        reader=BackupArchiveRecoveryReader(quarantine_dir=tmp_path / "quarantine"),
        stager=KeychainRecoveryStager(
            secret_provider=provider,
            staging_inventory_path=inventory,
        ),
        integrity=RecoveryIntegrityVerifier(
            database_opener=open_sqlcipher,
            engine_factory=create_sqlcipher_engine,
            clock=lambda: datetime(2026, 1, 1, tzinfo=UTC),
        ),
        factor_verifier=RestoredOwnerFactorVerifier(
            database_opener=open_sqlcipher,
            clock=lambda: datetime(2026, 1, 1, tzinfo=UTC),
        ),
        switcher=switcher,
        state_recorder=states,
        recovery_lock=recovery_lock,
    )

    def forbidden(*args: object, **kwargs: object) -> object:
        del args, kwargs
        raise AssertionError("fresh restore accessed installed ownership/signing")

    monkeypatch.setattr(ownership_module, "installed_ownership_context", forbidden)
    monkeypatch.setattr(ownership_module, "sign_record", forbidden)
    monkeypatch.setattr(ownership_store, "sign_record", forbidden)
    monkeypatch.setattr(ownership_store.MacOSLocalPresenceSigner, "sign", forbidden)

    staged = await bootstrap.stage(
        RecoveryRequest(
            archive=archive,
            exact_label=label,
            recovery_private_key=age_secret_key_from_private_bytes(bytes(range(32))),
            presence=RecoveryPresenceReceipt(
                local_console=True,
                filevault=True,
                os_auth=True,
            ),
        )
    )
    receipt = await staged.activate(
        RestoredPinAndCode(pin="000000", recovery_code="unused-code-1")
    )
    assert receipt.database_restored
    assert not receipt.provider_credentials_restored
    assert not receipt.tls_credentials_restored
    with OwnershipStore(fresh_layout.database).locked() as store:
        fence = store.require_fenced()
        assert store.read("intent.json") is None
        assert store.read("ready.json") is None
    assert fence.reason == "restore"
    assert _read_probe_and_ownership(fresh_layout.database) == (
        "snapshot",
        "closed_restore",
        fence.first_operation_id,
    )
    _assert_genesis_scope(fresh_layout.database, intent)
    assert backup.read_bytes() == backup_bytes
    assert _read_probe_and_ownership(backup) == ("snapshot", "eligible", None)
    assert _witness_bytes(issued_install) == witnesses
    assert _read_probe_and_ownership(issued_install.layout.database) == (
        "snapshot",
        "eligible",
        None,
    )
    assert states.records[-1].phase == "activated"
    assert not switcher._journal_path.exists()
    assert not inventory.exists()
    recovery_lock.acquire().release()

    real_read = LockedOwnershipStore.read

    def no_positive_read(store: LockedOwnershipStore, name: str) -> bytes | None:
        if name in {"intent.json", "ready.json"}:
            raise AssertionError("closed readiness attempted a positive record read")
        return real_read(store, name)

    def fresh_context(layout: ReleaseLayout):
        assert layout == fresh_layout
        return source_context

    monkeypatch.setattr(ownership_module, "installed_ownership_context", fresh_context)
    monkeypatch.setattr(ownership_module, "verify_record", forbidden)
    monkeypatch.setattr(LockedOwnershipStore, "read", no_positive_read)
    with pytest.raises(PermissionError, match="ownership_closed"):
        ownership_module.require_installed_ownership_ready(fresh_layout, KEY)
```

The source context returned after activation is intentionally inert: it was created
from the already synthetic issued fixture before the no-installed sentinel, and no
field is consulted because `read_intent_locked` calls `store.require_open()` first.
The forbidden verifier and positive-read observer make any ordering regression a
test failure. This does not qualify the fresh target for positive ownership.

`_add_recovery_only_rows` checkpoints the producer-key database, and
`_eligible_snapshot` checkpoints the visible probe before calling the real
`encrypted_backup`; `BackupWriter` therefore reads that completed encrypted
snapshot rather than a live WAL-dependent producer database. Do not replace
`sqlcipher_db_key=KEY` with the fresh-Mac module's `DB_KEY` or reuse `_bundle()`:
both accepted helpers are deliberately hard-coded to `bytes(range(1, 33))`, while
the issued producer uses `KEY = bytes(range(32))`.

- [ ] **Step 7: Add the runtime-uninstall preservation case.**

Append this test. `_connect_installer` uses `ConnectedOps(FakeOps)`:
`FakeOps.stop_service` only appends `service:stop`; candidate verification copies
files under the temporary release layout; installed authority publication is
already replaced with a no-op; the one storage child is the in-process `_dispatch`
bridge. After installation, replace `subprocess.run` with a forbidden sentinel so
uninstall cannot accidentally launch anything.

```python
def test_connected_positive_witnesses_survive_runtime_uninstall(
    issued_install: IssuedInstall,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    installer, ops = _connect_installer(issued_install, monkeypatch)
    installer.install_verified(
        issued_install.candidate,
        issued_install.preflight.verification_seal.candidate_version,
        issued_install.preflight,
    )
    intent = ops.production._ownership_intent
    assert intent is not None
    assert ownership_module.require_installed_ownership_ready(issued_install.layout, KEY) == intent
    witnesses = _witness_bytes(issued_install)

    def forbidden_subprocess(*args: object, **kwargs: object) -> object:
        del args, kwargs
        raise AssertionError("runtime uninstall launched a subprocess")

    monkeypatch.setattr(lifecycle_module.subprocess, "run", forbidden_subprocess)
    preserved = installer.uninstall_preserving_state()

    assert preserved == (
        issued_install.layout.data,
        issued_install.layout.models,
        issued_install.layout.backups,
    )
    assert not issued_install.layout.runtime.exists()
    assert _witness_bytes(issued_install) == witnesses
    assert ownership_module.require_installed_ownership_ready(issued_install.layout, KEY) == intent
    assert ops.events[-2:] == ["service:stop", "launch_agent:remove"]
```

This invokes no actual service manager, subprocess, installed binary, native API or
system path. `Installer.uninstall_preserving_state` unlinks only the fixture's
temporary `current`, launch-agent and runtime tree; data/models/backups are returned
and preserved.

- [ ] **Step 8: Perform a complete source audit of the new file before runtime.**

ROOT must verify:

- all four tests use only `tmp_path`/issued fixture paths;
- every positive database originates from `_prepare` + `_dispatch`;
- direct and managed restore visible snapshot bytes, not just receipts;
- every restored target retains the genuine producer intent scope JSON/hash;
- fresh recovery uses real archive verify/stage/activate/publication/closure;
- fresh restore has no installed-context/signing call and the post-restore public
  reader denies before a positive read/verification;
- marker-before-publication and terminal-native timing remain inherited guarantees
  of the accepted upstream restore source/tests; these connected post-return
  assertions consume those implementations but do not independently re-prove their
  fault/timing matrices;
- each factory/engine/recovery lease has owner-side terminal cleanup;
- no test introduces a first-owner/owner seed or calls `fixture_intent`;
- no unbounded wait, sleep, multiprocessing child, subprocess or network operation
  exists.

Only after this audit and prerequisite acceptance may ROOT dispatch runtime.

## Task 2: Preserve a valid marker across actual profile deletion

**Files:**

- Modify:
  `tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py`
- Exact test only:
  `test_completed_profile_delete_unlinks_every_managed_backup_archive`

**Interfaces:**

- Consumes `fence_installation(Path, "restore", UUID)` and
  `OwnershipStore(Path).locked().require_fenced()`.
- Produces no new helper or behavior.

- [ ] **Step 1: Add the two imports.**

Add this import with the existing `tuntun_core` imports; `uuid4` is already present:

```python
from tuntun_core.deploy.ownership_store import OwnershipStore, fence_installation
```

- [ ] **Step 2: Establish an external marker before the existing deletion setup.**

Immediately after `clock = _Clock()` add:

```python
    fence = fence_installation(lifecycle_database.path, "restore", uuid4())
    marker_path = OwnershipStore(lifecycle_database.path).root / "closed.json"
    marker_before = marker_path.read_bytes()
```

Do not change `_seed_deletion_inventory`, authorization, backup creation, deletion,
or any existing assertion.

- [ ] **Step 3: Assert preservation after the existing factory closes.**

After the existing `finally: await factory.aclose()` block, add:

```python
    assert marker_path.read_bytes() == marker_before
    with OwnershipStore(lifecycle_database.path).locked() as store:
        assert store.require_fenced() == fence
```

The lifecycle fixture begins as a generic head-migrated SQL database, not a signed
positive installation. Its valid external restore marker is deliberately only a
byte-preservation sentinel. The profile-deletion service does not read it, so the
marker must not alter authorization, SQL state or existing delete assertions. Do
not call the public setup-readiness reader or claim coherent positive provenance in
this test.

- [ ] **Step 4: Source-audit the exact test delta before runtime.**

Require the diff to contain only the import, three setup lines and three final
assertion lines above. Confirm the existing actual deletion service and managed
backup assertions are unchanged.

## Task 3: Preserve a valid marker across actual passkey/device revocation

**Files:**

- Modify: `tests/integration/storage/test_production_owner_passkeys.py`
- Exact test only:
  `test_passkey_revoke_consumes_action_bound_step_up_grant_once`

**Interfaces:**

- Consumes the same marker interfaces as Task 2.
- Produces no new helper or behavior.

- [ ] **Step 1: Add imports without changing production-auth imports.**

Change the UUID import and add the ownership-store import:

```python
from uuid import UUID, uuid4
```

```python
from tuntun_core.deploy.ownership_store import OwnershipStore, fence_installation
```

- [ ] **Step 2: Establish the byte-preservation sentinel before owner/passkey seed.**

At the beginning of
`test_passkey_revoke_consumes_action_bound_step_up_grant_once`, before generating
the P-256 key, add:

```python
    fence = fence_installation(migrated_database.path, "restore", uuid4())
    marker_path = OwnershipStore(migrated_database.path).root / "closed.json"
    marker_before = marker_path.read_bytes()
```

- [ ] **Step 3: Assert preservation after the service factory closes.**

After the existing `finally: await factory.aclose()` block, add:

```python
    assert marker_path.read_bytes() == marker_before
    with OwnershipStore(migrated_database.path).locked() as store:
        assert store.require_fenced() == fence
```

This test's `_seed_owner_and_passkey` intentionally inserts an existing owner and
credential for an already accepted authentication workflow. The external marker
does not authorize or deny that existing-owner service operation and is not a
positive-install fixture. Keep every grant-consumption, credential version,
session/proof revocation and replay-denial assertion unchanged. The successful
passkey revocation is the current concrete credential/device removal
representation; do not invent a separate device API.

- [ ] **Step 4: Source-audit the exact test delta before runtime.**

Require the diff to contain only the import changes and six marker lines above.
Confirm the real `ProductionOwnerPasskeyAuthService.revoke_passkey` call and all
existing authorization/effect assertions remain intact.

## Task 4: Bounded runtime, package/head assertions and independent review

**Files:** The same exact three implementation paths. The existing package-smoke
and migration-head files below are verification inputs only, not edit targets.

- [ ] **Step 1: Save final source checkpoint before execution.**

ROOT reads the complete new file and both tiny existing-test deltas, records exact
three-path hashes/diff against implementation beforeimages, and confirms the
target-binding and startup acceptance artifacts are final. If either prerequisite
is not accepted, stop without executing.

- [ ] **Step 2: Run each new connected node separately.**

```sh
bounded .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/deploy/test_installation_ownership_connected_acceptance.py::test_connected_eligible_snapshot_direct_restore_denies_ready --tb=short
bounded .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/deploy/test_installation_ownership_connected_acceptance.py::test_connected_eligible_snapshot_managed_restore_denies_ready --tb=short
bounded .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/deploy/test_installation_ownership_connected_acceptance.py::test_connected_eligible_snapshot_fresh_mac_restore_denies_ready --tb=short
bounded .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/deploy/test_installation_ownership_connected_acceptance.py::test_connected_positive_witnesses_survive_runtime_uninstall --tb=short
```

Expected: each source-audited synthetic/offline node completes without skip. A
failure is evidence for source diagnosis, not permission for a broad rerun or a
production edit.

- [ ] **Step 3: Run only the two modified existing nodes.**

```sh
bounded .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py::test_completed_profile_delete_unlinks_every_managed_backup_archive tests/integration/storage/test_production_owner_passkeys.py::test_passkey_revoke_consumes_action_bound_step_up_grant_once --tb=short
```

Expected: both existing real workflows retain every original assertion and the
external marker bytes. Do not run either full module.

- [ ] **Step 4: Run one exact final six-node gate.**

```sh
bounded .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/deploy/test_installation_ownership_connected_acceptance.py tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py::test_completed_profile_delete_unlinks_every_managed_backup_archive tests/integration/storage/test_production_owner_passkeys.py::test_passkey_revoke_consumes_action_bound_step_up_grant_once --tb=short
```

Expected: exactly the four tests in the new file plus the two selected preservation
tests run; report actual parameterized totals and warnings from terminal output.
Do not cite historical accepted counts as part of this command.

- [ ] **Step 5: Run the exact existing package/head source assertions.**

```sh
bounded .venv/bin/python -m pytest -q -p no:cacheprovider tests/unit/test_package_smoke.py::test_core_wheel_smoke_assertions_track_packaged_migration_head tests/integration/storage/test_migrations.py::test_release_migration_graph_has_single_search_status_lifecycle_head --tb=short
```

These two unchanged nodes prove the already-packaged `0024` asset and single current
head remain represented. They do not build or install a wheel, execute a package
target, or reopen the accepted foundation/package matrices. A failure stops for
diagnosis and does not authorize edits outside the three implementation paths.

- [ ] **Step 6: Run static checks on exactly the three changed paths.**

```sh
acceptance_paths=(tests/integration/deploy/test_installation_ownership_connected_acceptance.py tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py tests/integration/storage/test_production_owner_passkeys.py)
bounded .venv/bin/python -m ruff check --no-cache "${acceptance_paths[@]}"
bounded .venv/bin/python -m ruff format --check --no-cache "${acceptance_paths[@]}"
```

No mypy or package/install target is needed because production types and packaging
are unchanged. Do not broaden the two exact source assertions into the accepted
foundation/package/head matrices unless a separately authorized repair changes one
of those files.

- [ ] **Step 7: Independent source/spec/quality review.**

The reviewer reads the three-path beforeimage delta and current bodies, not the
whole dirty worktree. Required review points:

- genuine producer authority and public positive read before every snapshot;
- actual direct, managed and fresh publication, visible through the restored probe;
- exact producer intent scope JSON/hash retained by all three restored targets;
- SQL closure identity in every connected result; marker-before-publication and
  terminal-native timing are inherited from the accepted upstream source/tests,
  not claimed from these post-return assertions;
- target-bound managed helper inherited from the accepted prerequisite;
- fresh no-installed/signing sentinel and marker-first public denial;
- exact witness immutability and no ready/epoch mint on fresh target;
- factory/engine/recovery-lock cleanup and no retained publisher lease;
- uninstall `FakeOps`/temporary-layout confinement and subprocess sentinel;
- deletion/revoke marker mismatch is a negative byte sentinel only and leaves
  authorization untouched;
- no owner seed used as producer proof and no first-owner/setup claim;
- no packaging, production, external, installed or Git scope expansion.

- [ ] **Step 8: ROOT final verification and handback.**

ROOT reads every raw terminal chunk, terminal process-group status, final hashes,
task diff, implementation report and independent review before acceptance. All
handles must be terminal and custody explicitly returned. No commit, installation,
native acceptance, home-readiness, first-owner or Phase 1 completion claim follows.

## Major-decision and failure gates

No major user decision is required by these three test-path changes. The user's
small-design authority covers test-local synthetic context factoring, the exact
negative marker sentinels and reuse of accepted fixtures.

Stop and request a separate decision if a proposed fix requires actual installed
authority/Keychain/native authentication, package installation, a new first-owner
or device ceremony, remote/hardware monotonic state, whole-Mac replay detection,
restored-state re-eligibility, authority-outage retry policy, or any new production
capability. Stop for a new ROOT-scoped technical plan if a test exposes a production
defect; do not repair production under this acceptance-only plan.

## Plan self-review

- Spec coverage: genuine producer, all three publication classes, public readiness
  denial, uninstall, profile deletion, credential/device revocation, no installed
  authority on fresh recovery, and separate canonical closure evidence are mapped.
- File scope: exactly one new and two existing test paths; no production/package or
  active prerequisite edit. Two unchanged source assertions cover package/head
  representation without duplicating their accepted matrices.
- Interface consistency: all named constructors/methods and fixture properties were
  source-read from current code. The fresh case uses the producer `KEY`, fixed
  recovery keys, matching record-root/PIN HMAC helpers, and actual stage/activate.
- Placeholder scan: no TBD/TODO or fake success callback remains. Any observed
  failure stops for ROOT diagnosis.
- Runtime bounds: every command has the 180-second group wrapper; no test adds a
  wait, and any later coordination wait remains capped at 10 seconds.
- Execution status: source-only plan. No implementation, tests, imports, linters,
  compilers, package/install commands, Git operations or external/native actions
  were executed while preparing it.
