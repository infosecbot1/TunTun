from __future__ import annotations

import hashlib
import json
from contextlib import AbstractContextManager
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import cast
from uuid import uuid4

import pytest
from sqlalchemy import text
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.adapters.sqlcipher import connection as connection_module
from tuntun_core.adapters.sqlcipher.connection import QualifiedSQLCipherConnection
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.migrations import upgrade_encrypted
from tuntun_core.cli.commands import storage_probe as storage_commands
from tuntun_core.cli.main import app
from tuntun_core.deploy import installation_ownership as ownership_module
from tuntun_core.deploy import lifecycle as lifecycle_module
from tuntun_core.deploy.bootstrap_preflight import (
    VerifiedBootstrapPreflight,
    consume_verified_bootstrap_preflight,
    production_clean_bootstrap_preflight,
)
from tuntun_core.deploy.installed_authority import TARGET_KEY_ID
from tuntun_core.deploy.lifecycle import Installer, LifecycleJournal, ReleaseLayout
from tuntun_core.deploy.native_bootstrap import test_only_verified_candidate_context
from tuntun_core.deploy.ownership_store import (
    LockedOwnershipStore,
    OwnershipStore,
    fence_installation,
    require_installation_fenced,
)
from typer.testing import CliRunner

from tests.integration.deploy.test_clean_bootstrap_preflight import (
    NOW,
    RELEASE_MANIFEST_TEST_PUBLIC_KEY_SHA256,
    _external_authority_for_kit,
    _kit,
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
        "tests.integration.deploy.test_clean_bootstrap_preflight.datetime",
        FrozenSealClock,
    )
    kit = _kit(tmp_path)
    kit["candidate"].chmod(0o700)
    home = tmp_path.resolve() / "account"
    home.mkdir(mode=0o700)
    with (
        cast(AbstractContextManager[object], _external_authority_for_kit(kit)) as authority,
        test_only_verified_candidate_context(kit["candidate"], external_owner_authority=authority),
    ):
        preflight = production_clean_bootstrap_preflight(
            candidate_dir=kit["candidate"],
            authorization_path=kit["authorization"],
            owner_trust_path=kit["owner_trust"],
            owner_presence_receipt_path=kit["presence"],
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
    monkeypatch.setattr(
        ownership_module, "production_installed_authority_container", lambda h: container
    )
    monkeypatch.setattr(
        ownership_module,
        "production_installed_approval",
        lambda *, mode, home, container: preflight.approval,
    )
    monkeypatch.setattr(storage_commands, "layout", lambda: layout)
    monkeypatch.setattr(storage_commands, "_read_lifecycle_database_key", lambda: KEY)
    monkeypatch.setattr(
        "tuntun_core.adapters.keychain.macos.MacOSKeychainSecretProvider.get",
        lambda self, service, account: KEY,
    )
    return IssuedInstall(layout, preflight, kit["candidate"])


def _prepare(issued: IssuedInstall):
    claim = consume_verified_bootstrap_preflight(
        issued.preflight,
        installer_id="installer:phase1-task2",
    )
    record = LifecycleJournal(issued.layout).begin(
        mode="install",
        bundle=issued.candidate,
        version=issued.preflight.verification_seal.candidate_version,
        preflight=issued.preflight,
    )
    intent = ownership_module.prepare_installation_ownership(
        issued.layout,
        issued.preflight,
        claim,
        record.record_id,
    )
    return claim, record, intent


def _dispatch(issued: IssuedInstall):
    return CliRunner().invoke(
        app,
        [
            "storage",
            "sqlcipher-init",
            "--path",
            str(issued.layout.database),
            "--json",
        ],
    )


def test_actual_dispatch_requires_signed_producer(issued_install):
    result = _dispatch(issued_install)
    assert result.exit_code != 0
    assert not issued_install.layout.database.exists()


def test_consumed_producer_actual_dispatch_exact_scope_and_ready(issued_install):
    claim, record, intent = _prepare(issued_install)
    result = _dispatch(issued_install)
    assert result.exit_code == 0, result.output
    assert ownership_module.require_installed_ownership_ready(issued_install.layout, KEY) == intent
    assert (
        ownership_module.prepare_installation_ownership(
            issued_install.layout,
            issued_install.preflight,
            claim,
            record.record_id,
        )
        == intent
    )
    engine = create_sqlcipher_engine(issued_install.layout.database, KEY)
    try:
        with engine.connect() as connection:
            rows = connection.execute(
                text("SELECT state,scope_json,scope_sha256 FROM installation_ownership")
            ).all()
        assert rows == [("eligible", intent.canonical().decode(), intent.digest())]
    finally:
        engine.dispose()
    assert _dispatch(issued_install).exit_code == 0


@pytest.mark.parametrize(
    "field",
    (
        "schema_version",
        "installer_id",
        "one_use_nonce",
        "target_id",
        "approval_commitment_sha256",
        "candidate_version",
        "release_tag",
        "candidate_commit",
        "candidate_tree",
        "candidate_manifest_sha256",
        "source_policy_sha256",
        "preflight_runtime_manifest_sha256",
        "preflight_runtime_tar_sha256",
        "report_sha256",
        "expires_at",
    ),
)
def test_constructible_claim_cannot_rebind_consumed_seal(issued_install, field):
    claim = consume_verified_bootstrap_preflight(
        issued_install.preflight,
        installer_id="installer:phase1-task2",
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


class ConnectedOps(FakeOps):
    def __init__(self, issued: IssuedInstall) -> None:
        super().__init__()
        self.production = lifecycle_module.ProductionLifecycleOps(issued.layout)

    def verify_candidate_bundle(self, bundle, version, release):
        super().verify_candidate_bundle(bundle, version, release)
        self.production._candidate_release = release

    def prepare_installation_ownership(self, preflight, claim, record_id):
        self.events.append("ownership:prepare")
        self.production.prepare_installation_ownership(preflight, claim, record_id)

    def initialize_sqlcipher(self):
        self.events.append("sqlcipher:init")
        self.production.initialize_sqlcipher()


def _connect_installer(issued: IssuedInstall, monkeypatch: pytest.MonkeyPatch):
    def synthetic_child(command, **kwargs):
        assert tuple(command[-5:]) == (
            "storage",
            "sqlcipher-init",
            "--path",
            str(issued.layout.database),
            "--json",
        )
        result = _dispatch(issued)
        return lifecycle_module.subprocess.CompletedProcess(
            command,
            result.exit_code,
            result.output,
            "",
        )

    monkeypatch.setattr(lifecycle_module.subprocess, "run", synthetic_child)
    monkeypatch.setattr(
        lifecycle_module,
        "_publish_task1_installed_authority_material",
        lambda *args: None,
    )
    ops = ConnectedOps(issued)
    return Installer(issued.layout, ops), ops


def test_installer_calls_real_preparation_before_actual_dispatch(issued_install, monkeypatch):
    installer, ops = _connect_installer(issued_install, monkeypatch)
    installer.install_verified(
        issued_install.candidate,
        issued_install.preflight.verification_seal.candidate_version,
        issued_install.preflight,
    )
    assert ops.events.index("ownership:prepare") < ops.events.index("sqlcipher:init")
    intent = ops.production._ownership_intent
    assert intent is not None
    assert ownership_module.require_installed_ownership_ready(issued_install.layout, KEY) == intent
    intent_path = issued_install.layout.data / "ownership-continuity/intent.json"
    intent_bytes = intent_path.read_bytes()
    installer.uninstall_preserving_state()
    assert intent_path.read_bytes() == intent_bytes


@pytest.mark.parametrize("kind", ("database", "empty", "journal", "claim", "fence"))
def test_prior_local_state_cannot_mint_positive_genesis(issued_install, kind):
    issued = issued_install
    claim = consume_verified_bootstrap_preflight(
        issued.preflight,
        installer_id="installer:phase1-task2",
    )
    journal = LifecycleJournal(issued.layout)
    record = journal.begin(
        mode="install",
        bundle=issued.candidate,
        version=issued.preflight.verification_seal.candidate_version,
        preflight=issued.preflight,
    )
    if kind == "database":
        upgrade_encrypted(issued.layout.database, KEY, backup=None)
    elif kind == "empty":
        issued.layout.database.touch(mode=0o600)
    elif kind == "journal":
        (issued.layout.journal / "unknown.json").write_bytes(b"{}")
    elif kind == "claim":
        (issued.layout.bootstrap_claims / "unknown.json").write_bytes(b"{}")
    else:
        fence_installation(issued.layout.database, "restore", uuid4())
    with pytest.raises(PermissionError):
        ownership_module.prepare_installation_ownership(
            issued.layout,
            issued.preflight,
            claim,
            record.record_id,
        )
    assert not (issued.layout.data / "ownership-continuity/intent.json").exists()


def test_legacy_test_preflight_never_qualifies_production_preparation(issued_install):
    from tests.integration.deploy.test_core_macos_lifecycle import _verified_preflight

    legacy = _verified_preflight(issued_install.candidate)
    ops = lifecycle_module.ProductionLifecycleOps(issued_install.layout)
    with pytest.raises(lifecycle_module.InstallationError, match="ownership_verified_install"):
        ops.prepare_installation_ownership(legacy, None, uuid4())
    assert ops._ownership_intent is None


def test_registered_init_rejects_another_path(issued_install):
    _prepare(issued_install)
    other = issued_install.layout.data / "other.db"
    result = CliRunner().invoke(
        app,
        [
            "storage",
            "sqlcipher-init",
            "--path",
            str(other),
            "--json",
        ],
    )
    assert result.exit_code != 0
    assert not other.exists()
    assert not issued_install.layout.database.exists()


@pytest.mark.parametrize("filename", ("intent.json", "ready.json"))
def test_signed_records_cannot_be_replaced_with_unsigned_json(issued_install, filename):
    _prepare(issued_install)
    assert _dispatch(issued_install).exit_code == 0
    path = issued_install.layout.data / "ownership-continuity" / filename
    path.write_bytes(b"{}")
    with pytest.raises((PermissionError, ValueError, TypeError, OSError)):
        ownership_module.require_installed_ownership_ready(issued_install.layout, KEY)
    assert _dispatch(issued_install).exit_code != 0


def test_prepare_retry_cannot_replace_original_record(issued_install):
    claim, record, intent = _prepare(issued_install)
    intent_path = issued_install.layout.data / "ownership-continuity/intent.json"
    before = intent_path.read_bytes()
    with pytest.raises(PermissionError, match="ownership_original_operation_required"):
        ownership_module.prepare_installation_ownership(
            issued_install.layout,
            issued_install.preflight,
            claim,
            uuid4(),
        )
    assert intent_path.read_bytes() == before
    assert (
        ownership_module.prepare_installation_ownership(
            issued_install.layout,
            issued_install.preflight,
            claim,
            record.record_id,
        )
        == intent
    )


def test_genesis_callback_is_the_fresh_migration_writer(issued_install):
    _, _, intent = _prepare(issued_install)
    seen = []
    primary = RuntimeError("synthetic callback primary")

    def seed_then_fail(connection):
        seen.append(connection)
        assert connection.in_transaction()
        ownership_module.seed_genesis_in_tx(connection, intent)
        row = connection.exec_driver_sql(
            "SELECT state, scope_sha256 FROM installation_ownership"
        ).one()
        assert tuple(row) == ("eligible", intent.digest())
        raise primary

    with pytest.raises(RuntimeError) as caught:
        upgrade_encrypted(
            issued_install.layout.database,
            KEY,
            backup=None,
            fresh_initializer=seed_then_fail,
        )
    assert caught.value is primary
    assert len(seen) == 1
    assert not (issued_install.layout.data / "ownership-continuity/ready.json").exists()
    assert (issued_install.layout.data / "ownership-continuity/intent.json").exists()


def test_installer_failure_after_ready_fences_before_database_removal(issued_install, monkeypatch):
    installer, ops = _connect_installer(issued_install, monkeypatch)
    primary = RuntimeError("synthetic later install failure")
    original_unlink = lifecycle_module._unlink_if_exists
    observed = []

    def fail_later():
        assert ownership_module.require_installed_ownership_ready(issued_install.layout, KEY)
        raise primary

    def guarded_unlink(path):
        if path == issued_install.layout.database:
            observed.append(require_installation_fenced(path))
        return original_unlink(path)

    monkeypatch.setattr(ops, "initialize_audit_genesis", fail_later, raising=False)
    monkeypatch.setattr(lifecycle_module, "_unlink_if_exists", guarded_unlink)
    with pytest.raises(RuntimeError) as caught:
        installer.install_verified(
            issued_install.candidate,
            issued_install.preflight.verification_seal.candidate_version,
            issued_install.preflight,
        )
    assert caught.value is primary
    assert len(observed) == 1
    assert observed[0].reason == "failed_install"
    assert not issued_install.layout.database.exists()
    assert (issued_install.layout.data / "ownership-continuity/intent.json").exists()
    assert (issued_install.layout.data / "ownership-continuity/ready.json").exists()
    assert _dispatch(issued_install).exit_code != 0


def test_installer_fence_failure_preserves_database_and_original_error(issued_install, monkeypatch):
    installer, ops = _connect_installer(issued_install, monkeypatch)
    primary = RuntimeError("synthetic later install failure")
    cause = ValueError("synthetic underlying failure")
    primary.__cause__ = cause

    def fail_later():
        raise primary

    def fail_fence(*args):
        raise OSError("synthetic private fence failure")

    monkeypatch.setattr(ops, "initialize_audit_genesis", fail_later, raising=False)
    monkeypatch.setattr(lifecycle_module, "fence_installation", fail_fence)
    with pytest.raises(RuntimeError) as caught:
        installer.install_verified(
            issued_install.candidate,
            issued_install.preflight.verification_seal.candidate_version,
            issued_install.preflight,
        )
    assert caught.value is primary
    assert caught.value.__cause__ is cause
    assert issued_install.layout.database.exists()
    assert "service:stop" in ops.events
    assert not issued_install.layout.release_path(
        issued_install.preflight.verification_seal.candidate_version
    ).exists()
    assert "keychain:rollback" not in ops.events
    assert "roots:rollback" not in ops.events
    record = installer.journal.latest()
    assert record is not None
    assert record.state == "needs_owner_recovery"
    assert lifecycle_module._recovery_failed(record)


def test_install_resume_revalidates_even_when_database_removal_already_complete(
    issued_install,
    monkeypatch,
):
    _, record, _ = _prepare(issued_install)
    journal = LifecycleJournal(issued_install.layout)
    journal.mark_recovery(record, "database:remove", ok=True, error=None)
    calls = []

    def fail_fence(*args):
        raise OSError("synthetic fence unavailable")

    monkeypatch.setattr(lifecycle_module, "fence_installation", fail_fence)
    lifecycle_module._attempt_recovery_steps(
        journal,
        record,
        (
            ("database:remove", lambda: calls.append("remove")),
            ("service:stop", lambda: calls.append("stop")),
        ),
    )
    assert calls == ["stop"]
    assert lifecycle_module._recovery_failed(record)
    assert any(
        item["name"] == "database:remove" and item.get("ok") is False for item in record.recovery
    )


def test_real_install_recovery_resume_preserves_fence_and_skips_removed_database(
    issued_install,
    monkeypatch,
):
    _, record, _ = _prepare(issued_install)
    journal = LifecycleJournal(issued_install.layout)
    journal.mark_recovery(record, "database:remove", ok=True, error=None)
    seen = []
    real_unlink = lifecycle_module._unlink_if_exists

    def observe(path):
        assert path != issued_install.layout.database
        seen.append(path)
        return real_unlink(path)

    monkeypatch.setattr(lifecycle_module, "_unlink_if_exists", observe)
    ops = FakeOps()
    lifecycle_module.RecoveryCoordinator(issued_install.layout, ops).resume(record.record_id)
    assert journal.load(record.record_id).state == "recovered"
    first = require_installation_fenced(issued_install.layout.database)
    lifecycle_module.RecoveryCoordinator(issued_install.layout, ops).resume(record.record_id)
    assert require_installation_fenced(issued_install.layout.database) == first
    assert first.reason == "failed_install"


def test_positive_lease_retains_exact_tuple_when_merge_raises(issued_install, monkeypatch):
    lease = ownership_module._PositiveLease(issued_install.layout.database)
    original = (object(), object())
    primary = KeyboardInterrupt()
    cause = ValueError("synthetic cause")
    primary.__cause__ = cause
    with pytest.raises(KeyboardInterrupt) as caught:
        try:
            with lease:

                def fail_merge(self, originals):
                    assert originals is original
                    raise primary

                monkeypatch.setattr(ownership_module._PositiveLease, "_merge_originals", fail_merge)
                lease.retain_unreleased(original)
        finally:
            assert lease._pending_originals is original
            assert lease.quarantined
            lease._context.__exit__(None, None, None)
    assert caught.value is primary
    assert caught.value.__cause__ is cause
    assert lease.quarantined
    assert lease in ownership_module._POSITIVE_QUARANTINE


def test_migration_callback_failure_retains_original_and_installation_lock(
    issued_install,
    monkeypatch,
):
    _prepare(issued_install)
    primary = RuntimeError("synthetic migration body failure")
    cause = ValueError("synthetic original cause")
    primary.__cause__ = cause
    original_seed = ownership_module.seed_genesis_in_tx
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    before = len(ownership_module._POSITIVE_QUARANTINE)
    state = {"native": None, "originals": None}

    def seed_then_fail(connection, intent):
        with (
            pytest.raises(PermissionError, match="ownership_busy"),
            OwnershipStore(issued_install.layout.database).locked(),
        ):
            raise AssertionError("SQL writer preceded installation admission")
        original_seed(connection, intent)
        raise primary

    def fail_close(self):
        state["native"] = self
        raise OSError("private synthetic native cleanup")

    def fail_merge(self, originals):
        state["originals"] = originals
        raise MemoryError("private synthetic retention allocation")

    monkeypatch.setattr(ownership_module, "seed_genesis_in_tx", seed_then_fail)
    monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", fail_close)
    monkeypatch.setattr(ownership_module._PositiveLease, "_merge_originals", fail_merge)
    try:
        with pytest.raises(RuntimeError) as caught:
            ownership_module.initialize_installed_ownership(issued_install.layout, KEY)
        assert caught.value is primary
        assert caught.value.__cause__ is cause
        retained = ownership_module._POSITIVE_QUARANTINE[before:]
        assert len(retained) == 1
        lease = retained[0]
        assert lease._pending_originals is state["originals"]
        terminal = lease._pending_originals[0]
        assert terminal.native is state["native"]
        assert not terminal.complete
        assert lease.quarantined
        assert issued_install.layout.database.exists()
        assert not (issued_install.layout.data / "ownership-continuity/ready.json").exists()
        assert "private synthetic" not in " ".join(getattr(primary, "__notes__", ()))
        with pytest.raises(PermissionError, match="ownership_busy"):
            fence_installation(issued_install.layout.database, "failed_install", uuid4())
    finally:
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close)
        for lease in ownership_module._POSITIVE_QUARANTINE[before:]:
            originals = lease._pending_originals or lease._retained
            if originals:
                terminal = originals[0]
                terminal.close_once()
                assert terminal.complete
                engine = originals[1]
                if engine is not None:
                    engine.dispose()
            lease._context.__exit__(None, None, None)
            assert lease.quarantined
        if not ownership_module._POSITIVE_QUARANTINE[before:] and state["native"] is not None:
            state["native"].close()


def test_readback_retains_exact_native_with_base_primary_and_opaque_notes(
    issued_install,
    monkeypatch,
):
    _prepare(issued_install)
    assert _dispatch(issued_install).exit_code == 0
    primary = KeyboardInterrupt()
    cause = ValueError("synthetic original cause")
    primary.__cause__ = cause
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    before = len(ownership_module._POSITIVE_QUARANTINE)
    state = {"native": None}

    def fail_close(self):
        state["native"] = self
        raise OSError("private synthetic native close detail")

    def fail_body(*args):
        raise primary

    monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", fail_close)
    monkeypatch.setattr(ownership_module, "require_exact_genesis_in_tx", fail_body)
    try:
        with pytest.raises(KeyboardInterrupt) as caught:
            ownership_module.require_installed_ownership_ready(issued_install.layout, KEY)
        assert caught.value is primary
        assert caught.value.__cause__ is cause
        retained = ownership_module._POSITIVE_QUARANTINE[before:]
        assert len(retained) == 1
        lease = retained[0]
        assert lease._pending_native.native is state["native"]
        assert not lease._pending_native.complete
        assert lease.quarantined
        assert "private synthetic" not in " ".join(getattr(primary, "__notes__", ()))
        with (
            pytest.raises(PermissionError, match="ownership_busy"),
            OwnershipStore(issued_install.layout.database).locked(),
        ):
            raise AssertionError("retained installation lease released")
    finally:
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close)
        # Recover state independently of preceding assertions, on the owning thread.
        for lease in ownership_module._POSITIVE_QUARANTINE[before:]:
            terminal = lease._pending_native
            if terminal is not None:
                terminal.close_once()
                assert terminal.complete
            if lease._pending_engine is not None:
                lease._pending_engine.dispose()
            lease._context.__exit__(None, None, None)
            assert lease.quarantined
        if not ownership_module._POSITIVE_QUARANTINE[before:] and state["native"] is not None:
            state["native"].close()


@pytest.mark.parametrize("merge_fails", [False, True])
def test_readback_retains_uncaptured_prebind_error_before_parent_recovery(
    issued_install, monkeypatch, merge_fails
):
    _, record, _ = _prepare(issued_install)
    assert _dispatch(issued_install).exit_code == 0
    layout = issued_install.layout
    real_bind = QualifiedSQLCipherConnection._bind_path_guard
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    before = len(ownership_module._POSITIVE_QUARANTINE)
    natives = []
    guards = []
    attempts = []
    primary = RuntimeError("private synthetic prebind failure")
    cleanup = RuntimeError("private synthetic prebind close failure")
    removed = []
    real_unlink = lifecycle_module._unlink_if_exists

    def bind(native, guard):
        natives.append(native)
        guards.append(guard)
        raise primary

    def close(native):
        attempts.append(native)
        raise cleanup

    def fail_merge(self, originals):
        raise MemoryError("private synthetic retention allocation")

    def observe_unlink(path):
        if path == layout.database:
            removed.append(path)
        real_unlink(path)

    monkeypatch.setattr(QualifiedSQLCipherConnection, "_bind_path_guard", bind)
    monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", close)
    monkeypatch.setattr(lifecycle_module, "_unlink_if_exists", observe_unlink)
    if merge_fails:
        monkeypatch.setattr(ownership_module._PositiveLease, "_merge_originals", fail_merge)
    try:
        with pytest.raises(connection_module.SQLCipherCleanupError) as caught:
            ownership_module.require_installed_ownership_ready(layout, KEY)
        error = caught.value
        assert error.initialization_error is primary
        assert error.close_error is cleanup and error.__cause__ is cleanup
        assert error.connection is natives[0] and error.guard is guards[0]
        assert natives[0]._path_guard is None
        assert attempts == [natives[0]], "uncaptured native has no outer cleanup authority"
        retained = ownership_module._POSITIVE_QUARANTINE[before:]
        assert len(retained) == 1, "uncaptured prebind resources must retain installation admission"
        lease = retained[0]
        assert lease._pending_initialization is error
        assert lease.quarantined and lease._pending_uow is not None
        assert lease._pending_native is lease._pending_uow._native_terminal
        assert lease._pending_native.native is None
        assert lease._pending_engine is not None
        originals = lease._pending_originals if merge_fails else lease._retained
        assert originals is not None
        for expected in (error, natives[0], guards[0], lease._pending_uow, lease._pending_engine):
            assert any(item is expected for item in originals)
        assert "private synthetic" not in " ".join(getattr(error, "__notes__", ()))
        assert not guards[0].reservation.released and not guards[0]._closed
        with pytest.raises(PermissionError, match="ownership_busy"):
            fence_installation(layout.database, "failed_install", uuid4())
        # Parent recovery must retain the database when its own ready readback
        # has unresolved resources, even though the initializer already ended.
        with pytest.raises(lifecycle_module.InstallationError, match="needs owner recovery"):
            lifecycle_module.RecoveryCoordinator(layout, FakeOps()).resume(record.record_id)
        saved = LifecycleJournal(layout).load(record.record_id)
        assert lifecycle_module._recovery_failed(saved)
        assert removed == [] and layout.database.exists()
        assert not (layout.data / "ownership-continuity/closed.json").exists()
        assert attempts == [natives[0]]
    finally:
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_bind_path_guard", real_bind)
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close)
        # Only this creation seam knows the original's owner; production cannot
        # infer that owner from the cleanup exception or promote it to captured.
        for native in natives:
            native.close()
        for guard in guards:
            with connection_module._hold_open_lock():
                guard.rollback_connect_failure_locked()
        for lease in ownership_module._POSITIVE_QUARANTINE[before:]:
            if lease._pending_engine is not None:
                lease._pending_engine.dispose()
            lease._context.__exit__(None, None, None)
            assert lease.quarantined
    assert connection_module._registry_snapshot(layout.database) is None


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


def test_parent_preserves_interruption_even_after_exact_reaped_ack(issued_install, monkeypatch):
    _, _, intent = _prepare(issued_install)
    ops = lifecycle_module.ProductionLifecycleOps(issued_install.layout)
    ops._ownership_intent = intent
    failure = KeyboardInterrupt()

    def reaped_then_interrupted(*argv, initialization, terminal_observer):
        original, database, invocation = initialization
        terminal_observer(
            lifecycle_module._acknowledge_initialization_terminal(
                argv,
                original,
                database,
                invocation,
            )
        )
        raise failure

    def forbidden(*args, **kwargs):
        raise AssertionError("interruption was swallowed by positive reconciliation")

    monkeypatch.setattr(ops, "_run_candidate_tuntunctl", reaped_then_interrupted)
    monkeypatch.setattr(ownership_module, "reconcile_original_installation", forbidden)
    with pytest.raises(KeyboardInterrupt) as caught:
        ops.initialize_sqlcipher()
    assert caught.value is failure


def test_terminal_scope_mismatch_consumes_exact_receipt(issued_install):
    _, _, intent = _prepare(issued_install)
    invocation = uuid4()
    argv = ("storage", "sqlcipher-init", "--path", str(issued_install.layout.database), "--json")
    terminal = lifecycle_module._acknowledge_initialization_terminal(
        argv,
        intent,
        issued_install.layout.database,
        invocation,
    )
    with pytest.raises(PermissionError, match="ownership_original_terminal_mismatch"):
        lifecycle_module._consume_initialization_terminal(
            terminal,
            intent,
            issued_install.layout.database,
            uuid4(),
        )
    with pytest.raises(PermissionError, match="ownership_original_terminal_required"):
        lifecycle_module._consume_initialization_terminal(
            terminal,
            intent,
            issued_install.layout.database,
            invocation,
        )


def test_unissued_terminal_never_allows_reconciliation(issued_install):
    _, _, intent = _prepare(issued_install)
    with pytest.raises(PermissionError, match="ownership_original_terminal_required"):
        ownership_module.reconcile_original_installation(
            issued_install.layout,
            KEY,
            intent,
            terminal=object(),
            invocation_id=uuid4(),
        )
    assert not issued_install.layout.database.exists()


def test_install_resume_recovers_after_transient_fence_failure_without_repeating_remove(
    issued_install,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, record, _ = _prepare(issued_install)
    layout = issued_install.layout
    journal = LifecycleJournal(layout)
    journal.finish(record, "started", primary_error="original install failed")
    layout.database.write_bytes(b"temporary failed-install database")
    layout.database.chmod(0o600)
    real_unlink = lifecycle_module._unlink_if_exists
    removed: list[Path] = []

    def observe_unlink(path: Path) -> None:
        if path == layout.database:
            require_installation_fenced(layout.database)
            removed.append(path)
        real_unlink(path)

    monkeypatch.setattr(lifecycle_module, "_unlink_if_exists", observe_unlink)
    coordinator = lifecycle_module.RecoveryCoordinator(layout, FakeOps())
    coordinator.resume(record.record_id)
    first = journal.load(record.record_id)
    assert first.state == "recovered"
    assert not layout.database.exists()
    assert removed == [layout.database]
    fence = require_installation_fenced(layout.database)
    fence_path = layout.data / "ownership-continuity/closed.json"
    original_fence_bytes = fence_path.read_bytes()

    def unavailable_fence(*args: object) -> None:
        raise OSError("synthetic fence acknowledgement unavailable")

    with monkeypatch.context() as unavailable:
        unavailable.setattr(lifecycle_module, "fence_installation", unavailable_fence)
        with pytest.raises(
            lifecycle_module.InstallationError,
            match="lifecycle recovery needs owner recovery",
        ):
            coordinator.resume(record.record_id)
    second = journal.load(record.record_id)
    assert second.state == "needs_owner_recovery"
    assert lifecycle_module._recovery_failed(second)
    assert removed == [layout.database]
    database_results = [
        item["ok"]
        for item in second.recovery
        if item.get("name") == "database:remove" and item.get("state", "attempted") != "planned"
    ]
    assert database_results == [True, False]
    coordinator.resume(record.record_id)
    third = journal.load(record.record_id)
    assert third.state == "recovered"
    assert third.primary_error == "original install failed"
    assert not lifecycle_module._recovery_failed(third)
    assert removed == [layout.database]
    assert not layout.database.exists()
    assert require_installation_fenced(layout.database) == fence
    assert fence_path.read_bytes() == original_fence_bytes
    database_results = [
        item["ok"]
        for item in third.recovery
        if item.get("name") == "database:remove" and item.get("state", "attempted") != "planned"
    ]
    assert database_results == [True, False, True]
    coordinator.resume(record.record_id)
    assert journal.load(record.record_id).state == "recovered"
    assert removed == [layout.database]
    assert fence_path.read_bytes() == original_fence_bytes
