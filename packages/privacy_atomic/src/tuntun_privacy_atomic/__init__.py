from __future__ import annotations

from ._native import NativeAuthorityWord, PrivacyNativeClosePostCasError

CLOSED_BIT = 1
EXHAUSTED_BIT = 2
GENERATION_MAX = (1 << 62) - 1


def decode_word(raw: int) -> tuple[bool, bool, int]:
    if not isinstance(raw, int) or raw < 0 or raw > (1 << 64) - 1:
        raise ValueError("invalid privacy atomic word")
    return bool(raw & CLOSED_BIT), bool(raw & EXHAUSTED_BIT), raw >> 2


__all__ = [
    "GENERATION_MAX",
    "NativeAuthorityWord",
    "PrivacyNativeClosePostCasError",
    "decode_word",
]
