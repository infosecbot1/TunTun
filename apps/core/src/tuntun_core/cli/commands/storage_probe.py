from __future__ import annotations

import ast
import json
import os
import shutil
import stat
from pathlib import Path
from typing import Annotated

import typer
from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
from tuntun_core.adapters.sqlcipher.migrations import encrypted_backup, upgrade_encrypted
from tuntun_core.adapters.sqlcipher.probe import probe_storage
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
        upgrade_encrypted(path, key, backup=None)
    except (RuntimeError, PermissionError) as error:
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
        _verify_sqlcipher_file(backup_path, key)
        database.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        temporary = database.with_name(f".{database.name}.restore.tmp")
        shutil.copy2(backup_path, temporary)
        temporary.chmod(0o600)
        _verify_sqlcipher_file(temporary, key)
        temporary.replace(database)
    except (RuntimeError, PermissionError, OSError) as error:
        fail_closed(f"storage restore failed: {error}")
    emit_json({"ok": True}, enabled=json_output)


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
