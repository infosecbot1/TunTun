from __future__ import annotations

import base64
import binascii
import fcntl
import hashlib
import hmac
import math
import os
import platform
import stat
import threading
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import Any

import keyring
from keyring.backend import KeyringBackend
from tuntun_core.config.paths import ApplicationPaths

from .provider import (
    MAX_SECRET_BYTES,
    SecretProvider,
    validate_secret_identifier,
    validate_secret_value,
)

MAX_ENCODED_SECRET_CHARS = ((MAX_SECRET_BYTES + 2) // 3) * 4
_ERR_SEC_DUPLICATE_ITEM = -25299
_KEYCHAIN_LOCK_DIRECTORY = "keychain-locks"
_KEYCHAIN_LOCKS_GUARD = threading.Lock()
_KEYCHAIN_LOCKS: dict[str, threading.Lock] = {}


def _load_macos_keyring_type() -> type[KeyringBackend]:
    try:
        from keyring.backends.macOS import Keyring
    except Exception:
        raise RuntimeError("macOS Keychain backend is unavailable") from None
    return Keyring


def _load_macos_keyring_api() -> Any:
    try:
        from keyring.backends.macOS import api
    except Exception:
        raise RuntimeError("macOS Keychain backend is unavailable") from None
    return api


def _bind_macos_backend(
    system_name: str,
    backend: KeyringBackend,
    expected_type: type[KeyringBackend],
) -> KeyringBackend:
    if (
        type(system_name) is not str
        or system_name != "Darwin"
        or type(backend) is not expected_type
    ):
        raise RuntimeError("production secret backend must be macOS Keychain")
    try:
        raw_priority = expected_type.priority
        raw_priority_type = type(raw_priority)
        if raw_priority_type is not int and raw_priority_type is not float:
            raise ValueError("macOS Keychain priority must be numeric")
        priority = float(raw_priority)
    except Exception:
        raise RuntimeError("macOS Keychain backend is unavailable") from None
    if not math.isfinite(priority) or priority < 1:
        raise RuntimeError("macOS Keychain backend is unavailable")
    return backend


def _keychain_lock_root() -> Path:
    return ApplicationPaths.create().data / _KEYCHAIN_LOCK_DIRECTORY


def _keychain_lock_name(service: str, account: str) -> str:
    return hashlib.sha256(f"{service}\0{account}".encode()).hexdigest()


def _process_keychain_lock(lock_name: str) -> threading.Lock:
    with _KEYCHAIN_LOCKS_GUARD:
        lock = _KEYCHAIN_LOCKS.get(lock_name)
        if lock is None:
            lock = threading.Lock()
            _KEYCHAIN_LOCKS[lock_name] = lock
        return lock


def _release_exclusive_keychain_lock(
    lock_file: Any | None,
    process_lock: threading.Lock,
    *,
    process_locked: bool,
    file_locked: bool,
) -> None:
    try:
        if lock_file is not None:
            try:
                if file_locked:
                    with suppress(Exception):
                        fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
            finally:
                with suppress(Exception):
                    lock_file.close()
    finally:
        if process_locked:
            with suppress(RuntimeError):
                process_lock.release()


@contextmanager
def _exclusive_keychain_lock(service: str, account: str) -> Iterator[None]:
    lock_name = _keychain_lock_name(service, account)
    process_lock = _process_keychain_lock(lock_name)
    lock_file: Any | None = None
    process_locked = False
    file_locked = False
    try:
        process_lock.acquire()
        process_locked = True
        lock_root = _keychain_lock_root()
        lock_root.mkdir(parents=True, mode=0o700, exist_ok=True)
        root_metadata = lock_root.lstat()
        if not stat.S_ISDIR(root_metadata.st_mode) or root_metadata.st_uid != os.geteuid():
            raise RuntimeError("invalid keychain lock root")
        lock_root.chmod(0o700)
        root_metadata = lock_root.lstat()
        if stat.S_IMODE(root_metadata.st_mode) != 0o700:
            raise RuntimeError("invalid keychain lock root")
        lock_path = lock_root / f"{lock_name}.lock"
        flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_CLOEXEC", 0)
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd = os.open(lock_path, flags, 0o600)
        try:
            lock_metadata = os.fstat(fd)
            if not stat.S_ISREG(lock_metadata.st_mode) or lock_metadata.st_uid != os.geteuid():
                raise RuntimeError("invalid keychain lock file")
            os.fchmod(fd, 0o600)
            lock_metadata = os.fstat(fd)
            if stat.S_IMODE(lock_metadata.st_mode) != 0o600:
                raise RuntimeError("invalid keychain lock file")
            lock_file = os.fdopen(fd, "r+b", closefd=True)
        except Exception:
            with suppress(OSError):
                os.close(fd)
            raise
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        file_locked = True
    except Exception:
        _release_exclusive_keychain_lock(
            lock_file,
            process_lock,
            process_locked=process_locked,
            file_locked=file_locked,
        )
        raise RuntimeError("secret write failed") from None
    except BaseException:
        _release_exclusive_keychain_lock(
            lock_file,
            process_lock,
            process_locked=process_locked,
            file_locked=file_locked,
        )
        raise
    try:
        yield
    finally:
        _release_exclusive_keychain_lock(
            lock_file,
            process_lock,
            process_locked=process_locked,
            file_locked=file_locked,
        )


class MacOSKeychainSecretProvider(SecretProvider):
    def __init__(self) -> None:
        system_name = platform.system()
        if type(system_name) is not str or system_name != "Darwin":
            raise RuntimeError("production secret backend must be macOS Keychain")
        expected_type = _load_macos_keyring_type()
        try:
            backend = keyring.get_keyring()
        except Exception:
            raise RuntimeError("macOS Keychain backend is unavailable") from None
        self._backend = _bind_macos_backend(system_name, backend, expected_type)

    def _read_encoded(self, service: str, account: str) -> str | None:
        try:
            encoded = self._backend.get_password(service, account)
        except Exception:
            raise RuntimeError("secret read failed") from None
        if encoded is not None and type(encoded) is not str:
            raise RuntimeError("invalid stored secret")
        return encoded

    @staticmethod
    def _decode(encoded: str) -> bytes:
        try:
            if not 1 <= len(encoded) <= MAX_ENCODED_SECRET_CHARS:
                raise ValueError("stored secret encoding is not bounded")
            value = base64.b64decode(encoded, validate=True)
            value = validate_secret_value(value)
            if base64.b64encode(value).decode("ascii") != encoded:
                raise ValueError("stored secret encoding is not canonical")
            return value
        except (binascii.Error, ValueError):
            raise RuntimeError("invalid stored secret") from None

    def get(self, service: str, account: str) -> bytes:
        service, account = validate_secret_identifier(service, account)
        encoded = self._read_encoded(service, account)
        if encoded is None:
            raise RuntimeError("missing secret")
        return self._decode(encoded)

    def set(self, service: str, account: str, value: bytes) -> None:
        service, account = validate_secret_identifier(service, account)
        value = validate_secret_value(value)
        encoded = base64.b64encode(value).decode("ascii")
        try:
            self._backend.set_password(service, account, encoded)
        except Exception:
            raise RuntimeError("secret write failed") from None
        if not hmac.compare_digest(self.get(service, account), value):
            raise RuntimeError("secret write verification failed")

    def create_if_absent(self, service: str, account: str, value: bytes) -> bool:
        service, account = validate_secret_identifier(service, account)
        value = validate_secret_value(value)
        encoded = base64.b64encode(value).decode("ascii")
        api = _load_macos_keyring_api()
        try:
            query = api.create_query(
                kSecClass=api.k_("kSecClassGenericPassword"),
                kSecAttrService=service,
                kSecAttrAccount=account,
                kSecValueData=encoded,
            )
            status = api.SecItemAdd(query, None)
            if status == _ERR_SEC_DUPLICATE_ITEM:
                return False
            api.Error.raise_for_status(status)
        except api.KeychainDenied as error:
            raise RuntimeError("secret write failed") from error
        except api.Error:
            raise RuntimeError("secret write failed") from None
        if not hmac.compare_digest(self.get(service, account), value):
            raise RuntimeError("secret write verification failed")
        return True

    def replace_if_current(
        self,
        service: str,
        account: str,
        expected: bytes,
        value: bytes,
    ) -> bool:
        """Replace a secret only after a serialized re-read verifies the expected value.

        macOS Keychain has no supported value compare-and-swap query for generic
        passwords. This lock serializes cooperating TunTun processes, then
        re-reads, writes, and verifies readback. Non-cooperating writers remain
        outside this lock, so any mismatch or readback failure is treated as
        failure instead of success.
        """
        service, account = validate_secret_identifier(service, account)
        expected = validate_secret_value(expected)
        value = validate_secret_value(value)
        with _exclusive_keychain_lock(service, account):
            encoded = self._read_encoded(service, account)
            if encoded is None:
                return False
            if not hmac.compare_digest(self._decode(encoded), expected):
                return False
            try:
                self.set(service, account, value)
            except RuntimeError as error:
                if str(error) == "secret write failed":
                    raise RuntimeError("secret write failed") from None
                self._restore_after_failed_replace(service, account, expected)
                raise RuntimeError("secret write verification failed") from None
            try:
                current = self.get(service, account)
            except RuntimeError:
                self._restore_after_failed_replace(service, account, expected)
                raise RuntimeError("secret write verification failed") from None
            if not hmac.compare_digest(current, value):
                self._restore_after_failed_replace(service, account, expected)
                raise RuntimeError("secret write verification failed")
            return True

    def _restore_after_failed_replace(
        self,
        service: str,
        account: str,
        expected: bytes,
    ) -> None:
        with suppress(Exception):
            self.set(service, account, expected)

    def delete(self, service: str, account: str) -> None:
        service, account = validate_secret_identifier(service, account)
        if self._read_encoded(service, account) is None:
            return
        try:
            self._backend.delete_password(service, account)
        except keyring.errors.PasswordDeleteError:
            try:
                absent = self._read_encoded(service, account) is None
            except RuntimeError:
                raise RuntimeError("secret deletion could not be verified") from None
            if absent:
                return
            raise RuntimeError("secret deletion failed") from None
        except Exception:
            raise RuntimeError("secret deletion failed") from None
        try:
            present = self._read_encoded(service, account) is not None
        except RuntimeError:
            raise RuntimeError("secret deletion could not be verified") from None
        if present:
            raise RuntimeError("secret deletion verification failed")

    def exists(self, service: str, account: str) -> bool:
        service, account = validate_secret_identifier(service, account)
        encoded = self._read_encoded(service, account)
        if encoded is None:
            return False
        self._decode(encoded)
        return True

    def __repr__(self) -> str:
        return "MacOSKeychainSecretProvider()"
