"""Load the closed, repository-bound Phase 1 evidence-schema registry."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

import jsonschema  # type: ignore[import-untyped]

from scripts.evidence import parse_control_json

EVIDENCE_SCHEMA_ROLES = frozenset(
    {
        "security",
        "acceptance",
        "soak_bundle",
        "soak_run",
        "latency_deviation",
        "family_trial",
        "family_stage",
        "family_review",
        "p1r0_approval",
    }
)
_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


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
    raw_paths = document.get("schemas")
    if (
        set(document) != {"schema_version", "schemas"}
        or document.get("schema_version") != "tuntun.evidence-schema-paths.v1"
        or not isinstance(raw_paths, Mapping)
        or set(raw_paths) != EVIDENCE_SCHEMA_ROLES
    ):
        raise ValueError("evidence schema path registry rejected")
    result: dict[str, Path] = {}
    for role in sorted(EVIDENCE_SCHEMA_ROLES):
        value = raw_paths.get(role)
        if (
            type(value) is not str
            or not value
            or "\\" in value
            or Path(value).is_absolute()
            or any(part in {"", ".", ".."} for part in Path(value).parts)
        ):
            raise ValueError("evidence schema path registry rejected")
        lexical = root.joinpath(*Path(value).parts)
        try:
            resolved = lexical.resolve(strict=True)
        except OSError:
            raise ValueError("evidence schema path registry rejected") from None
        if not resolved.is_relative_to(root) or lexical.is_symlink() or not resolved.is_file():
            raise ValueError("evidence schema path registry rejected")
        result[role] = resolved
    return MappingProxyType(result)


__all__ = ["EVIDENCE_SCHEMA_ROLES", "load_evidence_schema_paths"]
