from __future__ import annotations

import argparse
import gzip
import os
import stat
import tarfile
from pathlib import Path

from scripts.verify_reachy_archive import EXECUTABLE_MEMBERS, MAX_MEMBERS


def write_archive(root: Path, output: Path, *, mtime: int) -> None:
    paths = sorted(root.rglob("*"), key=lambda item: item.relative_to(root).as_posix())
    if len(paths) > MAX_MEMBERS:
        raise ValueError("package entry limit")
    names = {path.relative_to(root).as_posix() for path in paths if path.is_file()}
    if not names >= EXECUTABLE_MEMBERS:
        raise ValueError("executable inventory incomplete")
    with (
        output.open("xb") as raw,
        gzip.GzipFile(filename="", mode="wb", compresslevel=9, fileobj=raw, mtime=mtime) as gz,
        tarfile.open(fileobj=gz, mode="w", format=tarfile.USTAR_FORMAT) as archive,
    ):
        for path in paths:
            if path.is_symlink():
                raise ValueError("package symlinks are forbidden")
            name = path.relative_to(root).as_posix()
            info = tarfile.TarInfo(name + ("/" if path.is_dir() else ""))
            info.uid = 0
            info.gid = 0
            info.uname = ""
            info.gname = ""
            info.mtime = mtime
            if path.is_dir():
                info.type = tarfile.DIRTYPE
                info.mode = 0o755
                archive.addfile(info)
            elif path.is_file():
                metadata = path.stat(follow_symlinks=False)
                if not stat.S_ISREG(metadata.st_mode):
                    raise ValueError("unsupported package entry")
                info.size = metadata.st_size
                info.mode = 0o755 if name in EXECUTABLE_MEMBERS else 0o644
                with path.open("rb") as source:
                    archive.addfile(info, source)
            else:
                raise ValueError("unsupported package entry")
        raw.flush()
        os.fsync(raw.fileno())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mtime", type=int, required=True)
    args = parser.parse_args()
    write_archive(args.root, args.output, mtime=args.mtime)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
