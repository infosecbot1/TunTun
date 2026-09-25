from __future__ import annotations

import ast
import json
import os
import secrets
import shutil
import stat
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated
from uuid import uuid4

import typer
from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
from tuntun_core.adapters.sqlcipher.migrations import encrypted_backup, upgrade_encrypted
from tuntun_core.adapters.sqlcipher.native_terminal import publisher_cleanup_pending
from tuntun_core.adapters.sqlcipher.probe import probe_storage
from tuntun_core.config.secure_paths import absolute_lexical_path
from tuntun_core.deploy.installation_ownership import initialize_installed_ownership
from tuntun_core.deploy.lifecycle import InstallationError, ReleaseLayout
from tuntun_core.services.identity.capability_state import (
    SEARCH_FEATURE_HEAD as _SEARCH_FEATURE_HEAD,
)
from tuntun_core.services.identity.capability_state import (
    SEARCH_VERSION_TABLE as _SEARCH_VERSION_TABLE,
)
from tuntun_core.services.identity.capability_state import (
    capability_schema_inventory,
    capability_schema_names,
    require_capability_schema_and_facade_absent,
)

from ._lifecycle_common import _BACKUP_SERVICE, _DATABASE_SERVICE, emit_json, fail_closed, layout

storage_app = typer.Typer(no_args_is_help=True, help="Inspect encrypted local storage.")
_MISSING_DATABASE_KEY_MESSAGE = "storage probe: database key unavailable"
_SEARCH_FEATURE_SCHEMA = capability_schema_names("search_capabilities")


def _read_database_key() -> bytes:
    try:
        return MacOSKeychainSecretProvider().get("tuntun.database", "root-v1")
    except RuntimeError as error:
        if type(error) is not RuntimeError or error.args != ("missing secret",):
            raise
        typer.echo(_MISSING_DATABASE_KEY_MESSAGE, err=True)
        raise typer.Exit(code=1) from None


def _read_lifecycle_database_key() -> bytes:
    try:
        return MacOSKeychainSecretProvider().get(_DATABASE_SERVICE, "root-v1")
    except RuntimeError as error:
        fail_closed(f"storage key unavailable: {error}")


def _read_lifecycle_database_key_for_preflight() -> bytes | None:
    try:
        return MacOSKeychainSecretProvider().get(_DATABASE_SERVICE, "root-v1")
    except RuntimeError:
        return None


def _verify_sqlcipher_file(path: Path, key: bytes) -> None:
    result = probe_storage(path, key)
    if not result.integrity_ok:
        fail_closed("storage verification failed")


def _managed_root_paths(current_layout: ReleaseLayout) -> tuple[Path, ...]:
    return (
        current_layout.root,
        current_layout.runtime,
        current_layout.releases,
        current_layout.data,
        current_layout.models,
        current_layout.backups,
        current_layout.bootstrap_claims,
        current_layout.journal,
        current_layout.logs,
        current_layout.config.parent,
    )


def _owner_roots_ready(current_layout: ReleaseLayout, *, require_existing: bool) -> bool:
    return all(
        _owner_only_directory(path, require_existing=require_existing)
        for path in _managed_root_paths(current_layout)
    )


def _owner_only_directory(path: Path, *, require_existing: bool) -> bool:
    try:
        stat_result = os.lstat(path)
    except FileNotFoundError:
        return not require_existing
    mode = stat.S_IMODE(stat_result.st_mode)
    return stat.S_ISDIR(stat_result.st_mode) and stat_result.st_uid == os.getuid() and mode == 0o700


def _free_bytes(current_layout: ReleaseLayout) -> int:
    try:
        return int(shutil.disk_usage(current_layout.home).free)
    except OSError:
        return 0


def _database_accessible(current_layout: ReleaseLayout) -> bool:
    key = _read_lifecycle_database_key_for_preflight()
    if key is None:
        return False
    try:
        return probe_storage(current_layout.database, key).integrity_ok
    except (RuntimeError, PermissionError, OSError):
        return False


@storage_app.command("probe")
def storage_probe(
    path: Annotated[Path, typer.Option("--path", help="Database path to probe.")],
    json_output: Annotated[
        bool,
        typer.Option(
            "--json",
            help="Emit sanitized machine-readable probe metadata.",
        ),
    ] = False,
) -> None:
    """Verify SQLCipher compatibility without exposing the path or key."""
    key = _read_database_key()
    result = probe_storage(path, key).as_dict()
    typer.echo(json.dumps(result, sort_keys=True, indent=None if json_output else 2))


@storage_app.command("sqlcipher-init")
def sqlcipher_init(
    path: Annotated[Path, typer.Option("--path", help="Database path to initialize.")],
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Initialize a SQLCipher database through the hardened migration path."""
    key = _read_lifecycle_database_key()
    try:
        current_layout = layout()
        if absolute_lexical_path(path) != current_layout.database:
            raise PermissionError("ownership_database_mismatch")
        initialize_installed_ownership(current_layout, key)
    except (RuntimeError, PermissionError, OSError) as error:
        fail_closed(f"storage initialization failed: {error}")
    emit_json({"ok": True}, enabled=json_output)


@storage_app.command("backup-recipient-init")
def backup_recipient_init(
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Require local backup recipient material to be present."""
    try:
        MacOSKeychainSecretProvider().get(_BACKUP_SERVICE, "local-v1")
    except RuntimeError as error:
        fail_closed(f"backup recipient unavailable: {error}")
    emit_json({"ok": True}, enabled=json_output)


@storage_app.command("clean-preflight")
def clean_preflight(
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Report clean-install storage readiness without assuming initialized state."""
    current_layout = layout()
    emit_json(
        {
            "owner_roots": _owner_roots_ready(current_layout, require_existing=False),
            "free_bytes": _free_bytes(current_layout),
        },
        enabled=json_output,
    )


@storage_app.command("installed-preflight")
def installed_preflight(
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Report installed-state storage readiness for lifecycle preflight."""
    current_layout = layout()
    emit_json(
        {
            "database_access": _database_accessible(current_layout),
            "owner_roots": _owner_roots_ready(current_layout, require_existing=True),
            "free_bytes": _free_bytes(current_layout),
        },
        enabled=json_output,
    )


@storage_app.command("backup")
def backup(
    destination: Annotated[Path, typer.Option("--destination", help="Encrypted backup path.")],
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Create an exclusive SQLCipher backup for lifecycle rollback."""
    key = _read_lifecycle_database_key()
    try:
        encrypted_backup(layout().database, destination, key)
    except (RuntimeError, PermissionError) as error:
        fail_closed(f"storage backup failed: {error}")
    emit_json({"ok": True}, enabled=json_output)


@storage_app.command("verify-backup")
def verify_backup(
    backup_path: Annotated[Path, typer.Option("--backup", help="Encrypted backup path.")],
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Verify an encrypted SQLCipher backup without restoring it."""
    key = _read_lifecycle_database_key()
    try:
        _verify_sqlcipher_file(backup_path, key)
    except (RuntimeError, PermissionError) as error:
        fail_closed(f"storage backup verification failed: {error}")
    emit_json({"ok": True}, enabled=json_output)


@storage_app.command("restore")
def restore(
    backup_path: Annotated[Path, typer.Option("--backup", help="Verified backup path.")],
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Restore a previously verified SQLCipher backup over the installed database."""
    key = _read_lifecycle_database_key()
    database = layout().database
    try:
        _restore_verified_sqlcipher_backup(backup_path, database, key)
    except (RuntimeError, PermissionError, OSError) as error:
        fail_closed(f"storage restore failed: {error}")
    emit_json({"ok": True}, enabled=json_output)


@dataclass(frozen=True, slots=True)
class _RestoreFileIdentity:
    device: int
    inode: int
    mode: int
    size: int
    links: int
    uid: int


def _restore_verified_sqlcipher_backup(backup_path: Path, database: Path, key: bytes) -> None:
    from tuntun_core.adapters.sqlcipher.restore_ownership import restore_with_sql_closure

    restore_with_sql_closure(
        database=database,
        key=key,
        operation_id=uuid4(),
        publish=lambda: _restore_verified_sqlcipher_backup_locked(
            backup_path,
            database,
            key,
        ),
    )


def _restore_verified_sqlcipher_backup_locked(
    backup_path: Path,
    database: Path,
    key: bytes,
) -> None:
    parent = database.parent
    parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    parent_fd = _open_restore_directory(parent)
    backup_fd = -1
    prior_fd = -1
    staging_fd = -1
    rollback_fd = -1
    staging_name: str | None = None
    staging_identity: _RestoreFileIdentity | None = None
    rollback_name: str | None = None
    rollback_identity: _RestoreFileIdentity | None = None
    published = False
    try:
        prior_fd, prior_identity = _open_optional_restore_file(parent_fd, database.name)
        backup_fd, backup_identity = _open_restore_source(backup_path)
        _verify_sqlcipher_file(backup_path, key)
        _require_path_identity(backup_path, backup_identity)
        staging_name, staging_fd = _create_restore_temp(parent_fd, database.name, "restore.tmp")
        _copy_regular_fd(backup_fd, staging_fd, backup_identity.size)
        os.fsync(staging_fd)
        staging_identity = _identity_from_fd(staging_fd)
        _require_named_identity(parent_fd, staging_name, staging_identity)
        _close_fd(staging_fd)
        staging_fd = -1
        _require_path_identity(backup_path, backup_identity)
        _verify_sqlcipher_file(parent / staging_name, key)
        _require_named_identity(parent_fd, staging_name, staging_identity)
        if prior_fd >= 0 and prior_identity is not None:
            rollback_name, rollback_fd = _create_restore_temp(parent_fd, database.name, "rollback")
            _copy_regular_fd(prior_fd, rollback_fd, prior_identity.size)
            os.fsync(rollback_fd)
            rollback_identity = _identity_from_fd(rollback_fd)
            _require_named_identity(parent_fd, rollback_name, rollback_identity)
            _close_fd(rollback_fd)
            rollback_fd = -1
        _require_optional_existing_identity(parent_fd, database.name, prior_identity)
        os.replace(staging_name, database.name, src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
        published = True
        staging_name = None
        _require_named_identity(parent_fd, database.name, staging_identity)
        _fsync_named_restore_file(parent_fd, database.name)
        os.fsync(parent_fd)
        if rollback_name is not None and rollback_identity is not None:
            with suppress(OSError):
                _unlink_named_if_identity(parent_fd, rollback_name, rollback_identity)
                rollback_name = None
                rollback_identity = None
                os.fsync(parent_fd)
    except BaseException:
        if publisher_cleanup_pending():
            raise
        if staging_fd >= 0:
            _close_fd(staging_fd)
        if rollback_fd >= 0:
            _close_fd(rollback_fd)
        if staging_name is not None and staging_identity is not None:
            with suppress(OSError):
                _unlink_named_if_identity(parent_fd, staging_name, staging_identity)
        if published and staging_identity is not None:
            if rollback_name is not None and rollback_identity is not None:
                if _named_identity_matches(
                    parent_fd,
                    database.name,
                    staging_identity,
                ) and _named_identity_matches(parent_fd, rollback_name, rollback_identity):
                    with suppress(OSError):
                        os.replace(
                            rollback_name,
                            database.name,
                            src_dir_fd=parent_fd,
                            dst_dir_fd=parent_fd,
                        )
                        rollback_name = None
                        rollback_identity = None
            else:
                with suppress(OSError):
                    _unlink_named_if_identity(parent_fd, database.name, staging_identity)
        if not published and rollback_name is not None and rollback_identity is not None:
            with suppress(OSError):
                _unlink_named_if_identity(parent_fd, rollback_name, rollback_identity)
        with suppress(OSError):
            os.fsync(parent_fd)
        raise
    finally:
        for fd in (rollback_fd, staging_fd, prior_fd, backup_fd, parent_fd):
            _close_fd(fd)


def _open_restore_directory(path: Path) -> int:
    flags = os.O_RDONLY
    if hasattr(os, "O_DIRECTORY"):
        flags |= os.O_DIRECTORY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags)
    try:
        fd_stat = os.fstat(fd)
        named = os.stat(path, follow_symlinks=False)
        if (
            not stat.S_ISDIR(fd_stat.st_mode)
            or not _same_identity(fd_stat, named)
            or fd_stat.st_mode != named.st_mode
            or fd_stat.st_uid != os.getuid()
            or stat.S_IMODE(fd_stat.st_mode) & 0o077
        ):
            raise PermissionError("restore directory unsafe")
        return fd
    except BaseException:
        os.close(fd)
        raise


def _open_restore_source(path: Path) -> tuple[int, _RestoreFileIdentity]:
    flags = os.O_RDONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags)
    try:
        identity = _validated_restore_identity(fd)
        _require_path_identity(path, identity)
        return fd, identity
    except BaseException:
        os.close(fd)
        raise


def _open_optional_restore_file(
    parent_fd: int,
    name: str,
) -> tuple[int, _RestoreFileIdentity | None]:
    flags = os.O_RDONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(name, flags, dir_fd=parent_fd)
    except FileNotFoundError:
        return -1, None
    try:
        identity = _validated_restore_identity(fd)
        _require_named_identity(parent_fd, name, identity)
        return fd, identity
    except BaseException:
        os.close(fd)
        raise


def _create_restore_temp(parent_fd: int, database_name: str, suffix: str) -> tuple[str, int]:
    flags = os.O_RDWR | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    for _attempt in range(32):
        name = f".{database_name}.{secrets.token_hex(16)}.{suffix}"
        try:
            fd = os.open(name, flags, 0o600, dir_fd=parent_fd)
        except FileExistsError:
            continue
        try:
            _validated_restore_identity(fd)
            return name, fd
        except BaseException:
            os.close(fd)
            raise
    raise FileExistsError("restore staging name collision")


def _validated_restore_identity(fd: int) -> _RestoreFileIdentity:
    metadata = os.fstat(fd)
    if (
        not stat.S_ISREG(metadata.st_mode)
        or metadata.st_nlink != 1
        or metadata.st_uid != os.getuid()
        or stat.S_IMODE(metadata.st_mode) & 0o077
    ):
        raise PermissionError("restore file unsafe")
    return _identity_from_stat(metadata)


def _identity_from_fd(fd: int) -> _RestoreFileIdentity:
    return _identity_from_stat(os.fstat(fd))


def _identity_from_stat(metadata: os.stat_result) -> _RestoreFileIdentity:
    return _RestoreFileIdentity(
        device=metadata.st_dev,
        inode=metadata.st_ino,
        mode=metadata.st_mode,
        size=metadata.st_size,
        links=metadata.st_nlink,
        uid=metadata.st_uid,
    )


def _require_path_identity(path: Path, identity: _RestoreFileIdentity) -> None:
    try:
        metadata = os.stat(path, follow_symlinks=False)
    except OSError as error:
        raise PermissionError("restore file changed during operation") from error
    if not _identity_matches_stat(identity, metadata):
        raise PermissionError("restore file changed during operation")


def _require_named_identity(
    parent_fd: int,
    name: str,
    identity: _RestoreFileIdentity,
) -> None:
    try:
        metadata = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
    except OSError as error:
        raise PermissionError("restore file changed during operation") from error
    if not _identity_matches_stat(identity, metadata):
        raise PermissionError("restore file changed during operation")


def _require_optional_existing_identity(
    parent_fd: int,
    name: str,
    identity: _RestoreFileIdentity | None,
) -> None:
    if identity is None:
        try:
            os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        except FileNotFoundError:
            return
        raise PermissionError("restore target changed during operation")
    _require_named_identity(parent_fd, name, identity)


def _named_identity_matches(
    parent_fd: int,
    name: str,
    identity: _RestoreFileIdentity,
) -> bool:
    try:
        metadata = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
    except OSError:
        return False
    return _identity_matches_stat(identity, metadata)


def _identity_matches_stat(identity: _RestoreFileIdentity, metadata: os.stat_result) -> bool:
    return (
        identity.device == metadata.st_dev
        and identity.inode == metadata.st_ino
        and identity.mode == metadata.st_mode
        and identity.size == metadata.st_size
        and identity.links == metadata.st_nlink
        and identity.uid == metadata.st_uid
        and stat.S_ISREG(metadata.st_mode)
        and metadata.st_nlink == 1
        and metadata.st_uid == os.getuid()
        and stat.S_IMODE(metadata.st_mode) & 0o077 == 0
    )


def _same_identity(left: os.stat_result, right: os.stat_result) -> bool:
    return left.st_dev == right.st_dev and left.st_ino == right.st_ino


def _copy_regular_fd(source_fd: int, destination_fd: int, size: int) -> None:
    offset = 0
    remaining = size
    while remaining:
        chunk = os.pread(source_fd, min(remaining, 1024 * 1024), offset)
        if not chunk:
            raise OSError("restore source truncated")
        _write_all(destination_fd, chunk)
        offset += len(chunk)
        remaining -= len(chunk)
    if os.pread(source_fd, 1, offset):
        raise OSError("restore source changed during operation")


def _write_all(fd: int, payload: bytes) -> None:
    view = memoryview(payload)
    while view:
        written = os.write(fd, view)
        if written <= 0:
            raise OSError("restore write failed")
        view = view[written:]


def _fsync_named_restore_file(parent_fd: int, name: str) -> None:
    flags = os.O_RDONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(name, flags, dir_fd=parent_fd)
    try:
        _validated_restore_identity(fd)
        os.fsync(fd)
    finally:
        os.close(fd)


def _unlink_named_if_identity(
    parent_fd: int,
    name: str,
    identity: _RestoreFileIdentity,
) -> None:
    if _named_identity_matches(parent_fd, name, identity):
        os.unlink(name, dir_fd=parent_fd)


def _close_fd(fd: int) -> None:
    if fd >= 0:
        with suppress(OSError):
            os.close(fd)


@storage_app.command("migrate")
def migrate(
    backup_path: Annotated[
        Path | None,
        typer.Option("--backup", help="Verified backup path."),
    ] = None,
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Apply packaged SQLCipher migrations with a verified backup for existing databases."""
    key = _read_lifecycle_database_key()
    try:
        upgrade_encrypted(layout().database, key, backup_path)
    except (RuntimeError, PermissionError) as error:
        fail_closed(f"storage migration failed: {error}")
    emit_json({"ok": True}, enabled=json_output)


@storage_app.command("verify-migration-graph")
def verify_migration_graph(
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
    database_state: Annotated[
        bool,
        typer.Option(
            "--database-state",
            help="Also verify the installed SQLCipher Alembic/version-table state.",
        ),
    ] = False,
) -> None:
    """Verify packaged migration files are present and linearly linked."""
    candidates = (
        Path(__file__).resolve().parents[4] / "migrations" / "versions",
        Path(__file__).resolve().parents[2] / "_migration_assets" / "migrations" / "versions",
    )
    for versions in candidates:
        if versions.is_dir():
            try:
                head = _verify_linear_migration_graph(versions)
            except InstallationError as error:
                fail_closed(f"{error} failed")
            result = {"ok": True, "head": head}
            if database_state:
                try:
                    result.update(
                        _verify_installed_migration_state(
                            layout().database,
                            _read_lifecycle_database_key(),
                            head,
                        )
                    )
                except InstallationError as error:
                    fail_closed(f"{error} failed")
            emit_json(result, enabled=json_output)
            return
    fail_closed("phase1 migration graph unavailable")


def _verify_linear_migration_graph(versions: Path) -> str:
    files = tuple(path for path in sorted(versions.glob("*.py")) if path.name != "__init__.py")
    if not files:
        raise InstallationError("phase1 migration graph mismatch")

    previous_revision: str | None = None
    seen: set[str] = set()
    for index, path in enumerate(files, start=1):
        metadata = _migration_metadata(path)
        revision = metadata.get("revision")
        down_revision = metadata.get("down_revision")
        if (
            type(revision) is not str
            or not revision.startswith(f"{index:04d}_")
            or path.stem != revision
            or revision in seen
            or down_revision != previous_revision
            or metadata.get("branch_labels") is not None
            or metadata.get("depends_on") is not None
        ):
            raise InstallationError("phase1 migration graph mismatch")
        seen.add(revision)
        previous_revision = revision

    if previous_revision is None:
        raise InstallationError("phase1 migration graph mismatch")
    return previous_revision


def _verify_installed_migration_state(
    path: Path,
    key: bytes,
    expected_head: str,
) -> dict[str, str]:
    try:
        db = open_sqlcipher(path, key)
    except (RuntimeError, PermissionError, OSError) as error:
        raise InstallationError("phase1 migration graph mismatch") from error
    try:
        main_heads = _version_rows(db, "alembic_version")
        if main_heads != (expected_head,):
            raise InstallationError("phase1 migration graph mismatch")
        schema_names = _schema_names(db)
        search_heads = _optional_version_rows(db, _SEARCH_VERSION_TABLE, schema_names)
        if search_heads is None:
            _verify_absent_search_feature_state(schema_names)
            return {"database_head": expected_head, "search_feature": "absent"}
        if (
            search_heads != (_SEARCH_FEATURE_HEAD,)
            or _search_feature_schema_inventory(schema_names) != _SEARCH_FEATURE_SCHEMA
        ):
            raise InstallationError("phase1 migration graph mismatch")
        return {"database_head": expected_head, "search_feature": "present"}
    except InstallationError:
        raise
    except (RuntimeError, PermissionError, OSError) as error:
        raise InstallationError("phase1 migration graph mismatch") from error
    finally:
        db.close()


def _schema_names(db: object) -> set[str]:
    return {
        str(row[0])
        for row in db.execute(  # type: ignore[attr-defined]
            "SELECT name FROM sqlite_master WHERE type IN ('table','view')"
        )
        if not str(row[0]).startswith("sqlite_")
    }


def _verify_absent_search_feature_state(schema_names: set[str]) -> None:
    try:
        require_capability_schema_and_facade_absent(
            "search_capabilities",
            _SEARCH_FEATURE_HEAD,
            installed_schema_names=frozenset(schema_names),
        )
    except RuntimeError as error:
        raise InstallationError("phase1 migration graph mismatch") from error


def _search_feature_schema_inventory(schema_names: set[str]) -> frozenset[str]:
    return capability_schema_inventory("search_capabilities", schema_names)


def _optional_version_rows(
    db: object,
    table: str,
    tables: set[str],
) -> tuple[str, ...] | None:
    if table not in tables:
        return None
    return _version_rows(db, table)


def _version_rows(db: object, table: str) -> tuple[str, ...]:
    return tuple(
        str(row[0])
        for row in db.execute(f"SELECT version_num FROM {table}")  # type: ignore[attr-defined]
    )


def _migration_metadata(path: Path) -> dict[str, object]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError) as error:
        raise InstallationError("phase1 migration graph mismatch") from error
    values: dict[str, object] = {}
    try:
        for node in tree.body:
            if not isinstance(node, ast.Assign) or len(node.targets) != 1:
                continue
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in {
                "revision",
                "down_revision",
                "branch_labels",
                "depends_on",
            }:
                values[target.id] = ast.literal_eval(node.value)
    except (ValueError, TypeError, SyntaxError) as error:
        raise InstallationError("phase1 migration graph mismatch") from error
    return values
