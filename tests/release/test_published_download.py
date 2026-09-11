from __future__ import annotations

import copy
import json
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from scripts.assemble_release import REACHY_PACKAGE_ROLES, REQUIRED_ROLES
from scripts.evidence import canonical
from scripts.verify_published_download import main, verify_published_download

VERSION = "0.1.0-beta.1"
COMMIT = "c" * 40


def _role_path(role: str) -> str:
    if role == "reachy_package":
        return "artifacts/reachy/tuntun-edge-0.1.0-beta.1.tar.gz"
    if role == "reachy_package_sha256":
        return "artifacts/reachy/tuntun-edge-0.1.0-beta.1.tar.gz.sha256"
    if role == "reachy_package_manifest":
        return "artifacts/reachy/tuntun-edge-0.1.0-beta.1.tar.gz.manifest.json"
    return f"artifacts/{role}/{role}.json"


@dataclass
class PublishedFixture:
    root: Path
    manifest_sha256: str
    schema: dict[str, Any]

    def mutate_manifest(self, manifest: dict[str, Any]) -> None:
        data = canonical(manifest)
        (self.root / "release-candidate.json").write_bytes(data)
        self.manifest_sha256 = sha256(data).hexdigest()


@pytest.fixture
def published_fixture(tmp_path: Path) -> PublishedFixture:
    root = tmp_path / "download"
    root.mkdir()
    rows: list[dict[str, Any]] = []
    contents: dict[str, bytes] = {}
    for role in sorted(REQUIRED_ROLES):
        if role == "reachy_package":
            payload = b"synthetic reachy archive\n"
        elif role == "reachy_package_sha256":
            payload = b""
        else:
            payload = canonical({"role": role, "version": VERSION, "commit": COMMIT})
        contents[role] = payload
    archive_hash = sha256(contents["reachy_package"]).hexdigest()
    contents["reachy_package_sha256"] = (
        f"{archive_hash}  tuntun-edge-0.1.0-beta.1.tar.gz\n".encode()
    )
    for role, payload in contents.items():
        path = _role_path(role)
        basename = Path(path).name
        (root / basename).write_bytes(payload)
        rows.append(
            {
                "role": role,
                "path": path,
                "sha256": sha256(payload).hexdigest(),
                "size": len(payload),
            }
        )
    manifest = {
        "schema_version": "tuntun.release-candidate.v1",
        "version": VERSION,
        "commit": COMMIT,
        "evidence_hashes": {
            "acceptance_report_sha256": "a" * 64,
            "security_evidence_sha256": "b" * 64,
            "soak_evidence_sha256": "d" * 64,
            "family_trial_sha256": "e" * 64,
        },
        "p1r0_approval_sha256": next(
            item["sha256"] for item in rows if item["role"] == "p1r0_approval"
        ),
        "artifacts": sorted(rows, key=lambda item: item["path"]),
    }
    manifest_bytes = canonical(manifest)
    (root / "release-candidate.json").write_bytes(manifest_bytes)
    (root / "SHA256SUMS").write_text(
        "".join(
            f'{item["sha256"]}  {item["path"]}\n'
            for item in sorted(rows, key=lambda item: item["path"])
        ),
        encoding="utf-8",
    )
    schema = json.loads(Path("release/schemas/release-candidate-v1.schema.json").read_text())
    return PublishedFixture(root, sha256(manifest_bytes).hexdigest(), schema)


def test_mocked_download_verifies_every_role_and_reopens_reachy_triple(
    published_fixture: PublishedFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = []
    monkeypatch.setattr(
        "scripts.verify_published_download.verify_reachy_package_set",
        lambda paths: calls.append(paths),
    )

    hashes = verify_published_download(
        published_fixture.root,
        published_fixture.schema,
        published_fixture.manifest_sha256,
    )

    assert set(hashes) == REQUIRED_ROLES
    assert set(calls[0]) == REACHY_PACKAGE_ROLES


@pytest.mark.parametrize("mutation", ("missing", "substituted", "extra"))
def test_published_artifact_set_is_closed(
    published_fixture: PublishedFixture,
    monkeypatch: pytest.MonkeyPatch,
    mutation: str,
) -> None:
    monkeypatch.setattr(
        "scripts.verify_published_download.verify_reachy_package_set",
        lambda _: None,
    )
    target = published_fixture.root / "python_wheels.json"
    if mutation == "missing":
        target.unlink()
    elif mutation == "substituted":
        target.write_bytes(b"replacement")
    elif mutation == "extra":
        (published_fixture.root / "extra.bin").write_bytes(b"extra")
    else:
        raise AssertionError(mutation)

    with pytest.raises(ValueError, match="published artifact|SHA256SUMS|mismatch"):
        verify_published_download(
            published_fixture.root,
            published_fixture.schema,
            published_fixture.manifest_sha256,
        )


def test_duplicate_manifest_basename_is_rejected(
    published_fixture: PublishedFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "scripts.verify_published_download.verify_reachy_package_set",
        lambda _: None,
    )
    manifest = json.loads((published_fixture.root / "release-candidate.json").read_text())
    changed = copy.deepcopy(manifest)
    changed["artifacts"][0]["path"] = (
        "artifacts/"
        + changed["artifacts"][0]["role"]
        + "/"
        + Path(changed["artifacts"][1]["path"]).name
    )
    published_fixture.mutate_manifest(changed)

    with pytest.raises(ValueError, match="basename"):
        verify_published_download(
            published_fixture.root,
            published_fixture.schema,
            published_fixture.manifest_sha256,
        )


def test_verification_outputs_are_exclusive_and_never_follow_symlinks(
    published_fixture: PublishedFixture,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(
        "scripts.verify_published_download.verify_reachy_package_set",
        lambda _: None,
    )
    protected = tmp_path / "protected"
    protected.write_text("unchanged", encoding="utf-8")
    output = tmp_path / "hashes.json"
    output.symlink_to(protected)

    with pytest.raises(OSError):
        main(
            (
                "--root",
                str(published_fixture.root),
                "--candidate-schema",
                "release/schemas/release-candidate-v1.schema.json",
                "--expected-candidate-manifest-sha256",
                published_fixture.manifest_sha256,
                "--hashes-output",
                str(output),
            )
        )

    assert protected.read_text(encoding="utf-8") == "unchanged"
