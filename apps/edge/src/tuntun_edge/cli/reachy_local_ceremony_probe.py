from __future__ import annotations

import sys
from typing import Final

_ARGV: Final = ("collect", "--schema", "tuntun.reachy-local-ceremony.v1")


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if tuple(args) != _ARGV:
        return 64
    return 70


if __name__ == "__main__":
    raise SystemExit(main())
