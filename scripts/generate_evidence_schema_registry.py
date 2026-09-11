from __future__ import annotations

# ruff: noqa: E402
import argparse
import hashlib
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.evidence import canonical

SCHEMA_PATHS: dict[str, str] = {
    "acceptance": "evals/reports/acceptance-report-v1.schema.json",
    "acceptance_measurements": "evals/reports/acceptance-measurements-v1.schema.json",
    "family_review": "evals/reports/family-review-v1.schema.json",
    "family_stage": "evals/reports/family-stage-v1.schema.json",
    "family_trial": "evals/reports/family-trial-v1.schema.json",
    "latency_deviation": "evals/reports/latency-deviation-v1.schema.json",
    "p1r0_approval": "evals/reports/p1r0-approval-v1.schema.json",
    "qualification_artifact": "security/schemas/qualification-artifact-manifest-v1.schema.json",
    "security": "security/schemas/security-evidence-v1.schema.json",
    "soak_bundle": "evals/reports/soak-bundle-v1.schema.json",
    "soak_run": "evals/reports/soak-evidence-v1.schema.json",
}


def build_registry(repo_root: Path) -> dict[str, Any]:
    root = Path(repo_root)
    rows: list[dict[str, str]] = []
    for role, relative in sorted(SCHEMA_PATHS.items()):
        path = root / relative
        if path.is_file():
            rows.append(
                {
                    "path": relative,
                    "role": role,
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    "status": "resolved",
                }
            )
        else:
            rows.append(
                {
                    "path": relative,
                    "pending_on": "Task8 integration",
                    "role": role,
                    "status": "pending_task8",
                }
            )
    return {"schema_version": "tuntun.evidence-schema-paths.v1", "schemas": rows}


def main(argv: tuple[str, ...] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate the release evidence schema path registry"
    )
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--require-complete", action="store_true")
    args = parser.parse_args(argv)
    registry = build_registry(args.repo_root)
    pending = [row["role"] for row in registry["schemas"] if row.get("status") != "resolved"]
    if args.require_complete and pending:
        raise SystemExit("pending evidence schemas: " + ",".join(pending))
    payload = canonical(registry)
    if args.output is None:
        sys.stdout.buffer.write(payload)
        sys.stdout.buffer.write(b"\n")
    else:
        args.output.write_bytes(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["SCHEMA_PATHS", "build_registry"]
