from __future__ import annotations

import hashlib
import os
import stat
import sys
from collections.abc import Mapping
from importlib import import_module
from pathlib import Path
from typing import Annotated, Any, cast

import typer
from tuntun_core.deploy import native_bootstrap
from tuntun_core.deploy.installed_authority import ensure_local_presence_target_key
from tuntun_core.deploy.lifecycle import (
    InstallationError,
    ReleaseLayout,
    _installed_authority_container,
    _open_verified_relative_regular_file_from_dir_fd,
)

from ._lifecycle_common import (
    _AUDIT_SERVICE,
    _BACKUP_SERVICE,
    _DATABASE_SERVICE,
    emit_json,
    ensure_secret,
    fail_closed,
    keychain,
    require_installed_runtime,
)

authority_app = typer.Typer(no_args_is_help=True, help="Manage installed lifecycle authority.")
_TRUSTED_BOOTSTRAP_UNAVAILABLE = "trusted bootstrap unavailable"


@authority_app.command("keychain-init")
def keychain_init(
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Create and verify required installed Keychain slots without overwriting."""
    for service, account in (
        (_DATABASE_SERVICE, "root-v1"),
        (_AUDIT_SERVICE, "root-v1"),
        (_BACKUP_SERVICE, "local-v1"),
    ):
        ensure_secret(service, account)
    try:
        ensure_local_presence_target_key(keychain())
    except RuntimeError as error:
        fail_closed(f"target signing key failed: {error}")
    emit_json({"ok": True}, enabled=json_output)


@authority_app.command("publish-installed")
def publish_installed(
    bootstrap_candidate_runtime: Annotated[
        Path | None,
        typer.Option("--bootstrap-candidate-runtime", hidden=True),
    ] = None,
    bootstrap_candidate_runtime_fd: Annotated[
        int | None,
        typer.Option("--bootstrap-candidate-runtime-fd", hidden=True),
    ] = None,
    bootstrap_candidate_manifest_sha256: Annotated[
        str | None,
        typer.Option("--bootstrap-candidate-manifest-sha256", hidden=True),
    ] = None,
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Verify and surface the installed Task-1 owner/target approval."""
    try:
        runtime = _authority_runtime(
            bootstrap_candidate_runtime=bootstrap_candidate_runtime,
            bootstrap_candidate_runtime_fd=bootstrap_candidate_runtime_fd,
            bootstrap_candidate_manifest_sha256=bootstrap_candidate_manifest_sha256,
        )
        payload = _verified_host_approval_payload(runtime, mode="verify-installed")
        emit_json({"ok": True, **payload}, enabled=json_output)
    except InstallationError as error:
        fail_closed(str(error))


@authority_app.command("reopen-installed")
def reopen_installed(
    mode: Annotated[
        str,
        typer.Option("--mode", help="Installed lifecycle authority mode."),
    ] = "verify-installed",
    bootstrap_candidate_runtime: Annotated[
        Path | None,
        typer.Option("--bootstrap-candidate-runtime", hidden=True),
    ] = None,
    bootstrap_candidate_runtime_fd: Annotated[
        int | None,
        typer.Option("--bootstrap-candidate-runtime-fd", hidden=True),
    ] = None,
    bootstrap_candidate_manifest_sha256: Annotated[
        str | None,
        typer.Option("--bootstrap-candidate-manifest-sha256", hidden=True),
    ] = None,
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Reopen and verify the installed owner/target approval before lifecycle commands run."""
    try:
        runtime = _authority_runtime(
            bootstrap_candidate_runtime=bootstrap_candidate_runtime,
            bootstrap_candidate_runtime_fd=bootstrap_candidate_runtime_fd,
            bootstrap_candidate_manifest_sha256=bootstrap_candidate_manifest_sha256,
        )
        expected = _verified_host_approval_payload(runtime, mode=mode)
    except InstallationError as error:
        fail_closed(str(error))
    emit_json({"ok": True, **expected}, enabled=json_output)


@authority_app.command("household-ca-init")
def household_ca_init(
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Create and verify the local household CA seed slot."""
    ensure_secret("tuntun.household-ca", "root-v1")
    emit_json({"ok": True}, enabled=json_output)


def _verified_host_approval_payload(runtime: Path, *, mode: str) -> dict[str, object]:
    home = _home_from_runtime(runtime)
    container = _installed_authority_container(ReleaseLayout.for_home(home))
    approval = _production_installed_approval(mode=mode, home=home, container=container)
    payload: dict[str, object] = {
        "target_id": _string_field(approval, "target_id"),
        "approval_commitment_sha256": _digest_field(approval, "approval_commitment_sha256"),
        "source_policy_sha256": _digest_field(approval, "source_policy_sha256"),
        "execution_closure": _json_mapping(getattr(approval, "execution_closure", None)),
    }
    return payload


def _authority_runtime(
    *,
    bootstrap_candidate_runtime: Path | None,
    bootstrap_candidate_runtime_fd: int | None,
    bootstrap_candidate_manifest_sha256: str | None,
) -> Path:
    provided = (
        bootstrap_candidate_runtime is not None,
        bootstrap_candidate_runtime_fd is not None,
        bootstrap_candidate_manifest_sha256 is not None,
    )
    if not any(provided):
        return require_installed_runtime()
    if not all(provided):
        raise InstallationError(_TRUSTED_BOOTSTRAP_UNAVAILABLE)
    assert bootstrap_candidate_runtime is not None
    assert bootstrap_candidate_runtime_fd is not None
    assert bootstrap_candidate_manifest_sha256 is not None
    return _verified_bootstrap_candidate_runtime(
        bootstrap_candidate_runtime,
        bootstrap_candidate_runtime_fd=bootstrap_candidate_runtime_fd,
        bootstrap_candidate_manifest_sha256=bootstrap_candidate_manifest_sha256,
    )


def _verified_bootstrap_candidate_runtime(
    candidate_runtime: Path,
    *,
    bootstrap_candidate_runtime_fd: int,
    bootstrap_candidate_manifest_sha256: str,
) -> Path:
    try:
        candidate = Path(candidate_runtime)
        if (
            not candidate.is_absolute()
            or bootstrap_candidate_runtime_fd < 0
            or not _digest_string(bootstrap_candidate_manifest_sha256)
            or any(part in {"", ".", ".."} for part in candidate.parts[1:])
        ):
            raise InstallationError(_TRUSTED_BOOTSTRAP_UNAVAILABLE)
        candidate_home = _candidate_home_from_runtime(candidate)
        if candidate.parent != ReleaseLayout.for_home(candidate_home).releases:
            raise InstallationError(_TRUSTED_BOOTSTRAP_UNAVAILABLE)
        argv0_fd = _argv0_descriptor_fd()
        if argv0_fd is None:
            raise InstallationError(_TRUSTED_BOOTSTRAP_UNAVAILABLE)
        _require_fd_path_identity(bootstrap_candidate_runtime_fd, candidate, kind="directory")
        manifest_fd = _open_candidate_regular(
            bootstrap_candidate_runtime_fd,
            native_bootstrap.RELEASE_MANIFEST_NAME,
            executable=False,
        )
        try:
            context = native_bootstrap.read_candidate_manifest_descriptor(candidate, manifest_fd)
        finally:
            os.close(manifest_fd)
        if context.manifest_file_sha256 != bootstrap_candidate_manifest_sha256:
            raise InstallationError(_TRUSTED_BOOTSTRAP_UNAVAILABLE)
        _require_fd_path_identity(bootstrap_candidate_runtime_fd, candidate, kind="directory")
        for entrypoint in context.manifest.runtime_entrypoints:
            entrypoint_fd = _open_candidate_regular(
                bootstrap_candidate_runtime_fd,
                entrypoint.path,
                executable=True,
            )
            try:
                entrypoint_stat = os.fstat(entrypoint_fd)
                if entrypoint_stat.st_size != entrypoint.size:
                    raise InstallationError(_TRUSTED_BOOTSTRAP_UNAVAILABLE)
                if _fd_sha256(entrypoint_fd, entrypoint.size) != entrypoint.sha256:
                    raise InstallationError(_TRUSTED_BOOTSTRAP_UNAVAILABLE)
                if entrypoint.path == "bin/tuntunctl":
                    executing = os.fstat(argv0_fd)
                    if not _same_file_identity(entrypoint_stat, executing):
                        raise InstallationError(_TRUSTED_BOOTSTRAP_UNAVAILABLE)
            finally:
                os.close(entrypoint_fd)
        _require_fd_path_identity(bootstrap_candidate_runtime_fd, candidate, kind="directory")
        return candidate
    except InstallationError:
        raise
    except Exception as error:
        raise InstallationError(_TRUSTED_BOOTSTRAP_UNAVAILABLE) from error


def _production_installed_approval(
    *,
    mode: str,
    home: Path,
    container: object | None = None,
) -> object:
    try:
        module = import_module("tuntun_core.deploy.host_approval")
        verifier = getattr(module, "production_installed_approval", None)
        if not callable(verifier):
            raise RuntimeError
        return verifier(
            mode=mode,
            home=home,
            container=container
            if container is not None
            else _installed_authority_container(ReleaseLayout.for_home(home)),
        )
    except Exception as error:
        raise InstallationError("trusted owner target unavailable") from error


def _home_from_runtime(runtime: Path) -> Path:
    return _runtime_home_from_release_path(
        runtime,
        error_message="trusted owner target unavailable",
    )


def _candidate_home_from_runtime(runtime: Path) -> Path:
    return _runtime_home_from_release_path(
        runtime,
        error_message=_TRUSTED_BOOTSTRAP_UNAVAILABLE,
    )


def _runtime_home_from_release_path(runtime: Path, *, error_message: str) -> Path:
    parts = runtime.parts
    suffix = ("Library", "Application Support", "Tuntun", "runtime", "releases")
    if (
        not runtime.is_absolute()
        or len(parts) < len(suffix) + 2
        or tuple(parts[-(len(suffix) + 1) : -1]) != suffix
        or parts[-1] in {"", ".", ".."}
    ):
        raise InstallationError(error_message)
    home = Path(*parts[: -(len(suffix) + 1)])
    if not home.is_absolute():
        raise InstallationError(error_message)
    return home


def _argv0_descriptor_fd() -> int | None:
    argv0 = Path(sys.argv[0])
    if argv0.parent not in {Path("/dev/fd"), Path("/proc/self/fd")}:
        return None
    try:
        descriptor_fd = int(argv0.name, 10)
    except ValueError:
        return None
    if descriptor_fd < 0:
        return None
    try:
        os.fstat(descriptor_fd)
    except OSError:
        return None
    return descriptor_fd


def _open_candidate_regular(candidate_fd: int, relative: str, *, executable: bool) -> int:
    if not _relative_posix_path(relative):
        raise InstallationError(_TRUSTED_BOOTSTRAP_UNAVAILABLE)
    try:
        return _open_verified_relative_regular_file_from_dir_fd(
            candidate_fd,
            tuple(relative.split("/")),
            executable=executable,
            owner_only=True,
        )
    except (InstallationError, OSError) as error:
        raise InstallationError(_TRUSTED_BOOTSTRAP_UNAVAILABLE) from error


def _require_fd_path_identity(fd: int, path: Path, *, kind: str) -> None:
    try:
        fd_stat = os.fstat(fd)
        path_stat = os.stat(path, follow_symlinks=False)
    except OSError as error:
        raise InstallationError(_TRUSTED_BOOTSTRAP_UNAVAILABLE) from error
    if kind == "directory":
        correct_kind = stat.S_ISDIR(fd_stat.st_mode) and stat.S_ISDIR(path_stat.st_mode)
    elif kind == "regular":
        correct_kind = stat.S_ISREG(fd_stat.st_mode) and stat.S_ISREG(path_stat.st_mode)
    else:
        raise InstallationError(_TRUSTED_BOOTSTRAP_UNAVAILABLE)
    if (
        not correct_kind
        or not _same_file_identity(fd_stat, path_stat)
        or fd_stat.st_mode != path_stat.st_mode
        or fd_stat.st_uid != os.getuid()
        or stat.S_IMODE(fd_stat.st_mode) & 0o077
    ):
        raise InstallationError(_TRUSTED_BOOTSTRAP_UNAVAILABLE)


def _same_file_identity(left: os.stat_result, right: os.stat_result) -> bool:
    return left.st_dev == right.st_dev and left.st_ino == right.st_ino


def _fd_sha256(fd: int, expected_size: int) -> str:
    digest = hashlib.sha256()
    offset = 0
    remaining = expected_size
    while remaining:
        chunk = os.pread(fd, min(remaining, 1024 * 1024), offset)
        if not chunk:
            raise InstallationError(_TRUSTED_BOOTSTRAP_UNAVAILABLE)
        digest.update(chunk)
        offset += len(chunk)
        remaining -= len(chunk)
    if os.pread(fd, 1, offset):
        raise InstallationError(_TRUSTED_BOOTSTRAP_UNAVAILABLE)
    return digest.hexdigest()


def _digest_string(value: object) -> bool:
    return (
        type(value) is str
        and len(value) == 64
        and all(character in "0123456789abcdef" for character in value)
    )


def _relative_posix_path(value: object) -> bool:
    if type(value) is not str or not value or value.startswith("/") or "\\" in value:
        return False
    parts = value.split("/")
    return not any(part in {"", ".", ".."} for part in parts)


def _string_field(approval: object, name: str) -> str:
    value = getattr(approval, name, None)
    if type(value) is not str or not value:
        raise InstallationError("trusted owner target unavailable")
    return value


def _digest_field(approval: object, name: str) -> str:
    value = _string_field(approval, name)
    if len(value) != 64 or any(character not in "0123456789abcdef" for character in value):
        raise InstallationError("trusted owner target unavailable")
    return value


def _json_mapping(value: object) -> dict[str, object]:
    if hasattr(value, "model_dump"):
        value = cast(Any, value).model_dump(mode="json")
    if not isinstance(value, Mapping):
        raise InstallationError("trusted owner target unavailable")
    return {str(key): item for key, item in value.items()}
