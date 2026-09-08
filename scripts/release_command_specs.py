from __future__ import annotations

import argparse
import subprocess
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class ReleaseCommandExecutor(Protocol):
    def run(self, argv: tuple[str, ...], *, cwd: Path) -> Any: ...


@dataclass(frozen=True, slots=True)
class ReleaseCommandSpec:
    name: str
    argv: tuple[str, ...]
    make_target: str
    stdout_path: str | None = None
    output_paths: tuple[str, ...] = ()

    @property
    def command(self) -> str:
        return " ".join(self.argv)


@dataclass(frozen=True, slots=True)
class ReleaseCommandResult:
    args: tuple[str, ...]
    returncode: int
    stdout: str
    stderr: str


REQUIRED_RELEASE_COMMAND_SPECS: tuple[ReleaseCommandSpec, ...] = (
    ReleaseCommandSpec(
        name="pip-audit",
        argv=("uv", "run", "pip-audit"),
        make_target="security-scan",
    ),
    ReleaseCommandSpec(
        name="pnpm-audit",
        argv=("pnpm", "audit", "--prod", "--json"),
        make_target="security-scan",
    ),
    ReleaseCommandSpec(
        name="openapi-client-drift",
        argv=("sh", "scripts/generate_openapi_client.sh"),
        make_target="security-scan",
    ),
    ReleaseCommandSpec(
        name="gitleaks",
        argv=("gitleaks", "git", "--log-opts=--all"),
        make_target="security-scan",
    ),
    ReleaseCommandSpec(
        name="bandit",
        argv=("uv", "run", "bandit", "-r", "apps", "packages", "scripts", "tests"),
        make_target="security-scan",
    ),
    ReleaseCommandSpec(
        name="semgrep",
        argv=("uv", "run", "semgrep", "scan", "--config", "auto", "--error"),
        make_target="security-scan",
    ),
    ReleaseCommandSpec(
        name="verify-private-data",
        argv=("uv", "run", "python", "scripts/verify_private_data.py", ".", "dist", "var"),
        make_target="security-scan",
    ),
    ReleaseCommandSpec(
        name="security-gate",
        argv=(
            "uv",
            "run",
            "python",
            "scripts/security_gate.py",
            "--policy",
            "security/policy-v1.yaml",
            "--schema",
            "security/policy-v1.schema.json",
            "--findings",
            "var/security/findings.json",
            "--flows",
            "var/security/observed-flows.json",
            "--candidate-binding",
            "dist/release-candidate/security/evidence/candidate-binding.json",
        ),
        make_target="security-scan",
    ),
    ReleaseCommandSpec(
        name="check-model-manifest",
        argv=("uv", "run", "python", "scripts/check_model_manifest.py", "models/manifest.yaml"),
        make_target="model-manifest-check",
    ),
    ReleaseCommandSpec(
        name="cyclonedx-py",
        argv=(
            "uv",
            "run",
            "cyclonedx-py",
            "environment",
            "--output-file",
            "dist/release-candidate/security/python-sbom.cdx.json",
        ),
        make_target="sbom",
        output_paths=("dist/release-candidate/security/python-sbom.cdx.json",),
    ),
    ReleaseCommandSpec(
        name="cyclonedx-npm",
        argv=(
            "pnpm",
            "exec",
            "cyclonedx-npm",
            "--output-file",
            "dist/release-candidate/security/npm-sbom.cdx.json",
        ),
        make_target="sbom",
        output_paths=("dist/release-candidate/security/npm-sbom.cdx.json",),
    ),
    ReleaseCommandSpec(
        name="pip-licenses",
        argv=(
            "uv",
            "run",
            "pip-licenses",
            "--format=json",
            "--output-file",
            "dist/release-candidate/security/python-licenses.json",
        ),
        make_target="license-check",
        output_paths=("dist/release-candidate/security/python-licenses.json",),
    ),
    ReleaseCommandSpec(
        name="pnpm-licenses",
        argv=("pnpm", "licenses", "list", "--json"),
        make_target="license-check",
        stdout_path="dist/release-candidate/security/npm-licenses.json",
        output_paths=("dist/release-candidate/security/npm-licenses.json",),
    ),
)


def release_command_spec_by_name() -> Mapping[str, ReleaseCommandSpec]:
    return {spec.name: spec for spec in REQUIRED_RELEASE_COMMAND_SPECS}


def _run_subprocess(argv: tuple[str, ...], *, cwd: Path) -> ReleaseCommandResult:
    completed = subprocess.run(
        argv,
        cwd=cwd,
        check=False,
        capture_output=True,
        shell=False,
        stdin=subprocess.DEVNULL,
        text=True,
    )
    return ReleaseCommandResult(
        args=argv,
        returncode=completed.returncode,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )


def _coerce_result(argv: tuple[str, ...], raw: Any) -> ReleaseCommandResult:
    return ReleaseCommandResult(
        args=tuple(getattr(raw, "args", argv)),
        returncode=int(raw.returncode),
        stdout=str(getattr(raw, "stdout", "")),
        stderr=str(getattr(raw, "stderr", "")),
    )


def _require_bound_outputs(spec: ReleaseCommandSpec, root: Path) -> None:
    for relative in spec.output_paths:
        path = root / relative
        if path.is_symlink() or not path.is_file():
            raise RuntimeError(f"release command output missing: {spec.name}:{relative}")


def run_release_command(
    spec: ReleaseCommandSpec,
    *,
    root: Path = ROOT,
    executor: ReleaseCommandExecutor | None = None,
) -> ReleaseCommandResult:
    root = root.resolve(strict=True)
    for relative in (*spec.output_paths, *(path for path in (spec.stdout_path,) if path)):
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
    if executor is None:
        result = _run_subprocess(spec.argv, cwd=root)
    else:
        result = _coerce_result(spec.argv, executor.run(spec.argv, cwd=root))
    if spec.stdout_path is not None:
        (root / spec.stdout_path).write_text(result.stdout, encoding="utf-8")
    if result.returncode == 0:
        _require_bound_outputs(spec, root)
    return result


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run fixed Tuntun release gate commands")
    subcommands = parser.add_subparsers(dest="command", required=True)
    run = subcommands.add_parser("run")
    run.add_argument("name", choices=tuple(release_command_spec_by_name()))
    run.add_argument("--root", type=Path, default=Path("."))
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    arguments = _build_parser().parse_args(tuple(argv) if argv is not None else None)
    if arguments.command != "run":
        raise AssertionError(arguments.command)
    spec = release_command_spec_by_name()[arguments.name]
    result = run_release_command(spec, root=arguments.root)
    if result.returncode != 0:
        if result.stderr:
            print(result.stderr, file=sys.stderr, end="" if result.stderr.endswith("\n") else "\n")
        return result.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
