from __future__ import annotations

# mypy: ignore-errors
# ruff: noqa: E402,I001

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import jsonschema

from scripts.control_files import parse_control_json

_VALIDSIG = re.compile(r"^\[GNUPG:\] VALIDSIG ([0-9A-Fa-f]{40,64})\b", re.MULTILINE)
_FINGERPRINT = re.compile(r"^[0-9A-F]{40,64}$")


class GitRunner(Protocol):
    def run(self, argv: tuple[str, ...]) -> object: ...


@dataclass(frozen=True, slots=True)
class TagSignerRecord:
    fingerprint: str
    algorithm: str
    purpose: str
    approved_at: datetime
    not_before: datetime
    not_after: datetime
    revoked_at: datetime | None


class TagSignerRegistry:
    def __init__(self, by_fingerprint: dict[str, TagSignerRecord]) -> None:
        rows: dict[str, TagSignerRecord] = {}
        for fingerprint, record in by_fingerprint.items():
            normalized = fingerprint.upper()
            if normalized != record.fingerprint.upper() or normalized in rows:
                raise ValueError("duplicate tag signer fingerprint")
            rows[normalized] = TagSignerRecord(
                fingerprint=normalized,
                algorithm=record.algorithm,
                purpose=record.purpose,
                approved_at=_require_aware(record.approved_at),
                not_before=_require_aware(record.not_before),
                not_after=_require_aware(record.not_after),
                revoked_at=None if record.revoked_at is None else _require_aware(record.revoked_at),
            )
        self.by_fingerprint = rows

    @classmethod
    def load(cls, schema_path: Path, registry_path: Path) -> TagSignerRegistry:
        schema = parse_control_json(schema_path, max_bytes=262_144, require_canonical=False)
        raw = parse_control_json(registry_path, max_bytes=131_072, require_canonical=True)
        try:
            jsonschema.Draft202012Validator.check_schema(schema)
            jsonschema.Draft202012Validator(
                schema,
                format_checker=jsonschema.FormatChecker(),
            ).validate(raw)
        except jsonschema.ValidationError as error:
            raise ValueError("tag signer registry schema rejected") from error
        rows: dict[str, TagSignerRecord] = {}
        for item in raw["signers"]:  # type: ignore[index]
            fingerprint = item["fingerprint"].upper()
            if fingerprint in rows:
                raise ValueError("duplicate tag signer fingerprint")
            record = TagSignerRecord(
                fingerprint=fingerprint,
                algorithm=item["algorithm"],
                purpose=item["purpose"],
                approved_at=_parse_datetime(item["approved_at"]),
                not_before=_parse_datetime(item["not_before"]),
                not_after=_parse_datetime(item["not_after"]),
                revoked_at=(
                    None if item["revoked_at"] is None else _parse_datetime(item["revoked_at"])
                ),
            )
            if (
                _FINGERPRINT.fullmatch(record.fingerprint) is None
                or record.algorithm != "OpenPGP"
                or record.purpose != "release_tag"
                or record.not_before >= record.not_after
            ):
                raise ValueError("tag signer registry record invalid")
            if _is_placeholder_fingerprint(record.fingerprint):
                raise ValueError("placeholder tag signer fingerprint")
            rows[fingerprint] = record
        return cls(rows)


@dataclass(frozen=True, slots=True)
class TagVerification:
    valid: bool
    tag: str
    commit: str
    signer_fingerprint: str
    failures: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SubprocessResult:
    returncode: int
    stdout: str
    stderr: str


class SubprocessGitRunner:
    def run(self, argv: tuple[str, ...]) -> SubprocessResult:
        completed = subprocess.run(
            argv,
            check=False,
            capture_output=True,
            shell=False,
            stdin=subprocess.DEVNULL,
            text=True,
        )
        return SubprocessResult(completed.returncode, completed.stdout, completed.stderr)


def verify_tag(
    tag: str,
    version: str,
    commit: str,
    registry: TagSignerRegistry,
    now: datetime,
    runner: GitRunner,
) -> TagVerification:
    now = _require_aware(now).astimezone(UTC)
    failures: list[str] = []
    verification = runner.run(("git", "verify-tag", "--raw", tag))
    stderr = str(getattr(verification, "stderr", ""))
    match = _VALIDSIG.search(stderr)
    if int(getattr(verification, "returncode", 1)) != 0 or match is None:
        failures.append("cryptographic_signature")
    fingerprint = "" if match is None else match.group(1).upper()

    rev_parse = runner.run(("git", "rev-parse", f"{tag}^{{}}"))
    actual_commit = str(getattr(rev_parse, "stdout", "")).strip()
    if (
        int(getattr(rev_parse, "returncode", 1)) != 0
        or re.fullmatch(r"[0-9a-f]{40}", actual_commit) is None
    ):
        actual_commit = ""
        failures.append("tag_commit")

    if tag != f"v{version}":
        failures.append("tag_name")

    record = registry.by_fingerprint.get(fingerprint)
    if record is None or record.algorithm != "OpenPGP" or record.purpose != "release_tag":
        failures.append("signer_fingerprint")
    elif (
        record.revoked_at is not None
        or record.approved_at > now
        or not record.not_before <= now <= record.not_after
    ):
        failures.append("signer_lifecycle")

    if actual_commit and actual_commit != commit:
        failures.append("tag_commit")

    return TagVerification(
        valid=not failures,
        tag=tag,
        commit=actual_commit,
        signer_fingerprint=fingerprint,
        failures=tuple(dict.fromkeys(failures)),
    )


def _parse_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return _require_aware(parsed).astimezone(UTC)


def _require_aware(value: datetime) -> datetime:
    if type(value) is not datetime or value.tzinfo is None:
        raise ValueError("tag signer datetime must be timezone-aware")
    return value


def _is_placeholder_fingerprint(value: str) -> bool:
    return len(set(value.upper())) == 1


def main(argv: tuple[str, ...] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify the signed Tuntun release tag")
    parser.add_argument("tag")
    parser.add_argument("--version", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--signers", type=Path, required=True)
    parser.add_argument("--signers-schema", type=Path, required=True)
    parser.add_argument("--now")
    args = parser.parse_args(argv)
    now = _parse_datetime(args.now) if args.now else datetime.now(UTC)
    registry = TagSignerRegistry.load(args.signers_schema, args.signers)
    result = verify_tag(args.tag, args.version, args.commit, registry, now, SubprocessGitRunner())
    print(json.dumps({"valid": result.valid, "failures": result.failures}, sort_keys=True))
    if not result.valid:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
