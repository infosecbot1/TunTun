from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest
from tuntun_core.adapters.sqlcipher import restore_ownership
from tuntun_core.adapters.sqlcipher.migrations import upgrade_encrypted
from tuntun_core.cli.commands import storage_probe as storage_commands
from tuntun_core.cli.main import app
from tuntun_core.deploy.lifecycle import ReleaseLayout
from typer.testing import CliRunner

KEY = bytes(range(32))
FREE_BYTES = 1_073_741_824
ROOT = Path(__file__).resolve().parents[3]


def test_installed_tuntunctl_storage_help_works_without_evals_or_bootstrap_container(
    tmp_path: Path,
) -> None:
    (tmp_path / "sitecustomize.py").write_text(
        textwrap.dedent(
            """
            import importlib.abc
            import sys

            class BlockRepoOnly(importlib.abc.MetaPathFinder):
                def find_spec(self, fullname, path=None, target=None):
                    if fullname == "evals" or fullname.startswith("evals."):
                        raise ModuleNotFoundError("blocked repo-local evals")
                    if fullname == "tuntun_core.bootstrap.container":
                        raise ModuleNotFoundError("blocked bootstrap container")
                    return None

            sys.meta_path.insert(0, BlockRepoOnly())
            """
        ),
        encoding="utf-8",
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        (
            str(tmp_path),
            str(ROOT / "apps/core/src"),
            str(ROOT / "packages/contracts/src"),
        )
    )
    env["PYTHONNOUSERSITE"] = "1"
    env.pop("PYTHONHOME", None)
    entrypoint = Path(sys.executable).with_name("tuntunctl")

    completed = subprocess.run(
        [str(entrypoint), "storage", "--help"],
        check=False,
        capture_output=True,
        cwd=tmp_path,
        env=env,
        text=True,
        timeout=30,
    )

    assert completed.returncode == 0, completed.stderr
    assert "clean-preflight" in completed.stdout
    assert "installed-preflight" in completed.stdout
    assert "verify-migration-graph" in completed.stdout


def _storage_layout(monkeypatch: pytest.MonkeyPatch, home: Path) -> ReleaseLayout:
    layout = ReleaseLayout.for_home(home)
    layout.ensure_owner_only_roots()
    monkeypatch.setattr(storage_commands, "layout", lambda: layout)
    monkeypatch.setattr(
        storage_commands.shutil,
        "disk_usage",
        lambda path: SimpleNamespace(free=FREE_BYTES),
    )
    return layout


def test_storage_clean_preflight_cli_reports_owner_roots_and_free_space(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _storage_layout(monkeypatch, tmp_path)

    result = CliRunner().invoke(app, ["storage", "clean-preflight", "--json"])

    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == {
        "free_bytes": FREE_BYTES,
        "owner_roots": True,
    }


def test_storage_installed_preflight_cli_reports_roots_database_and_free_space(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = _storage_layout(monkeypatch, tmp_path)
    upgrade_encrypted(layout.database, KEY, backup=None)
    monkeypatch.setattr(storage_commands, "_read_lifecycle_database_key_for_preflight", lambda: KEY)

    result = CliRunner().invoke(app, ["storage", "installed-preflight", "--json"])

    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == {
        "database_access": True,
        "free_bytes": FREE_BYTES,
        "owner_roots": True,
    }


@pytest.fixture
def file_only_restore_scope(monkeypatch: pytest.MonkeyPatch) -> None:
    def publish_only(
        *,
        database: Path,
        key: bytes,
        operation_id: UUID,
        publish: Callable[[], None],
    ) -> None:
        assert database.is_absolute()
        assert key == KEY
        assert type(operation_id) is UUID and operation_id.int != 0
        publish()

    monkeypatch.setattr(restore_ownership, "restore_with_sql_closure", publish_only)


def _patch_storage_restore_key_and_verifier(
    monkeypatch: pytest.MonkeyPatch,
    *,
    accepted_bytes: bytes,
) -> None:
    monkeypatch.setattr(storage_commands, "_read_lifecycle_database_key", lambda: KEY)

    def verify_sqlcipher_file(path: Path, key: bytes) -> None:
        assert key == KEY
        if Path(path).read_bytes() != accepted_bytes:
            raise RuntimeError("unexpected restored database bytes")

    monkeypatch.setattr(storage_commands, "_verify_sqlcipher_file", verify_sqlcipher_file)


def test_storage_restore_ignores_precreated_predictable_symlink_without_clobbering_external_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    file_only_restore_scope: None,
) -> None:
    layout = _storage_layout(monkeypatch, tmp_path)
    restored = b"restored database bytes\n"
    prior = b"prior database bytes\n"
    external_original = b"external sentinel must survive\n"
    backup = tmp_path / "verified-backup.db"
    backup.write_bytes(restored)
    backup.chmod(0o600)
    layout.database.write_bytes(prior)
    layout.database.chmod(0o600)
    external = tmp_path / "external-file"
    external.write_bytes(external_original)
    external.chmod(0o600)
    predictable = layout.database.with_name(f".{layout.database.name}.restore.tmp")
    predictable.symlink_to(external)
    _patch_storage_restore_key_and_verifier(monkeypatch, accepted_bytes=restored)

    result = CliRunner().invoke(app, ["storage", "restore", "--backup", str(backup), "--json"])

    assert result.exit_code == 0, result.output
    assert layout.database.read_bytes() == restored
    assert not layout.database.is_symlink()
    assert external.read_bytes() == external_original
    assert predictable.is_symlink()


def test_storage_restore_rejects_backup_symlink_and_preserves_prior_database(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    file_only_restore_scope: None,
) -> None:
    layout = _storage_layout(monkeypatch, tmp_path)
    restored = b"restored database bytes\n"
    prior = b"prior database bytes\n"
    external = tmp_path / "external-backup.db"
    external.write_bytes(restored)
    external.chmod(0o600)
    backup = tmp_path / "backup-link.db"
    backup.symlink_to(external)
    layout.database.write_bytes(prior)
    layout.database.chmod(0o600)
    _patch_storage_restore_key_and_verifier(monkeypatch, accepted_bytes=restored)

    result = CliRunner().invoke(app, ["storage", "restore", "--backup", str(backup), "--json"])

    assert result.exit_code == 70, result.output
    assert layout.database.read_bytes() == prior
    assert external.read_bytes() == restored
    assert list(layout.database.parent.glob(f".{layout.database.name}.*.restore.tmp")) == []


def test_storage_restore_rejects_backup_hardlink_and_preserves_prior_database(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    file_only_restore_scope: None,
) -> None:
    layout = _storage_layout(monkeypatch, tmp_path)
    restored = b"restored database bytes\n"
    prior = b"prior database bytes\n"
    backup = tmp_path / "backup.db"
    backup.write_bytes(restored)
    backup.chmod(0o600)
    os.link(backup, tmp_path / "backup-hardlink.db")
    layout.database.write_bytes(prior)
    layout.database.chmod(0o600)
    _patch_storage_restore_key_and_verifier(monkeypatch, accepted_bytes=restored)

    result = CliRunner().invoke(app, ["storage", "restore", "--backup", str(backup), "--json"])

    assert result.exit_code == 70, result.output
    assert layout.database.read_bytes() == prior
    assert list(layout.database.parent.glob(f".{layout.database.name}.*.restore.tmp")) == []


def test_storage_restore_rejects_backup_path_swap_after_secure_open_and_cleans_staging(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    file_only_restore_scope: None,
) -> None:
    layout = _storage_layout(monkeypatch, tmp_path)
    original = b"original verified database bytes\n"
    replacement_bytes = b"replacement database bytes\n"
    prior = b"prior database bytes\n"
    backup = tmp_path / "backup.db"
    replacement = tmp_path / "replacement.db"
    backup.write_bytes(original)
    backup.chmod(0o600)
    replacement.write_bytes(replacement_bytes)
    replacement.chmod(0o600)
    layout.database.write_bytes(prior)
    layout.database.chmod(0o600)
    monkeypatch.setattr(storage_commands, "_read_lifecycle_database_key", lambda: KEY)
    swapped = False

    def verify_sqlcipher_file(path: Path, key: bytes) -> None:
        nonlocal swapped
        assert key == KEY
        current = Path(path)
        if current == backup and not swapped:
            assert current.read_bytes() == original
            replacement.replace(backup)
            swapped = True
            return
        if current.read_bytes() != original:
            raise RuntimeError("staged bytes were not copied from the held backup descriptor")

    monkeypatch.setattr(storage_commands, "_verify_sqlcipher_file", verify_sqlcipher_file)

    result = CliRunner().invoke(app, ["storage", "restore", "--backup", str(backup), "--json"])

    assert result.exit_code == 70, result.output
    assert swapped
    assert layout.database.read_bytes() == prior
    assert backup.read_bytes() == replacement_bytes
    assert list(layout.database.parent.glob(f".{layout.database.name}.*.restore.tmp")) == []


def test_storage_restore_rejects_existing_database_symlink_without_touching_external_target(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    file_only_restore_scope: None,
) -> None:
    layout = _storage_layout(monkeypatch, tmp_path)
    restored = b"restored database bytes\n"
    external_original = b"external database sentinel\n"
    backup = tmp_path / "verified-backup.db"
    backup.write_bytes(restored)
    backup.chmod(0o600)
    external = tmp_path / "external-database.db"
    external.write_bytes(external_original)
    external.chmod(0o600)
    layout.database.unlink(missing_ok=True)
    layout.database.symlink_to(external)
    _patch_storage_restore_key_and_verifier(monkeypatch, accepted_bytes=restored)

    result = CliRunner().invoke(app, ["storage", "restore", "--backup", str(backup), "--json"])

    assert result.exit_code == 70, result.output
    assert layout.database.is_symlink()
    assert external.read_bytes() == external_original
    assert list(layout.database.parent.glob(f".{layout.database.name}.*.restore.tmp")) == []


def test_storage_restore_rejects_existing_database_nonregular_without_publish(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    file_only_restore_scope: None,
) -> None:
    layout = _storage_layout(monkeypatch, tmp_path)
    restored = b"restored database bytes\n"
    backup = tmp_path / "verified-backup.db"
    backup.write_bytes(restored)
    backup.chmod(0o600)
    layout.database.unlink(missing_ok=True)
    layout.database.mkdir()
    _patch_storage_restore_key_and_verifier(monkeypatch, accepted_bytes=restored)

    result = CliRunner().invoke(app, ["storage", "restore", "--backup", str(backup), "--json"])

    assert result.exit_code == 70, result.output
    assert layout.database.is_dir()
    assert list(layout.database.parent.glob(f".{layout.database.name}.*.restore.tmp")) == []


def test_storage_restore_rejects_existing_database_hardlink_before_publish(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    file_only_restore_scope: None,
) -> None:
    layout = _storage_layout(monkeypatch, tmp_path)
    restored = b"restored database bytes\n"
    prior = b"prior database bytes\n"
    backup = tmp_path / "verified-backup.db"
    backup.write_bytes(restored)
    backup.chmod(0o600)
    layout.database.write_bytes(prior)
    layout.database.chmod(0o600)
    peer = tmp_path / "database-peer.db"
    os.link(layout.database, peer)
    _patch_storage_restore_key_and_verifier(monkeypatch, accepted_bytes=restored)

    result = CliRunner().invoke(app, ["storage", "restore", "--backup", str(backup), "--json"])

    assert result.exit_code == 70, result.output
    assert layout.database.read_bytes() == prior
    assert peer.read_bytes() == prior
    assert list(layout.database.parent.glob(f".{layout.database.name}.*.restore.tmp")) == []


def test_storage_restore_fsyncs_staged_regular_file_before_rename_and_parent_after_rename(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    file_only_restore_scope: None,
) -> None:
    layout = _storage_layout(monkeypatch, tmp_path)
    restored = b"restored database bytes\n"
    backup = tmp_path / "verified-backup.db"
    backup.write_bytes(restored)
    backup.chmod(0o600)
    _patch_storage_restore_key_and_verifier(monkeypatch, accepted_bytes=restored)
    events: list[str] = []
    fd_labels: dict[int, str] = {}
    parent_fd_holder: dict[str, int] = {}
    real_open = storage_commands.os.open
    real_fsync = storage_commands.os.fsync
    real_replace = storage_commands.os.replace

    def record_open(
        path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
        flags: int,
        mode: int = 0o777,
        *,
        dir_fd: int | None = None,
    ) -> int:
        if dir_fd is None:
            descriptor = real_open(path, flags, mode)
        else:
            descriptor = real_open(path, flags, mode, dir_fd=dir_fd)
        name = os.fsdecode(path)
        if flags & os.O_DIRECTORY and Path(name) == layout.database.parent:
            fd_labels[descriptor] = "parent"
            parent_fd_holder["fd"] = descriptor
        elif dir_fd == parent_fd_holder.get("fd") and name.startswith(f".{layout.database.name}."):
            fd_labels[descriptor] = "staging"
        elif dir_fd == parent_fd_holder.get("fd") and name == layout.database.name:
            fd_labels[descriptor] = "published"
        return descriptor

    def record_fsync(descriptor: int) -> None:
        events.append(f"fsync:{fd_labels.get(descriptor, 'unknown')}")
        real_fsync(descriptor)

    def record_replace(
        source: str | os.PathLike[str],
        destination: str | os.PathLike[str],
        *,
        src_dir_fd: int | None = None,
        dst_dir_fd: int | None = None,
    ) -> None:
        events.append("rename")
        if src_dir_fd is None and dst_dir_fd is None:
            real_replace(source, destination)
            return
        real_replace(source, destination, src_dir_fd=src_dir_fd, dst_dir_fd=dst_dir_fd)

    monkeypatch.setattr(storage_commands.os, "open", record_open)
    monkeypatch.setattr(storage_commands.os, "fsync", record_fsync)
    monkeypatch.setattr(storage_commands.os, "replace", record_replace)

    result = CliRunner().invoke(app, ["storage", "restore", "--backup", str(backup), "--json"])

    assert result.exit_code == 0, result.output
    assert "rename" in events
    rename_index = events.index("rename")
    assert events.index("fsync:staging") < rename_index
    assert events.index("fsync:published") > rename_index
    assert (
        max(index for index, event in enumerate(events) if event == "fsync:parent") > rename_index
    )
    assert layout.database.read_bytes() == restored


def test_storage_restore_replace_failure_preserves_prior_database_and_removes_staging(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    file_only_restore_scope: None,
) -> None:
    layout = _storage_layout(monkeypatch, tmp_path)
    restored = b"restored database bytes\n"
    prior = b"prior database bytes\n"
    backup = tmp_path / "verified-backup.db"
    backup.write_bytes(restored)
    backup.chmod(0o600)
    layout.database.write_bytes(prior)
    layout.database.chmod(0o600)
    _patch_storage_restore_key_and_verifier(monkeypatch, accepted_bytes=restored)
    real_replace = storage_commands.os.replace

    def fail_database_publish(
        source: str | os.PathLike[str],
        destination: str | os.PathLike[str],
        *,
        src_dir_fd: int | None = None,
        dst_dir_fd: int | None = None,
    ) -> None:
        if os.fsdecode(destination) == layout.database.name:
            raise OSError("publish failed")
        if src_dir_fd is None and dst_dir_fd is None:
            real_replace(source, destination)
            return
        real_replace(source, destination, src_dir_fd=src_dir_fd, dst_dir_fd=dst_dir_fd)

    monkeypatch.setattr(storage_commands.os, "replace", fail_database_publish)

    result = CliRunner().invoke(app, ["storage", "restore", "--backup", str(backup), "--json"])

    assert result.exit_code == 70, result.output
    assert layout.database.read_bytes() == prior
    assert list(layout.database.parent.glob(f".{layout.database.name}.*.restore.tmp")) == []
    assert list(layout.database.parent.glob(f".{layout.database.name}.*.rollback")) == []


def test_storage_restore_publish_fsync_failure_rolls_back_prior_database(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    file_only_restore_scope: None,
) -> None:
    layout = _storage_layout(monkeypatch, tmp_path)
    restored = b"restored database bytes\n"
    prior = b"prior database bytes\n"
    backup = tmp_path / "verified-backup.db"
    backup.write_bytes(restored)
    backup.chmod(0o600)
    layout.database.write_bytes(prior)
    layout.database.chmod(0o600)
    _patch_storage_restore_key_and_verifier(monkeypatch, accepted_bytes=restored)
    fd_labels: dict[int, str] = {}
    parent_fd_holder: dict[str, int] = {}
    real_open = storage_commands.os.open
    real_fsync = storage_commands.os.fsync
    published_fsync_failed = False

    def record_open(
        path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
        flags: int,
        mode: int = 0o777,
        *,
        dir_fd: int | None = None,
    ) -> int:
        if dir_fd is None:
            descriptor = real_open(path, flags, mode)
        else:
            descriptor = real_open(path, flags, mode, dir_fd=dir_fd)
        name = os.fsdecode(path)
        if flags & os.O_DIRECTORY and Path(name) == layout.database.parent:
            parent_fd_holder["fd"] = descriptor
        elif dir_fd == parent_fd_holder.get("fd") and name == layout.database.name:
            fd_labels[descriptor] = "published"
        return descriptor

    def fail_published_fsync_once(descriptor: int) -> None:
        nonlocal published_fsync_failed
        if fd_labels.get(descriptor) == "published" and not published_fsync_failed:
            published_fsync_failed = True
            raise OSError("published fsync failed")
        real_fsync(descriptor)

    monkeypatch.setattr(storage_commands.os, "open", record_open)
    monkeypatch.setattr(storage_commands.os, "fsync", fail_published_fsync_once)

    result = CliRunner().invoke(app, ["storage", "restore", "--backup", str(backup), "--json"])

    assert result.exit_code == 70, result.output
    assert published_fsync_failed
    assert layout.database.read_bytes() == prior
    assert list(layout.database.parent.glob(f".{layout.database.name}.*.restore.tmp")) == []
    assert list(layout.database.parent.glob(f".{layout.database.name}.*.rollback")) == []


def test_storage_restore_cleans_staging_and_preserves_prior_database_when_verification_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    file_only_restore_scope: None,
) -> None:
    layout = _storage_layout(monkeypatch, tmp_path)
    restored = b"restored database bytes\n"
    prior = b"prior database bytes\n"
    backup = tmp_path / "verified-backup.db"
    backup.write_bytes(restored)
    backup.chmod(0o600)
    layout.database.write_bytes(prior)
    layout.database.chmod(0o600)
    monkeypatch.setattr(storage_commands, "_read_lifecycle_database_key", lambda: KEY)

    def verify_sqlcipher_file(path: Path, key: bytes) -> None:
        assert key == KEY
        if Path(path) != backup:
            raise RuntimeError("staged database verification failed")

    monkeypatch.setattr(storage_commands, "_verify_sqlcipher_file", verify_sqlcipher_file)

    result = CliRunner().invoke(app, ["storage", "restore", "--backup", str(backup), "--json"])

    assert result.exit_code == 70, result.output
    assert layout.database.read_bytes() == prior
    assert list(layout.database.parent.glob(f".{layout.database.name}.*.restore.tmp")) == []
    assert not layout.database.with_name(f".{layout.database.name}.restore.tmp").exists()
