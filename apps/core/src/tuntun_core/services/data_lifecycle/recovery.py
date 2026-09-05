from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

_BACKUP_LABEL = re.compile(r"^backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}$", flags=re.ASCII)


@dataclass(frozen=True, slots=True)
class RecoveryPresenceReceipt:
    local_console: bool
    filevault: bool
    os_auth: bool
    ssh: bool = False

    def __post_init__(self) -> None:
        for name, value in (
            ("local_console", self.local_console),
            ("filevault", self.filevault),
            ("os_auth", self.os_auth),
            ("ssh", self.ssh),
        ):
            if type(value) is not bool:
                raise TypeError(f"{name} must be an exact bool")


@dataclass(frozen=True, slots=True)
class RecoveryRequest:
    archive: Path
    exact_label: str
    recovery_private_key: str
    presence: RecoveryPresenceReceipt

    def __post_init__(self) -> None:
        if not isinstance(self.archive, Path):
            raise TypeError("recovery archive must be a concrete Path")
        if type(self.exact_label) is not str or _BACKUP_LABEL.fullmatch(self.exact_label) is None:
            raise ValueError("recovery archive label is invalid")
        if type(self.recovery_private_key) is not str or not self.recovery_private_key.startswith(
            "AGE-SECRET-KEY-"
        ):
            raise ValueError("recovery private key is invalid")
        if type(self.presence) is not RecoveryPresenceReceipt:
            raise TypeError("recovery presence receipt must be exact")


@dataclass(frozen=True, slots=True)
class RestoredPasskey:
    credential_id: str
    assertion: str

    def __post_init__(self) -> None:
        _require_text(self.credential_id, "restored passkey credential id")
        _require_text(self.assertion, "restored passkey assertion")


@dataclass(frozen=True, slots=True)
class RestoredPinAndCode:
    pin: str
    recovery_code: str

    def __post_init__(self) -> None:
        _require_text(self.pin, "restored PIN")
        _require_text(self.recovery_code, "restored recovery code")


@dataclass(frozen=True, slots=True)
class RestoreReceipt:
    provider_credentials_restored: bool
    tls_credentials_restored: bool
    database_restored: bool

    def __post_init__(self) -> None:
        for name, value in (
            ("provider_credentials_restored", self.provider_credentials_restored),
            ("tls_credentials_restored", self.tls_credentials_restored),
            ("database_restored", self.database_restored),
        ):
            if type(value) is not bool:
                raise TypeError(f"{name} must be an exact bool")


class EmptyInstallPort(Protocol):
    def require_empty(self) -> None: ...


class PhysicalRecoveryPresenceVerifierPort(Protocol):
    async def require_physical_non_ssh_filevault_os_auth(
        self,
        presence: RecoveryPresenceReceipt,
    ) -> None: ...


class ArchiveLabelVerifierPort(Protocol):
    def require_exact(self, archive: Path, exact_label: str) -> None: ...


class RecoveryBackupReaderPort(Protocol):
    def verify(self, archive: Path, recovery_private_key: str) -> object: ...


class RestoreStagerPort(Protocol):
    async def decrypt_private(self, verified: object) -> object: ...


class RestoreIntegrityPort(Protocol):
    async def verify_database_keys_segments(self, temp: object) -> None: ...


class RestoredFactorVerifierPort(Protocol):
    async def verify_restored(self, factor: object, temp: object) -> bool: ...


class RestoreSwitcherPort(Protocol):
    async def atomic_import_without_provider_or_tls(self, temp: object) -> RestoreReceipt: ...

    async def rollback_temp_keys_and_data(self, temp: object) -> None: ...


class RecoveryRequestVerifier:
    def __init__(
        self,
        presence_verifier: PhysicalRecoveryPresenceVerifierPort,
        archive_labels: ArchiveLabelVerifierPort,
    ) -> None:
        self._presence = presence_verifier
        self._labels = archive_labels

    async def require_exact(self, request: RecoveryRequest) -> None:
        if type(request) is not RecoveryRequest:
            raise TypeError("recovery request must be exact")
        await self._presence.require_physical_non_ssh_filevault_os_auth(request.presence)
        self._labels.require_exact(request.archive, request.exact_label)


class RecoveryBootstrap:
    def __init__(
        self,
        *,
        install: EmptyInstallPort,
        presence_verifier: PhysicalRecoveryPresenceVerifierPort,
        archive_labels: ArchiveLabelVerifierPort,
        reader: RecoveryBackupReaderPort,
        stager: RestoreStagerPort,
        integrity: RestoreIntegrityPort,
        factor_verifier: RestoredFactorVerifierPort,
        switcher: RestoreSwitcherPort,
    ) -> None:
        self._install = install
        self._requests = RecoveryRequestVerifier(presence_verifier, archive_labels)
        self._reader = reader
        self._stager = stager
        self._integrity = integrity
        self._factor_verifier = factor_verifier
        self._switcher = switcher

    async def stage(self, request: RecoveryRequest) -> StagedRestore:
        self._install.require_empty()
        await self._requests.require_exact(request)
        verified = self._reader.verify(request.archive, request.recovery_private_key)
        temp = await self._stager.decrypt_private(verified)
        await self._integrity.verify_database_keys_segments(temp)
        return StagedRestore(temp, self._factor_verifier, self._switcher)


class StagedRestore:
    def __init__(
        self,
        temp: object,
        factor_verifier: RestoredFactorVerifierPort,
        switcher: RestoreSwitcherPort,
    ) -> None:
        self._temp = temp
        self._factor_verifier = factor_verifier
        self._switcher = switcher

    async def activate(self, factor: object) -> RestoreReceipt:
        if not await self._factor_verifier.verify_restored(factor, self._temp):
            raise PermissionError("restored_owner_factor")
        try:
            receipt = await self._switcher.atomic_import_without_provider_or_tls(self._temp)
            if type(receipt) is not RestoreReceipt:
                raise TypeError("restore receipt must be exact")
            if receipt.provider_credentials_restored or receipt.tls_credentials_restored:
                raise PermissionError("restore_imported_prohibited_credentials")
            return receipt
        except BaseException:
            await self._switcher.rollback_temp_keys_and_data(self._temp)
            raise


def _require_text(value: object, label: str) -> str:
    if type(value) is not str or not 1 <= len(value) <= 16_384:
        raise ValueError(f"{label} must be bounded text")
    return value


__all__ = [
    "ArchiveLabelVerifierPort",
    "EmptyInstallPort",
    "PhysicalRecoveryPresenceVerifierPort",
    "RecoveryBackupReaderPort",
    "RecoveryBootstrap",
    "RecoveryPresenceReceipt",
    "RecoveryRequest",
    "RecoveryRequestVerifier",
    "RestoredFactorVerifierPort",
    "RestoredPasskey",
    "RestoredPinAndCode",
    "RestoreIntegrityPort",
    "RestoreReceipt",
    "RestoreStagerPort",
    "RestoreSwitcherPort",
    "StagedRestore",
]
