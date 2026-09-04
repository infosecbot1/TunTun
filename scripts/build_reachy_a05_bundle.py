#!/usr/bin/env python3
"""Build a pure offline Reachy A0.5 bundle archive."""

from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Final

from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.adapters.reachy.deploy_a05 import ReachyA05BundleDescriptor

SCHEMA_VERSION: Final = "tuntun.reachy-a05-bundle-manifest.v1"
DESCRIPTOR_SCHEMA_VERSION: Final = "tuntun.reachy-a05-bundle.v1"
PROJECT_DISTRIBUTIONS: Final = ("tuntun_contracts", "tuntun_edge")
NATIVE_SUFFIXES: Final = (".so", ".dylib", ".pyd", ".dll")
FIXED_ZIP_DATE: Final = (1980, 1, 1, 0, 0, 0)


class ReachyA05BundleBuildError(ValueError):
    """Content-free bundle rejection."""

    def __init__(self) -> None:
        super().__init__("reachy-a05-bundle-rejected")

    def __repr__(self) -> str:
        return "ReachyA05BundleBuildError()"


@dataclass(frozen=True, slots=True)
class ReachyA05BundleArchive:
    archive_bytes: bytes
    bundle_sha256: str
    artifact_bytes: bytes
    descriptor: ReachyA05BundleDescriptor

    @property
    def stage_payload(self) -> dict[str, object]:
        return dict(self.descriptor.stage_payload)


@dataclass(frozen=True, slots=True)
class _WheelArtifact:
    distribution: str
    filename: str
    body: bytes

    @property
    def archive_path(self) -> str:
        return f"wheels/{self.filename}"

    @property
    def record(self) -> dict[str, object]:
        return {
            "path": self.archive_path,
            "size": len(self.body),
            "sha256": hashlib.sha256(self.body).hexdigest(),
            "executable": False,
        }


def build_reachy_a05_bundle(
    *,
    wheel_paths: Sequence[Path],
    source_commit: str,
    capability_report_sha256: str,
    commissioning_state_sha256: str,
    runtime_inventory_sha256: str,
    dispatcher_sha256: str,
) -> ReachyA05BundleArchive:
    wheels = _load_project_wheels(wheel_paths)
    wheel_records = [wheel.record for wheel in wheels]
    manifest: dict[str, object] = {
        "schema_version": SCHEMA_VERSION,
        "source_commit": source_commit,
        "capability_report_sha256": capability_report_sha256,
        "commissioning_state_sha256": commissioning_state_sha256,
        "runtime_inventory_sha256": runtime_inventory_sha256,
        "dispatcher_sha256": dispatcher_sha256,
        "artifacts": wheel_records,
    }
    try:
        manifest_bytes = canonical_mapping_bytes(manifest)
    except Exception:
        raise ReachyA05BundleBuildError from None
    dispatch_artifacts = [
        _artifact_record("manifest.json", manifest_bytes),
        *wheel_records,
    ]
    artifact_bytes = b"".join((manifest_bytes, *(wheel.body for wheel in wheels)))
    archive_bytes = _zip_archive(
        (
            ("manifest.json", manifest_bytes),
            *((wheel.archive_path, wheel.body) for wheel in wheels),
        )
    )
    bundle_sha256 = hashlib.sha256(archive_bytes).hexdigest()
    descriptor = ReachyA05BundleDescriptor.model_validate(
        {
            "schema_version": DESCRIPTOR_SCHEMA_VERSION,
            "bundle_sha256": bundle_sha256,
            "source_commit": source_commit,
            "capability_report_sha256": capability_report_sha256,
            "commissioning_state_sha256": commissioning_state_sha256,
            "runtime_inventory_sha256": runtime_inventory_sha256,
            "dispatcher_sha256": dispatcher_sha256,
            "artifact_bytes_sha256": hashlib.sha256(artifact_bytes).hexdigest(),
            "stage_payload": {
                "bundle_sha256": bundle_sha256,
                "artifacts": dispatch_artifacts,
            },
        }
    )
    return ReachyA05BundleArchive(
        archive_bytes=archive_bytes,
        bundle_sha256=bundle_sha256,
        artifact_bytes=artifact_bytes,
        descriptor=descriptor,
    )


def _load_project_wheels(wheel_paths: Sequence[Path]) -> tuple[_WheelArtifact, ...]:
    if type(wheel_paths) not in {list, tuple} or len(wheel_paths) != 2:
        raise ReachyA05BundleBuildError
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
    by_distribution = {wheel.distribution: wheel for wheel in loaded}
    if set(by_distribution) != set(PROJECT_DISTRIBUTIONS):
        raise ReachyA05BundleBuildError
    return tuple(by_distribution[distribution] for distribution in PROJECT_DISTRIBUTIONS)


def _load_wheel(path: Path) -> _WheelArtifact:
    if path.suffix != ".whl" or not path.is_file():
        raise ReachyA05BundleBuildError
    distribution, tag = _parse_wheel_filename(path.name)
    if distribution not in PROJECT_DISTRIBUTIONS or tag != "py3-none-any":
        raise ReachyA05BundleBuildError
    body = path.read_bytes()
    if not 1 <= len(body) <= 32 * 1024 * 1024:
        raise ReachyA05BundleBuildError
    _verify_wheel_body(body)
    return _WheelArtifact(distribution=distribution, filename=path.name, body=body)


def _parse_wheel_filename(filename: str) -> tuple[str, str]:
    parts = filename.removesuffix(".whl").split("-")
    if len(parts) < 5:
        raise ReachyA05BundleBuildError
    return parts[0], "-".join(parts[-3:])


def _verify_wheel_body(body: bytes) -> None:
    try:
        with zipfile.ZipFile(BytesIO(body)) as archive:
            names = archive.namelist()
            if not names:
                raise ReachyA05BundleBuildError
            if any(_unsafe_archive_name(name) for name in names):
                raise ReachyA05BundleBuildError
            if any(name.casefold().endswith(NATIVE_SUFFIXES) for name in names):
                raise ReachyA05BundleBuildError
            wheel_names = [name for name in names if name.endswith(".dist-info/WHEEL")]
            if len(wheel_names) != 1:
                raise ReachyA05BundleBuildError
            metadata = archive.read(wheel_names[0]).decode("utf-8", errors="strict")
    except ReachyA05BundleBuildError:
        raise
    except Exception:
        raise ReachyA05BundleBuildError from None
    fields = _parse_email_metadata(metadata)
    if fields.get("root-is-purelib") != ["true"] or "py3-none-any" not in fields.get("tag", []):
        raise ReachyA05BundleBuildError


def _parse_email_metadata(text: str) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for raw_line in text.splitlines():
        if not raw_line or ":" not in raw_line:
            continue
        key, value = raw_line.split(":", 1)
        result.setdefault(key.strip().casefold(), []).append(value.strip())
    return result


def _unsafe_archive_name(name: str) -> bool:
    return (
        not name
        or name.startswith("/")
        or name.endswith("/")
        or "\\" in name
        or any(part in {"", ".", ".."} for part in name.split("/"))
    )


def _artifact_record(path: str, body: bytes) -> dict[str, object]:
    return {
        "path": path,
        "size": len(body),
        "sha256": hashlib.sha256(body).hexdigest(),
        "executable": False,
    }


def _zip_archive(members: Iterable[tuple[str, bytes]]) -> bytes:
    output = BytesIO()
    with zipfile.ZipFile(output, mode="w", compression=zipfile.ZIP_STORED) as archive:
        for name, body in members:
            info = zipfile.ZipInfo(name, date_time=FIXED_ZIP_DATE)
            info.compress_type = zipfile.ZIP_STORED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, body)
    return output.getvalue()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", action="append", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--capability-report-sha256", required=True)
    parser.add_argument("--commissioning-state-sha256", required=True)
    parser.add_argument("--runtime-inventory-sha256", required=True)
    parser.add_argument("--dispatcher-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        bundle = build_reachy_a05_bundle(
            wheel_paths=tuple(Path(value) for value in args.wheel),
            source_commit=args.source_commit,
            capability_report_sha256=args.capability_report_sha256,
            commissioning_state_sha256=args.commissioning_state_sha256,
            runtime_inventory_sha256=args.runtime_inventory_sha256,
            dispatcher_sha256=args.dispatcher_sha256,
        )
    except ReachyA05BundleBuildError:
        parser.exit(70, "reachy-a05-bundle-rejected\n")
    output = Path(args.out)
    output.write_bytes(bundle.archive_bytes)
    descriptor_output = output.with_suffix(output.suffix + ".json")
    descriptor_output.write_bytes(
        json.dumps(
            bundle.descriptor.model_dump(mode="python", warnings="error"),
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        + b"\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
