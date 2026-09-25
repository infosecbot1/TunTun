from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import plistlib
import pwd
import re
import secrets
import shlex
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import weakref
from collections.abc import Callable, Iterable, MutableSequence, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from functools import partial
from importlib import import_module
from pathlib import Path, PurePosixPath
from typing import Any, Protocol, TypeVar, cast
from uuid import UUID, uuid4

from tuntun_core.deploy import native_bootstrap
from tuntun_core.deploy.ownership_store import fence_installation, require_installation_fenced
from tuntun_core.services.identity.installation_ownership import OwnershipIntent

PHASE1_VERSION = "0.1.0-beta.1"
_LOOPBACK = ipaddress.ip_address("127.0.0.1")
_RFC1918_NETWORKS = (
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
)
_VERSION_PATTERN = re.compile(r"^0\.1\.0-(?:alpha|beta)\.\d+$")
_LISTENER_PATTERN = re.compile(
    r"(?P<host>localhost|0\.0\.0\.0|\*|::|\[::\]|"
    r"\[(?P<bracketed>[0-9A-Fa-f:.]+)\]|(?:\d{1,3}\.){3}\d{1,3})"
    r":(?P<port>\d{1,5})"
)
_MAX_BUNDLE_FILE_BYTES = 256 * 1024 * 1024
_MAX_SBOM_BYTES = 16 * 1024 * 1024
_REQUIRED_CANDIDATE_SBOMS = (
    "dist/python_sbom.cdx.json",
    "dist/npm_sbom.cdx.json",
)
_SAFE_SUBPROCESS_ENV = {
    "LANG": "C.UTF-8",
    "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
}
_LIFECYCLE_RECORD_KEYS = frozenset(
    {
        "record_id",
        "mode",
        "version",
        "bundle_sha256",
        "bootstrap_authority_kind",
        "bootstrap_nonce",
        "target_id",
        "candidate_sha256",
        "source_policy_sha256",
        "preflight_result_sha256",
        "state",
        "primary_error",
        "previous_current",
        "backup",
        "candidate",
        "steps",
        "recovery",
    }
)
_LIFECYCLE_MODES = frozenset({"install", "upgrade", "repair"})
_LIFECYCLE_STATES = frozenset({"started", "complete", "recovered", "needs_owner_recovery"})
_STEP_STATES = frozenset({"started", "completed", "failed"})
_READINESS_PROBES = ("privacy", "storage", "network", "device")
_T = TypeVar("_T")


class InstallationError(RuntimeError):
    """Raised when a deployment operation fails closed."""


class PathSecurityError(InstallationError):
    """Raised when a managed path is not owner-only and stable."""


@dataclass(frozen=True, slots=True)
class PreflightReport:
    ok: bool
    checks: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class BootstrapApproval:
    nonce: str
    target_id: str
    candidate_sha256: str
    source_policy_sha256: str

    def __post_init__(self) -> None:
        _require_sha256(self.candidate_sha256, "candidate_sha256")
        _require_sha256(self.source_policy_sha256, "source_policy_sha256")
        if not self.nonce:
            raise ValueError("bootstrap nonce is required")
        if not self.target_id.startswith("target:"):
            raise ValueError("opaque target ID is required")


class BootstrapSeal:
    """One-use seal standing in front of the native Task-1 authority."""

    def __init__(self, *, candidate_sha256: str, version: str, nonce: str) -> None:
        _require_sha256(candidate_sha256, "candidate_sha256")
        _validate_version(version)
        if not nonce:
            raise ValueError("bootstrap nonce is required")
        self._candidate_sha256 = candidate_sha256
        self._version = version
        self._nonce = nonce
        self._consumed = False

    @property
    def nonce(self) -> str:
        return self._nonce

    @staticmethod
    def digest_bundle(bundle: Path) -> str:
        return _digest_bundle(Path(bundle))

    def verify_read_only(self, *, bundle: Path, version: str, nonce: str) -> None:
        if self._consumed:
            raise InstallationError("trusted bootstrap unavailable")
        if version != self._version or nonce != self._nonce:
            raise InstallationError("trusted bootstrap unavailable")
        if _digest_bundle(bundle) != self._candidate_sha256:
            raise InstallationError("trusted bootstrap unavailable")

    def consume(self, *, bundle: Path, version: str, nonce: str) -> None:
        self.verify_read_only(bundle=bundle, version=version, nonce=nonce)
        self._consumed = True


@dataclass(frozen=True, slots=True, init=False, weakref_slot=True)
class VerifiedBootstrapPreflight:
    report: PreflightReport
    approval: BootstrapApproval
    authority_kind: str
    _seal: BootstrapSeal

    def __init__(
        self,
        *_args: object,
        **_kwargs: object,
    ) -> None:
        raise TypeError("VerifiedBootstrapPreflight is native-created only")


_ISSUED_LOCAL_BOOTSTRAP_PREFLIGHTS: weakref.WeakSet[VerifiedBootstrapPreflight] = weakref.WeakSet()


def _issue_test_verified_bootstrap_preflight(
    *,
    report: PreflightReport,
    approval: BootstrapApproval,
    seal: BootstrapSeal,
) -> VerifiedBootstrapPreflight:
    preflight = object.__new__(VerifiedBootstrapPreflight)
    object.__setattr__(preflight, "report", report)
    object.__setattr__(preflight, "approval", approval)
    object.__setattr__(preflight, "authority_kind", "one_use_bootstrap")
    object.__setattr__(preflight, "_seal", seal)
    _ISSUED_LOCAL_BOOTSTRAP_PREFLIGHTS.add(preflight)
    return preflight


class DeploymentOps(Protocol):
    def verify_candidate_bundle(self, bundle: Path, version: str, release: Path) -> None: ...

    def prepare_installation_ownership(
        self,
        preflight: object,
        claim: object,
        record_id: UUID,
    ) -> None: ...

    def stop_service(self) -> None: ...

    def start_service(self) -> None: ...

    def check_readiness(self) -> bool: ...

    def verify_recovery_storage(self) -> None: ...


_UPGRADE_RECOVERY_INTENTS: tuple[tuple[str, str], ...] = (
    ("ownership:close", "storage:migrate"),
    ("service:stop", "service:start"),
    ("link:restore", "link:switch"),
    ("database:restore", "storage:migrate"),
    ("storage:verify", "storage:migrate"),
    ("candidate:remove", "bundle:verify"),
    ("staging:remove", "bundle:verify"),
    ("service:start", "service:stop"),
    ("protocol:verify", "service:start"),
)
_INSTALL_RECOVERY_INTENTS: tuple[tuple[str, str], ...] = (
    ("ownership:close", "ownership:prepare"),
    ("service:stop", "service:load"),
    ("link:remove", "link:switch"),
    ("candidate:remove", "bundle:verify"),
    ("staging:remove", "bundle:verify"),
    ("launch_agent:remove", "launch_agent:install"),
    ("installed_authority:remove", "installed_authority:publish"),
    ("backup_recipient:remove", "backup_recipient:init"),
    ("household_ca:remove", "household_ca:init"),
    ("audit_genesis:remove", "audit_genesis:init"),
    ("database:remove", "sqlcipher:init"),
    ("keychain:rollback", "keychain:init"),
    ("roots:rollback", "roots:init"),
)


@dataclass(frozen=True, slots=True)
class ManagedPathSnapshot:
    path: Path
    device: int
    inode: int
    mode: int
    uid: int
    owner_only: bool = True

    @classmethod
    def capture_directory(
        cls,
        path: Path,
        *,
        owner_uid: int | None = None,
        owner_only: bool = True,
    ) -> ManagedPathSnapshot:
        stat_result = _lstat_no_follow_owned(path, owner_uid=owner_uid, owner_only=owner_only)
        if not stat.S_ISDIR(stat_result.st_mode):
            raise PathSecurityError("managed path is not a directory")
        return cls(
            path=path,
            device=stat_result.st_dev,
            inode=stat_result.st_ino,
            mode=stat.S_IMODE(stat_result.st_mode),
            uid=stat_result.st_uid,
            owner_only=owner_only,
        )

    def verify(self) -> None:
        try:
            current = _lstat_no_follow_owned(
                self.path,
                owner_uid=self.uid,
                owner_only=self.owner_only,
            )
        except PathSecurityError as error:
            raise PathSecurityError("managed path changed during operation") from error
        if (
            current.st_dev != self.device
            or current.st_ino != self.inode
            or stat.S_IMODE(current.st_mode) != self.mode
        ):
            raise PathSecurityError("managed path changed during operation")


@dataclass(frozen=True, slots=True)
class ReleaseLayout:
    home: Path
    root: Path
    runtime: Path
    releases: Path
    current: Path
    data: Path
    database: Path
    models: Path
    backups: Path
    bootstrap_claims: Path
    journal: Path
    launch_agent: Path
    logs: Path
    config: Path

    @classmethod
    def for_home(cls, home: Path) -> ReleaseLayout:
        resolved_home = Path(home)
        if not resolved_home.is_absolute():
            raise ValueError("home path must be absolute")
        root = resolved_home / "Library/Application Support/Tuntun"
        runtime = root / "runtime"
        data = root / "data"
        return cls(
            home=resolved_home,
            root=root,
            runtime=runtime,
            releases=runtime / "releases",
            current=runtime / "current",
            data=data,
            database=data / "tuntun.db",
            models=root / "models",
            backups=data / "backups",
            bootstrap_claims=data / "bootstrap-claims",
            journal=data / "lifecycle-journal",
            launch_agent=resolved_home / "Library/LaunchAgents/com.tuntun.core.plist",
            logs=resolved_home / "Library/Logs/Tuntun",
            config=root / "config/core.yaml",
        )

    def ensure_owner_only_roots(self) -> None:
        for path in (
            self.root,
            self.runtime,
            self.releases,
            self.data,
            self.models,
            self.backups,
            self.bootstrap_claims,
            self.journal,
            self.logs,
            self.config.parent,
        ):
            _ensure_private_dir(path)

    def release_path(self, version: str) -> Path:
        _validate_version(version)
        return self.releases / version

    def publish_current(
        self,
        target: Path,
        events: MutableSequence[str] | None = None,
        *,
        event: str = "link:switch",
    ) -> None:
        target_path = Path(target)
        _require_child(target_path, self.releases)
        snapshot = ManagedPathSnapshot.capture_directory(target_path)
        _ensure_private_dir(self.runtime)
        temp_link = self.runtime / f".current.{secrets.token_hex(8)}.tmp"
        previous_link: str | None = None
        if os.path.lexists(self.current):
            current_stat = os.lstat(self.current)
            if not stat.S_ISLNK(current_stat.st_mode):
                raise PathSecurityError("managed current link is not a symlink")
            previous_link = os.readlink(self.current)
        os.symlink(target_path, temp_link)
        try:
            os.replace(temp_link, self.current)
            snapshot.verify()
            _fsync_dir(self.runtime)
        except BaseException:
            if os.path.lexists(self.current):
                self.current.unlink()
            if previous_link is not None:
                os.symlink(previous_link, self.current)
                _fsync_dir(self.runtime)
            raise
        finally:
            if os.path.lexists(temp_link):
                temp_link.unlink()
        _record(events, event)


@dataclass(frozen=True, slots=True)
class ReadinessReport:
    failures: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not self.failures


@dataclass(frozen=True, slots=True)
class ReadinessChecker:
    allowed_private_lan_ip: str
    require_reachy: bool = False
    allow_lan_console: bool = False
    admin_port: int = 8787
    edge_gateway_port: int = 7443
    admin_lan_port: int = 8443
    require_rfc1918_lan: bool = True

    def evaluate(
        self,
        *,
        listeners: Iterable[str],
        reachy_available: bool | None,
    ) -> ReadinessReport:
        failures: list[str] = []
        allowed_lan = ipaddress.ip_address(self.allowed_private_lan_ip)
        if self.require_rfc1918_lan and not _is_rfc1918(allowed_lan):
            raise ValueError("allowed LAN listener must be RFC1918/private")
        if not self.require_rfc1918_lan and not (
            _is_rfc1918(allowed_lan) or allowed_lan.is_loopback
        ):
            raise ValueError("allowed LAN listener must be loopback or RFC1918/private")

        observed: set[tuple[str, int]] = set()
        for line in listeners:
            parsed = _parse_listener(line)
            if parsed is None:
                failures.append(f"unparsed_listener:{_listener_label(line)}")
                continue
            host, port = parsed
            if host == "localhost":
                host = "127.0.0.1"
            label_host = host if ":" not in host or host.startswith("[") else f"[{host}]"
            bare_host = host[1:-1] if host.startswith("[") and host.endswith("]") else host
            if bare_host in {"0.0.0.0", "*", "::"}:
                failures.append(f"public_listener:{label_host}:{port}")
                continue
            address = ipaddress.ip_address(bare_host)
            observed.add((bare_host, port))
            if address == _LOOPBACK and port == self.admin_port:
                continue
            if address == allowed_lan and port == self.edge_gateway_port:
                continue
            if self.allow_lan_console and address == allowed_lan and port == self.admin_lan_port:
                continue
            reason = (
                "unexpected_listener"
                if _is_rfc1918(address) or address.is_loopback
                else "public_listener"
            )
            failures.append(f"{reason}:{label_host}:{port}")

        mandatory = (("127.0.0.1", self.admin_port), (str(allowed_lan), self.edge_gateway_port))
        for host, port in mandatory:
            if (host, port) not in observed:
                failures.append(f"missing_listener:{host}:{port}")

        if self.require_reachy:
            if reachy_available is None:
                failures.append("reachy_hardware_unavailable")
            elif reachy_available is False:
                failures.append("reachy_not_ready")

        return ReadinessReport(tuple(failures))


@dataclass(slots=True)
class LifecycleRecord:
    record_id: UUID
    mode: str
    version: str
    bundle_sha256: str
    bootstrap_authority_kind: str | None = None
    bootstrap_nonce: str | None = None
    target_id: str | None = None
    candidate_sha256: str | None = None
    source_policy_sha256: str | None = None
    preflight_result_sha256: str | None = None
    state: str = "started"
    primary_error: str | None = None
    previous_current: str | None = None
    backup: str | None = None
    candidate: str | None = None
    steps: list[dict[str, Any]] = field(default_factory=list)
    recovery: list[dict[str, Any]] = field(default_factory=list)

    def step_completed(self, name: str) -> bool:
        return any(item["name"] == name and item["state"] == "completed" for item in self.steps)


class LifecycleJournal:
    def __init__(self, layout: ReleaseLayout) -> None:
        self.layout = layout

    def begin(
        self,
        *,
        mode: str,
        bundle: Path,
        version: str,
        previous_current: Path | None = None,
        preflight: object | None = None,
    ) -> LifecycleRecord:
        record = LifecycleRecord(
            record_id=uuid4(),
            mode=mode,
            version=version,
            bundle_sha256=_digest_bundle(bundle) if bundle.exists() else "0" * 64,
            bootstrap_authority_kind=(
                _preflight_authority_kind(preflight) if preflight is not None else None
            ),
            bootstrap_nonce=_preflight_nonce(preflight) if preflight is not None else None,
            target_id=_preflight_target_id(preflight) if preflight is not None else None,
            candidate_sha256=(
                _preflight_candidate_sha256(preflight) if preflight is not None else None
            ),
            source_policy_sha256=(
                _preflight_source_policy_sha256(preflight) if preflight is not None else None
            ),
            preflight_result_sha256=(
                _digest_preflight_result(preflight) if preflight is not None else None
            ),
            previous_current=str(previous_current) if previous_current is not None else None,
        )
        self.save(record)
        return record

    def mark_step(
        self,
        record: LifecycleRecord,
        name: str,
        state: str,
        error: str | None,
        *,
        inverse: str | None = None,
    ) -> None:
        item: dict[str, Any] = {"name": name, "state": state, "error": error}
        if inverse is not None:
            if state != "started":
                raise InstallationError("lifecycle record invalid")
            item["inverse"] = inverse
            item["idempotent_inverse"] = True
        record.steps.append(item)
        self.save(record)

    def mark_recovery(
        self,
        record: LifecycleRecord,
        name: str,
        *,
        ok: bool,
        error: str | None,
    ) -> None:
        record.recovery.append({"name": name, "ok": ok, "error": error})
        self.save(record)

    def plan_recovery(
        self,
        record: LifecycleRecord,
        intents: Sequence[tuple[str, str]],
    ) -> None:
        changed = False
        for name, inverse_of in intents:
            if any(
                item.get("name") == name
                and item.get("state") == "planned"
                and item.get("inverse_of") == inverse_of
                for item in record.recovery
            ):
                continue
            record.recovery.append(
                {
                    "name": name,
                    "state": "planned",
                    "ok": None,
                    "error": None,
                    "inverse_of": inverse_of,
                    "idempotent": True,
                }
            )
            changed = True
        if changed:
            self.save(record)

    def finish(
        self,
        record: LifecycleRecord,
        state: str,
        *,
        primary_error: str | None = None,
    ) -> None:
        record.state = state
        if primary_error is not None:
            record.primary_error = primary_error
        self.save(record)

    def load(self, record_id: UUID) -> LifecycleRecord:
        path = self._path(record_id)
        record = _read_lifecycle_record(path)
        _validate_lifecycle_record(record, self.layout)
        return record

    def latest(self) -> LifecycleRecord | None:
        records = sorted(self.layout.journal.glob("*.json"), key=lambda item: item.stat().st_mtime)
        if not records:
            return None
        record = _read_lifecycle_record(records[-1])
        _validate_lifecycle_record(record, self.layout)
        return record

    def save(self, record: LifecycleRecord) -> None:
        _write_json_atomic(self._path(record.record_id), _record_to_json(record))

    def _path(self, record_id: UUID) -> Path:
        return self.layout.journal / f"{record_id}.json"


class Installer:
    def __init__(self, layout: ReleaseLayout, ops: DeploymentOps) -> None:
        self.layout = layout
        self.ops = ops
        self.journal = LifecycleJournal(layout)

    def install(self, bundle: Path, version: str = PHASE1_VERSION) -> Path:
        if os.path.lexists(self.layout.current):
            raise InstallationError("existing runtime detected; use upgrade")
        _ = (bundle, version)
        raise InstallationError("native bootstrap unavailable")

    def install_verified(
        self,
        bundle: Path,
        version: str,
        preflight: object,
    ) -> Path:
        _validate_verified_preflight(bundle=bundle, version=version, preflight=preflight)
        if os.path.lexists(self.layout.current):
            raise InstallationError("existing runtime detected; use upgrade")

        _event(self.ops, "bootstrap_nonce:claim")
        consumed_claim = _claim_bootstrap_and_consume(
            layout=self.layout,
            bundle=bundle,
            version=version,
            preflight=preflight,
        )
        _event(self.ops, "bootstrap_result:consume")

        record = self.journal.begin(
            mode="install",
            bundle=bundle,
            version=version,
            preflight=preflight,
        )
        candidate = self.layout.release_path(version)
        record.candidate = str(candidate)
        self.journal.save(record)
        self.journal.plan_recovery(record, _INSTALL_RECOVERY_INTENTS)
        try:
            self._step(
                record,
                "roots:init",
                self.layout.ensure_owner_only_roots,
                inverse="roots:rollback",
            )
            self._step(
                record,
                "bundle:verify",
                lambda: self.ops.verify_candidate_bundle(bundle, version, candidate),
                inverse="candidate:remove",
            )
            self._step(
                record,
                "installed_authority:material",
                lambda: _publish_task1_installed_authority_material(
                    self.layout,
                    candidate,
                    preflight,
                ),
                inverse="installed_authority:remove",
            )
            self._optional_step(
                record,
                "installed_authority:publish",
                "publish_installed_authority",
                inverse="installed_authority:remove",
            )
            self._optional_step(record, "installed_authority:reopen", "reopen_installed_authority")
            self._optional_step(
                record,
                "keychain:init",
                "initialize_keychain_items",
                inverse="keychain:rollback",
            )
            self._step(
                record,
                "ownership:prepare",
                lambda: self.ops.prepare_installation_ownership(
                    preflight,
                    consumed_claim,
                    record.record_id,
                ),
                inverse="ownership:close",
            )
            self._optional_step(
                record,
                "sqlcipher:init",
                "initialize_sqlcipher",
                inverse="database:remove",
            )
            self._optional_step(record, "database:head:verify", "verify_migration_graph")
            self._optional_step(
                record,
                "audit_genesis:init",
                "initialize_audit_genesis",
                inverse="audit_genesis:remove",
            )
            self._optional_step(
                record,
                "household_ca:init",
                "initialize_household_ca",
                inverse="household_ca:remove",
            )
            self._optional_step(
                record,
                "backup_recipient:init",
                "initialize_backup_recipient",
                inverse="backup_recipient:remove",
            )
            self._optional_step(record, "recovery:ceremony", "verify_recovery_ceremony")
            self._step(
                record,
                "launch_agent:install",
                self._install_launch_agent,
                inverse="launch_agent:remove",
            )
            self._step(
                record,
                "link:switch",
                lambda: self._publish_verified_candidate(bundle, version, preflight, candidate),
                inverse="link:remove",
            )
            self._optional_step(
                record,
                "service:load",
                "load_service",
                self.ops.start_service,
                inverse="service:stop",
            )
            self._candidate_probes(record)
            self._step(record, "readiness:check", self._require_ready)
            self._optional_step(record, "preflight:verify-installed", "verify_installed_preflight")
            self.journal.finish(record, "complete")
            return candidate.resolve(strict=True)
        except BaseException as error:
            self._attempt_clean_install_recovery(record, candidate, error)
            raise

    def uninstall_preserving_state(self) -> tuple[Path, Path, Path]:
        self.ops.stop_service()
        if os.path.lexists(self.layout.current):
            self.layout.current.unlink()
            _fsync_dir(self.layout.runtime)
        if self.layout.launch_agent.exists():
            self.layout.launch_agent.unlink()
            _fsync_dir(self.layout.launch_agent.parent)
        if self.layout.runtime.exists():
            _remove_owned_tree(self.layout.runtime)
        _event(self.ops, "launch_agent:remove")
        return (self.layout.data, self.layout.models, self.layout.backups)

    def _step(
        self,
        record: LifecycleRecord,
        name: str,
        operation: Callable[[], _T],
        *,
        inverse: str | None = None,
    ) -> _T:
        self.journal.mark_step(record, name, "started", None, inverse=inverse)
        try:
            result = operation()
        except BaseException as error:
            self.journal.mark_step(record, name, "failed", _public_error(error))
            raise
        self.journal.mark_step(record, name, "completed", None)
        return result

    def _optional_step(
        self,
        record: LifecycleRecord,
        name: str,
        method_name: str,
        fallback: Callable[[], object] | None = None,
        inverse: str | None = None,
    ) -> None:
        operation = getattr(self.ops, method_name, None)
        if operation is None:
            if fallback is None:
                _event(self.ops, name)
                return
            operation = fallback
        self._step(record, name, operation, inverse=inverse)

    def _candidate_probes(self, record: LifecycleRecord) -> None:
        for probe in ("privacy", "listener", "storage", "network", "device"):
            method = getattr(self.ops, "run_candidate_probe", None)
            name = f"candidate:{probe}_probe"
            if method is None:
                self._optional_step(record, name, name)
            else:
                operation = cast(Callable[[str], None], method)
                self._step(record, name, partial(operation, probe))

    def _install_launch_agent(self) -> None:
        method = getattr(self.ops, "install_launch_agent", None)
        if method is None:
            write_launchd_plist(self.layout)
        else:
            method(self.layout.launch_agent)

    def _require_ready(self) -> None:
        if not self.ops.check_readiness():
            raise InstallationError("candidate readiness unavailable")

    def _publish_verified_candidate(
        self,
        bundle: Path,
        version: str,
        preflight: object,
        candidate: Path,
    ) -> None:
        _verify_staged_release_commitment(candidate, preflight)
        _ = (bundle, version)
        self.layout.publish_current(candidate, _events(self.ops))

    def _attempt_clean_install_recovery(
        self,
        record: LifecycleRecord,
        candidate: Path,
        primary: BaseException,
    ) -> None:
        steps: tuple[tuple[str, Callable[[], None]], ...] = (
            ("service:stop", self.ops.stop_service),
            ("link:remove", lambda: _unlink_if_exists(self.layout.current)),
            ("candidate:remove", lambda: _remove_owned_tree(candidate)),
            ("launch_agent:remove", lambda: _unlink_if_exists(self.layout.launch_agent)),
            ("installed_authority:remove", lambda: _event(self.ops, "installed_authority:remove")),
            ("backup_recipient:remove", lambda: _event(self.ops, "backup_recipient:remove")),
            ("household_ca:remove", lambda: _event(self.ops, "household_ca:remove")),
            ("audit_genesis:remove", lambda: _event(self.ops, "audit_genesis:remove")),
            ("database:remove", lambda: _unlink_if_exists(self.layout.database)),
            ("keychain:rollback", lambda: _event(self.ops, "keychain:rollback")),
            ("roots:rollback", lambda: _event(self.ops, "roots:rollback")),
        )
        _attempt_recovery_steps(self.journal, record, steps)
        state = "needs_owner_recovery" if _recovery_failed(record) else "recovered"
        self.journal.finish(record, state, primary_error=_public_error(primary))


class UpgradeCoordinator:
    def __init__(self, layout: ReleaseLayout, ops: DeploymentOps) -> None:
        self.layout = layout
        self.ops = ops
        self.journal = LifecycleJournal(layout)

    def apply(self, bundle: Path, version: str = PHASE1_VERSION) -> str:
        return self._apply(bundle, version, mode="upgrade")

    def repair(self, bundle: Path, version: str = PHASE1_VERSION) -> str:
        return self._apply(bundle, version, mode="repair")

    def _apply(self, bundle: Path, version: str, *, mode: str) -> str:
        if not os.path.lexists(self.layout.current):
            raise InstallationError("installed runtime unavailable; use install")
        previous = _current_release_path(self.layout)
        record = self.journal.begin(
            mode=mode,
            bundle=bundle,
            version=version,
            previous_current=previous,
        )
        backup: Path | None = None
        candidate = self._candidate_path(version, mode=mode)
        try:
            self._installed_preflight_step(record, mode)
            self._optional_step(record, "privacy:activate", "activate_privacy_shield")
            self._optional_step(record, "providers:disable-new", "disable_new_provider_attempts")
            self._optional_step(record, "providers:drain-zero", "drain_provider_calls")
            backup = self.layout.backups / f"{version}.{record.record_id}.pre-{mode}.tuntunbak"
            record.candidate = str(candidate)
            self.journal.save(record)
            self.journal.plan_recovery(record, _UPGRADE_RECOVERY_INTENTS)
            self._step(record, "backup:create", lambda: self._create_encrypted_backup(backup))
            self._step(record, "backup:verify", lambda: self._verify_encrypted_backup(backup))
            record.backup = str(backup)
            self.journal.save(record)
            if candidate.exists():
                raise InstallationError("candidate release already exists")
            self._step(
                record,
                "bundle:verify",
                lambda: self.ops.verify_candidate_bundle(bundle, version, candidate),
                inverse="candidate:remove",
            )
            self._optional_step(
                record, "candidate:storage:compatibility", "verify_candidate_storage_compatibility"
            )
            self._optional_step(
                record, "candidate:audit:compatibility", "verify_candidate_audit_compatibility"
            )
            self._optional_step(
                record, "candidate:model:compatibility", "verify_candidate_model_compatibility"
            )
            self._optional_step(
                record, "candidate:migration:graph", "verify_candidate_migration_graph"
            )
            self._optional_step(
                record,
                "candidate:protocol:compatibility",
                "verify_candidate_protocol_compatibility",
            )
            self._step(record, "service:stop", self.ops.stop_service, inverse="service:start")
            self._step(
                record,
                "link:switch",
                lambda: self.layout.publish_current(candidate, _events(self.ops)),
                inverse="link:restore",
            )
            self._optional_step(
                record,
                "storage:migrate",
                "migrate_storage",
                inverse="database:restore",
            )
            self._optional_step(record, "database:head:verify", "verify_migration_graph")
            self._step(record, "service:start", self.ops.start_service, inverse="service:stop")
            self._candidate_probes(record)
            self._step(record, "readiness:check", self._require_ready)
            self._optional_step(record, "protocol:verify", "verify_protocol")
            self.journal.finish(record, "complete")
            return version
        except BaseException as error:
            self._attempt_upgrade_recovery(record, previous, backup, candidate, error)
            if isinstance(error, InstallationError):
                raise
            raise InstallationError("upgrade failed closed") from error

    def _step(
        self,
        record: LifecycleRecord,
        name: str,
        operation: Callable[[], _T],
        *,
        inverse: str | None = None,
    ) -> _T:
        self.journal.mark_step(record, name, "started", None, inverse=inverse)
        try:
            result = operation()
        except BaseException as error:
            self.journal.mark_step(record, name, "failed", _public_error(error))
            raise
        self.journal.mark_step(record, name, "completed", None)
        return result

    def _optional_step(
        self,
        record: LifecycleRecord,
        name: str,
        method_name: str,
        *,
        inverse: str | None = None,
    ) -> None:
        operation = getattr(self.ops, method_name, None)
        if operation is None:
            _event(self.ops, name)
            return
        self._step(record, name, operation, inverse=inverse)

    def _installed_preflight_step(self, record: LifecycleRecord, mode: str) -> None:
        operation = getattr(self.ops, "verify_installed_preflight", None)
        if operation is None:
            _event(self.ops, "preflight")
            return
        self._step(record, "preflight", partial(operation, mode))

    def _create_encrypted_backup(self, backup: Path) -> None:
        method = getattr(self.ops, "create_encrypted_backup", None)
        if method is None:
            raise InstallationError("encrypted backup operation unavailable")
        method(backup)

    def _verify_encrypted_backup(self, backup: Path) -> None:
        method = getattr(self.ops, "verify_encrypted_backup", None)
        if method is None:
            raise InstallationError("encrypted backup verification unavailable")
        method(backup)

    def _candidate_probes(self, record: LifecycleRecord) -> None:
        for probe in ("privacy", "listener", "storage", "network", "device"):
            method = getattr(self.ops, "run_candidate_probe", None)
            name = f"candidate:{probe}_probe"
            if method is None:
                _event(self.ops, name)
            else:
                operation = cast(Callable[[str], None], method)
                self._step(record, name, partial(operation, probe))

    def _require_ready(self) -> None:
        if not self.ops.check_readiness():
            raise InstallationError("candidate readiness unavailable")

    def _attempt_upgrade_recovery(
        self,
        record: LifecycleRecord,
        previous: Path,
        backup: Path | None,
        candidate: Path,
        primary: BaseException,
    ) -> None:
        steps: tuple[tuple[str, Callable[[], None]], ...] = (
            ("service:stop", self.ops.stop_service),
            (
                "link:restore",
                lambda: self.layout.publish_current(
                    previous,
                    _events(self.ops),
                    event="link:restore",
                ),
            ),
            ("database:restore", lambda: self._restore_database(record, backup)),
            ("candidate:remove", lambda: _remove_owned_tree(candidate)),
            ("staging:remove", lambda: None),
            ("service:start", self.ops.start_service),
            ("protocol:verify", lambda: _call_optional_or_event(self.ops, "verify_protocol")),
        )
        _attempt_recovery_steps(
            self.journal, record, steps, verify_storage=lambda: self.ops.verify_recovery_storage()
        )
        state = "needs_owner_recovery" if _recovery_failed(record) else "recovered"
        self.journal.finish(record, state, primary_error=_public_error(primary))

    def _restore_database(self, record: LifecycleRecord, backup: Path | None) -> None:
        if backup is None or not record.step_completed("backup:verify"):
            return
        method = getattr(self.ops, "restore_encrypted_backup", None)
        if method is None:
            raise InstallationError("encrypted backup restore unavailable")
        method(backup)

    def _candidate_path(self, version: str, *, mode: str) -> Path:
        candidate = self.layout.release_path(version)
        if mode == "repair" and candidate.exists():
            return self.layout.releases / f".{version}.{uuid4()}.repair"
        return candidate


class RepairCoordinator:
    def __init__(self, layout: ReleaseLayout, ops: DeploymentOps) -> None:
        self._upgrade = UpgradeCoordinator(layout, ops)

    def apply(self, bundle: Path, version: str = PHASE1_VERSION) -> str:
        return self._upgrade.repair(bundle, version)


class RecoveryCoordinator:
    def __init__(self, layout: ReleaseLayout, ops: DeploymentOps) -> None:
        self.layout = layout
        self.ops = ops
        self.journal = LifecycleJournal(layout)

    def resume(self, record_id: UUID) -> None:
        record = self.journal.load(record_id)
        if record.state not in {"started", "needs_owner_recovery", "recovered"}:
            raise InstallationError("lifecycle record is not recoverable")
        if record.mode in {"upgrade", "repair"}:
            steps = self._upgrade_recovery_steps(record)
        elif record.mode == "install":
            steps = self._install_recovery_steps(record)
        else:
            raise InstallationError("lifecycle record is not recoverable")

        _attempt_recovery_steps(
            self.journal,
            record,
            steps,
            verify_storage=(
                (lambda: self.ops.verify_recovery_storage())
                if record.mode in {"upgrade", "repair"}
                else None
            ),
        )
        state = "needs_owner_recovery" if _recovery_failed(record) else "recovered"
        self.journal.finish(record, state, primary_error=record.primary_error)
        if state == "needs_owner_recovery":
            raise InstallationError("lifecycle recovery needs owner recovery")

    def _upgrade_recovery_steps(
        self, record: LifecycleRecord
    ) -> tuple[tuple[str, Callable[[], None]], ...]:
        previous = Path(record.previous_current) if record.previous_current is not None else None
        backup = (
            Path(record.backup)
            if record.backup is not None and record.step_completed("backup:verify")
            else None
        )
        candidate = Path(record.candidate) if record.candidate is not None else None
        return (
            ("service:stop", self.ops.stop_service),
            ("link:restore", lambda: self._restore_link(previous)),
            ("database:restore", lambda: self._restore_database(backup)),
            ("candidate:remove", lambda: self._remove_tree(candidate)),
            ("staging:remove", lambda: self._remove_staging(record.version)),
            ("service:start", self.ops.start_service),
            ("protocol:verify", lambda: _call_optional_or_event(self.ops, "verify_protocol")),
        )

    def _install_recovery_steps(
        self, record: LifecycleRecord
    ) -> tuple[tuple[str, Callable[[], None]], ...]:
        candidate = (
            Path(record.candidate)
            if record.candidate is not None
            else self.layout.release_path(record.version)
        )
        return (
            ("service:stop", self.ops.stop_service),
            ("link:remove", lambda: _unlink_if_exists(self.layout.current)),
            ("candidate:remove", lambda: self._remove_tree(candidate)),
            ("staging:remove", lambda: self._remove_staging(record.version)),
            ("launch_agent:remove", lambda: _unlink_if_exists(self.layout.launch_agent)),
            ("installed_authority:remove", lambda: _event(self.ops, "installed_authority:remove")),
            ("backup_recipient:remove", lambda: _event(self.ops, "backup_recipient:remove")),
            ("household_ca:remove", lambda: _event(self.ops, "household_ca:remove")),
            ("audit_genesis:remove", lambda: _event(self.ops, "audit_genesis:remove")),
            ("database:remove", lambda: _unlink_if_exists(self.layout.database)),
            ("keychain:rollback", lambda: _event(self.ops, "keychain:rollback")),
            ("roots:rollback", lambda: _event(self.ops, "roots:rollback")),
        )

    def _restore_link(self, previous: Path | None) -> None:
        if previous is None:
            return
        self.layout.publish_current(previous, _events(self.ops), event="link:restore")

    def _restore_database(self, backup: Path | None) -> None:
        if backup is None:
            return
        method = getattr(self.ops, "restore_encrypted_backup", None)
        if method is None:
            raise InstallationError("encrypted backup restore unavailable")
        method(backup)

    def _remove_tree(self, path: Path | None) -> None:
        if path is not None:
            _remove_owned_tree(path)

    def _remove_staging(self, version: str) -> None:
        for stage in self.layout.releases.glob(f".{version}.*.staging"):
            _remove_owned_tree(stage)


class ProductionLifecycleOps:
    def __init__(self, layout: ReleaseLayout) -> None:
        self.layout = layout
        self._candidate_release: Path | None = None
        self._last_verified_backup: Path | None = None
        self._ownership_intent: OwnershipIntent | None = None

    def verify_candidate_bundle(self, bundle: Path, version: str, release: Path) -> None:
        _validate_version(version)
        bundle_path = Path(bundle)
        try:
            _verify_release_candidate_bundle(bundle_path, version)
        except (OSError, RuntimeError, ValueError, TypeError, PathSecurityError) as error:
            raise InstallationError("candidate verification failed") from error
        except InstallationError as error:
            raise InstallationError("candidate verification failed") from error
        _materialize_bundle(bundle_path, release)
        try:
            _verify_release_candidate_bundle(release, version)
        except (OSError, RuntimeError, ValueError, TypeError, PathSecurityError) as error:
            raise InstallationError("candidate verification failed") from error
        except InstallationError as error:
            raise InstallationError("candidate verification failed") from error
        self._candidate_release = release

    def install_launch_agent(self, path: Path) -> None:
        write_launchd_plist(self.layout, destination=path)

    def initialize_keychain_items(self) -> None:
        self._run_candidate_tuntunctl("authority", "keychain-init", "--json")

    def prepare_installation_ownership(
        self,
        preflight: object,
        claim: object,
        record_id: UUID,
    ) -> None:
        from tuntun_core.deploy.bootstrap_preflight import (
            VerifiedBootstrapPreflight as NativePreflight,
        )
        from tuntun_core.deploy.installation_ownership import prepare_installation_ownership
        from tuntun_core.deploy.native_bootstrap import BootstrapConsumptionClaim

        if type(preflight) is not NativePreflight or type(claim) is not BootstrapConsumptionClaim:
            raise InstallationError("ownership_verified_install_required")
        self._ownership_intent = prepare_installation_ownership(
            self.layout,
            preflight,
            claim,
            record_id,
        )

    def publish_installed_authority(self) -> None:
        self._run_candidate_tuntunctl("authority", "publish-installed", "--json")

    def reopen_installed_authority(self) -> None:
        self._run_candidate_tuntunctl("authority", "reopen-installed", "--json")

    def initialize_sqlcipher(self) -> None:
        from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider
        from tuntun_core.deploy.installation_ownership import (
            reconcile_original_installation,
            require_installed_ownership_ready,
        )

        original = self._ownership_intent
        if original is None:
            raise InstallationError("ownership_original_operation_required")
        invocation_id = uuid4()
        terminal: list[_InitializationTerminal] = []
        primary: BaseException | None = None
        try:
            self._run_candidate_tuntunctl(
                "storage",
                "sqlcipher-init",
                "--path",
                str(self.layout.database),
                "--json",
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
        try:
            key = MacOSKeychainSecretProvider().get("tuntun.database", "root-v1")
        except BaseException as key_error:
            if primary is not None:
                BaseException.add_note(primary, "ownership database key unavailable")
                raise primary.with_traceback(primary.__traceback__) from None
            raise key_error.with_traceback(key_error.__traceback__) from None
        if type(key) is not bytes or len(key) != 32:
            if primary is not None:
                BaseException.add_note(primary, "ownership database key unavailable")
                raise primary.with_traceback(primary.__traceback__) from None
            raise InstallationError("ownership_database_key_unavailable")
        if primary is not None:
            try:
                reconcile_original_installation(
                    self.layout,
                    key,
                    original,
                    terminal=terminal[0],
                    invocation_id=invocation_id,
                )
            except BaseException:
                BaseException.add_note(
                    primary, "ownership original initialization remains unresolved"
                )
                raise primary.with_traceback(primary.__traceback__) from None
            return
        _consume_initialization_terminal(terminal[0], original, self.layout.database, invocation_id)
        if require_installed_ownership_ready(self.layout, key) != original:
            raise InstallationError("ownership_initialization_scope_changed")

    def initialize_audit_genesis(self) -> None:
        self._run_candidate_tuntunctl("audit", "genesis", "--json")

    def initialize_household_ca(self) -> None:
        self._run_candidate_tuntunctl("authority", "household-ca-init", "--json")

    def initialize_backup_recipient(self) -> None:
        self._run_candidate_tuntunctl("storage", "backup-recipient-init", "--json")

    def verify_recovery_ceremony(self) -> None:
        self._run_candidate_tuntunctl("recovery", "verify-ceremony", "--json")

    def activate_privacy_shield(self) -> None:
        self._run_tuntunctl("privacy", "activate", "--reason", "packaging", "--json")

    def disable_new_provider_attempts(self) -> None:
        self._run_tuntunctl("providers", "disable-new", "--json")

    def drain_provider_calls(self) -> None:
        self._run_tuntunctl("providers", "drain", "--timeout-seconds", "30", "--json")

    def create_encrypted_backup(self, destination: Path) -> None:
        self._run_tuntunctl("storage", "backup", "--destination", str(destination), "--json")

    def verify_encrypted_backup(self, backup: Path) -> None:
        self._run_tuntunctl("storage", "verify-backup", "--backup", str(backup), "--json")
        self._last_verified_backup = backup

    def stop_service(self) -> None:
        self._launchctl("bootout")

    def start_service(self) -> None:
        self._launchctl("bootstrap")

    def migrate_storage(self) -> None:
        if self._last_verified_backup is None:
            raise InstallationError("verified backup unavailable for migration")
        self._run_tuntunctl(
            "storage",
            "migrate",
            "--backup",
            str(self._last_verified_backup),
            "--json",
        )

    def restore_encrypted_backup(self, backup: Path) -> None:
        fence_installation(self.layout.database, "rollback", uuid4())
        self._run_tuntunctl("storage", "restore", "--backup", str(backup), "--json")

    def verify_recovery_storage(self) -> None:
        from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider
        from tuntun_core.adapters.sqlcipher.restore_ownership import restore_with_sql_closure

        first = require_installation_fenced(self.layout.database)
        self._run_tuntunctl("storage", "verify-migration-graph", "--database-state", "--json")
        if require_installation_fenced(self.layout.database) != first:
            raise InstallationError("ownership recovery fence changed")
        try:
            key = MacOSKeychainSecretProvider().get("tuntun.database", "root-v1")
        except Exception:
            raise InstallationError("ownership_database_key_unavailable") from None
        if type(key) is not bytes or len(key) != 32:
            raise InstallationError("ownership_database_key_unavailable")
        restore_with_sql_closure(
            database=self.layout.database,
            key=key,
            operation_id=UUID(first.first_operation_id),
            publish=lambda: None,
        )
        if require_installation_fenced(self.layout.database) != first:
            raise InstallationError("ownership recovery fence changed")

    def verify_storage_compatibility(self) -> None:
        self._run_tuntunctl("storage", "probe", "--path", str(self.layout.database), "--json")

    def verify_candidate_storage_compatibility(self) -> None:
        self._run_candidate_tuntunctl(
            "storage",
            "probe",
            "--path",
            str(self.layout.database),
            "--json",
        )

    def verify_audit_compatibility(self) -> None:
        self._run_tuntunctl("audit", "verify", "--json")

    def verify_candidate_audit_compatibility(self) -> None:
        self._run_candidate_tuntunctl("audit", "verify", "--json")

    def verify_model_compatibility(self) -> None:
        self._run_tuntunctl("models", "verify")

    def verify_candidate_model_compatibility(self) -> None:
        self._run_candidate_tuntunctl("models", "verify")

    def verify_migration_graph(self) -> None:
        argv = ("storage", "verify-migration-graph", "--database-state", "--json")
        if self._candidate_release is not None and not os.path.lexists(self.layout.current):
            self._run_candidate_tuntunctl(*argv)
            return
        self._run_tuntunctl(*argv)

    def verify_candidate_migration_graph(self) -> None:
        self._run_candidate_tuntunctl("storage", "verify-migration-graph", "--json")

    def verify_candidate_protocol_compatibility(self) -> None:
        self._run_candidate_tuntunctl("service", "verify-protocol", "--candidate", "--json")

    def run_candidate_probe(self, probe: str) -> None:
        self._run_candidate_tuntunctl("service", "probe", probe, "--json")

    def check_readiness(self) -> bool:
        try:
            pid = self._launchd_pid()
            actual_executable = self._process_executable(pid)
            expected_executable = _current_runtime_executable_path(
                self.layout, "tuntun-core-service"
            )
            if actual_executable.resolve(strict=True) != expected_executable.resolve(strict=True):
                return False
            listeners = self._listener_inventory(pid)
            allowed_lan = _select_required_lan_listener(listeners)
            if allowed_lan is None:
                return False
            report = ReadinessChecker(
                allowed_private_lan_ip=allowed_lan,
                require_reachy=True,
            ).evaluate(
                listeners=listeners,
                reachy_available=self._reachy_available(),
            )
            if not report.ok:
                return False
            return all(self._probe_status(probe) for probe in _READINESS_PROBES)
        except (OSError, ValueError, InstallationError, PathSecurityError):
            return False

    def verify_protocol(self) -> None:
        self._run_tuntunctl("service", "verify-protocol", "--json")

    def verify_installed_preflight(self, mode: str = "verify-installed") -> None:
        if mode not in {"verify-installed", "upgrade", "repair"}:
            raise InstallationError("installed lifecycle command failed")
        self._run_tuntunctl(
            "doctor",
            "preflight",
            "--mode",
            mode,
            "--json",
            authority_mode=mode,
        )

    def run_service_runtime(self) -> None:
        executable = _open_current_runtime_executable(self.layout, "tuntun-core-service")
        os.set_inheritable(executable, True)
        descriptor_path = f"/dev/fd/{executable}"
        os.execve(
            descriptor_path,
            (descriptor_path, "--config", str(self.layout.config)),
            _runtime_environment(),
        )

    def _run_tuntunctl(self, *argv: str, authority_mode: str = "verify-installed") -> None:
        result = self._run_tuntunctl_allowing_failure(*argv, authority_mode=authority_mode)
        if result.returncode != 0:
            raise InstallationError("installed lifecycle command failed")

    def _run_tuntunctl_allowing_failure(
        self,
        *argv: str,
        authority_mode: str = "verify-installed",
    ) -> subprocess.CompletedProcess[str]:
        task1_result = _run_task1_trusted_installed_command(
            self.layout,
            ("tuntunctl", *argv),
            mode=authority_mode,
        )
        return _coerce_command_result(("tuntunctl", *argv), task1_result)

    def _run_candidate_tuntunctl(
        self,
        *argv: str,
        initialization: tuple[OwnershipIntent, Path, UUID] | None = None,
        terminal_observer: Callable[[_InitializationTerminal], None] | None = None,
    ) -> None:
        if self._candidate_release is None:
            raise InstallationError("candidate lifecycle command unavailable")
        executable_fd = _open_verified_relative_regular_file(
            self._candidate_release,
            PurePosixPath("bin/tuntunctl"),
            executable=True,
            owner_only=True,
        )
        extra_fds: tuple[int, ...] = ()
        command_argv = argv
        handed_off = False
        try:
            if _candidate_authority_bootstrap_required(argv):
                candidate_root_fd = _open_verified_directory(self._candidate_release)
                extra_fds = (candidate_root_fd,)
                command_argv = _candidate_authority_bootstrap_argv(
                    self._candidate_release,
                    candidate_root_fd=candidate_root_fd,
                    argv=argv,
                )
            handed_off = True
            result = _run_verified_runtime_command(
                executable_fd,
                command_argv,
                extra_fds=extra_fds,
                initialization=initialization,
                terminal_observer=terminal_observer,
            )
        finally:
            if not handed_off:
                with suppress(OSError):
                    os.close(executable_fd)
                for fd in extra_fds:
                    with suppress(OSError):
                        os.close(fd)
        if result.returncode != 0:
            raise InstallationError("candidate lifecycle command failed")

    def _launchctl(self, command: str) -> None:
        argv: tuple[str, ...]
        if command == "bootstrap":
            if self._launchctl_loaded():
                return
            argv = (
                "/bin/launchctl",
                "bootstrap",
                f"gui/{os.getuid()}",
                str(self.layout.launch_agent),
            )
        elif command == "bootout":
            if not self._launchctl_loaded():
                return
            argv = ("/bin/launchctl", "bootout", f"gui/{os.getuid()}/com.tuntun.core")
        else:
            raise ValueError("unsupported launchctl command")
        result = subprocess.run(argv, check=False, capture_output=True, text=True, timeout=30)
        loaded_after = self._launchctl_loaded()
        if command == "bootstrap" and (result.returncode != 0 or not loaded_after):
            raise InstallationError("launchd operation failed")
        if command == "bootout" and loaded_after:
            raise InstallationError("launchd operation failed")

    def _launchctl_loaded(self) -> bool:
        return self._launchctl_print().returncode == 0

    def _launchctl_print(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ("/bin/launchctl", "print", f"gui/{os.getuid()}/com.tuntun.core"),
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )

    def _launchd_pid(self) -> int:
        result = self._launchctl_print()
        if result.returncode != 0:
            raise InstallationError("launchd service unavailable")
        match = re.search(r"\bpid\s*=\s*(\d+)", result.stdout)
        if match is None:
            raise InstallationError("launchd service unavailable")
        pid = int(match.group(1))
        if pid <= 0:
            raise InstallationError("launchd service unavailable")
        return pid

    def _process_executable(self, pid: int) -> Path:
        result = subprocess.run(
            ("/bin/ps", "-p", str(pid), "-o", "comm="),
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode != 0 or not result.stdout.strip():
            raise InstallationError("launchd service unavailable")
        return Path(result.stdout.strip())

    def _listener_inventory(self, pid: int) -> tuple[str, ...]:
        result = subprocess.run(
            ("/usr/sbin/lsof", "-nP", "-a", "-p", str(pid), "-iTCP", "-sTCP:LISTEN"),
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode != 0:
            raise InstallationError("listener inventory unavailable")
        return tuple(
            line for line in result.stdout.splitlines() if line and not line.startswith("COMMAND ")
        )

    def _probe_status(self, probe: str) -> bool:
        result = self._run_tuntunctl_allowing_failure("service", "probe", probe, "--json")
        if result.returncode != 0:
            return False
        try:
            payload = json.loads(result.stdout or "{}")
        except json.JSONDecodeError:
            return False
        return isinstance(payload, dict) and payload.get("ok") is True

    def _reachy_available(self) -> bool | None:
        result = self._run_tuntunctl_allowing_failure("service", "probe", "reachy", "--json")
        if result.returncode != 0:
            return None
        try:
            payload = json.loads(result.stdout or "{}")
        except json.JSONDecodeError:
            return None
        available = payload.get("available") if isinstance(payload, dict) else None
        return available if type(available) is bool else None


def production_clean_install(
    *,
    candidate_dir: Path,
    authorization_path: Path,
    owner_trust_path: Path,
    owner_presence_receipt_path: Path,
    home: Path,
) -> Path:
    preflight = production_clean_bootstrap_preflight(
        candidate_dir=candidate_dir,
        authorization_path=authorization_path,
        owner_trust_path=owner_trust_path,
        owner_presence_receipt_path=owner_presence_receipt_path,
        home=home,
    )
    _verify_candidate_code_signature(candidate_dir)
    layout = ReleaseLayout.for_home(home)
    return Installer(layout, ProductionLifecycleOps(layout)).install_verified(
        Path(candidate_dir),
        PHASE1_VERSION,
        preflight,
    )


def production_clean_bootstrap_preflight(
    *,
    candidate_dir: Path,
    authorization_path: Path,
    owner_trust_path: Path,
    owner_presence_receipt_path: Path,
    home: Path,
) -> object:
    _ = (candidate_dir, authorization_path, owner_trust_path, owner_presence_receipt_path, home)
    try:
        module = import_module("tuntun_core.deploy.bootstrap_preflight")
    except ModuleNotFoundError as error:
        raise InstallationError("native bootstrap unavailable") from error
    task1_preflight = getattr(module, "production_clean_bootstrap_preflight", None)
    if not callable(task1_preflight):
        raise InstallationError("native bootstrap unavailable")
    try:
        result = task1_preflight(
            candidate_dir=candidate_dir,
            authorization_path=authorization_path,
            owner_trust_path=owner_trust_path,
            owner_presence_receipt_path=owner_presence_receipt_path,
            home=home,
        )
    except Exception as error:
        raise InstallationError("native bootstrap unavailable") from error
    try:
        _validate_verified_preflight(bundle=candidate_dir, version=PHASE1_VERSION, preflight=result)
    except InstallationError as error:
        raise InstallationError("native bootstrap unavailable") from error
    return result


def run_installed_service(layout: ReleaseLayout) -> None:
    ProductionLifecycleOps(layout).run_service_runtime()


def run_production_service_runtime(config: Path) -> int:
    from .runtime_control import run_production_service_runtime as run_runtime

    return run_runtime(config)


def service_main(argv: Sequence[str] | None = None) -> int:
    parser = _service_parser()
    args = parser.parse_args(argv)
    config = Path(args.config)
    try:
        _lstat_no_follow_owned(config, owner_only=True)
        return run_production_service_runtime(config)
    except (InstallationError, PathSecurityError, OSError, PermissionError, ValueError):
        print("production service runtime unavailable", file=sys.stderr)
        return 70


def owner_home() -> Path:
    home = pwd.getpwuid(os.getuid()).pw_dir
    if not home:
        raise InstallationError("owner home unavailable")
    return Path(home)


def render_launchd_plist(layout: ReleaseLayout) -> dict[str, object]:
    return {
        "Label": "com.tuntun.core",
        "ProgramArguments": [
            str(layout.current / "bin/tuntun-core-service"),
            "--config",
            str(layout.config),
        ],
        "RunAtLoad": True,
        "KeepAlive": True,
        "ThrottleInterval": 10,
        "WorkingDirectory": str(layout.current),
        "StandardOutPath": str(layout.logs / "core.out.log"),
        "StandardErrorPath": str(layout.logs / "core.err.log"),
        "SoftResourceLimits": {
            "Core": 0,
            "NumberOfFiles": 1024,
            "NumberOfProcesses": 128,
        },
    }


def write_launchd_plist(layout: ReleaseLayout, destination: Path | None = None) -> Path:
    target = destination or layout.launch_agent
    _ensure_private_dir(target.parent)
    temp = target.with_name(f".{target.name}.{secrets.token_hex(8)}.tmp")
    with _exclusive_regular_file(temp, 0o600) as fd, os.fdopen(fd, "wb") as handle:
        plistlib.dump(render_launchd_plist(layout), handle, sort_keys=True)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, target)
    _fsync_dir(target.parent)
    return target


def _service_parser() -> Any:
    import argparse

    parser = argparse.ArgumentParser(prog="tuntun-core-service")
    parser.add_argument("--config", required=True)
    return parser


def _validate_verified_preflight(
    *,
    bundle: Path,
    version: str,
    preflight: object,
) -> None:
    if type(preflight) is VerifiedBootstrapPreflight:
        if (
            preflight not in _ISSUED_LOCAL_BOOTSTRAP_PREFLIGHTS
            or preflight.authority_kind != "one_use_bootstrap"
            or preflight.report.ok is not True
        ):
            raise InstallationError("trusted bootstrap unavailable")
        preflight._seal.verify_read_only(
            bundle=bundle,
            version=version,
            nonce=preflight.approval.nonce,
        )
        return
    if not _is_task1_issued_bootstrap_preflight(preflight):
        _ = version
        raise InstallationError("trusted bootstrap unavailable")
    _verify_task1_preflight_commitment(bundle=bundle, preflight=preflight)


def _is_task1_issued_bootstrap_preflight(preflight: object) -> bool:
    try:
        module = import_module("tuntun_core.deploy.bootstrap_preflight")
    except ModuleNotFoundError:
        return False
    checker = getattr(module, "_is_issued_bootstrap_preflight", None)
    if callable(checker):
        try:
            return checker(preflight) is True
        except Exception:
            return False
    task1_type = getattr(module, "VerifiedBootstrapPreflight", None)
    return task1_type is not None and type(preflight) is task1_type


def _claim_bootstrap_and_consume(
    *,
    layout: ReleaseLayout,
    bundle: Path,
    version: str,
    preflight: object,
) -> native_bootstrap.BootstrapConsumptionClaim | None:
    if type(preflight) is VerifiedBootstrapPreflight:
        _write_local_bootstrap_consumption_claim(layout, bundle, version, preflight)
        preflight._seal.consume(
            bundle=bundle,
            version=version,
            nonce=preflight.approval.nonce,
        )
        return None
    try:
        from tuntun_core.deploy.bootstrap_preflight import (
            VerifiedBootstrapPreflight as NativePreflight,
        )
        from tuntun_core.deploy.bootstrap_preflight import (
            consume_verified_bootstrap_preflight,
        )

        if type(preflight) is not NativePreflight:
            raise RuntimeError("trusted bootstrap unavailable")
        return consume_verified_bootstrap_preflight(
            preflight,
            installer_id="installer:phase1-task2",
        )
    except Exception as error:
        raise InstallationError("trusted bootstrap unavailable") from error


def _write_local_bootstrap_consumption_claim(
    layout: ReleaseLayout,
    bundle: Path,
    version: str,
    preflight: VerifiedBootstrapPreflight,
) -> None:
    nonce = preflight.approval.nonce
    claim_path = layout.bootstrap_claims / (
        hashlib.sha256(nonce.encode("utf-8")).hexdigest() + ".json"
    )
    body = {
        "schema_version": "tuntun.bootstrap-consumption-claim.v1",
        "installer_id": "installer:phase1-task2",
        "one_use_nonce": nonce,
        "target_id": preflight.approval.target_id,
        "candidate_version": version,
        "bundle_sha256": _digest_bundle(bundle),
        "candidate_sha256": preflight.approval.candidate_sha256,
        "source_policy_sha256": preflight.approval.source_policy_sha256,
        "report_sha256": _digest_preflight_result(preflight),
    }
    raw = json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n"
    try:
        _ensure_private_dir(claim_path.parent)
        with _exclusive_regular_file(claim_path, 0o600) as fd:
            written = 0
            while written < len(raw):
                written += os.write(fd, raw[written:])
            os.fsync(fd)
        _fsync_dir(claim_path.parent)
        reopened = _open_verified_regular_file(claim_path, executable=False, owner_only=True)
        try:
            if os.read(reopened, len(raw) + 1) != raw:
                raise RuntimeError
        finally:
            os.close(reopened)
    except FileExistsError as error:
        raise InstallationError("trusted bootstrap unavailable") from error
    except (OSError, RuntimeError, PathSecurityError) as error:
        with suppress(OSError):
            claim_path.unlink()
        raise InstallationError("trusted bootstrap unavailable") from error


def _digest_preflight_result(preflight: object) -> str:
    payload = {
        "authority_kind": _preflight_authority_kind(preflight),
        "approval": {
            "nonce": _preflight_nonce(preflight),
            "target_id": _preflight_target_id(preflight),
            "candidate_sha256": _preflight_candidate_sha256(preflight),
            "source_policy_sha256": _preflight_source_policy_sha256(preflight),
        },
        "report": {
            "ok": _preflight_report_ok(preflight),
            "checks": _preflight_report_checks(preflight),
        },
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _attempt_install_recovery_steps(
    journal: LifecycleJournal,
    record: LifecycleRecord,
    steps: Sequence[tuple[str, Callable[[], None]]],
) -> None:
    if record.mode != "install":
        raise InstallationError("ownership_install_recovery_required")
    fence_error: BaseException | None = None
    try:
        fence_installation(journal.layout.database, "failed_install", record.record_id)
    except BaseException as error:
        fence_error = error
        journal.mark_recovery(record, "ownership:close", ok=False, error=_public_error(error))
    else:
        journal.mark_recovery(record, "ownership:close", ok=True, error=None)
    dependent = {
        "database:remove",
        "keychain:rollback",
        "roots:rollback",
        "installed_authority:remove",
        "backup_recipient:remove",
        "household_ca:remove",
        "audit_genesis:remove",
        "link:restore",
        "database:restore",
        "service:start",
        "protocol:verify",
    }
    for name, operation in steps:
        if name in dependent:
            try:
                if fence_error is not None:
                    raise InstallationError("ownership recovery closure unavailable")
                require_installation_fenced(journal.layout.database)
            except BaseException as error:
                journal.mark_recovery(record, name, ok=False, error=_public_error(error))
                continue
        if _recovery_completed(record, name):
            if name in dependent:
                # The inverse already completed; its current fence prerequisite
                # has just been revalidated above. Clear a later gate failure
                # without executing the destructive inverse a second time.
                journal.mark_recovery(record, name, ok=True, error=None)
            continue
        try:
            operation()
        except BaseException as error:
            journal.mark_recovery(record, name, ok=False, error=_public_error(error))
        else:
            journal.mark_recovery(record, name, ok=True, error=None)
    try:
        if fence_error is not None:
            raise InstallationError("ownership recovery closure unavailable")
        require_installation_fenced(journal.layout.database)
    except BaseException as error:
        journal.mark_recovery(record, "ownership:close", ok=False, error=_public_error(error))


def _attempt_recovery_steps(
    journal: LifecycleJournal,
    record: LifecycleRecord,
    steps: Sequence[tuple[str, Callable[[], None]]],
    *,
    verify_storage: Callable[[], None] | None = None,
) -> None:
    if record.mode == "install":
        _attempt_install_recovery_steps(journal, record, steps)
        return
    if record.mode not in {"upgrade", "repair"}:
        raise InstallationError("previous release recovery required")

    attempted: dict[str, tuple[bool, str | None]] = {}

    def mark(name: str, error: BaseException | None = None) -> None:
        result = (error is None, _public_error(error) if error is not None else None)
        if attempted.get(name) != result:
            journal.mark_recovery(record, name, ok=result[0], error=result[1])
            attempted[name] = result

    fence_error: BaseException | None = None
    try:
        fence_installation(journal.layout.database, "rollback", record.record_id)
    except BaseException as error:
        fence_error = error
    mark("ownership:close", fence_error)

    def require_fence() -> None:
        if fence_error is not None:
            raise InstallationError("ownership recovery closure unavailable")
        require_installation_fenced(journal.layout.database)

    def require_previous() -> None:
        if record.previous_current is None:
            raise InstallationError("previous release recovery target unavailable")
        previous = Path(record.previous_current)
        _validate_record_path(previous, journal.layout.releases, expect_directory=True)
        if _current_release_path(journal.layout) != previous:
            raise InstallationError("previous release recovery target changed")

    def storage_gate() -> BaseException | None:
        try:
            require_fence()
            require_previous()
            if (
                record.backup is not None
                and record.step_completed("backup:verify")
                and not _recovery_completed(record, "database:restore")
            ):
                raise InstallationError("verified backup recovery incomplete")
            if verify_storage is None:
                raise InstallationError("recovery storage verification unavailable")
            verify_storage()
            require_previous()
            require_fence()
        except BaseException as error:
            mark("storage:verify", error)
            return error
        mark("storage:verify")
        return None

    for name, operation in steps:
        completed = _recovery_completed(record, name)
        try:
            if name == "link:restore":
                require_fence()
                if not completed:
                    operation()
                require_previous()
            elif name == "database:restore":
                require_fence()
                require_previous()
                if not completed:
                    operation()
                    # Persist the child effect before any fallible validity check.
                    # Later False entries must never make an acknowledged restore replay.
                    mark(name)
                gate_error = storage_gate()
                if gate_error is not None:
                    raise gate_error
            elif name in {"service:start", "protocol:verify"}:
                gate_error = storage_gate()
                if gate_error is not None:
                    raise gate_error
                if not completed:
                    operation()
            elif completed:
                continue
            else:
                operation()
        except BaseException as error:
            mark(name, error)
        else:
            mark(name)

    final_error = storage_gate()
    for name in ("database:restore", "service:start", "protocol:verify"):
        if final_error is not None or _recovery_completed(record, name):
            mark(name, final_error)


def _recovery_completed(record: LifecycleRecord, name: str) -> bool:
    return any(
        item.get("name") == name
        and item.get("state", "attempted") != "planned"
        and item.get("ok") is True
        for item in record.recovery
    )


def _recovery_failed(record: LifecycleRecord) -> bool:
    latest: dict[str, bool] = {}
    for item in record.recovery:
        if item.get("state", "attempted") == "planned":
            continue
        latest[str(item.get("name"))] = item.get("ok") is True
    return any(ok is False for ok in latest.values())


def _preflight_approval(preflight: object) -> object:
    approval = getattr(preflight, "approval", None)
    if approval is None:
        raise InstallationError("trusted bootstrap unavailable")
    return approval


def _preflight_authority_kind(preflight: object) -> str:
    authority_kind = getattr(preflight, "authority_kind", None)
    if authority_kind != "one_use_bootstrap":
        raise InstallationError("trusted bootstrap unavailable")
    return "one_use_bootstrap"


def _preflight_report_ok(preflight: object) -> bool:
    report = getattr(preflight, "report", None)
    if getattr(report, "ok", None) is not True:
        raise InstallationError("trusted bootstrap unavailable")
    return True


def _preflight_report_checks(preflight: object) -> tuple[str, ...]:
    report = getattr(preflight, "report", None)
    checks = getattr(report, "checks", ())
    if type(checks) is tuple and all(type(item) is str for item in checks):
        return checks
    if type(checks) is list and all(type(item) is str for item in checks):
        return tuple(checks)
    if type(checks) is tuple and all(
        all(hasattr(item, attribute) for attribute in ("check_id", "passed", "reason"))
        for item in checks
    ):
        return tuple(f"{item.check_id}:{item.passed}:{item.reason}" for item in checks)
    raise InstallationError("trusted bootstrap unavailable")


def _preflight_nonce(preflight: object) -> str:
    approval = _preflight_approval(preflight)
    nonce = getattr(approval, "nonce", None)
    if nonce is None:
        nonce = getattr(approval, "one_use_nonce", None)
    if type(nonce) is not str or not nonce:
        raise InstallationError("trusted bootstrap unavailable")
    return nonce


def _preflight_target_id(preflight: object) -> str:
    target_id = getattr(_preflight_approval(preflight), "target_id", None)
    if type(target_id) is not str or not target_id.startswith("target:"):
        raise InstallationError("trusted bootstrap unavailable")
    return target_id


def _preflight_candidate_sha256(preflight: object) -> str:
    approval = _preflight_approval(preflight)
    candidate_sha256 = getattr(approval, "candidate_sha256", None)
    if candidate_sha256 is None:
        candidate_sha256 = getattr(approval, "candidate_manifest_sha256", None)
    try:
        _require_sha256(str(candidate_sha256), "candidate_sha256")
    except ValueError as error:
        raise InstallationError("trusted bootstrap unavailable") from error
    return str(candidate_sha256)


def _preflight_source_policy_sha256(preflight: object) -> str:
    source_policy_sha256 = getattr(_preflight_approval(preflight), "source_policy_sha256", None)
    try:
        _require_sha256(str(source_policy_sha256), "source_policy_sha256")
    except ValueError as error:
        raise InstallationError("trusted bootstrap unavailable") from error
    return str(source_policy_sha256)


def _string_preflight_field(value: object, name: str) -> str:
    field = getattr(value, name, None)
    if type(field) is not str or not field:
        raise InstallationError("trusted owner target unavailable")
    return field


def _bytes_preflight_field(value: object, name: str) -> bytes:
    field = getattr(value, name, None)
    if type(field) is not bytes or not field:
        raise InstallationError("trusted owner target unavailable")
    return field


def _int_preflight_field(value: object, name: str) -> int:
    field = getattr(value, name, None)
    if isinstance(field, bool) or type(field) is not int:
        raise InstallationError("trusted owner target unavailable")
    return field


def _verify_task1_preflight_commitment(
    *,
    bundle: Path,
    preflight: object,
    require_candidate_root: bool = True,
) -> None:
    _preflight_authority_kind(preflight)
    _preflight_report_ok(preflight)
    approval = _preflight_approval(preflight)
    manifest_sha256 = _preflight_candidate_sha256(preflight)
    _preflight_nonce(preflight)
    _preflight_target_id(preflight)
    source_policy_sha256 = _preflight_source_policy_sha256(preflight)
    candidate_commit = getattr(approval, "candidate_commit", None)
    candidate_tree = getattr(approval, "candidate_tree", None)
    if not _is_git_object_id(candidate_commit) or not _is_git_object_id(candidate_tree):
        raise InstallationError("trusted bootstrap unavailable")
    candidate = getattr(preflight, "candidate", None)
    candidate_root = Path(getattr(candidate, "root", bundle))
    if require_candidate_root and candidate_root != Path(bundle):
        raise InstallationError("trusted bootstrap unavailable")
    manifest_path = Path(getattr(candidate, "manifest_path", bundle / "release-manifest.json"))
    expected_manifest_path = Path(bundle) / "release-manifest.json"
    if require_candidate_root and manifest_path != expected_manifest_path:
        raise InstallationError("trusted bootstrap unavailable")
    try:
        verified_manifest = manifest_path if require_candidate_root else expected_manifest_path
        if _digest_file(verified_manifest) != manifest_sha256:
            raise InstallationError("trusted bootstrap unavailable")
    except (OSError, PathSecurityError) as error:
        raise InstallationError("trusted bootstrap unavailable") from error
    if getattr(candidate, "manifest_file_sha256", manifest_sha256) != manifest_sha256:
        raise InstallationError("trusted bootstrap unavailable")
    seal = getattr(preflight, "verification_seal", None)
    if seal is None:
        raise InstallationError("trusted bootstrap unavailable")
    if (
        getattr(seal, "candidate_commit", None) != candidate_commit
        or getattr(seal, "candidate_tree", None) != candidate_tree
        or getattr(seal, "candidate_manifest_sha256", None) != manifest_sha256
        or getattr(seal, "source_policy_sha256", None) != source_policy_sha256
    ):
        raise InstallationError("trusted bootstrap unavailable")
    if require_candidate_root and Path(getattr(seal, "candidate_root", bundle)) != Path(bundle):
        raise InstallationError("trusted bootstrap unavailable")


def _is_git_object_id(value: object) -> bool:
    return (
        type(value) is str
        and len(value) == 40
        and all(character in "0123456789abcdef" for character in value)
    )


def _ensure_private_dir(path: Path) -> None:
    if os.path.lexists(path):
        stat_result = _lstat_no_follow_owned(path, owner_only=False)
        if not stat.S_ISDIR(stat_result.st_mode):
            raise PathSecurityError("managed path is not a directory")
        snapshot = ManagedPathSnapshot.capture_directory(path, owner_only=False)
        if snapshot.mode != 0o700:
            path.chmod(0o700)
        repaired = ManagedPathSnapshot.capture_directory(path)
        if repaired.device != snapshot.device or repaired.inode != snapshot.inode:
            raise PathSecurityError("managed path changed during operation")
        repaired.verify()
        return
    path.mkdir(parents=True, mode=0o700)
    snapshot = ManagedPathSnapshot.capture_directory(path)
    if snapshot.mode != 0o700:
        path.chmod(0o700)
        ManagedPathSnapshot.capture_directory(path).verify()


def _lstat_managed(path: Path, *, owner_uid: int | None = None) -> os.stat_result:
    return _lstat_no_follow_owned(path, owner_uid=owner_uid, owner_only=True)


def _lstat_no_follow_owned(
    path: Path,
    *,
    owner_uid: int | None = None,
    owner_only: bool,
) -> os.stat_result:
    try:
        result = os.lstat(path)
    except FileNotFoundError as error:
        raise PathSecurityError("managed path unavailable") from error
    if stat.S_ISLNK(result.st_mode):
        raise PathSecurityError("managed path is a symlink")
    expected_uid = os.getuid() if owner_uid is None else owner_uid
    if result.st_uid != expected_uid:
        raise PathSecurityError("managed path owner mismatch")
    if owner_only and stat.S_IMODE(result.st_mode) & 0o077:
        raise PathSecurityError("managed path is not owner-only")
    return result


def _exclusive_regular_file(path: Path, mode: int) -> _FileDescriptorContext:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags, mode)
    stat_result = os.fstat(fd)
    if not stat.S_ISREG(stat_result.st_mode) or stat_result.st_nlink != 1:
        os.close(fd)
        raise PathSecurityError("managed file is not a single-link regular file")
    if stat_result.st_uid != os.getuid():
        os.close(fd)
        raise PathSecurityError("managed path owner mismatch")
    return _FileDescriptorContext(fd)


class _FileDescriptorContext:
    def __init__(self, fd: int) -> None:
        self._fd = fd

    def __enter__(self) -> int:
        return self._fd

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        if self._fd >= 0:
            with suppress(OSError):
                os.close(self._fd)
            self._fd = -1


def _fsync_dir(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _validate_version(version: str) -> None:
    if _VERSION_PATTERN.fullmatch(version) is None:
        raise ValueError("unsupported phase1 release version")


def _require_child(path: Path, parent: Path) -> None:
    try:
        path.relative_to(parent)
    except ValueError as error:
        raise PathSecurityError("managed path escaped root") from error


def _events(ops: DeploymentOps) -> MutableSequence[str] | None:
    events = getattr(ops, "events", None)
    if isinstance(events, list):
        return events
    return None


def _event(ops: DeploymentOps, event: str) -> None:
    events = _events(ops)
    if events is not None:
        events.append(event)


def _record(events: MutableSequence[str] | None, event: str) -> None:
    if events is not None:
        events.append(event)


def _is_rfc1918(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if not isinstance(address, ipaddress.IPv4Address):
        return False
    return any(address in network for network in _RFC1918_NETWORKS)


def _parse_listener(line: str) -> tuple[str, int] | None:
    if not line:
        return None
    match = _LISTENER_PATTERN.search(line)
    if match is None:
        return None
    port = int(match.group("port"))
    if port < 1 or port > 65535:
        raise ValueError("listener port out of range")
    host = match.group("host")
    bracketed = match.group("bracketed")
    return (f"[{bracketed}]" if bracketed is not None else host, port)


def _listener_label(line: str) -> str:
    return "empty" if line == "" else "line"


def _require_sha256(value: str, field_name: str) -> None:
    if len(value) != 64 or any(character not in "0123456789abcdef" for character in value):
        raise ValueError(f"{field_name} must be a lowercase sha256 digest")


def _digest_bundle(bundle: Path) -> str:
    if bundle.is_file():
        return _digest_file(bundle)
    if bundle.is_dir():
        digest = hashlib.sha256()
        for path in sorted(bundle.rglob("*")):
            stat_result = _lstat_no_follow_owned(path, owner_only=False)
            relative = path.relative_to(bundle).as_posix()
            digest.update(relative.encode("utf-8") + b"\0")
            if stat.S_ISDIR(stat_result.st_mode):
                digest.update(b"dir\0")
                continue
            if not stat.S_ISREG(stat_result.st_mode) or stat_result.st_nlink != 1:
                raise PathSecurityError("managed file is not a single-link regular file")
            digest.update(
                b"executable\0" if stat.S_IMODE(stat_result.st_mode) & 0o111 else b"file\0"
            )
            digest.update(_digest_file(path).encode("ascii") + b"\0")
        return digest.hexdigest()
    raise InstallationError("candidate bundle unavailable")


def _digest_file(path: Path) -> str:
    stat_result = _lstat_no_follow_owned(path, owner_only=False)
    if not stat.S_ISREG(stat_result.st_mode) or stat_result.st_nlink != 1:
        raise PathSecurityError("managed file is not a single-link regular file")
    if stat_result.st_size > _MAX_BUNDLE_FILE_BYTES:
        raise InstallationError("candidate bundle exceeds size limit")
    digest = hashlib.sha256()
    fd = _open_verified_regular_file(path, executable=False, owner_only=False)
    with os.fdopen(fd, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _materialize_bundle(bundle: Path, release: Path) -> None:
    if release.exists():
        raise InstallationError("candidate release already exists")
    if bundle.is_dir():
        _copy_bundle_directory(bundle, release)
        return
    if bundle.is_file():
        _extract_tar_bundle(bundle, release)
        return
    raise InstallationError("candidate bundle unavailable")


def _verify_release_candidate_bundle(bundle: Path, version: str) -> None:
    bundle_path = Path(bundle)
    if bundle_path.is_dir():
        _verify_release_candidate_directory(bundle_path, version)
        return
    if bundle_path.is_file():
        stage = Path(tempfile.mkdtemp(prefix="tuntun-candidate-verify-"))
        try:
            with _open_tar(bundle_path) as archive:
                for member in archive:
                    _extract_tar_member(archive, member, stage)
            _verify_release_candidate_directory(stage, version)
        finally:
            _remove_owned_tree(stage)
        return
    raise InstallationError("candidate bundle unavailable")


def _verify_release_candidate_directory(root: Path, version: str) -> None:
    candidate = native_bootstrap.read_candidate_manifest(root)
    if candidate.manifest.candidate_version != version:
        raise RuntimeError("candidate version mismatch")
    launcher = _candidate_child(
        root,
        PurePosixPath(candidate.manifest.native_bootstrap_launcher_path),
    )
    if _digest_file(launcher) != candidate.manifest.native_bootstrap_launcher_sha256:
        raise RuntimeError("candidate launcher hash mismatch")
    source_policy = root / native_bootstrap.PREFLIGHT_SOURCE_POLICY_RELATIVE_PATH
    _require_child(source_policy, root)
    if _digest_file(source_policy) != candidate.manifest.source_policy_sha256:
        raise RuntimeError("candidate source policy hash mismatch")
    _verify_manifest_bound_runtime_entrypoints(root, candidate.manifest.runtime_entrypoints)
    for relative in _REQUIRED_CANDIDATE_SBOMS:
        _verify_candidate_sbom(_candidate_child(root, PurePosixPath(relative)))


def _verify_manifest_bound_runtime_entrypoints(
    root: Path,
    entrypoints: Sequence[native_bootstrap.ReleaseRuntimeEntrypoint],
) -> None:
    for entrypoint in entrypoints:
        fd = _open_verified_relative_regular_file(
            root,
            PurePosixPath(entrypoint.path),
            executable=True,
            owner_only=False,
        )
        try:
            stat_result = os.fstat(fd)
            if stat_result.st_size != entrypoint.size:
                raise RuntimeError("candidate entrypoint unavailable")
            if _digest_fd_exact(fd, entrypoint.size) != entrypoint.sha256:
                raise RuntimeError("candidate entrypoint hash mismatch")
        finally:
            os.close(fd)


def _candidate_child(root: Path, relative: PurePosixPath) -> Path:
    if relative.is_absolute() or ".." in relative.parts or "." in relative.parts:
        raise PathSecurityError("candidate archive path escaped root")
    child = root / Path(*relative.parts)
    _require_child(child, root)
    return child


def _open_verified_relative_regular_file(
    root: Path,
    relative: PurePosixPath,
    *,
    executable: bool,
    owner_only: bool,
) -> int:
    if (
        relative.is_absolute()
        or not relative.parts
        or ".." in relative.parts
        or "." in relative.parts
    ):
        raise PathSecurityError("candidate archive path escaped root")
    root_fd = _open_verified_directory(root, owner_only=owner_only)
    try:
        return _open_verified_relative_regular_file_from_dir_fd(
            root_fd,
            relative.parts,
            executable=executable,
            owner_only=owner_only,
        )
    finally:
        os.close(root_fd)


def _open_verified_relative_regular_file_from_dir_fd(
    root_fd: int,
    parts: Sequence[str],
    *,
    executable: bool,
    owner_only: bool,
) -> int:
    if not parts or any(part in {"", ".", ".."} or "/" in part for part in parts):
        raise PathSecurityError("candidate archive path escaped root")
    parent_fd = os.dup(root_fd)
    try:
        for directory_name in parts[:-1]:
            child_fd = _open_verified_child_directory(
                parent_fd,
                directory_name,
                owner_only=owner_only,
            )
            os.close(parent_fd)
            parent_fd = child_fd
        fd = _open_verified_child_regular_file(
            parent_fd,
            parts[-1],
            executable=executable,
            owner_only=owner_only,
        )
    finally:
        os.close(parent_fd)
    return fd


def _open_verified_child_directory(parent_fd: int, name: str, *, owner_only: bool) -> int:
    flags = os.O_RDONLY
    if hasattr(os, "O_DIRECTORY"):
        flags |= os.O_DIRECTORY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(name, flags, dir_fd=parent_fd)
    try:
        stat_result = os.fstat(fd)
        named = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        if (
            stat_result.st_dev != named.st_dev
            or stat_result.st_ino != named.st_ino
            or stat_result.st_mode != named.st_mode
        ):
            raise PathSecurityError("managed path changed during operation")
        if not stat.S_ISDIR(stat_result.st_mode):
            raise PathSecurityError("managed path is not a directory")
        if stat_result.st_uid != os.getuid():
            raise PathSecurityError("managed path owner mismatch")
        if owner_only and stat.S_IMODE(stat_result.st_mode) & 0o077:
            raise PathSecurityError("managed path is not owner-only")
    except BaseException:
        os.close(fd)
        raise
    return fd


def _open_verified_child_regular_file(
    parent_fd: int,
    name: str,
    *,
    executable: bool,
    owner_only: bool,
) -> int:
    flags = os.O_RDONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(name, flags, dir_fd=parent_fd)
    try:
        stat_result = os.fstat(fd)
        named = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        if (
            stat_result.st_dev != named.st_dev
            or stat_result.st_ino != named.st_ino
            or stat_result.st_mode != named.st_mode
        ):
            raise PathSecurityError("managed path changed during operation")
        if not stat.S_ISREG(stat_result.st_mode) or stat_result.st_nlink != 1:
            raise PathSecurityError("managed file is not a single-link regular file")
        if stat_result.st_uid != os.getuid():
            raise PathSecurityError("managed path owner mismatch")
        if owner_only and stat.S_IMODE(stat_result.st_mode) & 0o077:
            raise PathSecurityError("managed path is not owner-only")
        if executable and stat.S_IMODE(stat_result.st_mode) & 0o111 == 0:
            raise InstallationError("installed runtime unavailable")
        if stat_result.st_size > _MAX_BUNDLE_FILE_BYTES:
            raise InstallationError("candidate bundle exceeds size limit")
    except BaseException:
        os.close(fd)
        raise
    return fd


def _digest_fd_exact(fd: int, expected_size: int) -> str:
    digest = hashlib.sha256()
    offset = 0
    remaining = expected_size
    while remaining:
        chunk = os.pread(fd, min(remaining, 1024 * 1024), offset)
        if not chunk:
            raise PathSecurityError("managed file changed during operation")
        digest.update(chunk)
        offset += len(chunk)
        remaining -= len(chunk)
    if os.pread(fd, 1, offset):
        raise PathSecurityError("managed file changed during operation")
    return digest.hexdigest()


def _verify_candidate_sbom(path: Path) -> None:
    raw = _read_verified_candidate_file(path, max_bytes=_MAX_SBOM_BYTES)
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as error:
        raise RuntimeError("candidate SBOM unavailable") from error
    if (
        not isinstance(value, dict)
        or value.get("bomFormat") != "CycloneDX"
        or type(value.get("specVersion")) is not str
        or isinstance(value.get("version"), bool)
        or type(value.get("version")) is not int
    ):
        raise RuntimeError("candidate SBOM unavailable")


def _read_verified_candidate_file(path: Path, *, max_bytes: int) -> bytes:
    stat_result = _lstat_no_follow_owned(path, owner_only=False)
    if not stat.S_ISREG(stat_result.st_mode) or stat_result.st_nlink != 1:
        raise PathSecurityError("candidate file is not a single-link regular file")
    if stat_result.st_size > max_bytes:
        raise InstallationError("candidate bundle exceeds size limit")
    fd = _open_verified_regular_file(path, executable=False, owner_only=False)
    with os.fdopen(fd, "rb") as handle:
        raw = handle.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise InstallationError("candidate bundle exceeds size limit")
    return raw


def _copy_bundle_directory(source: Path, release: Path) -> None:
    source_snapshot = ManagedPathSnapshot.capture_directory(source, owner_only=False)
    stage = release.with_name(f".{release.name}.{secrets.token_hex(8)}.staging")
    try:
        _safe_copy_tree(source, stage)
        source_snapshot.verify()
        ManagedPathSnapshot.capture_directory(stage)
        os.replace(stage, release)
        ManagedPathSnapshot.capture_directory(release).verify()
        _fsync_dir(release.parent)
    except BaseException:
        if stage.exists():
            _remove_owned_tree(stage)
        raise


def _extract_tar_bundle(bundle: Path, release: Path) -> None:
    stage = release.with_name(f".{release.name}.{secrets.token_hex(8)}.staging")
    _ensure_private_dir(stage)
    try:
        with _open_tar(bundle) as archive:
            for member in archive:
                _extract_tar_member(archive, member, stage)
        os.replace(stage, release)
        ManagedPathSnapshot.capture_directory(release).verify()
        _fsync_dir(release.parent)
    except BaseException:
        if stage.exists():
            shutil.rmtree(stage)
        raise


def _verify_staged_release_commitment(
    candidate: Path,
    preflight: object,
) -> None:
    if type(preflight) is not VerifiedBootstrapPreflight:
        _verify_task1_preflight_commitment(
            bundle=candidate,
            preflight=preflight,
            require_candidate_root=False,
        )
        return
    if _digest_bundle(candidate) != preflight.approval.candidate_sha256:
        raise InstallationError("trusted bootstrap unavailable")


def _publish_task1_installed_authority_material(
    layout: ReleaseLayout,
    candidate: Path,
    preflight: object,
) -> None:
    if type(preflight) is VerifiedBootstrapPreflight:
        return
    if not _is_task1_issued_bootstrap_preflight(preflight):
        raise InstallationError("trusted owner target unavailable")
    if not _has_task1_installed_authority_material(preflight):
        return
    approval = _preflight_approval(preflight)
    try:
        from tuntun_core.deploy.installed_authority import (
            INSTALLED_AUTHORITY_CANDIDATE_RELATIVE_PATH,
            MAX_AUTHORITY_BYTES,
            publish_installed_authority_material,
        )

        authority_path = candidate / INSTALLED_AUTHORITY_CANDIDATE_RELATIVE_PATH
        fd = _open_verified_regular_file(authority_path, executable=False, owner_only=False)
        try:
            with os.fdopen(fd, "rb") as handle:
                authority_raw = handle.read(MAX_AUTHORITY_BYTES + 1)
        except BaseException:
            with suppress(OSError):
                os.close(fd)
            raise
        if len(authority_raw) > MAX_AUTHORITY_BYTES:
            raise RuntimeError
        publish_installed_authority_material(
            layout.home,
            authority_raw,
            owner_public_key_raw=_bytes_preflight_field(preflight, "owner_public_key_raw"),
            owner_key_id=_string_preflight_field(preflight, "owner_key_id"),
            authority_generation=_int_preflight_field(preflight, "authority_generation"),
            opaque_target_id=_string_preflight_field(approval, "target_id"),
            expected_approval_commitment_sha256=_string_preflight_field(
                approval,
                "approval_commitment_sha256",
            ),
            expected_source_policy_sha256=_string_preflight_field(approval, "source_policy_sha256"),
            expected_execution_closure=getattr(approval, "execution_closure", None),
        )
    except (OSError, RuntimeError, ValueError, TypeError) as error:
        raise InstallationError("trusted owner target unavailable") from error


def _has_task1_installed_authority_material(preflight: object) -> bool:
    return (
        type(getattr(preflight, "owner_public_key_raw", None)) is bytes
        and type(getattr(preflight, "owner_key_id", None)) is str
        and not isinstance(getattr(preflight, "authority_generation", None), bool)
        and type(getattr(preflight, "authority_generation", None)) is int
    )


def _verify_candidate_code_signature(candidate: Path) -> None:
    if sys.platform != "darwin":
        return
    for argv in (
        ("/usr/bin/codesign", "--verify", "--strict", os.fspath(candidate)),
        ("/usr/sbin/spctl", "--assess", "--type", "execute", os.fspath(candidate)),
    ):
        result = subprocess.run(
            argv,
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
            env=_runtime_environment(),
        )
        if result.returncode != 0:
            raise InstallationError("candidate signature verification failed")


def _open_tar(bundle: Path) -> tarfile.TarFile:
    if bundle.name.endswith(".tar.zst"):
        try:
            import zstandard
        except ModuleNotFoundError as error:
            raise InstallationError("zstandard runtime unavailable") from error
        stream = zstandard.ZstdDecompressor().stream_reader(bundle.open("rb"))
        return tarfile.open(fileobj=stream, mode="r|")
    return tarfile.open(bundle, mode="r:*")


def _extract_tar_member(archive: tarfile.TarFile, member: tarfile.TarInfo, root: Path) -> None:
    relative = PurePosixPath(member.name)
    if relative.is_absolute() or ".." in relative.parts or "." in relative.parts:
        raise PathSecurityError("candidate archive path escaped root")
    target = root / Path(*relative.parts)
    _require_child(target, root)
    if member.isdir():
        _ensure_private_dir(target)
        return
    if not member.isfile() or member.size > _MAX_BUNDLE_FILE_BYTES:
        raise PathSecurityError("candidate archive member type unsupported")
    target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    source = archive.extractfile(member)
    if source is None:
        raise InstallationError("candidate archive member unavailable")
    with (
        _exclusive_regular_file(target, 0o500 if member.mode & 0o111 else 0o400) as fd,
        os.fdopen(fd, "wb") as handle,
    ):
        shutil.copyfileobj(source, handle)
        handle.flush()
        os.fsync(handle.fileno())


def _require_regular_executable(path: Path) -> None:
    stat_result = _lstat_no_follow_owned(path, owner_only=True)
    if not stat.S_ISREG(stat_result.st_mode) or stat_result.st_nlink != 1:
        raise PathSecurityError("managed file is not a single-link regular file")
    if stat.S_IMODE(stat_result.st_mode) & 0o111 == 0:
        raise InstallationError("installed runtime unavailable")


def _safe_copy_tree(source: Path, stage: Path) -> None:
    source_stat = _lstat_no_follow_owned(source, owner_only=False)
    if not stat.S_ISDIR(source_stat.st_mode):
        raise PathSecurityError("candidate source is not a directory")
    _ensure_private_dir(stage)
    for path in sorted(source.rglob("*")):
        source_item = _lstat_no_follow_owned(path, owner_only=False)
        relative = path.relative_to(source)
        target = stage / relative
        _require_child(target, stage)
        if stat.S_ISDIR(source_item.st_mode):
            _ensure_private_dir(target)
            continue
        if not stat.S_ISREG(source_item.st_mode) or source_item.st_nlink != 1:
            raise PathSecurityError("candidate file is not a single-link regular file")
        _ensure_private_dir(target.parent)
        target_mode = 0o500 if stat.S_IMODE(source_item.st_mode) & 0o111 else 0o400
        source_fd = _open_verified_regular_file(path, executable=False, owner_only=False)
        with (
            os.fdopen(source_fd, "rb") as source_handle,
            _exclusive_regular_file(target, target_mode) as target_fd,
            os.fdopen(target_fd, "wb") as target_handle,
        ):
            shutil.copyfileobj(source_handle, target_handle)
            target_handle.flush()
            os.fsync(target_handle.fileno())


def _open_current_runtime_executable(layout: ReleaseLayout, name: str) -> int:
    release = _current_release_path(layout)
    snapshot = ManagedPathSnapshot.capture_directory(release)
    descriptor = _open_verified_regular_file(release / "bin" / name, executable=True)
    snapshot.verify()
    return descriptor


def _current_runtime_executable_path(layout: ReleaseLayout, name: str) -> Path:
    release = _current_release_path(layout)
    snapshot = ManagedPathSnapshot.capture_directory(release)
    path = release / "bin" / name
    _require_regular_executable(path)
    snapshot.verify()
    return path


def _current_release_path(layout: ReleaseLayout) -> Path:
    ancestry_snapshots = _current_release_ancestry_snapshots(layout)
    try:
        stat_result = os.lstat(layout.current)
    except FileNotFoundError as error:
        raise PathSecurityError("managed current link unavailable") from error
    if not stat.S_ISLNK(stat_result.st_mode):
        raise PathSecurityError("managed current link is not a symlink")
    if stat_result.st_uid != os.getuid():
        raise PathSecurityError("managed path owner mismatch")
    link = os.readlink(layout.current)
    _require_safe_current_link_target(link)
    release = Path(link)
    if not release.is_absolute():
        release = layout.current.parent / release
    try:
        releases_root = layout.releases.resolve(strict=True)
        resolved_release = release.resolve(strict=True)
    except (OSError, RuntimeError) as error:
        raise PathSecurityError("managed current link invalid") from error
    if resolved_release == releases_root or not resolved_release.is_relative_to(releases_root):
        raise PathSecurityError("managed path escaped root")
    release_snapshot = ManagedPathSnapshot.capture_directory(resolved_release)
    try:
        current_stat = os.lstat(layout.current)
    except FileNotFoundError as error:
        raise PathSecurityError("managed current link changed during operation") from error
    if (
        current_stat.st_dev != stat_result.st_dev
        or current_stat.st_ino != stat_result.st_ino
        or current_stat.st_mode != stat_result.st_mode
        or current_stat.st_uid != stat_result.st_uid
    ):
        raise PathSecurityError("managed current link changed during operation")
    for snapshot in ancestry_snapshots:
        snapshot.verify()
    release_snapshot.verify()
    return resolved_release


def _current_release_ancestry_snapshots(layout: ReleaseLayout) -> tuple[ManagedPathSnapshot, ...]:
    return (
        ManagedPathSnapshot.capture_directory(layout.root),
        ManagedPathSnapshot.capture_directory(layout.current.parent),
        ManagedPathSnapshot.capture_directory(layout.releases),
    )


def _require_safe_current_link_target(link: str) -> None:
    if not link:
        raise PathSecurityError("managed current link invalid")
    relative_scan = link[1:] if link.startswith("/") else link
    if not relative_scan:
        raise PathSecurityError("managed current link invalid")
    parts = relative_scan.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise PathSecurityError("managed current link invalid")


def _candidate_authority_bootstrap_required(argv: Sequence[str]) -> bool:
    return (
        len(argv) >= 2
        and argv[0] == "authority"
        and argv[1] in {"publish-installed", "reopen-installed"}
    )


def _candidate_authority_bootstrap_argv(
    candidate: Path,
    *,
    candidate_root_fd: int,
    argv: Sequence[str],
) -> tuple[str, ...]:
    manifest = native_bootstrap.read_candidate_manifest(candidate)
    return (
        *argv[:2],
        "--bootstrap-candidate-runtime",
        os.fspath(candidate),
        "--bootstrap-candidate-runtime-fd",
        str(candidate_root_fd),
        "--bootstrap-candidate-manifest-sha256",
        manifest.manifest_file_sha256,
        *argv[2:],
    )


def _open_verified_directory(path: Path, *, owner_only: bool = True) -> int:
    flags = os.O_RDONLY
    if hasattr(os, "O_DIRECTORY"):
        flags |= os.O_DIRECTORY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags)
    try:
        stat_result = os.fstat(fd)
        named = os.stat(path, follow_symlinks=False)
        if (
            stat_result.st_dev != named.st_dev
            or stat_result.st_ino != named.st_ino
            or stat_result.st_mode != named.st_mode
        ):
            raise PathSecurityError("managed path changed during operation")
        if not stat.S_ISDIR(stat_result.st_mode):
            raise PathSecurityError("managed path is not a directory")
        if stat_result.st_uid != os.getuid():
            raise PathSecurityError("managed path owner mismatch")
        if owner_only and stat.S_IMODE(stat_result.st_mode) & 0o077:
            raise PathSecurityError("managed path is not owner-only")
    except BaseException:
        os.close(fd)
        raise
    return fd


def _open_verified_regular_file(
    path: Path,
    *,
    executable: bool,
    owner_only: bool = True,
) -> int:
    parent = path.parent
    filename = path.name
    parent_flags = os.O_RDONLY
    if hasattr(os, "O_DIRECTORY"):
        parent_flags |= os.O_DIRECTORY
    if hasattr(os, "O_NOFOLLOW"):
        parent_flags |= os.O_NOFOLLOW
    parent_fd = os.open(parent, parent_flags)
    try:
        flags = os.O_RDONLY
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd = os.open(filename, flags, dir_fd=parent_fd)
    except BaseException:
        os.close(parent_fd)
        raise
    try:
        stat_result = os.fstat(fd)
        named = os.stat(filename, dir_fd=parent_fd, follow_symlinks=False)
        if (
            stat_result.st_dev != named.st_dev
            or stat_result.st_ino != named.st_ino
            or stat_result.st_mode != named.st_mode
        ):
            raise PathSecurityError("managed path changed during operation")
        if not stat.S_ISREG(stat_result.st_mode) or stat_result.st_nlink != 1:
            raise PathSecurityError("managed file is not a single-link regular file")
        if stat_result.st_uid != os.getuid():
            raise PathSecurityError("managed path owner mismatch")
        if owner_only and stat.S_IMODE(stat_result.st_mode) & 0o077:
            raise PathSecurityError("managed path is not owner-only")
        if executable and stat.S_IMODE(stat_result.st_mode) & 0o111 == 0:
            raise InstallationError("installed runtime unavailable")
    except BaseException:
        os.close(fd)
        raise
    finally:
        os.close(parent_fd)
    return fd


@dataclass(frozen=True, slots=True, eq=False, weakref_slot=True)
class _InitializationTerminal:
    invocation_id: UUID
    intent_sha256: str
    database: Path


_INITIALIZATION_TERMINALS: weakref.WeakSet[_InitializationTerminal] = weakref.WeakSet()


def _acknowledge_initialization_terminal(
    argv: Sequence[str],
    intent: OwnershipIntent,
    database: Path,
    invocation_id: UUID,
) -> _InitializationTerminal:
    expected = ("storage", "sqlcipher-init", "--path", str(database), "--json")
    if tuple(argv) != expected or type(invocation_id) is not UUID or invocation_id.int == 0:
        raise InstallationError("ownership_initialization_invocation_invalid")
    receipt = _InitializationTerminal(invocation_id, intent.digest(), database)
    _INITIALIZATION_TERMINALS.add(receipt)
    return receipt


def _consume_initialization_terminal(
    receipt: object,
    intent: OwnershipIntent,
    database: Path,
    invocation_id: UUID,
) -> None:
    if type(receipt) is not _InitializationTerminal or receipt not in _INITIALIZATION_TERMINALS:
        raise PermissionError("ownership_original_terminal_required")
    _INITIALIZATION_TERMINALS.remove(receipt)
    if (
        receipt.invocation_id != invocation_id
        or receipt.intent_sha256 != intent.digest()
        or receipt.database != database
    ):
        raise PermissionError("ownership_original_terminal_mismatch")


def _run_verified_runtime_command(
    executable_fd: int,
    argv: Sequence[str],
    *,
    extra_fds: Sequence[int] = (),
    initialization: tuple[OwnershipIntent, Path, UUID] | None = None,
    terminal_observer: Callable[[_InitializationTerminal], None] | None = None,
) -> subprocess.CompletedProcess[str]:
    pass_fds = tuple(dict.fromkeys((executable_fd, *extra_fds)))

    def acknowledge() -> None:
        if initialization is not None:
            if terminal_observer is None:
                raise InstallationError("ownership_terminal_observer_required")
            intent, database, invocation_id = initialization
            terminal_observer(
                _acknowledge_initialization_terminal(
                    argv,
                    intent,
                    database,
                    invocation_id,
                )
            )

    try:
        for fd in pass_fds:
            os.set_inheritable(fd, True)
        descriptor_path = f"/dev/fd/{executable_fd}"
        command = _descriptor_execution_argv(executable_fd, descriptor_path, argv)
        try:
            result = subprocess.run(
                command,
                check=False,
                capture_output=True,
                text=True,
                timeout=30,
                pass_fds=pass_fds,
                env=_runtime_environment(),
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


def _installed_authority_container(
    layout: ReleaseLayout,
    *,
    provider: object | None = None,
) -> object:
    from tuntun_core.deploy.installed_authority import production_installed_authority_container

    return production_installed_authority_container(layout.home, provider=cast(Any, provider))


def _run_task1_trusted_installed_command(
    layout: ReleaseLayout,
    argv: tuple[str, ...],
    *,
    mode: str = "verify-installed",
) -> object:
    try:
        host_approval = import_module("tuntun_core.deploy.host_approval")
        trusted_commands = import_module("tuntun_core.deploy.trusted_commands")
        production_installed_approval = cast(Any, host_approval).production_installed_approval
        registry_type = cast(Any, trusted_commands).TrustedCommandRegistry
        runner_type = cast(Any, trusted_commands).CommandRunner
        approval = production_installed_approval(
            mode=mode,
            home=layout.home,
            container=_installed_authority_container(layout),
        )
        approval = cast(Any, approval)
        release = _current_release_path(layout)
        registry = registry_type.open(
            approval.execution_closure,
            release,
            release / "release-manifest.json",
            expected_source_policy_sha256=approval.source_policy_sha256,
        )
        return runner_type(registry).run(argv)
    except ModuleNotFoundError as error:
        raise InstallationError("trusted owner target unavailable") from error
    except (OSError, RuntimeError, AttributeError, TypeError, ValueError) as error:
        raise InstallationError("installed lifecycle command failed") from error


def _coerce_command_result(
    argv: tuple[str, ...],
    result: object,
) -> subprocess.CompletedProcess[str]:
    returncode = getattr(result, "returncode", None)
    stdout = getattr(result, "stdout", "")
    stderr = getattr(result, "stderr", "")
    if type(returncode) is not int or type(stdout) is not str or type(stderr) is not str:
        raise InstallationError("installed lifecycle command failed")
    return subprocess.CompletedProcess(argv, returncode, stdout, stderr)


def _descriptor_execution_argv(
    executable_fd: int,
    descriptor_path: str,
    argv: Sequence[str],
) -> tuple[str, ...]:
    shebang = _descriptor_shebang(executable_fd)
    if shebang is None:
        return (descriptor_path, *argv)
    return (*shebang, descriptor_path, *argv)


def _descriptor_shebang(executable_fd: int) -> tuple[str, ...] | None:
    try:
        header = os.pread(executable_fd, 512, 0)
    except OSError as error:
        raise InstallationError("installed runtime unavailable") from error
    if not header.startswith(b"#!"):
        return None
    first_line = header.splitlines()[0][2:].decode("utf-8", errors="strict").strip()
    try:
        parts = tuple(shlex.split(first_line))
    except ValueError as error:
        raise InstallationError("installed runtime shebang unavailable") from error
    if not parts or not parts[0].startswith("/"):
        raise InstallationError("installed runtime shebang unavailable")
    return parts


def _remove_owned_tree(path: Path) -> None:
    if not os.path.lexists(path):
        return
    ManagedPathSnapshot.capture_directory(path)
    shutil.rmtree(path)
    _fsync_dir(path.parent)


def _unlink_if_exists(path: Path) -> None:
    if not os.path.lexists(path):
        return
    os.unlink(path)
    _fsync_dir(path.parent)


def _call_optional_or_event(ops: DeploymentOps, method_name: str) -> None:
    method = getattr(ops, method_name, None)
    if method is None:
        _event(ops, "protocol:verify")
        return
    method()


def _runtime_environment() -> dict[str, str]:
    return {"HOME": str(owner_home()), **_SAFE_SUBPROCESS_ENV}


def _select_required_lan_listener(
    listeners: Iterable[str],
    *,
    edge_gateway_port: int = 7443,
    require_rfc1918_lan: bool = True,
) -> str | None:
    hosts: set[str] = set()
    for line in listeners:
        parsed = _parse_listener(line)
        if parsed is None:
            continue
        host, port = parsed
        bare_host = host[1:-1] if host.startswith("[") and host.endswith("]") else host
        try:
            address = ipaddress.ip_address("127.0.0.1" if bare_host == "localhost" else bare_host)
        except ValueError:
            continue
        if port != edge_gateway_port:
            continue
        if _is_rfc1918(address) or (not require_rfc1918_lan and address.is_loopback):
            hosts.add(str(address))
    if len(hosts) != 1:
        return None
    return next(iter(hosts))


def _read_lifecycle_record(path: Path) -> LifecycleRecord:
    try:
        descriptor = _open_verified_regular_file(path, executable=False, owner_only=True)
        with os.fdopen(descriptor, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        raise InstallationError("lifecycle record invalid") from error
    if type(payload) is not dict or frozenset(payload) != _LIFECYCLE_RECORD_KEYS:
        raise InstallationError("lifecycle record invalid")
    try:
        record = _record_from_json(payload)
    except (KeyError, TypeError, ValueError) as error:
        raise InstallationError("lifecycle record invalid") from error
    if path.name != f"{record.record_id}.json":
        raise InstallationError("lifecycle record invalid")
    return record


def _validate_lifecycle_record(record: LifecycleRecord, layout: ReleaseLayout) -> None:
    try:
        _validate_version(record.version)
        _require_sha256(record.bundle_sha256, "bundle_sha256")
    except ValueError as error:
        raise InstallationError("lifecycle record invalid") from error
    if record.mode not in _LIFECYCLE_MODES or record.state not in _LIFECYCLE_STATES:
        raise InstallationError("lifecycle record invalid")
    if record.previous_current is not None:
        _validate_record_path(
            Path(record.previous_current),
            layout.releases,
            expect_directory=True,
        )
    if record.candidate is not None:
        _validate_record_path(Path(record.candidate), layout.releases, expect_directory=True)
    if record.backup is not None:
        _validate_record_path(Path(record.backup), layout.backups, expect_directory=False)
    for item in record.steps:
        if type(item) is not dict:
            raise InstallationError("lifecycle record invalid")
        keys = frozenset(item)
        inverse_keys = {"name", "state", "error", "inverse", "idempotent_inverse"}
        if keys not in ({"name", "state", "error"}, inverse_keys):
            raise InstallationError("lifecycle record invalid")
        if (
            type(item.get("name")) is not str
            or item.get("state") not in _STEP_STATES
            or not _valid_optional_error(item.get("error"))
        ):
            raise InstallationError("lifecycle record invalid")
        if keys == inverse_keys and (
            item.get("state") != "started"
            or type(item.get("inverse")) is not str
            or item.get("idempotent_inverse") is not True
        ):
            raise InstallationError("lifecycle record invalid")
    for item in record.recovery:
        if type(item) is not dict or type(item.get("name")) is not str:
            raise InstallationError("lifecycle record invalid")
        if item.get("state", "attempted") == "planned":
            if (
                frozenset(item) != {"name", "state", "ok", "error", "inverse_of", "idempotent"}
                or item.get("ok") is not None
                or item.get("error") is not None
                or type(item.get("inverse_of")) is not str
                or item.get("idempotent") is not True
            ):
                raise InstallationError("lifecycle record invalid")
            continue
        if (
            frozenset(item) != {"name", "ok", "error"}
            or type(item.get("ok")) is not bool
            or not _valid_optional_error(item.get("error"))
        ):
            raise InstallationError("lifecycle record invalid")


def _valid_optional_error(value: object) -> bool:
    return value is None or type(value) is str


def _validate_record_path(path: Path, parent: Path, *, expect_directory: bool) -> None:
    if not path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise InstallationError("lifecycle record invalid")
    try:
        path.relative_to(parent)
    except ValueError as error:
        raise InstallationError("lifecycle record invalid") from error
    if os.path.lexists(path):
        try:
            stat_result = _lstat_no_follow_owned(path, owner_only=not expect_directory)
        except PathSecurityError as error:
            raise InstallationError("lifecycle record invalid") from error
        if expect_directory:
            if not stat.S_ISDIR(stat_result.st_mode):
                raise InstallationError("lifecycle record invalid")
            ManagedPathSnapshot.capture_directory(path).verify()
        elif not stat.S_ISREG(stat_result.st_mode) or stat_result.st_nlink != 1:
            raise InstallationError("lifecycle record invalid")


def _write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    _ensure_private_dir(path.parent)
    temp = path.with_name(f".{path.name}.{secrets.token_hex(8)}.tmp")
    with _exclusive_regular_file(temp, 0o600) as fd, os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, sort_keys=True, separators=(",", ":"))
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, path)
    _fsync_dir(path.parent)


def _record_to_json(record: LifecycleRecord) -> dict[str, Any]:
    return {
        "record_id": str(record.record_id),
        "mode": record.mode,
        "version": record.version,
        "bundle_sha256": record.bundle_sha256,
        "bootstrap_authority_kind": record.bootstrap_authority_kind,
        "bootstrap_nonce": record.bootstrap_nonce,
        "target_id": record.target_id,
        "candidate_sha256": record.candidate_sha256,
        "source_policy_sha256": record.source_policy_sha256,
        "preflight_result_sha256": record.preflight_result_sha256,
        "state": record.state,
        "primary_error": record.primary_error,
        "previous_current": record.previous_current,
        "backup": record.backup,
        "candidate": record.candidate,
        "steps": record.steps,
        "recovery": record.recovery,
    }


def _record_from_json(payload: dict[str, Any]) -> LifecycleRecord:
    return LifecycleRecord(
        record_id=UUID(str(payload["record_id"])),
        mode=str(payload["mode"]),
        version=str(payload["version"]),
        bundle_sha256=str(payload["bundle_sha256"]),
        bootstrap_authority_kind=(
            str(payload["bootstrap_authority_kind"])
            if payload.get("bootstrap_authority_kind") is not None
            else None
        ),
        bootstrap_nonce=(
            str(payload["bootstrap_nonce"]) if payload.get("bootstrap_nonce") is not None else None
        ),
        target_id=str(payload["target_id"]) if payload.get("target_id") is not None else None,
        candidate_sha256=(
            str(payload["candidate_sha256"])
            if payload.get("candidate_sha256") is not None
            else None
        ),
        source_policy_sha256=(
            str(payload["source_policy_sha256"])
            if payload.get("source_policy_sha256") is not None
            else None
        ),
        preflight_result_sha256=(
            str(payload["preflight_result_sha256"])
            if payload.get("preflight_result_sha256") is not None
            else None
        ),
        state=str(payload["state"]),
        primary_error=(
            str(payload["primary_error"]) if payload.get("primary_error") is not None else None
        ),
        previous_current=(
            str(payload["previous_current"]) if payload.get("previous_current") else None
        ),
        backup=str(payload["backup"]) if payload.get("backup") else None,
        candidate=str(payload["candidate"]) if payload.get("candidate") else None,
        steps=list(payload.get("steps", [])),
        recovery=list(payload.get("recovery", [])),
    )


def _public_error(error: BaseException) -> str:
    if isinstance(error, InstallationError) and error.args:
        return str(error)
    if isinstance(error, RuntimeError) and error.args:
        return str(error)
    return error.__class__.__name__
