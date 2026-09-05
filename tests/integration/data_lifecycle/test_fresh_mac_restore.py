from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest
from tuntun_core.services.data_lifecycle.recovery import (
    RecoveryBootstrap,
    RecoveryPresenceReceipt,
    RecoveryRequest,
    RestoredPasskey,
    RestoredPinAndCode,
    RestoreReceipt,
)


@dataclass(frozen=True, slots=True)
class _TempRestore:
    restored_passkey_id: str = "restored-passkey"
    unused_recovery_code: str = "unused-code"


class _EmptyInstall:
    def __init__(self) -> None:
        self.empty = True
        self.listeners: list[str] = []
        self.require_empty_calls = 0

    def require_empty(self) -> None:
        self.require_empty_calls += 1
        if not self.empty:
            raise PermissionError("empty_install_required")


class _PresenceVerifier:
    def __init__(self) -> None:
        self.calls: list[RecoveryPresenceReceipt] = []

    async def require_physical_non_ssh_filevault_os_auth(
        self,
        presence: RecoveryPresenceReceipt,
    ) -> None:
        if (
            type(presence) is not RecoveryPresenceReceipt
            or not presence.local_console
            or not presence.filevault
            or not presence.os_auth
            or presence.ssh
        ):
            raise PermissionError("physical_non_ssh_filevault_os_auth")
        self.calls.append(presence)


class _ArchiveLabels:
    def __init__(self, archive: Path, label: str) -> None:
        self.archive = archive
        self.label = label
        self.calls: list[tuple[Path, str]] = []

    def require_exact(self, archive: Path, exact_label: str) -> None:
        if archive != self.archive or exact_label != self.label:
            raise PermissionError("archive_label_mismatch")
        self.calls.append((archive, exact_label))


class _Reader:
    def __init__(self, verified: object) -> None:
        self.verified = verified
        self.calls: list[tuple[Path, str]] = []

    def verify(self, archive: Path, recovery_private_key: str) -> object:
        self.calls.append((archive, recovery_private_key))
        return self.verified


class _Stager:
    def __init__(self, temp: _TempRestore) -> None:
        self.temp = temp
        self.calls: list[object] = []

    async def decrypt_private(self, verified: object) -> _TempRestore:
        self.calls.append(verified)
        return self.temp


class _Integrity:
    def __init__(self) -> None:
        self.calls: list[_TempRestore] = []

    async def verify_database_keys_segments(self, temp: _TempRestore) -> None:
        self.calls.append(temp)


class _Factors:
    async def verify_restored(self, factor: object, temp: _TempRestore) -> bool:
        if type(factor) is RestoredPinAndCode:
            return factor.pin == "correct" and factor.recovery_code == temp.unused_recovery_code
        if type(factor) is RestoredPasskey:
            return factor.credential_id == temp.restored_passkey_id and factor.assertion == "valid"
        return False


class _Switcher:
    def __init__(self, install: _EmptyInstall, *, fail_import: bool = False) -> None:
        self.install = install
        self.fail_import = fail_import
        self.imports: list[_TempRestore] = []
        self.rollbacks: list[_TempRestore] = []

    async def atomic_import_without_provider_or_tls(
        self,
        temp: _TempRestore,
    ) -> RestoreReceipt:
        self.imports.append(temp)
        if self.fail_import:
            raise RuntimeError("atomic_import_failed")
        self.install.empty = False
        return RestoreReceipt(
            provider_credentials_restored=False,
            tls_credentials_restored=False,
            database_restored=True,
        )

    async def rollback_temp_keys_and_data(self, temp: _TempRestore) -> None:
        self.rollbacks.append(temp)
        self.install.empty = True
        self.install.listeners.clear()


@dataclass(slots=True)
class _FreshHarness:
    recovery: RecoveryBootstrap
    install: _EmptyInstall
    reader: _Reader
    switcher: _Switcher
    temp: _TempRestore

    @property
    def listeners(self) -> list[str]:
        return self.install.listeners


@dataclass(frozen=True, slots=True)
class _Archive:
    path: Path
    exact_label: str = "backup-freshmac-0001"
    recovery_private_key: str = "AGE-SECRET-KEY-synthetic"
    unused_code: str = "unused-code"

    def request(
        self,
        *,
        local_console: bool,
        filevault: bool,
        os_auth: bool,
        ssh: bool = False,
    ) -> RecoveryRequest:
        return RecoveryRequest(
            archive=self.path,
            exact_label=self.exact_label,
            recovery_private_key=self.recovery_private_key,
            presence=RecoveryPresenceReceipt(
                local_console=local_console,
                filevault=filevault,
                os_auth=os_auth,
                ssh=ssh,
            ),
        )


def _fresh(tmp_path: Path, *, fail_import: bool = False) -> tuple[_FreshHarness, _Archive]:
    archive = _Archive(tmp_path / "backup.ttbk")
    archive.path.write_bytes(b"synthetic encrypted backup archive")
    archive.path.chmod(0o600)
    install = _EmptyInstall()
    temp = _TempRestore()
    reader = _Reader(verified=object())
    switcher = _Switcher(install, fail_import=fail_import)
    recovery = RecoveryBootstrap(
        install=install,
        presence_verifier=_PresenceVerifier(),
        archive_labels=_ArchiveLabels(archive.path, archive.exact_label),
        reader=reader,
        stager=_Stager(temp),
        integrity=_Integrity(),
        factor_verifier=_Factors(),
        switcher=switcher,
    )
    return _FreshHarness(recovery, install, reader, switcher, temp), archive


@pytest.mark.asyncio
async def test_restore_accepts_pin_code_and_starts_no_listener_early(tmp_path: Path) -> None:
    fresh, archive = _fresh(tmp_path)

    staged = await fresh.recovery.stage(
        archive.request(local_console=True, filevault=True, os_auth=True)
    )

    assert fresh.listeners == []
    with pytest.raises(PermissionError, match="restored_owner_factor"):
        await staged.activate(None)
    assert fresh.listeners == []

    receipt = await staged.activate(
        RestoredPinAndCode(pin="correct", recovery_code=archive.unused_code)
    )

    assert receipt.provider_credentials_restored is False
    assert receipt.tls_credentials_restored is False
    assert receipt.database_restored is True
    assert fresh.switcher.imports == [fresh.temp]
    assert fresh.install.empty is False


@pytest.mark.asyncio
async def test_restore_accepts_restored_passkey_branch(tmp_path: Path) -> None:
    fresh, archive = _fresh(tmp_path)
    staged = await fresh.recovery.stage(
        archive.request(local_console=True, filevault=True, os_auth=True)
    )

    receipt = await staged.activate(
        RestoredPasskey(credential_id="restored-passkey", assertion="valid")
    )

    assert receipt.database_restored is True
    assert receipt.provider_credentials_restored is False
    assert receipt.tls_credentials_restored is False


@pytest.mark.asyncio
async def test_stage_rejects_missing_physical_os_proof_before_archive_read(tmp_path: Path) -> None:
    fresh, archive = _fresh(tmp_path)

    with pytest.raises(PermissionError, match="physical_non_ssh_filevault_os_auth"):
        await fresh.recovery.stage(
            archive.request(local_console=True, filevault=False, os_auth=True)
        )

    assert fresh.reader.calls == []
    assert fresh.listeners == []
    assert fresh.install.empty is True


@pytest.mark.asyncio
async def test_activate_rolls_back_temp_restore_on_atomic_import_failure(tmp_path: Path) -> None:
    fresh, archive = _fresh(tmp_path, fail_import=True)
    staged = await fresh.recovery.stage(
        archive.request(local_console=True, filevault=True, os_auth=True)
    )

    with pytest.raises(RuntimeError, match="atomic_import_failed"):
        await staged.activate(RestoredPasskey(credential_id="restored-passkey", assertion="valid"))

    assert fresh.switcher.rollbacks == [fresh.temp]
    assert fresh.install.empty is True
    assert fresh.listeners == []
