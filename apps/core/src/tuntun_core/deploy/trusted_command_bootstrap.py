from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from tuntun_core.deploy.lifecycle import InstallationError, ProductionLifecycleOps, ReleaseLayout


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tuntun-trusted-command")
    parser.add_argument("--home", required=True)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    command = tuple(args.command)
    if command[:1] == ("--",):
        command = command[1:]
    if len(command) < 2 or command[0] != "tuntunctl":
        print("installed lifecycle unavailable", file=sys.stderr)
        return 70
    try:
        layout = ReleaseLayout.for_home(Path(args.home))
        result = ProductionLifecycleOps(layout)._run_tuntunctl_allowing_failure(*command[1:])
    except (InstallationError, OSError, PermissionError, ValueError):
        print("installed lifecycle unavailable", file=sys.stderr)
        return 70
    if result.stdout:
        sys.stdout.write(result.stdout)
    if result.stderr:
        sys.stderr.write(result.stderr)
    return result.returncode


__all__ = ("main",)
