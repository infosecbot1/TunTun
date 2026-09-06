from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import pytest
from tuntun_core.adapters.keychain.provider import InMemorySecretProvider

from tests.security.task5_evidence_support import NOW, FixedClock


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
