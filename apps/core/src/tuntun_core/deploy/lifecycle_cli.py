from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from tuntun_core.deploy.lifecycle import InstallationError, owner_home, production_clean_install


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tuntun_core.deploy.lifecycle_cli")
    subparsers = parser.add_subparsers(dest="command", required=True)
    clean_install = subparsers.add_parser("clean-install")
    clean_install.add_argument("--candidate", required=True, type=Path)
    clean_install.add_argument("--bootstrap-authorization", required=True, type=Path)
    clean_install.add_argument("--owner-trust", required=True, type=Path)
    clean_install.add_argument("--owner-presence-receipt", required=True, type=Path)
    clean_install.add_argument("--home", required=False, type=Path)
    args = parser.parse_args(argv)

    try:
        production_clean_install(
            candidate_dir=args.candidate,
            authorization_path=args.bootstrap_authorization,
            owner_trust_path=args.owner_trust,
            owner_presence_receipt_path=args.owner_presence_receipt,
            home=args.home or owner_home(),
        )
    except InstallationError as error:
        print(str(error), file=sys.stderr)
        return 70
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
