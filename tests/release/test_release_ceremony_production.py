from __future__ import annotations

import shutil
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import pytest
from tuntun_core.adapters.keychain.provider import InMemorySecretProvider

import scripts.evidence as evidence
from tests.security.task5_evidence_support import (
    NOW,
    Candidate,
    FixedClock,
    build_registry,
    make_commissioning_envelope,
    make_qualification_envelope,
    signer_specs,
)


@dataclass(frozen=True, slots=True)
class RecordedProcess:
    args: tuple[str, ...]
    returncode: int = 0
    stdout: str = "ok\n"
    stderr: str = ""


class RecordingExecutor:
    def __init__(self) -> None:
        self.calls: list[tuple[str, ...]] = []

    def run(self, argv: tuple[str, ...], *, cwd: Path) -> RecordedProcess:
        self.calls.append(argv)
        return RecordedProcess(argv)


class QualificationBuildExecutor(RecordingExecutor):
    def run(self, argv: tuple[str, ...], *, cwd: Path) -> RecordedProcess:
        self.calls.append(argv)
        if argv[:3] == ("git", "archive", "--format=tar"):
            output = Path(argv[4])
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(b"source archive\n")
        elif argv[:2] == ("uv", "build"):
            out_dir = Path(argv[-1])
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / f"{argv[3]}.whl").write_bytes(b"wheel\n")
        elif argv[:3] == ("pnpm", "--filter", "@tuntun/admin"):
            dist = cwd / "apps" / "admin" / "dist"
            dist.mkdir(parents=True, exist_ok=True)
            (dist / "index.html").write_text("<html></html>\n", encoding="utf-8")
        elif argv[:3] in {
            ("uv", "run", "cyclonedx-py"),
            ("pnpm", "exec", "cyclonedx-npm"),
            ("uv", "run", "pip-licenses"),
        }:
            return RecordedProcess(argv, stdout='{"ok":true}\n')
        return RecordedProcess(argv)


def test_promote_verified_release_candidate_copies_only_identical_snapshot_bytes(tmp_path) -> None:
    from scripts.run_release_ceremony import promote_verified_release_candidate

    first = tmp_path / "qualification-a"
    second = tmp_path / "qualification-b"
    for root in (first, second):
        (root / "dist").mkdir(parents=True)
        (root / "dist" / "artifact.txt").write_bytes(b"release-bytes\n")
    output = tmp_path / "dist" / "release-candidate"

    manifest = promote_verified_release_candidate(first, second, output)

    assert (output / "dist" / "artifact.txt").read_bytes() == b"release-bytes\n"
    assert manifest.root_sha256
    assert manifest.files == (
        {
            "path": "dist/artifact.txt",
            "sha256": manifest.files[0]["sha256"],
            "size": len(b"release-bytes\n"),
        },
    )

    (second / "dist" / "artifact.txt").write_bytes(b"rebuilt-bytes\n")
    try:
        promote_verified_release_candidate(first, second, tmp_path / "candidate-bad")
    except RuntimeError as error:
        assert "release candidate snapshots differ" in str(error)
    else:
        raise AssertionError("mismatched qualification snapshots were promoted")


def test_production_release_runner_uses_concrete_collectors_scanners_and_executor(
    tmp_path,
) -> None:
    from scripts.run_release_ceremony import ProductionReleaseRunner, ReleaseCeremonyConfig

    executor = RecordingExecutor()
    runner = ProductionReleaseRunner(
        ReleaseCeremonyConfig(
            root=tmp_path,
            candidate_version="0.1.0-beta.1",
            source_date_epoch=1_777_777_777,
            release_candidate_dir=tmp_path / "dist" / "release-candidate",
            schema_root=Path("security/schemas"),
            signer_registry_path=Path("security/evidence-signers-v1.json"),
        ),
        executor=executor,
        secret_provider=InMemorySecretProvider(),
        clock=FixedClock(NOW),
    )

    runner.run(("uv", "run", "python", "scripts/verify_private_data.py", ".", "dist", "var"))

    assert executor.calls == [
        ("uv", "run", "python", "scripts/verify_private_data.py", ".", "dist", "var"),
    ]
    assert runner.target_collector().__class__.__name__ == "ProductionTargetRuntimeCollector"
    assert runner.network_scanner("lan").__class__.__name__ == "ProductionNetworkVantageScanner"


def test_production_network_scanner_reports_open_nmap_ports(tmp_path) -> None:
    from scripts.run_release_ceremony import ProductionReleaseRunner, ReleaseCeremonyConfig

    runner = ProductionReleaseRunner(
        ReleaseCeremonyConfig(
            root=tmp_path,
            candidate_version="0.1.0-beta.1",
            source_date_epoch=1_777_777_777,
            release_candidate_dir=tmp_path / "dist" / "release-candidate",
            schema_root=Path("security/schemas"),
            signer_registry_path=Path("security/evidence-signers-v1.json"),
        ),
        executor=RecordingExecutor(),
        clock=FixedClock(NOW),
    )
    scanner = runner.network_scanner("lan")

    parsed = scanner.parse_nmap_xml(
        """<?xml version="1.0"?>
        <nmaprun>
          <host>
            <ports>
              <port protocol="tcp" portid="443"><state state="open"/></port>
              <port protocol="tcp" portid="22"><state state="closed"/></port>
            </ports>
          </host>
        </nmaprun>"""
    )

    assert parsed.unexpected_open_ports == ("tcp/443",)
    with pytest.raises(RuntimeError, match="not valid nmap XML"):
        scanner.parse_nmap_xml("<nmaprun>")


def test_release_ceremony_paths_are_root_relative_and_beneath_root(tmp_path) -> None:
    from scripts.run_release_ceremony import _config_from_args

    root = tmp_path / "repo"
    root.mkdir()
    config = _config_from_args(
        SimpleNamespace(
            root=root,
            version="0.1.0-beta.1",
            source_date_epoch=1_777_777_777,
            candidate_dir=Path("dist/release-candidate"),
            schema_root=Path("security/schemas"),
            signer_registry=Path("security/evidence-signers-v1.json"),
        )
    )

    assert config.release_candidate_dir == root / "dist" / "release-candidate"
    assert config.schema_root == root / "security" / "schemas"
    with pytest.raises(RuntimeError, match="candidate-dir must be beneath release root"):
        _config_from_args(
            SimpleNamespace(
                root=root,
                version="0.1.0-beta.1",
                source_date_epoch=1_777_777_777,
                candidate_dir=tmp_path / "outside-candidate",
                schema_root=Path("security/schemas"),
                signer_registry=Path("security/evidence-signers-v1.json"),
            )
        )


def test_qualification_reachy_artifacts_keep_assembler_tar_gz_sidecar_names(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from scripts.run_release_ceremony import (
        ProductionReleaseRunner,
        ReleaseCandidate,
        ReleaseCeremonyConfig,
    )

    root = tmp_path / "repo"
    (root / "models").mkdir(parents=True)
    (root / "models" / "manifest.yaml").write_text("models: []\n", encoding="utf-8")
    reachy = tmp_path / "tuntun-edge-0.1.0-beta.1.tar.gz"
    reachy.write_bytes(b"reachy package\n")
    reachy_sha = tmp_path / "tuntun-edge-0.1.0-beta.1.tar.gz.sha256"
    reachy_sha.write_text(f"{sha256(reachy.read_bytes()).hexdigest()}  {reachy.name}\n")
    reachy_manifest = tmp_path / "tuntun-edge-0.1.0-beta.1.tar.gz.manifest.json"
    reachy_manifest.write_text('{"schema_version":"test"}\n', encoding="utf-8")
    monkeypatch.setenv("TUNTUN_REACHY_PACKAGE", str(reachy))
    monkeypatch.setenv("TUNTUN_REACHY_PACKAGE_SHA256", str(reachy_sha))
    monkeypatch.setenv("TUNTUN_REACHY_PACKAGE_MANIFEST", str(reachy_manifest))
    runner = ProductionReleaseRunner(
        ReleaseCeremonyConfig(
            root=root,
            candidate_version="0.1.0-beta.1",
            source_date_epoch=1_777_777_777,
            release_candidate_dir=root / "dist" / "release-candidate",
            schema_root=Path("security/schemas"),
            signer_registry_path=Path("security/evidence-signers-v1.json"),
        ),
        executor=QualificationBuildExecutor(),
    )

    snapshot = runner.build_qualification(
        ReleaseCandidate(
            version="0.1.0-beta.1",
            commit="4a9af98b3851ac97f04c391454a0a2712f41cb4b",
            source_date_epoch=1_777_777_777,
            installed_artifact_sha256="0" * 64,
        ),
        "qualification-a",
    )

    by_role = {item["role"]: item for item in snapshot.artifacts}
    assert by_role["reachy_package"]["path"] == "dist/tuntun-edge-0.1.0-beta.1.tar.gz"
    assert by_role["reachy_package_sha256"]["path"] == "dist/tuntun-edge-0.1.0-beta.1.tar.gz.sha256"
    assert (
        by_role["reachy_package_manifest"]["path"]
        == "dist/tuntun-edge-0.1.0-beta.1.tar.gz.manifest.json"
    )


def test_production_tool_versions_match_signed_security_payload_shape() -> None:
    from scripts.run_release_ceremony import ROOT, ProductionReleaseRunner, ReleaseCeremonyConfig
    from scripts.verify_release_evidence import REQUIRED_SECURITY_TOOL_NAMES

    runner = ProductionReleaseRunner(
        ReleaseCeremonyConfig(
            root=ROOT,
            candidate_version="0.1.0-beta.1",
            source_date_epoch=1_777_777_777,
            release_candidate_dir=ROOT / "dist" / "release-candidate",
            schema_root=ROOT / "security" / "schemas",
            signer_registry_path=ROOT / "security" / "evidence-signers-v1.json",
        )
    )

    tools = runner.tool_versions()

    assert set(tools) == REQUIRED_SECURITY_TOOL_NAMES
    assert all(set(record) == {"version", "sha256", "source"} for record in tools.values())
    assert all(len(record["sha256"]) == 64 for record in tools.values())


def test_release_ceremony_verify_rejects_unsigned_nonqualified_candidate_tree(
    tmp_path,
    capsys,
) -> None:
    from scripts.run_release_ceremony import main as release_ceremony

    root = tmp_path / "repo"
    candidate = root / "dist" / "release-candidate"
    candidate.mkdir(parents=True)
    (candidate / "unsigned.txt").write_text("not release evidence\n", encoding="utf-8")

    result = release_ceremony(
        (
            "verify",
            "--root",
            str(root),
            "--candidate-dir",
            str(candidate),
            "--schema-root",
            str(root / "security" / "schemas"),
            "--signer-registry",
            str(root / "security" / "evidence-signers-v1.json"),
        )
    )

    assert result == 2
    assert "signed release evidence bundle missing" in capsys.readouterr().out


def test_release_ceremony_verify_reopens_qualified_candidate_bytes(tmp_path, capsys) -> None:
    from scripts.run_release_ceremony import main as release_ceremony
    from tests.security.task5_evidence_support import SCHEMA_ROOT
    from tests.security.test_supply_chain_evidence import _security_envelope_for_target_receipts

    candidate_dir = tmp_path / "candidate"
    candidate_dir.mkdir()
    receipts, qualification, security = _security_envelope_for_target_receipts(candidate_dir)
    expected_config_sha256 = receipts.runner.config_sha256()
    shutil.rmtree(candidate_dir / "runtime")
    shutil.rmtree(candidate_dir / "config")
    shutil.copytree(SCHEMA_ROOT, candidate_dir / "security" / "schemas")
    evidence_root = candidate_dir / "security" / "evidence"
    for name, envelope in {
        "security-evidence.json": security,
        "qualification-manifest.json": qualification,
        "target-commissioning.json": receipts.commissioning,
    }.items():
        (evidence_root / name).parent.mkdir(parents=True, exist_ok=True)
        (evidence_root / name).write_bytes(evidence.canonical(envelope.model_dump(mode="json")))
    for role, name in {
        "target_runtime": "target-runtime.json",
        "lan_scan": "lan-scan.json",
        "outer_scan": "outer-scan.json",
    }.items():
        (evidence_root / "requests" / name).parent.mkdir(parents=True, exist_ok=True)
        (evidence_root / "requests" / name).write_bytes(
            evidence.canonical(receipts.requests[role].model_dump(mode="json"))
        )
        (evidence_root / "receipts" / name).parent.mkdir(parents=True, exist_ok=True)
        (evidence_root / "receipts" / name).write_bytes(
            evidence.canonical(receipts.receipts[role].model_dump(mode="json"))
        )
    (evidence_root / "target-fact-hashes.json").write_bytes(
        evidence.canonical(dict(receipts.candidate.fact_hashes))
    )
    (evidence_root / "candidate-binding.json").write_bytes(
        evidence.canonical(
            {
                "schema_version": "tuntun.release-candidate-binding.v1",
                "candidate_version": receipts.candidate.version,
                "commit": receipts.candidate.commit,
                "source_date_epoch": receipts.candidate.source_date_epoch,
                "installed_artifact_sha256": receipts.candidate.installed_artifact_sha256,
                "config_sha256": expected_config_sha256,
                "verification_monotonic_ns": receipts.verification_monotonic_ns,
            }
        )
    )
    artifact_path = candidate_dir / qualification.payload["artifacts"][0]["path"]
    artifact_path.write_text("tampered\n", encoding="utf-8")

    result = release_ceremony(
        (
            "verify",
            "--root",
            str(candidate_dir),
            "--candidate-dir",
            ".",
            "--schema-root",
            "security/schemas",
            "--signer-registry",
            "evidence-signers-v1.json",
        )
    )

    assert result == 2
    assert "qualified artifact mismatch" in capsys.readouterr().out


def test_qualify_command_persists_full_signed_release_evidence_bundle(
    tmp_path,
    monkeypatch,
) -> None:
    import scripts.run_release_ceremony as ceremony
    from tests.security.task5_evidence_support import Candidate, signer_specs

    class FakeRunner:
        def __init__(self, config) -> None:
            self.config = config
            self.calls: list[str] = []

        def require_keychain_registry_binding(self) -> None:
            self.calls.append("registry")

        def evidence_signer(self, purpose: str):
            return keys[purpose].signer

        def _run_checked(self, argv: tuple[str, ...]) -> SimpleNamespace:
            assert argv == ("git", "rev-parse", "HEAD")
            return SimpleNamespace(stdout=f"{candidate.commit}\n")

        def assert_clean_frozen_commit(self, commit: str) -> None:
            assert commit == candidate.commit

        def now(self):
            return NOW

        def build_qualification(self, _candidate, label: str):
            snapshot = tmp_path / "repo" / "var" / "release" / label
            (snapshot / "dist").mkdir(parents=True)
            (snapshot / "dist" / "artifact.txt").write_text("candidate\n", encoding="utf-8")
            body = (snapshot / "dist" / "artifact.txt").read_bytes()
            artifact = {
                "role": "source_archive",
                "path": "dist/artifact.txt",
                "sha256": sha256(body).hexdigest(),
                "size": len(body),
                "platform": "source",
                "toolchain": "test",
            }
            return ceremony.QualificationSnapshot(
                root=snapshot,
                artifacts=(artifact,),
                manifest=evidence.canonical({"artifacts": [artifact]}),
                bytes_by_role={"source_archive": body},
            )

        def install_evidence_pending_exact_bytes(self, *_args, **_kwargs) -> None:
            self.calls.append("install")

        def verify_evidence_pending_install(self, *_args, **_kwargs) -> None:
            self.calls.append("verify-install")

    candidate = Candidate()
    keys = signer_specs()
    qualification = keys["qualification"].signer.sign({"schema_version": "qualification"})
    commissioning = keys["target_commissioning"].signer.sign({"schema_version": "commissioning"})
    security = keys["security"].signer.sign({"schema_version": "security"})
    requests = {
        role: keys["collection_request"].signer.sign({"schema_version": role})
        for role in ("target_runtime", "lan_scan", "outer_scan")
    }
    receipts = {
        "target_runtime": keys["target_runtime"].signer.sign({"schema_version": "target_runtime"}),
        "lan_scan": keys["network_scan"].signer.sign({"schema_version": "lan_scan"}),
        "outer_scan": keys["network_scan"].signer.sign({"schema_version": "outer_scan"}),
    }
    (tmp_path / "repo").mkdir()
    runner = FakeRunner(tmp_path / "repo")

    monkeypatch.setattr(ceremony, "_require_physical_gate", lambda: None)
    monkeypatch.setattr(ceremony, "_macos_keychain_provider", lambda: object())
    monkeypatch.setattr(ceremony, "ProductionReleaseRunner", lambda config, secret_provider: runner)
    monkeypatch.setattr(ceremony, "qualify", lambda *_args: qualification, raising=False)
    monkeypatch.setattr(ceremony, "commission_target", lambda *_args: commissioning, raising=False)

    def collect_with_current_candidate_binding(*_args):
        binding = evidence.parse_control_json(
            tmp_path
            / "repo"
            / "dist"
            / "release-candidate"
            / "security"
            / "evidence"
            / "candidate-binding.json",
            max_bytes=65_536,
            require_canonical=True,
        )
        assert binding["candidate_version"] == candidate.version
        assert binding["commit"] == candidate.commit
        assert binding["source_date_epoch"] == candidate.source_date_epoch
        return security

    monkeypatch.setattr(ceremony, "collect", collect_with_current_candidate_binding, raising=False)
    monkeypatch.setattr(
        ceremony, "extract_collection_evidence", lambda *_args: (requests, receipts), raising=False
    )

    ceremony.qualify_command(
        SimpleNamespace(
            root=tmp_path / "repo",
            version=candidate.version,
            source_date_epoch=candidate.source_date_epoch,
            candidate_dir=Path("dist/release-candidate"),
            schema_root=Path("security/schemas"),
            signer_registry=Path("security/evidence-signers-v1.json"),
            lan_scanner_identity="lan-scanner-v1",
            outer_scanner_identity="outer-scanner-v1",
            lan_scan_target="192.168.50.10",
            outer_scan_target="203.0.113.10",
        )
    )

    evidence_root = tmp_path / "repo" / "dist" / "release-candidate" / "security" / "evidence"
    assert (evidence_root / "qualification-manifest.json").is_file()
    assert (evidence_root / "target-commissioning.json").is_file()
    assert (evidence_root / "security-evidence.json").is_file()
    assert (evidence_root / "requests" / "target-runtime.json").is_file()
    assert (evidence_root / "receipts" / "outer-scan.json").is_file()


def test_target_evidence_identity_is_cryptographic_and_rechecked_against_commissioning(
    tmp_path,
    monkeypatch,
) -> None:
    from scripts.run_release_ceremony import (
        TARGET_EVIDENCE_KEY_ACCOUNT,
        TARGET_EVIDENCE_KEY_SERVICE,
        ProductionReleaseRunner,
        ReleaseCeremonyConfig,
    )

    provider = InMemorySecretProvider()
    runner = ProductionReleaseRunner(
        ReleaseCeremonyConfig(
            root=tmp_path,
            candidate_version="0.1.0-beta.1",
            source_date_epoch=1_777_777_777,
            release_candidate_dir=tmp_path / "dist" / "release-candidate",
            schema_root=Path("security/schemas"),
            signer_registry_path=Path("security/evidence-signers-v1.json"),
        ),
        executor=RecordingExecutor(),
        secret_provider=provider,
        clock=FixedClock(NOW),
    )
    monkeypatch.setattr(runner, "require_keychain_registry_binding", lambda: None)
    hardware_sha256 = "a" * 64
    qualification_sha256 = "b" * 64

    identity = runner.provision_target_evidence_identity(
        namespace="tuntun.release.qualification-target.v1",
        hardware_identity_sha256=hardware_sha256,
        qualification_manifest_sha256=qualification_sha256,
    )

    assert identity.key_id != "target-runtime-v1"
    assert identity.cert_fingerprint != hardware_sha256
    runner.target_collector().require_target_evidence_identity(
        namespace="tuntun.release.qualification-target.v1",
        key_id=identity.key_id,
        cert_fingerprint=identity.cert_fingerprint,
        hardware_identity_sha256=hardware_sha256,
        qualification_manifest_sha256=qualification_sha256,
    )

    provider.set(TARGET_EVIDENCE_KEY_SERVICE, TARGET_EVIDENCE_KEY_ACCOUNT, b"\x33" * 32)
    with pytest.raises(RuntimeError, match="target evidence identity"):
        runner.target_collector().require_target_evidence_identity(
            namespace="tuntun.release.qualification-target.v1",
            key_id=identity.key_id,
            cert_fingerprint=identity.cert_fingerprint,
            hardware_identity_sha256=hardware_sha256,
            qualification_manifest_sha256=qualification_sha256,
        )


def test_network_scanner_verifies_target_evidence_peer_with_commissioning_bound_command(
    tmp_path,
) -> None:
    from scripts.run_release_ceremony import ProductionReleaseRunner, ReleaseCeremonyConfig

    executor = RecordingExecutor()
    runner = ProductionReleaseRunner(
        ReleaseCeremonyConfig(
            root=tmp_path,
            candidate_version="0.1.0-beta.1",
            source_date_epoch=1_777_777_777,
            release_candidate_dir=tmp_path / "dist" / "release-candidate",
            schema_root=Path("security/schemas"),
            signer_registry_path=Path("security/evidence-signers-v1.json"),
        ),
        executor=executor,
        clock=FixedClock(NOW),
    )
    scanner = runner.network_scanner("lan")

    scanner.require_target_evidence_peer(
        namespace="tuntun.release.qualification-target.v1",
        key_id="target-evidence-ed25519-v1:abcdef0123456789",
        cert_fingerprint="c" * 64,
        target="192.168.50.10",
    )

    assert (
        "tuntunctl",
        "qualification",
        "verify-target-evidence-peer",
        "--target",
        "192.168.50.10",
        "--namespace",
        "tuntun.release.qualification-target.v1",
        "--key-id",
        "target-evidence-ed25519-v1:abcdef0123456789",
        "--cert-fingerprint",
        "c" * 64,
    ) in executor.calls


@pytest.mark.parametrize(
    "candidate_manifest_names",
    [
        (),
        ("release-manifest.json",),
        ("installed-release.json",),
        ("release-manifest.json", "installed-release.json"),
    ],
)
def test_production_runner_installs_and_verifies_exact_bytes_on_clean_target(
    tmp_path, monkeypatch, candidate_manifest_names: tuple[str, ...]
) -> None:
    from scripts.run_release_ceremony import (
        PHYSICAL_GATE_ENV,
        ProductionReleaseRunner,
        ReleaseCeremonyConfig,
        _tree_manifest,
    )

    candidate = Candidate()
    keys = signer_specs()
    candidate_dir = tmp_path / "candidate"
    qualification_runner = __import__(
        "tests.security.task5_evidence_support", fromlist=["QualificationRunner"]
    ).QualificationRunner(candidate_dir, candidate)
    candidate_manifest = b'{"synthetic_signed_candidate":"preserve-exact-bytes"}'
    for name in candidate_manifest_names:
        (candidate_dir / name).write_bytes(candidate_manifest)
    qualification = make_qualification_envelope(
        candidate, qualification_runner, keys["qualification"].signer
    )
    commissioning = make_commissioning_envelope(
        qualification_runner,
        keys["target_commissioning"].signer,
        evidence.signed_envelope_sha256(qualification),
    )
    registry_dir = tmp_path / "registry"
    build_registry(registry_dir, keys)
    runner = ProductionReleaseRunner(
        ReleaseCeremonyConfig(
            root=tmp_path,
            candidate_version=candidate.version,
            source_date_epoch=candidate.source_date_epoch,
            release_candidate_dir=candidate_dir,
            schema_root=Path("security/schemas").resolve(),
            signer_registry_path=registry_dir / "evidence-signers-v1.json",
            runtime_root=tmp_path / "runtime",
            config_root=tmp_path / "config",
        ),
        executor=RecordingExecutor(),
        clock=FixedClock(NOW),
    )
    monkeypatch.setenv(PHYSICAL_GATE_ENV, "1")

    runner.install_evidence_pending_exact_bytes(
        qualification,
        commissioning,
        expected_manifest_sha256=evidence.signed_envelope_sha256(qualification),
    )

    current = runner.runtime_root / "current"
    assert current.is_symlink()
    installed_release = current.resolve(strict=True)
    for name in candidate_manifest_names:
        assert (installed_release / name).read_bytes() == candidate_manifest
    assert _tree_manifest(installed_release) == _tree_manifest(candidate_dir)
    manifest = evidence.parse_control_json(
        installed_release.with_name(installed_release.name + ".installed-release.json"),
        max_bytes=65_536,
        require_canonical=True,
    )
    installed_artifact_sha256 = _tree_manifest(candidate_dir).root_sha256
    assert manifest == {
        "schema_version": "tuntun.installed-release.v1",
        "version": candidate.version,
        "commit": candidate.commit,
        "installed_artifact_sha256": installed_artifact_sha256,
    }
    for artifact in qualification.payload["artifacts"]:
        assert (installed_release / artifact["path"]).read_bytes() == (
            candidate_dir / artifact["path"]
        ).read_bytes()
    assert (runner.config_root / "tls" / "core-cert.pem").is_file()

    runner.verify_evidence_pending_install(
        qualification,
        commissioning,
        expected_manifest_sha256=evidence.signed_envelope_sha256(qualification),
    )
    for candidate_manifest_name in candidate_manifest_names:
        (installed_release / candidate_manifest_name).write_bytes(b"changed candidate manifest")
        with pytest.raises(RuntimeError, match="qualified artifact mismatch"):
            runner.verify_evidence_pending_install(
                qualification,
                commissioning,
                expected_manifest_sha256=evidence.signed_envelope_sha256(qualification),
            )
        (installed_release / candidate_manifest_name).write_bytes(candidate_manifest)
    (installed_release / qualification.payload["artifacts"][0]["path"]).write_text(
        "tampered\n", encoding="utf-8"
    )
    with pytest.raises(RuntimeError, match="qualified artifact mismatch"):
        runner.verify_evidence_pending_install(
            qualification,
            commissioning,
            expected_manifest_sha256=evidence.signed_envelope_sha256(qualification),
        )


class FakePacketProcess:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.returncode: int | None = None
        self.killed = False

    def poll(self) -> int | None:
        return self.returncode

    def terminate(self) -> None:
        self.events.append("terminate")
        self.returncode = -15

    def kill(self) -> None:
        self.events.append("kill")
        self.killed = True
        self.returncode = -9

    def communicate(self, timeout: float | None = None) -> tuple[str, str]:
        self.events.append(f"communicate:{timeout}")
        return (
            "1693915200.1 IP 192.168.50.10.8787 > 192.168.50.20.50100: tcp 0\n",
            "",
        )


class PacketExecutor(RecordingExecutor):
    def __init__(self) -> None:
        super().__init__()
        self.events: list[str] = []
        self.process = FakePacketProcess(self.events)

    def popen(self, argv: tuple[str, ...], *, cwd: Path) -> FakePacketProcess:
        self.events.append(f"start:{' '.join(argv)}")
        return self.process


def test_production_packet_capture_runs_around_controlled_turn_and_reaps(tmp_path) -> None:
    from scripts.collect_target_runtime import PACKET_FACT_COMMAND
    from scripts.run_release_ceremony import ProductionReleaseRunner, ReleaseCeremonyConfig

    executor = PacketExecutor()
    runner = ProductionReleaseRunner(
        ReleaseCeremonyConfig(
            root=tmp_path,
            candidate_version="0.1.0-beta.1",
            source_date_epoch=1_777_777_777,
            release_candidate_dir=tmp_path / "candidate",
            schema_root=Path("security/schemas"),
            signer_registry_path=Path("security/evidence-signers-v1.json"),
        ),
        executor=executor,
        clock=FixedClock(NOW),
    )
    collector = runner.target_collector()

    with collector.packet_header_observation(PACKET_FACT_COMMAND) as observation:
        executor.events.append("controlled-turn")
        assert executor.process.returncode is None

    assert observation.stdout.startswith("1693915200.1 IP ")
    assert executor.calls == []
    assert executor.events == [
        "start:/usr/sbin/tcpdump -q -n -tt -l",
        "controlled-turn",
        "terminate",
        "communicate:5.0",
    ]


def test_production_unexpected_endpoint_count_reconciles_raw_runtime_facts(tmp_path) -> None:
    from scripts.run_release_ceremony import ProductionReleaseRunner, ReleaseCeremonyConfig

    runner = ProductionReleaseRunner(
        ReleaseCeremonyConfig(
            root=tmp_path,
            candidate_version="0.1.0-beta.1",
            source_date_epoch=1_777_777_777,
            release_candidate_dir=tmp_path / "candidate",
            schema_root=Path("security/schemas"),
            signer_registry_path=Path("security/evidence-signers-v1.json"),
        ),
        executor=RecordingExecutor(),
        clock=FixedClock(NOW),
    )
    collector = runner.target_collector()

    assert collector.unexpected_endpoint_count({}, raw_facts={}) == 0
    assert (
        collector.unexpected_endpoint_count(
            {},
            raw_facts={
                "process_tree": "4101 1 501 /usr/local/bin/tuntun-core\n",
                "dns": "nameserver[0] : 8.8.8.8\n",
                "listeners": (
                    "COMMAND PID USER FD TYPE DEVICE SIZE/OFF NODE NAME\n"
                    "Python 4101 owner 5u IPv4 0x0 0t0 TCP 127.0.0.1:8787 (LISTEN)\n"
                    "Python 4102 owner 6u IPv4 0x0 0t0 TCP 0.0.0.0:9999 (LISTEN)\n"
                ),
                "sockets": (
                    "COMMAND PID USER FD TYPE DEVICE SIZE/OFF NODE NAME\n"
                    "Python 4101 owner 7u IPv4 0x0 0t0 TCP "
                    "192.168.50.10:50100->8.8.8.8:443 (ESTABLISHED)\n"
                ),
                "packet_egress": ("1693915200.1 IP 192.168.50.10.50100 > 8.8.8.8.443: tcp 0\n"),
            },
        )
        == 3
    )
