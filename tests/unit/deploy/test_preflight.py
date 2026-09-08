from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest
from tuntun_contracts.host_approval import (
    DarwinTrustedExecutionClosure,
    DarwinTrustedSystemExecutableDigests,
    LinuxTrustedExecutionClosure,
    LinuxTrustedSystemExecutableDigests,
)
from tuntun_core.deploy.bootstrap_preflight import VerifiedBootstrapApproval
from tuntun_core.deploy.host_approval import VerifiedHostApproval
from tuntun_core.deploy.preflight import (
    CommandResult,
    approval_commitment_sha256,
    required,
    run_clean_bootstrap_preflight,
    run_installed_preflight,
)

CANDIDATE_COMMIT = "1111111111111111111111111111111111111111"
CANDIDATE_TREE = "2222222222222222222222222222222222222222"
BOOTSTRAP_MANIFEST_SHA256 = "6" * 64
SYSTEM_DIGESTS = {
    name: "c" * 64
    for name in (
        "uname",
        "id",
        "fdesetup",
        "security",
        "route",
        "ipconfig",
        "stat",
        "plutil",
        "lsof",
    )
}
CLOSURE = DarwinTrustedExecutionClosure(
    platform_id="darwin-arm64",
    system_executable_sha256=DarwinTrustedSystemExecutableDigests(**SYSTEM_DIGESTS),
    python_sha256="c" * 64,
    runtime_manifest_sha256="d" * 64,
    preflight_runtime_tar_sha256="e" * 64,
    native_spawn_bridge_sha256="f" * 64,
)
INSTALLED_APPROVAL_COMMITMENT = approval_commitment_sha256(
    authority_kind="installed",
    target_id="target:opaque-01",
    candidate_commit=CANDIDATE_COMMIT,
    candidate_tree=CANDIDATE_TREE,
    candidate_manifest_sha256=None,
    source_policy_sha256="b" * 64,
    execution_closure=CLOSURE,
)
BOOTSTRAP_APPROVAL_COMMITMENT = approval_commitment_sha256(
    authority_kind="one_use_bootstrap",
    target_id="target:opaque-01",
    candidate_commit=CANDIDATE_COMMIT,
    candidate_tree=CANDIDATE_TREE,
    candidate_manifest_sha256=BOOTSTRAP_MANIFEST_SHA256,
    source_policy_sha256="b" * 64,
    execution_closure=CLOSURE,
)
APPROVAL = VerifiedHostApproval(
    "target:opaque-01",
    INSTALLED_APPROVAL_COMMITMENT,
    "b" * 64,
    CLOSURE,
)
BOOTSTRAP = VerifiedBootstrapApproval(
    target_id="target:opaque-01",
    approval_commitment_sha256=BOOTSTRAP_APPROVAL_COMMITMENT,
    source_policy_sha256="b" * 64,
    execution_closure=CLOSURE,
    one_use_nonce="nonce:opaque-bootstrap-01",
    candidate_commit=CANDIDATE_COMMIT,
    candidate_tree=CANDIDATE_TREE,
    candidate_manifest_sha256=BOOTSTRAP_MANIFEST_SHA256,
)
LINUX_CLOSURE = LinuxTrustedExecutionClosure(
    platform_id="linux-x86_64",
    system_executable_sha256=LinuxTrustedSystemExecutableDigests(
        uname="c" * 64,
        id="c" * 64,
        stat="c" * 64,
    ),
    python_sha256="c" * 64,
    runtime_manifest_sha256="d" * 64,
    preflight_runtime_tar_sha256="e" * 64,
    native_spawn_bridge_sha256="f" * 64,
)


def _zero_bootstrap_approval() -> VerifiedBootstrapApproval:
    closure = DarwinTrustedExecutionClosure(
        platform_id="darwin-arm64",
        system_executable_sha256=DarwinTrustedSystemExecutableDigests(
            uname="0" * 64,
            id="0" * 64,
            fdesetup="0" * 64,
            security="0" * 64,
            route="0" * 64,
            ipconfig="0" * 64,
            stat="0" * 64,
            plutil="0" * 64,
            lsof="0" * 64,
        ),
        python_sha256="0" * 64,
        runtime_manifest_sha256="0" * 64,
        preflight_runtime_tar_sha256="0" * 64,
        native_spawn_bridge_sha256="0" * 64,
    )
    return VerifiedBootstrapApproval(
        target_id="target:opaque-01",
        approval_commitment_sha256="a" * 64,
        source_policy_sha256="b" * 64,
        execution_closure=closure,
        one_use_nonce="nonce:opaque-bootstrap-01",
        candidate_commit=CANDIDATE_COMMIT,
        candidate_tree=CANDIDATE_TREE,
        candidate_manifest_sha256=BOOTSTRAP_MANIFEST_SHA256,
    )


class Runner:
    def __init__(self, *, physical_ready: bool = True) -> None:
        self.calls: list[tuple[str, ...]] = []
        self.physical_ready = physical_ready

    def run(self, argv: tuple[str, ...]) -> CommandResult:
        self.calls.append(argv)
        ready_bool = "true" if self.physical_ready else "false"
        values = {
            ("uname", "-m"): "arm64\n",
            ("id", "-un"): "test\n",
            ("fdesetup", "status"): "FileVault is On.\n",
            ("security", "list-keychains", "-d", "user"): (
                '    "/Users/test/Library/Keychains/login.keychain-db"\n'
            ),
            ("route", "-n", "get", "default"): "interface: en0\n",
            ("ipconfig", "getifaddr", "en0"): "192.168.50.10\n",
            ("tuntunctl", "source", "candidate", "--json"): (
                '{"commit":"' + CANDIDATE_COMMIT + '",'
                '"tree":"' + CANDIDATE_TREE + '",'
                '"dirty":false,"submodules":[]}\n'
            ),
            ("tuntunctl", "toolchain", "inventory", "--json"): (
                '{"python":"3.12.14","uv_lock_sha256":"'
                + "3" * 64
                + '","pnpm_lock_sha256":"'
                + "4" * 64
                + '","runtime_manifest_sha256":"'
                + "5" * 64
                + '"}\n'
            ),
            ("tuntunctl", "config", "verify", "--json"): (
                '{"schemas_current":true,"migrations_current":true,'
                '"model_manifest_current":true,"evidence_schemas_current":true}\n'
            ),
            ("tuntunctl", "storage", "clean-preflight", "--json"): (
                '{"owner_roots":true,"free_bytes":1073741824}\n'
            ),
            ("tuntunctl", "storage", "installed-preflight", "--json"): (
                '{"owner_roots":true,"database_access":true,"free_bytes":1073741824}\n'
            ),
            ("tuntunctl", "secrets", "preflight", "--json"): (
                '{"secrets_absent":true,"keychain_required_items":true}\n'
            ),
            ("tuntunctl", "network", "readiness", "--json"): (
                '{"firewall":true,"provider_account":'
                + ready_bool
                + ',"reachy":'
                + ready_bool
                + ',"admin_static":true,"downloads":true,"privacy":true}\n'
            ),
            ("tuntunctl", "system", "architecture", "--json"): '{"machine":"arm64"}\n',
            (
                "plutil",
                "-extract",
                "SoftResourceLimits.Core",
                "raw",
                str(Path("/Users/test/Library/LaunchAgents/com.tuntun.core.plist")),
            ): "0\n",
            ("tuntunctl", "service", "crash-probe", "--json"): (
                '{"core_files":0,"content_diagnostics":0}\n'
            ),
            ("tuntunctl", "service", "pid", "--json"): '{"pid":4321}\n',
            ("tuntunctl", "lan", "verify-commissioning", "--json"): (
                '{"verified":true,"private_dns":true,"certificate_match":true,'
                '"all_admin_devices":true,"drift":false}\n'
            ),
            ("lsof", "-nP", "-a", "-p", "4321", "-iTCP", "-sTCP:LISTEN"): (
                "Python TCP 127.0.0.1:8787 (LISTEN)\nPython TCP 192.168.50.10:7443 (LISTEN)\n"
            ),
            (
                "lsof",
                "-nP",
                "-iTCP:8787",
                "-iTCP:7443",
                "-iTCP:8443",
                "-sTCP:LISTEN",
            ): "",
            ("tuntunctl", "privacy", "activate", "--reason", "packaging", "--json"): (
                '{"egress_closed":true}\n'
            ),
            ("tuntunctl", "providers", "disable-new", "--json"): '{"disabled":true}\n',
            ("tuntunctl", "providers", "drain", "--timeout-seconds", "30", "--json"): (
                '{"in_flight":0,"ambiguous":0}\n'
            ),
            ("security", "find-generic-password", "-s", "tuntun.database", "-a", "root-v1"): (
                "ok\n"
            ),
        }
        if argv[:3] == ("stat", "-f", "%Su:%Lp"):
            return CommandResult(0, "test:700\n", "")
        return CommandResult(0, values[argv], "")


def test_upgrade_invokes_every_release_qualification_check() -> None:
    runner = Runner()
    report = run_installed_preflight("upgrade", Path("/Users/test"), runner, False, APPROVAL)

    assert report.ok
    assert {check.check_id for check in report.checks} == {
        "trusted_owner_target",
        "architecture",
        "filevault",
        "keychain_available",
        "resolved_interface",
        "candidate_git_identity",
        "runtime_toolchain_inventory",
        "lockfile_inventory",
        "config_schema_migration_model_evidence",
        "secret_inventory",
        "storage_permissions",
        "free_space",
        "firewall_readiness",
        "provider_account_readiness",
        "reachy_readiness",
        "admin_static_readiness",
        "download_privacy_readiness",
        "database_key",
        "owner_paths",
        "launchd_core_limit",
        "crash_diagnostics",
        "listeners",
        "privacy",
        "provider_drain",
    }
    assert ("tuntunctl", "providers", "drain", "--timeout-seconds", "30", "--json") in runner.calls


@pytest.mark.parametrize("mode", ("verify-installed", "upgrade", "repair"))
def test_installed_modes_require_complete_packaging_receipts(
    mode: Literal["verify-installed", "upgrade", "repair"],
) -> None:
    runner = Runner()
    report = run_installed_preflight(mode, Path("/Users/test"), runner, False, APPROVAL)

    required_checks = {
        "candidate_git_identity",
        "runtime_toolchain_inventory",
        "lockfile_inventory",
        "config_schema_migration_model_evidence",
        "secret_inventory",
        "storage_permissions",
        "database_key",
        "free_space",
        "firewall_readiness",
        "provider_account_readiness",
        "reachy_readiness",
        "admin_static_readiness",
        "download_privacy_readiness",
    }
    assert report.ok
    assert required_checks.issubset({check.check_id for check in report.checks})
    assert report.candidate_commit == CANDIDATE_COMMIT
    assert report.candidate_tree == CANDIDATE_TREE
    assert ("tuntunctl", "storage", "installed-preflight", "--json") in runner.calls
    assert ("tuntunctl", "storage", "clean-preflight", "--json") not in runner.calls


def test_missing_candidate_source_receipt_blocks_installed_preflight() -> None:
    class MissingSource(Runner):
        def run(self, argv: tuple[str, ...]) -> CommandResult:
            if argv == ("tuntunctl", "source", "candidate", "--json"):
                return CommandResult(1, "", "")
            return super().run(argv)

    report = run_installed_preflight(
        "verify-installed",
        Path("/Users/test"),
        MissingSource(),
        False,
        APPROVAL,
    )

    assert not report.ok
    check = next(item for item in report.checks if item.check_id == "candidate_git_identity")
    assert check.reason == "candidate_source_unclaimed"


def test_clean_install_runs_host_checks_without_assuming_initialized_state(tmp_path: Path) -> None:
    runner = Runner()
    report = run_clean_bootstrap_preflight(tmp_path, runner, BOOTSTRAP)

    assert report.ok
    assert {check.check_id for check in report.checks} == {
        "trusted_owner_target",
        "architecture",
        "filevault",
        "keychain_available",
        "resolved_interface",
        "storage_permissions",
        "free_space",
        "existing_runtime_absent",
        "ports_available",
    }
    forbidden = {
        "source",
        "toolchain",
        "config",
        "secrets",
        "network",
        "find-generic-password",
        "stat",
        "plutil",
        "crash-probe",
        "service",
        "installed-preflight",
    }
    assert all(not forbidden.intersection(call) for call in runner.calls)
    assert ("tuntunctl", "storage", "clean-preflight", "--json") in runner.calls


def test_clean_install_rejects_fabricated_zero_closure_before_host_commands(
    tmp_path: Path,
) -> None:
    runner = Runner()

    with pytest.raises(RuntimeError, match="^trusted owner target unavailable$"):
        run_clean_bootstrap_preflight(tmp_path, runner, _zero_bootstrap_approval())

    assert runner.calls == []


def test_clean_install_preflight_rejects_existing_or_broken_current_link(tmp_path: Path) -> None:
    current = tmp_path / "Library/Application Support/Tuntun/runtime/current"
    current.parent.mkdir(parents=True)
    current.symlink_to(current.parent / "releases/0.1.0-alpha.1")

    report = run_clean_bootstrap_preflight(tmp_path, Runner(), BOOTSTRAP)

    check = next(item for item in report.checks if item.check_id == "existing_runtime_absent")
    assert report.ok is False
    assert check.reason == "existing_runtime_detected_use_upgrade"


def test_lan_listener_allowance_requires_current_commissioning_receipt() -> None:
    runner = Runner()
    original = runner.run

    def run(argv: tuple[str, ...]) -> CommandResult:
        if argv == ("tuntunctl", "lan", "verify-commissioning", "--json"):
            return CommandResult(
                0,
                '{"verified":false,"private_dns":false,"certificate_match":false,'
                '"all_admin_devices":false,"drift":true}\n',
                "",
            )
        return original(argv)

    runner.run = run  # type: ignore[method-assign]

    report = run_installed_preflight(
        "verify-installed",
        Path("/Users/test"),
        runner,
        True,
        APPROVAL,
    )

    assert not report.ok
    assert (
        next(item for item in report.checks if item.check_id == "lan_commissioning").passed is False
    )


def test_verify_installed_does_not_run_upgrade_or_clean_install_checks() -> None:
    runner = Runner(physical_ready=False)
    report = run_installed_preflight(
        "verify-installed",
        Path("/Users/test"),
        runner,
        False,
        APPROVAL,
    )

    assert not report.ok
    assert {check.check_id for check in report.checks} == {
        "trusted_owner_target",
        "architecture",
        "filevault",
        "keychain_available",
        "resolved_interface",
        "candidate_git_identity",
        "runtime_toolchain_inventory",
        "lockfile_inventory",
        "config_schema_migration_model_evidence",
        "secret_inventory",
        "storage_permissions",
        "database_key",
        "free_space",
        "firewall_readiness",
        "provider_account_readiness",
        "reachy_readiness",
        "admin_static_readiness",
        "download_privacy_readiness",
        "owner_paths",
        "launchd_core_limit",
        "crash_diagnostics",
        "listeners",
    }
    assert (
        next(item for item in report.checks if item.check_id == "provider_account_readiness").passed
        is False
    )
    assert (
        next(item for item in report.checks if item.check_id == "reachy_readiness").passed is False
    )
    forbidden = {"clean-preflight", "privacy", "providers"}
    assert all(not forbidden.intersection(call) for call in runner.calls)


def test_architecture_match_cannot_replace_trusted_owner_target() -> None:
    with pytest.raises(RuntimeError, match="trusted owner target unavailable"):
        run_clean_bootstrap_preflight(Path("/Users/test"), Runner(), object())
    with pytest.raises(RuntimeError, match="trusted owner target unavailable"):
        run_installed_preflight("upgrade", Path("/Users/test"), Runner(), False, object())


def test_linux_distribution_ci_closure_cannot_authorize_macos_host_preflight() -> None:
    linux_bootstrap = VerifiedBootstrapApproval(
        target_id="target:opaque-01",
        approval_commitment_sha256="a" * 64,
        source_policy_sha256="b" * 64,
        execution_closure=LINUX_CLOSURE,
        one_use_nonce="nonce:opaque-bootstrap-01",
        candidate_commit=CANDIDATE_COMMIT,
        candidate_tree=CANDIDATE_TREE,
        candidate_manifest_sha256=BOOTSTRAP_MANIFEST_SHA256,
    )
    with pytest.raises(RuntimeError, match="^trusted owner target unavailable$"):
        run_clean_bootstrap_preflight(Path("/Users/test"), Runner(), linux_bootstrap)


def test_command_failure_does_not_disclose_arguments_or_output() -> None:
    class Failing:
        def run(self, argv: tuple[str, ...]) -> CommandResult:
            return CommandResult(1, "private-stdout", "private-stderr")

    with pytest.raises(RuntimeError, match="^preflight command failed$") as caught:
        required(Failing(), ("stat", "-f", "%Su:%Lp", "/Users/private-path-sentinel"))
    assert "private" not in str(caught.value)
    assert "/Users" not in str(caught.value)
