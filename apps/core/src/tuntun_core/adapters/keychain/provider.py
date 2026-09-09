from __future__ import annotations

from tuntun_core.services.secrets import (
    MAX_SECRET_BYTES,
    REQUIRED_SECRET_LENGTHS,
    REQUIRED_SECRETS,
    SECRET_IDS,
    SecretId,
    SecretProvider,
    validate_secret_identifier,
    validate_secret_value,
)


class InMemorySecretProvider:
    def __init__(self) -> None:
        self._values: dict[SecretId, bytes] = {}

    def get(self, service: str, account: str) -> bytes:
        key = validate_secret_identifier(service, account)
        try:
            return self._values[key]
        except KeyError:
            raise RuntimeError("missing secret") from None

    def set(self, service: str, account: str, value: bytes) -> None:
        key = validate_secret_identifier(service, account)
        self._values[key] = validate_secret_value(value)

    def create_if_absent(self, service: str, account: str, value: bytes) -> bool:
        key = validate_secret_identifier(service, account)
        if key in self._values:
            return False
        self._values[key] = validate_secret_value(value)
        return True

    def replace_if_current(
        self,
        service: str,
        account: str,
        expected: bytes,
        value: bytes,
    ) -> bool:
        key = validate_secret_identifier(service, account)
        if self._values.get(key) != validate_secret_value(expected):
            return False
        self._values[key] = validate_secret_value(value)
        return True

    def delete(self, service: str, account: str) -> None:
        key = validate_secret_identifier(service, account)
        self._values.pop(key, None)

    def exists(self, service: str, account: str) -> bool:
        key = validate_secret_identifier(service, account)
        return key in self._values

    def __repr__(self) -> str:
        return f"InMemorySecretProvider(entries={len(self._values)})"


def validate_production_secrets(provider: SecretProvider) -> None:
    for (service, account), required_length in REQUIRED_SECRET_LENGTHS.items():
        try:
            value = validate_secret_value(provider.get(service, account))
        except Exception:
            raise RuntimeError("missing or invalid required secret") from None
        if len(value) != required_length:
            raise RuntimeError("invalid required secret length")


__all__ = [
    "MAX_SECRET_BYTES",
    "REQUIRED_SECRET_LENGTHS",
    "REQUIRED_SECRETS",
    "SECRET_IDS",
    "InMemorySecretProvider",
    "SecretId",
    "SecretProvider",
    "validate_production_secrets",
    "validate_secret_identifier",
    "validate_secret_value",
]
