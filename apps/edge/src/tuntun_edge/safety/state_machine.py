from __future__ import annotations

from typing import Final

_PRIORITY: Final[dict[str, int]] = {
    "gesture": 0,
    "speech": 1,
    "error_safe": 2,
    "mute": 3,
    "stop": 4,
    "privacy": 5,
}


def preempts(candidate: str, current: str) -> bool:
    if (
        type(candidate) is not str
        or type(current) is not str
        or candidate not in _PRIORITY
        or current not in _PRIORITY
    ):
        raise ValueError("safety_state_invalid")
    return _PRIORITY[candidate] > _PRIORITY[current]


__all__ = ["preempts"]
