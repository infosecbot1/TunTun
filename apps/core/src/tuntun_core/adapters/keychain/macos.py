from __future__ import annotations

import base64
import binascii
import hmac
import math
import platform
from typing import Any

import keyring
from keyring.backend import KeyringBackend

from .provider import (
    MAX_SECRET_BYTES,
    SecretProvider,
    validate_secret_identifier,
    validate_secret_value,
)

MAX_ENCODED_SECRET_CHARS = ((MAX_SECRET_BYTES + 2) // 3) * 4
_ERR_SEC_DUPLICATE_ITEM = -25299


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
        service, account = validate_secret_identifier(service, account)
        expected = validate_secret_value(expected)
        value = validate_secret_value(value)
        encoded_expected = base64.b64encode(expected).decode("ascii")
        encoded_value = base64.b64encode(value).decode("ascii")
        api = _load_macos_keyring_api()
        sec_item_update = api._sec.SecItemUpdate
        sec_item_update.restype = api.OS_status
        sec_item_update.argtypes = (api.c_void_p, api.c_void_p)
        try:
            query = api.create_query(
                kSecClass=api.k_("kSecClassGenericPassword"),
                kSecAttrService=service,
                kSecAttrAccount=account,
                kSecValueData=encoded_expected,
            )
            attributes = api.create_query(kSecValueData=encoded_value)
            status = sec_item_update(query, attributes)
            if status == api.error.item_not_found:
                return False
            api.Error.raise_for_status(status)
        except api.KeychainDenied as error:
            raise RuntimeError("secret write failed") from error
        except api.Error:
            raise RuntimeError("secret write failed") from None
        if not hmac.compare_digest(self.get(service, account), value):
            raise RuntimeError("secret write verification failed")
        return True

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
