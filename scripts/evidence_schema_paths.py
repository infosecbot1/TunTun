"""Load the closed, repository-bound Phase 1 evidence-schema registry."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence
from pathlib import Path, PurePosixPath
from types import MappingProxyType

import jsonschema  # type: ignore[import-untyped]

from scripts.control_files import parse_control_json_bytes, read_frozen_control
from scripts.evidence import parse_control_json

EVIDENCE_SCHEMA_ROLES = frozenset(
    {
        "security",
        "acceptance",
        "acceptance_measurements",
        "soak_bundle",
        "soak_run",
        "latency_deviation",
        "family_trial",
        "family_stage",
        "family_review",
        "p1r0_approval",
        "qualification_artifact",
    }
)
_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_RESOLVED_ROW_FIELDS = frozenset({"path", "role", "sha256", "status"})


def load_evidence_schema_paths(
    document_path: Path,
    schema_path: Path,
    *,
    repository_root: Path | None = None,
) -> Mapping[str, Path]:
    """Validate the registry and resolve every schema below one trusted root."""
    if not isinstance(document_path, Path) or not isinstance(schema_path, Path):
        raise TypeError("evidence schema path registry paths required")
    root = _REPOSITORY_ROOT if repository_root is None else repository_root
    if not isinstance(root, Path) or root.is_symlink() or not root.is_dir():
        raise ValueError("evidence schema path registry root rejected")
    root = root.resolve()
    try:
        schema = parse_control_json(schema_path, max_bytes=256 * 1024, require_canonical=False)
        document = parse_control_json(
            document_path,
            max_bytes=128 * 1024,
            require_canonical=True,
        )
        if type(schema) is not dict or not isinstance(document, Mapping):
            raise ValueError
        jsonschema.Draft202012Validator.check_schema(schema)
        jsonschema.Draft202012Validator(schema).validate(document)
    except (OSError, TypeError, ValueError, jsonschema.SchemaError, jsonschema.ValidationError):
        raise ValueError("evidence schema path registry rejected") from None
    raw_rows = document.get("schemas")
    if (
        set(document) != {"schema_version", "schemas"}
        or document.get("schema_version") != "tuntun.evidence-schema-paths.v1"
        or not isinstance(raw_rows, Sequence)
        or isinstance(raw_rows, (str, bytes, bytearray))
        or len(raw_rows) != len(EVIDENCE_SCHEMA_ROLES)
    ):
        raise ValueError("evidence schema path registry rejected")
    result: dict[str, Path] = {}
    for row in raw_rows:
        if (
            not isinstance(row, Mapping)
            or set(row) != _RESOLVED_ROW_FIELDS
            or row.get("status") != "resolved"
        ):
            raise ValueError("evidence schema path registry rejected")
        role = row.get("role")
        value = row.get("path")
        expected_sha256 = row.get("sha256")
        if (
            type(role) is not str
            or role not in EVIDENCE_SCHEMA_ROLES
            or role in result
            or type(value) is not str
            or not value
            or "\\" in value
            or type(expected_sha256) is not str
            or _SHA256.fullmatch(expected_sha256) is None
        ):
            raise ValueError("evidence schema path registry rejected")
        relative = PurePosixPath(value)
        if (
            relative.is_absolute()
            or not relative.parts
            or relative.as_posix() != value
            or any(part in {"", ".", ".."} for part in relative.parts)
        ):
            raise ValueError("evidence schema path registry rejected")
        lexical = root.joinpath(*relative.parts)
        try:
            raw_schema = read_frozen_control(lexical, max_bytes=1024 * 1024)
            if hashlib.sha256(raw_schema).hexdigest() != expected_sha256:
                raise ValueError
            parsed_schema = parse_control_json_bytes(
                raw_schema,
                max_bytes=1024 * 1024,
                require_canonical=False,
            )
            if type(parsed_schema) is not dict:
                raise ValueError
            jsonschema.Draft202012Validator.check_schema(parsed_schema)
            resolved = lexical.resolve(strict=True)
        except (OSError, TypeError, ValueError, jsonschema.SchemaError):
            raise ValueError("evidence schema path registry rejected") from None
        if not resolved.is_relative_to(root) or lexical.is_symlink() or not resolved.is_file():
            raise ValueError("evidence schema path registry rejected")
        result[role] = resolved
    if set(result) != EVIDENCE_SCHEMA_ROLES:
        raise ValueError("evidence schema path registry rejected")
    return MappingProxyType(result)


__all__ = ["EVIDENCE_SCHEMA_ROLES", "load_evidence_schema_paths"]
