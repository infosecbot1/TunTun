from __future__ import annotations

import hashlib
import io
import json
import os
import stat
import subprocess
import tarfile
import tomllib
import zipfile
from pathlib import Path

import pytest

from scripts.deterministic_tar import write_archive
from scripts.verify_reachy_archive import EXECUTABLE_MEMBERS, verify
from scripts.verify_reachy_wheelhouse import verify_manifest, write_manifest


def test_manifest_is_pinned_managed_and_offline() -> None:
    value = tomllib.loads(Path("deploy/reachy/app.toml").read_text())

    assert value["app"] == {
        "id": "com.tuntun.edge",
        "version": "0.1.0-beta.1",
        "entrypoint": "entrypoint.sh",
        "managed_by": "reachy-mini-app-assistant",
    }
    assert value["runtime"] == {
        "python_source": "compatibility.json",
        "telemetry": False,
        "network_downloads": False,
    }


def test_public_and_python_release_versions_map_exactly() -> None:
    edge = tomllib.loads(Path("apps/edge/pyproject.toml").read_text())
    app = tomllib.loads(Path("deploy/reachy/app.toml").read_text())

    assert edge["project"]["version"] == "0.1.0b1"
    assert app["app"]["version"] == "0.1.0-beta.1"
    assert {"0.1.0b1": "0.1.0-beta.1"}[edge["project"]["version"]] == app["app"]["version"]


def _wheel(path: Path, *, distribution: str, tag: str = "py3-none-any") -> Path:
    dist_info = f"{distribution}-0.1.0b1.dist-info"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            f"{dist_info}/WHEEL",
            f"Wheel-Version: 1.0\nGenerator: tuntun-test\nRoot-Is-Purelib: true\nTag: {tag}\n",
        )
        archive.writestr(f"{distribution}/__init__.py", b"")
    return path


def _valid_payload_root(tmp_path: Path) -> Path:
    root = tmp_path / "payload"
    (root / "wheelhouse").mkdir(parents=True)
    (root / "locks").mkdir()
    (root / "app.toml").write_bytes(Path("deploy/reachy/app.toml").read_bytes())
    (root / "entrypoint.sh").write_text("#!/bin/sh\nexec ./.venv/bin/tuntun-edge managed\n")
    (root / "install_payload.sh").write_text("#!/bin/sh\nexit 0\n")
    (root / "recover_install.sh").write_text("#!/bin/sh\nexit 0\n")
    (root / "install_recovery_hook.sh").write_text("#!/bin/sh\nexit 0\n")
    (root / "recovery_bootstrap.py").write_text("raise SystemExit(0)\n")
    (root / "verify_reachy_wheelhouse.py").write_bytes(
        Path("scripts/verify_reachy_wheelhouse.py").read_bytes()
    )
    (root / "locks" / "uv.lock").write_text("version = 1\n")
    _wheel(
        root / "wheelhouse" / "tuntun_contracts-0.1.0b1-py3-none-any.whl",
        distribution="tuntun_contracts",
    )
    _wheel(root / "wheelhouse" / "tuntun_edge-0.1.0b1-py3-none-any.whl", distribution="tuntun_edge")
    write_manifest(root, platform="reachy-mini", abi="cp312")
    wheelhouse_sha256 = hashlib.sha256(
        (root / "wheelhouse" / "manifest.json").read_bytes()
    ).hexdigest()
    uv_lock_sha256 = hashlib.sha256((root / "locks" / "uv.lock").read_bytes()).hexdigest()
    compatibility = {
        "schema_version": "tuntun.reachy-compatibility.v1",
        "sdk": "1.2.3",
        "daemon": "4.5.6",
        "python_executable": "/venvs/apps_venv/bin/python3",
        "python_version": "3.12",
        "python_abi": "cp312",
        "selected_wheel_tag": "py3-none-any",
        "target_tag_set_sha256": "a" * 64,
        "runtime_inventory_sha256": "b" * 64,
        "uv_lock_sha256": uv_lock_sha256,
        "wheelhouse_manifest_sha256": wheelhouse_sha256,
        "exact_match": True,
    }
    (root / "compatibility.json").write_bytes(
        (json.dumps(compatibility, sort_keys=True, separators=(",", ":")) + "\n").encode()
    )
    return root


def test_two_deterministic_archives_are_byte_identical_and_verifiable(tmp_path: Path) -> None:
    root = _valid_payload_root(tmp_path)
    first = tmp_path / "first.tar.gz"
    second = tmp_path / "second.tar.gz"

    write_archive(root, first, mtime=1_800_000_000)
    write_archive(root, second, mtime=1_800_000_000)

    assert first.read_bytes() == second.read_bytes()
    expected = hashlib.sha256(first.read_bytes()).hexdigest()
    manifest_path = verify(first, expected_sha256=expected, manifest_path=None, extract=None)
    assert manifest_path == Path(str(first) + ".manifest.json")
    verify(
        first, expected_sha256=expected, manifest_path=manifest_path, extract=tmp_path / "extract"
    )

    with tarfile.open(fileobj=io.BytesIO(first.read_bytes()), mode="r:gz") as archive:
        members = archive.getmembers()
    assert [item.name for item in members] == sorted(item.name for item in members)
    assert all((item.uid, item.gid, item.uname, item.gname) == (0, 0, "", "") for item in members)
    assert all(item.mtime == 1_800_000_000 for item in members)
    for item in members:
        path = item.name.rstrip("/")
        expected_mode = 0o755 if item.isdir() or path in EXECUTABLE_MEMBERS else 0o644
        assert stat.S_IMODE(item.mode) == expected_mode
    assert any(item.name == "verify_reachy_wheelhouse.py" for item in members)


def test_archive_verifier_rejects_tampered_archive_before_extract(tmp_path: Path) -> None:
    root = _valid_payload_root(tmp_path)
    archive = tmp_path / "valid.tar.gz"
    write_archive(root, archive, mtime=1_800_000_000)
    expected = hashlib.sha256(archive.read_bytes()).hexdigest()
    tampered = tmp_path / "tampered.tar.gz"
    tampered.write_bytes(archive.read_bytes() + b"x")

    with pytest.raises(RuntimeError, match="archive digest mismatch"):
        verify(tampered, expected_sha256=expected, manifest_path=None, extract=tmp_path / "out")
    assert not (tmp_path / "out").exists()


def _write_noncanonical_metadata_archive(root: Path, archive: Path, kind: str) -> None:
    if kind == "pax":
        mode = tarfile.PAX_FORMAT
    else:
        mode = tarfile.GNU_FORMAT if kind == "gnu_longname" else tarfile.USTAR_FORMAT
    if kind == "gnu_longname":
        (root / ("z" * 101)).write_text("hidden long-name metadata\n")
    with tarfile.open(archive, "w:gz", format=mode) as value:
        for path in sorted(root.rglob("*"), key=lambda item: item.relative_to(root).as_posix()):
            name = path.relative_to(root).as_posix()
            info = value.gettarinfo(path, arcname=name)
            info.uid = 0
            info.gid = 0
            info.uname = ""
            info.gname = ""
            info.mtime = 1_800_000_000
            if kind == "pax":
                info.pax_headers = {"comment": "must-reject-before-extract"}
            if path.is_dir():
                info.mode = 0o755
                value.addfile(info)
            else:
                info.mode = 0o755 if name in EXECUTABLE_MEMBERS else 0o644
                with path.open("rb") as source:
                    value.addfile(info, source)
        if kind == "gnu_sparse":
            sparse = tarfile.TarInfo("zz_sparse")
            sparse.type = tarfile.GNUTYPE_SPARSE
            sparse.uid = 0
            sparse.gid = 0
            sparse.uname = ""
            sparse.gname = ""
            sparse.mtime = 1_800_000_000
            sparse.mode = 0o644
            sparse.size = 0
            value.addfile(sparse)


@pytest.mark.parametrize("kind", ("pax", "gnu_longname", "gnu_sparse"))
def test_archive_verifier_rejects_noncanonical_tar_metadata_before_extract(
    tmp_path: Path, kind: str
) -> None:
    root = _valid_payload_root(tmp_path)
    archive = tmp_path / f"{kind}.tar.gz"
    _write_noncanonical_metadata_archive(root, archive, kind)
    expected = hashlib.sha256(archive.read_bytes()).hexdigest()

    with pytest.raises(RuntimeError, match="USTAR|metadata|sparse|noncanonical|archive inventory"):
        verify(archive, expected_sha256=expected, manifest_path=None, extract=tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_public_installer_rejects_checksum_sidecar_mismatch_before_target_calls(
    tmp_path: Path,
) -> None:
    archive = tmp_path / "tuntun-edge-0.1.0-beta.1.tar.gz"
    archive.write_bytes(b"replacement archive bytes")
    Path(str(archive) + ".manifest.json").write_bytes(b"{}\n")
    Path(str(archive) + ".sha256").write_text(
        f"{'0' * 64}  {archive.name}\n",
        encoding="utf-8",
    )
    bin_dir = tmp_path / "bin"
    marker = tmp_path / "target-called"
    bin_dir.mkdir()
    for name in ("uv", "ssh", "scp"):
        script = bin_dir / name
        script.write_text(f"#!/bin/sh\n: > {marker}\nexit 70\n", encoding="utf-8")
        script.chmod(0o755)

    result = subprocess.run(
        ("deploy/reachy/install_app.sh", str(archive)),
        cwd=Path.cwd(),
        env={**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"},
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 65
    assert not marker.exists()


def _write_public_install_package(tmp_path: Path) -> tuple[Path, str]:
    root = _valid_payload_root(tmp_path)
    archive = tmp_path / "tuntun-edge-0.1.0-beta.1.tar.gz"
    write_archive(root, archive, mtime=1_800_000_000)
    expected = hashlib.sha256(archive.read_bytes()).hexdigest()
    verify(archive, expected_sha256=expected, manifest_path=None, extract=None)
    Path(str(archive) + ".sha256").write_text(
        f"{expected}  {archive.name}\n",
        encoding="utf-8",
    )
    return archive, expected


@pytest.mark.parametrize(
    "remote_stage",
    (
        "-oProxyCommand=sh",
        "/tmp/com.tuntun.edge.ABC12345",
        "/var/lib/reachy-mini-app-assistant/staging/../com.tuntun.edge.ABC12345",
        "/var/lib/reachy-mini-app-assistant/staging/com.tuntun.edge.ABC1234 ",
        "/var/lib/reachy-mini-app-assistant/staging/com.tuntun.edge.ABC1234;touch-x",
        "/var/lib/reachy-mini-app-assistant/staging/com.tuntun.edge-uninstall.ABC12345",
        "/var/lib/reachy-mini-app-assistant/staging/com.tuntun.edge.ABC12345\n"
        "/var/lib/reachy-mini-app-assistant/staging/com.tuntun.edge.ZZZZZZZZ",
    ),
)
def test_public_installer_rejects_malicious_remote_stage_before_transfer(
    tmp_path: Path, remote_stage: str
) -> None:
    archive, _expected = _write_public_install_package(tmp_path)
    bin_dir = tmp_path / "bin"
    scp_marker = tmp_path / "scp-called"
    later_ssh_marker = tmp_path / "later-ssh-called"
    ssh_log = tmp_path / "ssh.log"
    bin_dir.mkdir()
    (bin_dir / "uv").write_text(
        "#!/bin/sh\n"
        '[ "${1:-}" = "run" ] && [ "${2:-}" = "--project" ] && '
        '[ "${3:-}" = "$EXPECTED_PROJECT" ] || exit 81\n'
        "shift 3\n"
        'if [ "${4:-}" = "python" ]; then\n'
        "  shift 4\n"
        '  exec "$TEST_PYTHON" "$@"\n'
        "fi\n"
        'case "$*" in\n'
        '  *"commissioned-ssh-target"*) printf "%s\\n" "reachy@test";;\n'
        '  *"compatibility --field python-executable"*) '
        'printf "%s\\n" "/venvs/apps_venv/bin/python3";;\n'
        "  *) exit 80;;\n"
        "esac\n",
        encoding="utf-8",
    )
    (bin_dir / "uv").chmod(0o755)
    (bin_dir / "ssh").write_text(
        "#!/bin/sh\n"
        'printf "%s\\n" "$*" >> "$SSH_LOG"\n'
        'case "$*" in\n'
        '  *"mktemp -d"*) printf "%s\\n" "$REMOTE_STAGE";;\n'
        '  *) : > "$LATER_SSH_MARKER"; exit 0;;\n'
        "esac\n",
        encoding="utf-8",
    )
    (bin_dir / "ssh").chmod(0o755)
    (bin_dir / "scp").write_text(
        '#!/bin/sh\n: > "$SCP_MARKER"\nexit 88\n',
        encoding="utf-8",
    )
    (bin_dir / "scp").chmod(0o755)

    result = subprocess.run(
        ("deploy/reachy/install_app.sh", str(archive)),
        cwd=Path.cwd(),
        env={
            **os.environ,
            "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "REMOTE_STAGE": remote_stage,
            "SCP_MARKER": str(scp_marker),
            "LATER_SSH_MARKER": str(later_ssh_marker),
            "SSH_LOG": str(ssh_log),
            "EXPECTED_PROJECT": str(Path.cwd()),
            "TEST_PYTHON": os.sys.executable,
        },
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 70
    assert ssh_log.exists()
    assert not scp_marker.exists()
    assert not later_ssh_marker.exists()


def test_public_installer_transfers_bound_copy_after_source_replacement(tmp_path: Path) -> None:
    archive, expected = _write_public_install_package(tmp_path)

    project_root = Path.cwd()
    bin_dir = tmp_path / "bin"
    marker = tmp_path / "source-replaced-after-local-verify"
    bin_dir.mkdir()
    real_python = Path(os.environ.get("PYTHON", os.sys.executable))
    verifier = project_root / "scripts" / "verify_reachy_archive.py"
    (bin_dir / "python3").write_text(
        "#!/bin/sh\n"
        f"real_python={real_python}\n"
        '"$real_python" "$@"\n'
        "status=$?\n"
        f'if [ "$status" -eq 0 ] && [ "${{1:-}}" = "{verifier}" ] && [ ! -e "{marker}" ]; then\n'
        f'  printf "%s\\n" "replaced after verification" > "{archive}"\n'
        f'  printf "{{}}\\n" > "{archive}.manifest.json"\n'
        f'  : > "{marker}"\n'
        "fi\n"
        'exit "$status"\n',
        encoding="utf-8",
    )
    (bin_dir / "python3").chmod(0o755)
    (bin_dir / "uv").write_text(
        "#!/bin/sh\n"
        '[ "${1:-}" = "run" ] && [ "${2:-}" = "--project" ] && '
        '[ "${3:-}" = "$EXPECTED_PROJECT" ] || exit 81\n'
        "shift 3\n"
        'if [ "${4:-}" = "python" ]; then\n'
        "  shift 4\n"
        '  exec "$TEST_PYTHON" "$@"\n'
        "fi\n"
        'case "$*" in\n'
        '  *"commissioned-ssh-target"*) printf "%s\\n" "reachy@test";;\n'
        '  *"compatibility --field python-executable"*) '
        'printf "%s\\n" "/venvs/apps_venv/bin/python3";;\n'
        "  *) exit 80;;\n"
        "esac\n",
        encoding="utf-8",
    )
    (bin_dir / "uv").chmod(0o755)
    (bin_dir / "ssh").write_text(
        "#!/bin/sh\n"
        'case "$*" in\n'
        '  *"mktemp -d"*) '
        'printf "%s\\n" "/var/lib/reachy-mini-app-assistant/staging/com.tuntun.edge.AbC123z9";;\n'
        "  *) exit 0;;\n"
        "esac\n",
        encoding="utf-8",
    )
    (bin_dir / "ssh").chmod(0o755)
    (bin_dir / "scp").write_text(
        "#!/bin/sh\n"
        'while [ "$#" -gt 0 ]; do\n'
        '  [ "$1" = "--" ] && { shift; break; }\n'
        "  shift\n"
        "done\n"
        "source=$1\n"
        f'[ "$source" != "{archive}" ] || exit 71\n'
        "actual=$(shasum -a 256 \"$source\" | awk '{print $1}')\n"
        f'[ "$actual" = "{expected}" ] || exit 72\n',
        encoding="utf-8",
    )
    (bin_dir / "scp").chmod(0o755)

    result = subprocess.run(
        (str(project_root / "deploy" / "reachy" / "install_app.sh"), str(archive)),
        cwd=tmp_path,
        env={
            **os.environ,
            "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "EXPECTED_PROJECT": str(project_root),
            "TEST_PYTHON": str(bin_dir / "python3"),
        },
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert marker.exists()


def test_wheelhouse_manifest_requires_exact_two_pure_project_wheels(tmp_path: Path) -> None:
    root = _valid_payload_root(tmp_path)
    verify_manifest(root, platform="reachy-mini", abi="cp312")

    _wheel(root / "wheelhouse" / "third_party-1.0.0-py3-none-any.whl", distribution="third_party")
    with pytest.raises(RuntimeError, match="wheelhouse"):
        verify_manifest(root, platform="reachy-mini", abi="cp312")


def test_build_does_not_depend_on_gnu_tar() -> None:
    script = Path("deploy/reachy/build_app.sh").read_text()

    assert "tar --sort" not in script
    assert "--numeric-owner" not in script
    assert "python -m scripts.deterministic_tar" in script
    assert "python scripts/deterministic_tar.py" not in script


def test_target_installer_shell_delegates_to_the_tested_state_machine() -> None:
    script = " ".join(Path("deploy/reachy/install_payload.sh").read_text().split())
    state_machine = Path("deploy/reachy/recovery_bootstrap.py").read_text()

    for token in (
        '"$target_python"',
        '"$payload/recovery_bootstrap.py"',
        "install",
        '--base "$base"',
        '--payload "$payload"',
        '--artifact-sha256 "$artifact_sha256"',
    ):
        assert token in script
    assert 'mv "$payload"' not in script
    assert "ln -sfn" not in script
    assert "reachy-mini-app-assistant register" not in script
    assert "verify-install" in state_machine
    assert "register_managed_app" in state_machine


def test_entrypoint_fails_closed_before_importing_untrusted_current_link() -> None:
    script = Path("deploy/reachy/entrypoint.sh").read_text()

    assert 'release=$(readlink "$current") || exit 70' in script
    assert 'case "$release" in "$base"/releases/0.1.0-beta.1-*) ;; *) exit 70 ;; esac' in script
    assert '[ -d "$release" ] && [ ! -L "$release" ] || exit 70' in script
    assert '[ -f "$boot_gate" ] && [ ! -L "$boot_gate" ] || exit 70' in script
    assert '"$boot_gate" --require-current-boot-receipt' in script
    assert 'exec "$release/.venv/bin/tuntun-edge" managed' in script


def test_public_reachy_ssh_and_scp_calls_use_commissioned_pin() -> None:
    required = (
        "BatchMode=yes",
        "PasswordAuthentication=no",
        "KbdInteractiveAuthentication=no",
        "StrictHostKeyChecking=yes",
        'UserKnownHostsFile="$known_hosts"',
        "ConnectTimeout=10",
        "ConnectionAttempts=1",
    )
    for path in (Path("deploy/reachy/install_app.sh"), Path("deploy/reachy/uninstall_app.sh")):
        text = path.read_text()
        assert "known_hosts=/private/var/lib/tuntun/reachy/known_hosts" in text
        assert "reachy@" not in text
        assert "pollen@" not in text
        transport_lines = [
            line for line in text.splitlines() if "ssh " in line or line.lstrip().startswith("scp ")
        ]
        assert transport_lines
        assert all(all(option in line for option in required) for line in transport_lines)


def test_public_reachy_uv_calls_pin_reviewed_project() -> None:
    expected = 'uv run --project "$script_root" --frozen --offline --no-sync '
    for path in (Path("deploy/reachy/install_app.sh"), Path("deploy/reachy/uninstall_app.sh")):
        uv_lines = [line for line in path.read_text().splitlines() if "uv run " in line]
        assert uv_lines
        assert all(expected in line for line in uv_lines)
