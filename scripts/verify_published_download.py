from __future__ import annotations

# mypy: ignore-errors
# ruff: noqa: E402,I001

import argparse
import json
import os
import re
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import jsonschema

from scripts.assemble_release import (
    FrozenInput,
    MAX_CONTROL_BYTES,
    REACHY_PACKAGE_ROLES,
    REQUIRED_ROLES,
    ReachyVerifier,
    digest,
    verify_reachy_package_set,
)
from scripts.control_files import parse_control_json, parse_control_json_bytes

_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_MAX_JSON_BYTES = 8_388_608


def _canonical_candidate_path(value: object) -> PurePosixPath:
    if (
        type(value) is not str
        or not value
        or "\\" in value
        or any(ord(char) < 32 or ord(char) == 127 for char in value)
    ):
        raise ValueError("candidate artifact path invalid")
    path = PurePosixPath(value)
    if (
        path.is_absolute()
        or not path.parts
        or any(part in {"", ".", ".."} for part in path.parts)
        or path.as_posix() != value
        or path.name in {"release-candidate.json", "SHA256SUMS"}
    ):
        raise ValueError("candidate artifact path invalid")
    return path


def _parse_sums(raw: bytes) -> dict[str, str]:
    result: dict[str, str] = {}
    text = raw.decode("utf-8")
    for line in text.splitlines():
        checksum, separator, name = line.partition("  ")
        if separator != "  " or _SHA256.fullmatch(checksum) is None:
            raise ValueError("SHA256SUMS invalid")
        _canonical_candidate_path(name)
        if name in result:
            raise ValueError("SHA256SUMS duplicate entry")
        result[name] = checksum
    if not result:
        raise ValueError("SHA256SUMS invalid")
    return result


def _verify_published_download(
    root: Path,
    candidate_schema: dict[str, Any],
    expected_candidate_manifest_sha256: str,
    *,
    reachy_verifier: ReachyVerifier | None = None,
) -> tuple[dict[str, str], dict[str, dict[str, str | int]]]:
    if _SHA256.fullmatch(expected_candidate_manifest_sha256) is None:
        raise ValueError("candidate manifest hash invalid")
    supplied_root = Path(root)
    if supplied_root.is_symlink() or not supplied_root.is_dir():
        raise ValueError("published download root invalid")
    root = supplied_root.resolve()
    manifest_path = root / "release-candidate.json"
    sums_path = root / "SHA256SUMS"
    with ExitStack() as stack:
        manifest_source = stack.enter_context(FrozenInput(manifest_path))
        sums_source = stack.enter_context(FrozenInput(sums_path))
        manifest_bytes = manifest_source.bytes(MAX_CONTROL_BYTES)
        manifest_digest = manifest_source.digest()
        if manifest_digest != expected_candidate_manifest_sha256:
            raise ValueError("candidate manifest mismatch")
        manifest = parse_control_json_bytes(
            manifest_bytes,
            max_bytes=_MAX_JSON_BYTES,
            require_canonical=True,
        )
        jsonschema.Draft202012Validator(
            candidate_schema,
            format_checker=jsonschema.FormatChecker(),
        ).validate(manifest)
        by_role = {item["role"]: item for item in manifest["artifacts"]}  # type: ignore[index]
        if set(by_role) != REQUIRED_ROLES or len(by_role) != len(manifest["artifacts"]):  # type: ignore[index]
            raise ValueError("candidate artifact roles are not exact and unique")
        by_path: dict[str, dict[str, Any]] = {}
        by_basename: dict[str, dict[str, Any]] = {}
        for item in manifest["artifacts"]:  # type: ignore[index]
            candidate_path = _canonical_candidate_path(item["path"])
            if item["path"] in by_path:
                raise ValueError("candidate artifact path duplicate")
            if candidate_path.name in by_basename:
                raise ValueError("candidate artifact basename duplicate")
            by_path[item["path"]] = item
            by_basename[candidate_path.name] = item
        sums = _parse_sums(sums_source.bytes(MAX_CONTROL_BYTES))
        if set(sums) != set(by_path):
            raise ValueError("SHA256SUMS artifact set mismatch")
        expected_names = {"release-candidate.json", "SHA256SUMS", *by_basename}
        actual_names = {path.name for path in root.iterdir()}
        if actual_names != expected_names:
            raise ValueError("published artifact set mismatch")
        sources = {
            name: stack.enter_context(FrozenInput(root / name))
            for name in sorted(by_basename)
        }
        with tempfile.TemporaryDirectory(prefix="tuntun-published-verify-") as temporary:
            snapshot = Path(temporary)
            os.chmod(snapshot, 0o700)
            manifest_source.copy_to(snapshot / "release-candidate.json")
            sums_source.copy_to(snapshot / "SHA256SUMS")
            for name, source in sources.items():
                source.copy_to(snapshot / name)
            hashes: dict[str, str] = {}
            assets: dict[str, dict[str, str | int]] = {
                "release-candidate.json": {
                    "name": "release-candidate.json",
                    "size": manifest_source.identity[2],
                    "sha256": manifest_digest,
                },
                "SHA256SUMS": {
                    "name": "SHA256SUMS",
                    "size": sums_source.identity[2],
                    "sha256": sums_source.digest(),
                },
            }
            downloaded: dict[str, Path] = {}
            for role in sorted(REQUIRED_ROLES):
                item = by_role[role]
                basename = PurePosixPath(item["path"]).name
                path = snapshot / basename
                artifact_digest = digest(path)
                if (
                    artifact_digest != item["sha256"]
                    or path.stat(follow_symlinks=False).st_size != item["size"]
                    or sums[item["path"]] != artifact_digest
                ):
                    raise ValueError("published artifact mismatch")
                downloaded[role] = path
                hashes[role] = artifact_digest
                assets[role] = {
                    "name": basename,
                    "size": item["size"],
                    "sha256": artifact_digest,
                }
            reachy_paths = {role: downloaded[role] for role in REACHY_PACKAGE_ROLES}
            try:
                if reachy_verifier is None:
                    verify_reachy_package_set(reachy_paths)
                else:
                    verify_reachy_package_set(reachy_paths, reachy_verifier)
            except RuntimeError as error:
                raise ValueError("published Reachy archive verification failed") from error
            manifest_source._verify_unchanged()
            sums_source._verify_unchanged()
            for source in sources.values():
                source._verify_unchanged()
            return hashes, assets


def verify_published_download(
    root: Path,
    candidate_schema: dict[str, Any],
    expected_candidate_manifest_sha256: str,
    *,
    reachy_verifier: ReachyVerifier | None = None,
) -> dict[str, str]:
    return _verify_published_download(
        root,
        candidate_schema,
        expected_candidate_manifest_sha256,
        reachy_verifier=reachy_verifier,
    )[0]


def _write_exclusive_json(path: Path, value: object) -> None:
    data = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
    path = Path(path)
    parent = os.open(
        path.parent,
        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0),
    )
    try:
        descriptor = os.open(
            path.name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o600,
            dir_fd=parent,
        )
        try:
            view = memoryview(data)
            while view:
                written = os.write(descriptor, view)
                if written <= 0:
                    raise OSError("publication output write made no progress")
                view = view[written:]
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        os.fsync(parent)
    finally:
        os.close(parent)


def main(argv: tuple[str, ...] | None = None) -> dict[str, str]:
    parser = argparse.ArgumentParser(description="Verify a freshly downloaded draft release")
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--candidate-schema", type=Path, required=True)
    parser.add_argument("--expected-candidate-manifest-sha256", required=True)
    parser.add_argument("--hashes-output", type=Path)
    parser.add_argument("--assets-output", type=Path)
    args = parser.parse_args(argv)
    schema = parse_control_json(args.candidate_schema, max_bytes=262_144, require_canonical=False)
    if not isinstance(schema, dict):
        raise ValueError("candidate schema invalid")
    hashes, assets = _verify_published_download(
        args.root,
        schema,
        args.expected_candidate_manifest_sha256,
    )
    if args.hashes_output is not None:
        _write_exclusive_json(args.hashes_output, hashes)
    if args.assets_output is not None:
        _write_exclusive_json(args.assets_output, assets)
    print(json.dumps(hashes, sort_keys=True, separators=(",", ":")))
    return hashes


if __name__ == "__main__":
    main()
