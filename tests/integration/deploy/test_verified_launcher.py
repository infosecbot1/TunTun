from __future__ import annotations

import os
import subprocess
from collections.abc import Sequence
from pathlib import Path

import pytest


class _ExecObserved(Exception):
    pass


def _candidate(tmp_path: Path) -> Path:
    candidate = tmp_path / "candidate"
    bin_dir = candidate / "bin"
    bin_dir.mkdir(parents=True, mode=0o700)
    return candidate


def _write_bootstrap(candidate: Path, text: str = "#!/bin/sh\nexit 0\n") -> Path:
    bootstrap = candidate / "bin/tuntun-lifecycle-bootstrap"
    bootstrap.write_text(text, encoding="utf-8")
    bootstrap.chmod(0o500)
    return bootstrap


def test_verified_launcher_verifies_and_execs_descriptor_bytes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_core.deploy import verified_launcher

    candidate = _candidate(tmp_path)
    bootstrap = _write_bootstrap(candidate)
    calls: list[tuple[str, ...]] = []
    executed: dict[str, object] = {}

    def run(argv: Sequence[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        calls.append(tuple(argv))
        assert kwargs["pass_fds"] == (executed.get("fd") or kwargs["pass_fds"][0],)
        return subprocess.CompletedProcess(tuple(argv), 0, "", "")

    def exec_descriptor(
        descriptor: int,
        argv: Sequence[str],
        env: dict[str, str],
    ) -> None:
        executed["fd"] = descriptor
        executed["inode"] = os.fstat(descriptor).st_ino
        executed["argv"] = tuple(argv)
        executed["env"] = env
        raise _ExecObserved

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(verified_launcher, "_exec_descriptor", exec_descriptor)

    with pytest.raises(_ExecObserved):
        verified_launcher.main(
            [
                "--candidate",
                str(candidate),
                "--program",
                "bin/tuntun-lifecycle-bootstrap",
                "--",
                "clean-install",
                "--candidate",
                str(candidate),
            ]
        )

    assert executed["inode"] == bootstrap.stat().st_ino
    assert executed["argv"] == (
        "tuntun-lifecycle-bootstrap",
        "clean-install",
        "--candidate",
        str(candidate),
    )
    assert calls == [
        ("/usr/bin/codesign", "--verify", "--strict", f"/dev/fd/{executed['fd']}"),
        (
            "/usr/sbin/spctl",
            "--assess",
            "--type",
            "execute",
            f"/dev/fd/{executed['fd']}",
        ),
    ]
    assert executed["env"] == {
        "HOME": str(Path.home()),
        "LANG": "C.UTF-8",
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
    }


@pytest.mark.parametrize("link_kind", ("symlink", "hardlink"))
def test_verified_launcher_rejects_symlink_and_hardlink_bootstrap(
    tmp_path: Path,
    link_kind: str,
) -> None:
    from tuntun_core.deploy.verified_launcher import VerifiedLaunchError, open_verified_program

    candidate = _candidate(tmp_path)
    outside = tmp_path / "outside-bootstrap"
    outside.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    outside.chmod(0o500)
    bootstrap = candidate / "bin/tuntun-lifecycle-bootstrap"
    if link_kind == "symlink":
        bootstrap.symlink_to(outside)
    else:
        os.link(outside, bootstrap)

    with pytest.raises(VerifiedLaunchError):
        opened = open_verified_program(candidate, "bin/tuntun-lifecycle-bootstrap")
        os.close(opened.descriptor)


def test_verified_launcher_rejects_owner_mismatch_and_non_regular_targets(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_core.deploy.verified_launcher import VerifiedLaunchError, open_verified_program

    candidate = _candidate(tmp_path)
    bootstrap = _write_bootstrap(candidate)
    real_fstat = os.fstat
    real_stat = os.stat

    def with_mismatched_uid(observed: os.stat_result) -> os.stat_result:
        return os.stat_result(
            (
                observed.st_mode,
                observed.st_ino,
                observed.st_dev,
                observed.st_nlink,
                observed.st_uid + 1,
                observed.st_gid,
                observed.st_size,
                observed.st_atime,
                observed.st_mtime,
                observed.st_ctime,
            )
        )

    def mismatched_owner(descriptor: int) -> os.stat_result:
        observed = real_fstat(descriptor)
        if observed.st_ino != bootstrap.stat().st_ino:
            return observed
        return with_mismatched_uid(observed)

    def mismatched_named(
        path: str | bytes | Path,
        *args: object,
        **kwargs: object,
    ) -> os.stat_result:
        observed = real_stat(path, *args, **kwargs)
        if path == bootstrap.name and kwargs.get("dir_fd") is not None:
            return with_mismatched_uid(observed)
        return observed

    monkeypatch.setattr(os, "fstat", mismatched_owner)
    monkeypatch.setattr(os, "stat", mismatched_named)
    with pytest.raises(VerifiedLaunchError, match="owner"):
        opened = open_verified_program(candidate, "bin/tuntun-lifecycle-bootstrap")
        os.close(opened.descriptor)

    monkeypatch.setattr(os, "fstat", real_fstat)
    monkeypatch.setattr(os, "stat", real_stat)
    bootstrap.unlink()
    bootstrap.mkdir()
    with pytest.raises(VerifiedLaunchError, match="regular"):
        opened = open_verified_program(candidate, "bin/tuntun-lifecycle-bootstrap")
        os.close(opened.descriptor)


def test_verified_launcher_rejects_candidate_escape(tmp_path: Path) -> None:
    from tuntun_core.deploy.verified_launcher import VerifiedLaunchError, open_verified_program

    candidate = _candidate(tmp_path)
    outside = tmp_path / "outside-bootstrap"
    outside.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    outside.chmod(0o500)

    with pytest.raises(VerifiedLaunchError, match="candidate"):
        opened = open_verified_program(candidate, "../outside-bootstrap")
        os.close(opened.descriptor)


def test_verified_launcher_detects_replacement_between_open_and_exec(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_core.deploy.verified_launcher import VerifiedLaunchError, open_verified_program

    candidate = _candidate(tmp_path)
    bootstrap = _write_bootstrap(candidate, "#!/bin/sh\nexit 41\n")
    replacement = candidate / "bin/replacement"
    replacement.write_text("#!/bin/sh\nexit 42\n", encoding="utf-8")
    replacement.chmod(0o500)
    real_stat = os.stat
    raced = False

    def replace_before_named_recheck(
        path: str | bytes | Path,
        *args: object,
        **kwargs: object,
    ) -> os.stat_result:
        nonlocal raced
        if path == bootstrap.name and kwargs.get("dir_fd") is not None and not raced:
            raced = True
            os.replace(replacement, bootstrap)
        return real_stat(path, *args, **kwargs)

    monkeypatch.setattr(os, "stat", replace_before_named_recheck)

    with pytest.raises(VerifiedLaunchError, match="changed"):
        opened = open_verified_program(candidate, "bin/tuntun-lifecycle-bootstrap")
        os.close(opened.descriptor)

    assert raced is True
    assert bootstrap.read_text(encoding="utf-8") == "#!/bin/sh\nexit 42\n"


def test_verified_launcher_executes_original_descriptor_after_post_verify_replacement(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_core.deploy import verified_launcher

    candidate = _candidate(tmp_path)
    original = "#!/bin/sh\nexit 7\n"
    bootstrap = _write_bootstrap(candidate, original)
    replacement = candidate / "bin/replacement"
    replacement.write_text("#!/bin/sh\nexit 42\n", encoding="utf-8")
    replacement.chmod(0o500)
    observed: dict[str, object] = {}

    def verify_descriptor(descriptor: int) -> None:
        observed["verified_inode"] = os.fstat(descriptor).st_ino
        os.replace(replacement, bootstrap)

    def exec_descriptor(
        descriptor: int,
        argv: Sequence[str],
        env: dict[str, str],
    ) -> None:
        del argv, env
        observed["executed_inode"] = os.fstat(descriptor).st_ino
        observed["executed_bytes"] = os.pread(descriptor, len(original), 0)
        raise _ExecObserved

    monkeypatch.setattr(verified_launcher, "_verify_descriptor", verify_descriptor)
    monkeypatch.setattr(verified_launcher, "_exec_descriptor", exec_descriptor)

    with pytest.raises(_ExecObserved):
        verified_launcher.launch_verified_program(
            candidate=candidate,
            relative_program="bin/tuntun-lifecycle-bootstrap",
            program_args=("clean-install",),
        )

    assert observed["verified_inode"] == observed["executed_inode"]
    assert observed["executed_bytes"] == original.encode("utf-8")
    assert bootstrap.read_text(encoding="utf-8") == "#!/bin/sh\nexit 42\n"


def test_install_shell_delegates_bootstrap_handoff_to_packaged_launcher() -> None:
    root = Path(__file__).resolve().parents[3]
    source = (root / "deploy/macos/install.sh").read_text(encoding="utf-8")

    assert "tuntun-verified-launcher" in source
    assert "tuntun-lifecycle-bootstrap" in source
    assert 'exec 9< "$BOOTSTRAP"' not in source
    assert "/dev/fd/${BOOTSTRAP_FD}" not in source
    assert 'exec "$BOOTSTRAP" clean-install' not in source
