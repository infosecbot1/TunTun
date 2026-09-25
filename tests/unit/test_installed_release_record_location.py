from __future__ import annotations

from hashlib import sha256
from pathlib import Path

import pytest

from scripts import collect_target_runtime as collector
from scripts import run_release_ceremony as ceremony
from scripts.evidence import canonical
from tests.security.task5_evidence_support import make_target_receipts

RECORD = {
    "schema_version": "tuntun.installed-release.v1",
    "version": "0.1.0-beta.1",
    "commit": "a" * 40,
    "installed_artifact_sha256": "b" * 64,
}


class ForbiddenCollector:
    def run_checked(self, command: tuple[str, ...]) -> None:
        raise AssertionError("invalid metadata reached an external command")


def layout(tmp_path: Path) -> tuple[Path, Path]:
    runtime = tmp_path / "runtime"
    release = runtime / "releases" / "candidate"
    release.mkdir(parents=True)
    (runtime / "current").symlink_to(Path("releases/candidate"))
    return runtime, release


def record_path(release: Path) -> Path:
    return release.with_name(release.name + ".installed-release.json")


def observe(reader: str, runtime: Path) -> object:
    if reader == "ceremony":
        return ceremony._read_installed_manifest(ceremony._current_release_dir(runtime))
    return collector._installed_binding(
        runtime, runtime.parent / "config", ForbiddenCollector(), {}
    )


def test_ceremony_reads_only_release_sibling_record(tmp_path: Path) -> None:
    runtime, release = layout(tmp_path)
    record_path(release).write_bytes(canonical(RECORD))
    (release / "release-manifest.json").write_bytes(b"original signed candidate bytes")
    (release / "installed-release.json").write_bytes(b"candidate-owned same-name file")
    assert observe("ceremony", runtime) == RECORD


def test_collector_hashes_sibling_record_with_both_candidate_names(tmp_path: Path) -> None:
    receipts = make_target_receipts(tmp_path)
    runtime = receipts.runner.runtime_root
    release = (runtime / "current").resolve(strict=True)
    for name in ("release-manifest.json", "installed-release.json"):
        (release / name).write_bytes(b"candidate-owned bytes, not an installed observation")
    binding = collector._installed_binding(
        runtime,
        receipts.runner.config_root,
        receipts.runner.target_runner,
        receipts.commissioning.payload,
    )
    assert (
        binding["installed_manifest_sha256"]
        == sha256(record_path(release).read_bytes()).hexdigest()
    )
    assert binding["commit"] == receipts.candidate.commit


@pytest.mark.parametrize("reader", ["ceremony", "collector"])
@pytest.mark.parametrize("record_state", ["missing", "symlink"])
def test_invalid_sibling_record_never_falls_back_to_candidate_files(
    tmp_path: Path, reader: str, record_state: str
) -> None:
    runtime, release = layout(tmp_path)
    for path in (
        runtime / "installed-release.json",
        release / "release-manifest.json",
        release / "installed-release.json",
    ):
        path.write_bytes(canonical(RECORD))
    if record_state == "symlink":
        record_path(release).symlink_to(release / "installed-release.json")
    with pytest.raises(RuntimeError, match="installed release manifest invalid"):
        observe(reader, runtime)


@pytest.mark.parametrize("reader", ["ceremony", "collector"])
def test_current_switch_never_reuses_previous_release_record(tmp_path: Path, reader: str) -> None:
    runtime, release = layout(tmp_path)
    record_path(release).write_bytes(canonical(RECORD))
    replacement = release.with_name("replacement")
    replacement.mkdir()
    (runtime / "current").unlink()
    (runtime / "current").symlink_to(Path("releases/replacement"))
    with pytest.raises(RuntimeError, match="installed release manifest invalid"):
        observe(reader, runtime)
    assert record_path(release).read_bytes() == canonical(RECORD)


@pytest.mark.parametrize("reader", ["ceremony", "collector"])
@pytest.mark.parametrize("target_kind", ["releases_root", "regular_file", "outside"])
def test_sibling_lookup_requires_contained_release_directory(
    tmp_path: Path, reader: str, target_kind: str
) -> None:
    runtime, release = layout(tmp_path)
    if target_kind == "releases_root":
        target = release.parent
    elif target_kind == "regular_file":
        target = release.with_name("not-a-directory")
        target.write_bytes(b"not a release")
    else:
        target = tmp_path / "outside"
        target.mkdir()
    record_path(target).write_bytes(canonical(RECORD))
    (runtime / "current").unlink()
    (runtime / "current").symlink_to(target)
    with pytest.raises(RuntimeError, match="installed release link invalid"):
        observe(reader, runtime)
