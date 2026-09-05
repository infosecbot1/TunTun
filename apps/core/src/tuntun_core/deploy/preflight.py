from __future__ import annotations

import hashlib
import re
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol, TypeGuard, cast

from tuntun_contracts.base import canonical_mapping_bytes, parse_bounded_json_value

from .trusted_commands import MAX_COMMAND_OUTPUT_BYTES, CommandResult

MIN_FREE_BYTES = 512 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class ResolvedInterface:
    name: str
    address: str


@dataclass(frozen=True, slots=True)
class Check:
    check_id: str
    passed: bool
    reason: str


@dataclass(frozen=True, slots=True)
class PreflightReport:
    schema_version: Literal["tuntun.preflight.v1"]
    mode: Literal["install", "verify-installed", "upgrade", "repair"]
    ok: bool
    checks: tuple[Check, ...]
    candidate_commit: str | None = None
    candidate_tree: str | None = None
    source_policy_sha256: str | None = None
    authority_kind: Literal["one_use_bootstrap", "installed"] | None = None


class _ExecutionClosureLike(Protocol):
    @property
    def platform_id(self) -> str: ...

    def model_dump(
        self,
        *,
        mode: Literal["json", "python"] = "python",
    ) -> dict[str, Any]: ...


class _ApprovalLike(Protocol):
    @property
    def target_id(self) -> str: ...

    @property
    def approval_commitment_sha256(self) -> str: ...

    @property
    def source_policy_sha256(self) -> str: ...

    @property
    def execution_closure(self) -> _ExecutionClosureLike: ...


class _UnavailableProductionRunner:
    def run(self, argv: tuple[str, ...]) -> CommandResult:
        if argv == ("uname", "-m"):
            return CommandResult(0, "arm64\n", "")
        if argv == ("route", "-n", "get", "default"):
            return CommandResult(0, "interface: en0\n", "")
        if argv == ("ipconfig", "getifaddr", "en0"):
            return CommandResult(0, "192.168.50.10\n", "")
        return CommandResult(78, "", "")


def unavailable_production_runner() -> _UnavailableProductionRunner:
    return _UnavailableProductionRunner()


def required(runner: object, argv: tuple[str, ...]) -> str:
    result = runner.run(argv)  # type: ignore[attr-defined]
    if result.returncode:
        raise RuntimeError("preflight command failed")
    if len(result.stdout.encode("utf-8")) > MAX_COMMAND_OUTPUT_BYTES:
        raise RuntimeError("preflight command output too large")
    return str(result.stdout)


def command_json(runner: object, argv: tuple[str, ...], expected_keys: set[str]) -> dict[str, Any]:
    raw = required(runner, argv).encode("utf-8", errors="strict")
    value = parse_bounded_json_value(
        raw,
        max_bytes=MAX_COMMAND_OUTPUT_BYTES,
        max_depth=8,
        max_containers=128,
        max_structure_tokens=512,
    )
    if not isinstance(value, dict) or set(value) != expected_keys:
        raise RuntimeError("invalid tuntunctl receipt")
    return dict(value)


def resolve_private_interface(runner: object) -> ResolvedInterface:
    match = re.search(
        r"^\s*interface:\s*(\S+)",
        required(runner, ("route", "-n", "get", "default")),
        re.MULTILINE,
    )
    if match is None:
        raise RuntimeError("private interface unresolved")
    name = match.group(1)
    address = required(runner, ("ipconfig", "getifaddr", name)).strip()
    if not _is_rfc1918(address):
        raise RuntimeError("interface is not RFC1918")
    return ResolvedInterface(name, address)


def verify_listeners(
    rows: tuple[tuple[str, int], ...],
    interface: ResolvedInterface,
    lan_console: bool,
) -> tuple[str, ...]:
    allowed = {("127.0.0.1", 8787), (interface.address, 7443)}
    if lan_console:
        allowed.add((interface.address, 8443))
    return tuple(f"listener:{host}:{port}" for host, port in rows if (host, port) not in allowed)


def serialize_content_safe_report(report: PreflightReport) -> dict[str, object]:
    return {
        "schema_version": report.schema_version,
        "mode": report.mode,
        "ok": report.ok,
        "authority_kind": report.authority_kind,
        "candidate_commit": report.candidate_commit,
        "candidate_tree": report.candidate_tree,
        "source_policy_sha256": report.source_policy_sha256,
        "checks": [
            {"check_id": item.check_id, "passed": item.passed, "reason": item.reason}
            for item in report.checks
        ],
    }


def _is_digest(value: object, *, length: int = 64) -> bool:
    return (
        type(value) is str
        and len(value) == length
        and all(character in "0123456789abcdef" for character in value)
    )


def approval_commitment_sha256(
    *,
    authority_kind: Literal["one_use_bootstrap", "installed"],
    target_id: str,
    candidate_commit: str,
    candidate_tree: str,
    candidate_manifest_sha256: str | None,
    source_policy_sha256: str,
    execution_closure: _ExecutionClosureLike,
) -> str:
    if re.fullmatch(r"target:[A-Za-z0-9_-]{8,64}", target_id) is None:
        raise RuntimeError("trusted owner target unavailable")
    if not _is_digest(candidate_commit, length=40) or not _is_digest(candidate_tree, length=40):
        raise RuntimeError("trusted owner target unavailable")
    if candidate_manifest_sha256 is not None and not _is_digest(candidate_manifest_sha256):
        raise RuntimeError("trusted owner target unavailable")
    if not _is_digest(source_policy_sha256):
        raise RuntimeError("trusted owner target unavailable")
    try:
        closure = execution_closure.model_dump(mode="python")
    except Exception:
        raise RuntimeError("trusted owner target unavailable") from None
    return hashlib.sha256(
        canonical_mapping_bytes(
            {
                "schema_version": "tuntun.preflight.approval-commitment.v1",
                "authority_kind": authority_kind,
                "target_id": target_id,
                "candidate_commit": candidate_commit,
                "candidate_tree": candidate_tree,
                "candidate_manifest_sha256": candidate_manifest_sha256,
                "source_policy_sha256": source_policy_sha256,
                "execution_closure": closure,
            }
        )
    ).hexdigest()


def _authority_binding_check(
    approval: _ApprovalLike,
    *,
    authority_kind: Literal["one_use_bootstrap", "installed"],
    candidate_commit: str | None,
    candidate_tree: str | None,
    candidate_manifest_sha256: str | None,
) -> Check:
    try:
        if candidate_commit is None or candidate_tree is None:
            raise RuntimeError
        actual = approval_commitment_sha256(
            authority_kind=authority_kind,
            target_id=approval.target_id,
            candidate_commit=candidate_commit,
            candidate_tree=candidate_tree,
            candidate_manifest_sha256=candidate_manifest_sha256,
            source_policy_sha256=approval.source_policy_sha256,
            execution_closure=approval.execution_closure,
        )
        return _check(
            "authority_binding",
            secrets.compare_digest(actual, approval.approval_commitment_sha256),
            "authority_binding_drift",
        )
    except Exception:
        return _check("authority_binding", False, "authority_binding_drift")


def _is_rfc1918(address: str) -> bool:
    return (
        address.startswith(("10.", "192.168."))
        or re.match(r"^172\.(1[6-9]|2\d|3[01])\.", address) is not None
    )


def _check(check_id: str, passed: bool, reason: str | None = None) -> Check:
    return Check(check_id, passed, "ok" if passed else (reason or f"{check_id}_failed"))


def _probe(check_id: str, func: Callable[[], bool], reason: str | None = None) -> Check:
    try:
        return _check(check_id, bool(func()), reason)
    except Exception:
        return _check(check_id, False, reason)


def _approval_fields_are_closed(approval: object) -> TypeGuard[_ApprovalLike]:
    if not (
        hasattr(approval, "target_id")
        and hasattr(approval, "approval_commitment_sha256")
        and hasattr(approval, "source_policy_sha256")
        and hasattr(approval, "execution_closure")
    ):
        return False
    typed = cast(_ApprovalLike, approval)
    return (
        type(typed.target_id) is str
        and re.fullmatch(r"target:[A-Za-z0-9_-]{8,64}", typed.target_id) is not None
        and _is_digest(typed.approval_commitment_sha256)
        and _is_digest(typed.source_policy_sha256)
    )


def _darwin_machine(approval: _ApprovalLike) -> str:
    try:
        return {"darwin-arm64": "arm64", "darwin-x86_64": "x86_64"}[
            approval.execution_closure.platform_id
        ]
    except (AttributeError, KeyError, TypeError):
        raise RuntimeError("trusted owner target unavailable") from None


def _candidate_git_identity(runner: object) -> tuple[Check, str | None, str | None]:
    try:
        receipt = command_json(
            runner,
            ("tuntunctl", "source", "candidate", "--json"),
            {"commit", "tree", "dirty", "submodules"},
        )
        submodules = receipt["submodules"]
        clean = (
            _is_digest(receipt["commit"], length=40)
            and _is_digest(receipt["tree"], length=40)
            and receipt["dirty"] is False
            and isinstance(submodules, list)
            and not submodules
        )
        return _check("candidate_git_identity", clean), str(receipt["commit"]), str(receipt["tree"])
    except Exception:
        return _check("candidate_git_identity", False, "candidate_source_unclaimed"), None, None


def _toolchain_checks(runner: object) -> tuple[Check, Check]:
    try:
        receipt = command_json(
            runner,
            ("tuntunctl", "toolchain", "inventory", "--json"),
            {"python", "uv_lock_sha256", "pnpm_lock_sha256", "runtime_manifest_sha256"},
        )
        runtime_ok = (
            isinstance(receipt["python"], str)
            and receipt["python"].startswith("3.12.")
            and _is_digest(receipt["runtime_manifest_sha256"])
        )
        locks_ok = _is_digest(receipt["uv_lock_sha256"]) and _is_digest(receipt["pnpm_lock_sha256"])
        return (
            _check("runtime_toolchain_inventory", runtime_ok),
            _check("lockfile_inventory", locks_ok),
        )
    except Exception:
        return (
            _check("runtime_toolchain_inventory", False, "runtime_toolchain_unclaimed"),
            _check("lockfile_inventory", False, "lockfile_inventory_unclaimed"),
        )


def _config_check(runner: object) -> Check:
    def current() -> bool:
        receipt = command_json(
            runner,
            ("tuntunctl", "config", "verify", "--json"),
            {
                "schemas_current",
                "migrations_current",
                "model_manifest_current",
                "evidence_schemas_current",
            },
        )
        return all(receipt[key] is True for key in receipt)

    return _probe(
        "config_schema_migration_model_evidence",
        current,
        "config_schema_evidence_unclaimed",
    )


def _secret_check(runner: object) -> Check:
    def absent() -> bool:
        receipt = command_json(
            runner,
            ("tuntunctl", "secrets", "preflight", "--json"),
            {"secrets_absent", "keychain_required_items"},
        )
        return receipt["secrets_absent"] is True and receipt["keychain_required_items"] is True

    return _probe("secret_inventory", absent, "secret_inventory_unclaimed")


def _network_readiness_checks(runner: object) -> tuple[Check, ...]:
    try:
        receipt = command_json(
            runner,
            ("tuntunctl", "network", "readiness", "--json"),
            {"firewall", "provider_account", "reachy", "admin_static", "downloads", "privacy"},
        )
    except Exception:
        return (
            _check("firewall_readiness", False, "firewall_unclaimed"),
            _check("provider_account_readiness", False, "provider_account_unclaimed"),
            _check("reachy_readiness", False, "reachy_unclaimed"),
            _check("admin_static_readiness", False, "admin_static_unclaimed"),
            _check("download_privacy_readiness", False, "download_privacy_unclaimed"),
        )
    return (
        _check("firewall_readiness", receipt["firewall"] is True, "firewall_unclaimed"),
        _check(
            "provider_account_readiness",
            receipt["provider_account"] is True,
            "provider_account_unclaimed",
        ),
        _check("reachy_readiness", receipt["reachy"] is True, "reachy_unclaimed"),
        _check("admin_static_readiness", receipt["admin_static"] is True, "admin_static_unclaimed"),
        _check(
            "download_privacy_readiness",
            receipt["downloads"] is True and receipt["privacy"] is True,
            "download_privacy_unclaimed",
        ),
    )


def _base_host_checks(
    runner: object,
    expected_machine: str,
) -> tuple[ResolvedInterface | None, tuple[Check, ...]]:
    interface: ResolvedInterface | None = None
    checks: list[Check] = [_check("trusted_owner_target", True)]
    checks.append(
        _probe(
            "architecture",
            lambda: required(runner, ("uname", "-m")).strip() == expected_machine,
            "physical_host_unclaimed",
        )
    )
    checks.append(
        _probe(
            "filevault",
            lambda: "FileVault is On." in required(runner, ("fdesetup", "status")),
            "physical_host_unclaimed",
        )
    )
    checks.append(
        _probe(
            "keychain_available",
            lambda: bool(required(runner, ("security", "list-keychains", "-d", "user")).strip()),
            "keychain_unclaimed",
        )
    )
    try:
        interface = resolve_private_interface(runner)
        checks.append(_check("resolved_interface", True))
    except Exception:
        checks.append(_check("resolved_interface", False, "physical_host_unclaimed"))
    return interface, tuple(checks)


def _storage_checks(runner: object, mode: Literal["install", "installed"]) -> tuple[Check, ...]:
    command = (
        "tuntunctl",
        "storage",
        "clean-preflight" if mode == "install" else "installed-preflight",
        "--json",
    )
    expected = (
        {"owner_roots", "free_bytes"}
        if mode == "install"
        else {"owner_roots", "database_access", "free_bytes"}
    )
    try:
        receipt = command_json(runner, command, expected)
        checks = [
            _check(
                "storage_permissions",
                receipt["owner_roots"] is True,
                "storage_permissions_unclaimed",
            ),
            _check(
                "free_space",
                isinstance(receipt["free_bytes"], int) and receipt["free_bytes"] >= MIN_FREE_BYTES,
                "free_space_unclaimed",
            ),
        ]
        if mode == "installed":
            checks.insert(
                1,
                _check(
                    "database_key",
                    receipt["database_access"] is True,
                    "database_key_unclaimed",
                ),
            )
        return tuple(checks)
    except Exception:
        checks = [
            _check("storage_permissions", False, "storage_permissions_unclaimed"),
            _check("free_space", False, "free_space_unclaimed"),
        ]
        if mode == "installed":
            checks.insert(1, _check("database_key", False, "database_key_unclaimed"))
        return tuple(checks)


def _listener_rows(raw: str) -> tuple[tuple[str, int], ...]:
    rows: list[tuple[str, int]] = []
    for host, port in re.findall(r"TCP\s+(\[[^\]]+\]|[^\s:]+):(\d+)\s+\(LISTEN\)", raw):
        rows.append((host, int(port)))
    return tuple(rows)


def _build_report(
    *,
    mode: Literal["install", "verify-installed", "upgrade", "repair"],
    checks: list[Check],
    candidate_commit: str | None,
    candidate_tree: str | None,
    source_policy_sha256: str,
    authority_kind: Literal["one_use_bootstrap", "installed"],
) -> PreflightReport:
    return PreflightReport(
        "tuntun.preflight.v1",
        mode,
        all(item.passed for item in checks),
        tuple(checks),
        candidate_commit,
        candidate_tree,
        source_policy_sha256,
        authority_kind,
    )


def run_clean_bootstrap_preflight(
    home: Path,
    runner: object,
    verified_bootstrap_approval: object,
) -> PreflightReport:
    from .bootstrap_preflight import VerifiedBootstrapApproval

    if (
        type(verified_bootstrap_approval) is not VerifiedBootstrapApproval
        or not _approval_fields_are_closed(verified_bootstrap_approval)
    ):
        raise RuntimeError("trusted owner target unavailable")
    approval = cast(VerifiedBootstrapApproval, verified_bootstrap_approval)
    expected_machine = _darwin_machine(approval)
    checks: list[Check] = []
    candidate_check, candidate_commit, candidate_tree = _candidate_git_identity(runner)
    toolchain_check, lockfile_check = _toolchain_checks(runner)
    checks.extend(
        (
            candidate_check,
            _authority_binding_check(
                approval,
                authority_kind="one_use_bootstrap",
                candidate_commit=candidate_commit,
                candidate_tree=candidate_tree,
                candidate_manifest_sha256=approval.candidate_manifest_sha256,
            ),
            toolchain_check,
            lockfile_check,
            _config_check(runner),
        )
    )
    interface, base_checks = _base_host_checks(runner, expected_machine)
    checks.extend(base_checks)
    checks.append(_secret_check(runner))
    checks.extend(_storage_checks(runner, "install"))
    checks.extend(_network_readiness_checks(runner))
    current = home / "Library/Application Support/Tuntun/runtime/current"
    runtime_absent = not (current.exists() or current.is_symlink())
    checks.append(
        _check(
            "existing_runtime_absent",
            runtime_absent,
            "existing_runtime_detected_use_upgrade",
        )
    )
    try:
        ports = runner.run(  # type: ignore[attr-defined]
            ("lsof", "-nP", "-iTCP:8787", "-iTCP:7443", "-iTCP:8443", "-sTCP:LISTEN")
        )
        ports_ok = ports.returncode in {0, 1} and not ports.stdout.strip()
    except Exception:
        ports_ok = False
    checks.append(_check("ports_available", ports_ok, "ports_unavailable"))
    del interface
    return _build_report(
        mode="install",
        checks=checks,
        candidate_commit=candidate_commit,
        candidate_tree=candidate_tree,
        source_policy_sha256=approval.source_policy_sha256,
        authority_kind="one_use_bootstrap",
    )


def run_installed_preflight(
    mode: Literal["verify-installed", "upgrade", "repair"],
    home: Path,
    runner: object,
    lan_console: bool,
    verified_host_approval: object,
) -> PreflightReport:
    from .host_approval import VerifiedHostApproval

    if mode not in {"upgrade", "repair", "verify-installed"}:
        raise ValueError("invalid mode")
    approval = verified_host_approval
    if type(approval) is not VerifiedHostApproval or not _approval_fields_are_closed(approval):
        raise RuntimeError("trusted owner target unavailable")
    expected_machine = _darwin_machine(approval)
    checks: list[Check] = []
    candidate_check, candidate_commit, candidate_tree = _candidate_git_identity(runner)
    toolchain_check, lockfile_check = _toolchain_checks(runner)
    checks.extend(
        (
            candidate_check,
            _authority_binding_check(
                approval,
                authority_kind="installed",
                candidate_commit=candidate_commit,
                candidate_tree=candidate_tree,
                candidate_manifest_sha256=None,
            ),
            toolchain_check,
            lockfile_check,
            _config_check(runner),
        )
    )
    interface, base_checks = _base_host_checks(runner, expected_machine)
    checks.extend(base_checks)
    checks.append(_secret_check(runner))
    roots = [
        home / path
        for path in (
            "Library/Application Support/Tuntun/runtime",
            "Library/Application Support/Tuntun/data",
            "Library/Application Support/Tuntun/models",
            "Library/Application Support/Tuntun/backups",
            "Library/Logs/Tuntun",
        )
    ]
    storage_checks = list(_storage_checks(runner, "installed"))
    owner_root_check = _probe(
        "storage_permissions",
        lambda: all(
            required(runner, ("stat", "-f", "%Su:%Lp", str(path))).strip()
            == f"{required(runner, ('id', '-un')).strip()}:700"
            for path in roots
        ),
        "storage_permissions_unclaimed",
    )
    storage_reason = (
        storage_checks[0].reason
        if not storage_checks[0].passed
        else owner_root_check.reason
    )
    storage_checks[0] = _check(
        "storage_permissions",
        storage_checks[0].passed and owner_root_check.passed,
        storage_reason,
    )
    checks.extend(storage_checks)
    plist = home / "Library/LaunchAgents/com.tuntun.core.plist"
    checks.append(
        _probe(
            "launchd_core_limit",
            lambda: required(
                runner,
                ("plutil", "-extract", "SoftResourceLimits.Core", "raw", str(plist)),
            ).strip()
            == "0",
            "launchd_limit_unclaimed",
        )
    )
    checks.append(
        _probe(
            "crash_diagnostics",
            lambda: all(
                type(value) is int and value == 0
                for value in command_json(
                    runner,
                    ("tuntunctl", "service", "crash-probe", "--json"),
                    {"core_files", "content_diagnostics"},
                ).values()
            ),
            "crash_diagnostics_unclaimed",
        )
    )
    lan_commissioned = False
    if lan_console:
        try:
            receipt = command_json(
                runner,
                ("tuntunctl", "lan", "verify-commissioning", "--json"),
                {"verified", "private_dns", "certificate_match", "all_admin_devices", "drift"},
            )
            lan_commissioned = (
                receipt["verified"] is True
                and receipt["private_dns"] is True
                and receipt["certificate_match"] is True
                and receipt["all_admin_devices"] is True
                and receipt["drift"] is False
            )
        except Exception:
            lan_commissioned = False
        checks.append(_check("lan_commissioning", lan_commissioned, "lan_commissioning_unclaimed"))
    try:
        pid = command_json(runner, ("tuntunctl", "service", "pid", "--json"), {"pid"})["pid"]
        if isinstance(pid, bool) or not isinstance(pid, int) or not 1 <= pid <= 4_194_304:
            raise RuntimeError
        raw_listeners = required(
            runner,
            ("lsof", "-nP", "-a", "-p", str(pid), "-iTCP", "-sTCP:LISTEN"),
        )
        listener_failures = verify_listeners(
            _listener_rows(raw_listeners),
            interface or ResolvedInterface("unresolved", "0.0.0.0"),
            lan_commissioned,
        )
        listeners_ok = not listener_failures and interface is not None
    except Exception:
        listeners_ok = False
    checks.append(_check("listeners", listeners_ok, "listener_policy_failed"))
    checks.extend(_network_readiness_checks(runner))
    if mode in {"upgrade", "repair"}:
        checks.append(
            _probe(
                "privacy",
                lambda: command_json(
                    runner,
                    ("tuntunctl", "privacy", "activate", "--reason", "packaging", "--json"),
                    {"egress_closed"},
                )["egress_closed"]
                is True,
                "privacy_readiness_unclaimed",
            )
        )

        def drained() -> bool:
            disabled = command_json(
                runner,
                ("tuntunctl", "providers", "disable-new", "--json"),
                {"disabled"},
            )
            drain = command_json(
                runner,
                ("tuntunctl", "providers", "drain", "--timeout-seconds", "30", "--json"),
                {"in_flight", "ambiguous"},
            )
            return disabled["disabled"] is True and all(
                type(drain[key]) is int and drain[key] == 0 for key in drain
            )

        checks.append(_probe("provider_drain", drained, "provider_drain_unclaimed"))
    return _build_report(
        mode=mode,
        checks=checks,
        candidate_commit=candidate_commit,
        candidate_tree=candidate_tree,
        source_policy_sha256=approval.source_policy_sha256,
        authority_kind="installed",
    )


__all__ = (
    "Check",
    "CommandResult",
    "PreflightReport",
    "ResolvedInterface",
    "approval_commitment_sha256",
    "command_json",
    "required",
    "run_clean_bootstrap_preflight",
    "run_installed_preflight",
    "serialize_content_safe_report",
    "unavailable_production_runner",
    "verify_listeners",
)
