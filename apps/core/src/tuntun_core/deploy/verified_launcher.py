from __future__ import annotations

import argparse
import os
import stat
import subprocess
import sys
from collections.abc import Sequence
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

_SAFE_SUBPROCESS_ENV = {
    "LANG": "C.UTF-8",
    "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
}


class VerifiedLaunchError(RuntimeError):
    """Raised when candidate bootstrap handoff cannot be proven descriptor-stable."""


@dataclass(frozen=True, slots=True)
class VerifiedProgram:
    descriptor: int
    argv0: str


def open_verified_program(
    candidate: Path,
    relative_program: str,
    *,
    owner_uid: int | None = None,
) -> VerifiedProgram:
    candidate_path = Path(candidate)
    if not candidate_path.is_absolute():
        raise VerifiedLaunchError("candidate root must be absolute")
    program_path = Path(relative_program)
    if (
        type(relative_program) is not str
        or not relative_program
        or program_path.is_absolute()
        or any(part in {"", ".", ".."} for part in program_path.parts)
    ):
        raise VerifiedLaunchError("candidate executable escaped root")
    expected_uid = os.getuid() if owner_uid is None else owner_uid
    root_fd = _open_verified_directory(candidate_path, expected_uid)
    parent_fd = root_fd
    opened_dirs: list[int] = [root_fd]
    try:
        for part in program_path.parts[:-1]:
            next_fd = _open_verified_directory_at(parent_fd, part, expected_uid)
            opened_dirs.append(next_fd)
            parent_fd = next_fd
        descriptor = _open_executable_at(parent_fd, program_path.name, expected_uid)
    except BaseException:
        for directory_fd in reversed(opened_dirs):
            os.close(directory_fd)
        raise
    for directory_fd in reversed(opened_dirs):
        os.close(directory_fd)
    return VerifiedProgram(descriptor=descriptor, argv0=program_path.name)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tuntun-verified-launcher")
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--program", required=True)
    parser.add_argument("program_args", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    program_args = tuple(args.program_args)
    if program_args[:1] == ("--",):
        program_args = program_args[1:]
    try:
        launch_verified_program(
            candidate=Path(args.candidate),
            relative_program=args.program,
            program_args=program_args,
        )
    except VerifiedLaunchError as error:
        print(str(error), file=sys.stderr)
        return 70
    return 70


def launch_verified_program(
    *,
    candidate: Path,
    relative_program: str,
    program_args: Sequence[str],
) -> None:
    opened = open_verified_program(candidate, relative_program)
    try:
        _verify_descriptor(opened.descriptor)
        _exec_descriptor(
            opened.descriptor,
            (opened.argv0, *tuple(program_args)),
            _runtime_environment(),
        )
    finally:
        with suppress(OSError):
            os.close(opened.descriptor)


def _open_flags(*, directory: bool = False) -> int:
    flags = os.O_RDONLY
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    if directory and hasattr(os, "O_DIRECTORY"):
        flags |= os.O_DIRECTORY
    return flags


def _open_verified_directory(path: Path, owner_uid: int) -> int:
    try:
        descriptor = os.open(path, _open_flags(directory=True))
    except OSError as error:
        raise VerifiedLaunchError("candidate root unavailable") from error
    try:
        _require_directory(os.fstat(descriptor), owner_uid)
    except BaseException:
        os.close(descriptor)
        raise
    return descriptor


def _open_verified_directory_at(parent_fd: int, name: str, owner_uid: int) -> int:
    try:
        descriptor = os.open(name, _open_flags(directory=True), dir_fd=parent_fd)
    except OSError as error:
        raise VerifiedLaunchError("candidate directory unavailable") from error
    try:
        _require_directory(os.fstat(descriptor), owner_uid)
    except BaseException:
        os.close(descriptor)
        raise
    return descriptor


def _open_executable_at(parent_fd: int, name: str, owner_uid: int) -> int:
    try:
        descriptor = os.open(name, _open_flags(), dir_fd=parent_fd)
    except OSError as error:
        raise VerifiedLaunchError("candidate executable unavailable") from error
    try:
        opened = os.fstat(descriptor)
        named = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        _require_matching_identity(opened, named)
        _require_executable_file(opened, named, owner_uid)
    except BaseException:
        os.close(descriptor)
        raise
    return descriptor


def _require_directory(observed: os.stat_result, owner_uid: int) -> None:
    if not stat.S_ISDIR(observed.st_mode):
        raise VerifiedLaunchError("candidate path is not a directory")
    if observed.st_uid != owner_uid:
        raise VerifiedLaunchError("candidate path owner mismatch")
    if stat.S_IMODE(observed.st_mode) & 0o022:
        raise VerifiedLaunchError("candidate path is writable outside owner")


def _require_matching_identity(opened: os.stat_result, named: os.stat_result) -> None:
    if (
        opened.st_dev != named.st_dev
        or opened.st_ino != named.st_ino
        or opened.st_mode != named.st_mode
        or opened.st_size != named.st_size
        or opened.st_mtime_ns != named.st_mtime_ns
        or opened.st_ctime_ns != named.st_ctime_ns
    ):
        raise VerifiedLaunchError("candidate executable changed during open")


def _require_executable_file(
    opened: os.stat_result,
    named: os.stat_result,
    owner_uid: int,
) -> None:
    if not stat.S_ISREG(opened.st_mode) or not stat.S_ISREG(named.st_mode):
        raise VerifiedLaunchError("candidate executable is not a regular file")
    if opened.st_nlink != 1 or named.st_nlink != 1:
        raise VerifiedLaunchError("candidate executable is not a single-link regular file")
    if opened.st_uid != owner_uid or named.st_uid != owner_uid:
        raise VerifiedLaunchError("candidate executable owner mismatch")
    mode = stat.S_IMODE(opened.st_mode)
    if mode & 0o022:
        raise VerifiedLaunchError("candidate executable is writable outside owner")
    if mode & 0o111 == 0:
        raise VerifiedLaunchError("candidate executable is not executable")


def _verify_descriptor(descriptor: int) -> None:
    os.set_inheritable(descriptor, True)
    descriptor_path = f"/dev/fd/{descriptor}"
    for argv in (
        ("/usr/bin/codesign", "--verify", "--strict", descriptor_path),
        ("/usr/sbin/spctl", "--assess", "--type", "execute", descriptor_path),
    ):
        try:
            result = subprocess.run(
                argv,
                check=False,
                capture_output=True,
                text=True,
                timeout=30,
                pass_fds=(descriptor,),
                env=_runtime_environment(),
            )
        except OSError as error:
            raise VerifiedLaunchError("candidate bootstrap verification unavailable") from error
        if result.returncode != 0:
            raise VerifiedLaunchError("candidate bootstrap verification unavailable")


def _exec_descriptor(
    descriptor: int,
    argv: Sequence[str],
    env: dict[str, str],
) -> None:
    os.set_inheritable(descriptor, True)
    executable = descriptor if os.execve in os.supports_fd else f"/dev/fd/{descriptor}"
    os.execve(executable, tuple(argv), env)


def _runtime_environment() -> dict[str, str]:
    return {"HOME": str(Path.home()), **_SAFE_SUBPROCESS_ENV}


__all__ = (
    "VerifiedLaunchError",
    "VerifiedProgram",
    "launch_verified_program",
    "main",
    "open_verified_program",
)
