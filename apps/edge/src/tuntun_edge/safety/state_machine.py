from __future__ import annotations

from typing import Final

_PRIORITY: Final[dict[str, int]] = {
    "idle": 0,
    "gesture": 1,
    "speech": 2,
    "thinking": 3,
    "mute": 4,
    "error_safe": 5,
    "offline_essential": 6,
    "stop": 7,
    "privacy": 8,
}


def preempts(candidate: str, current: str) -> bool:
    if type(candidate) is not str or type(current) is not str:
        raise TypeError("safety state names must be exact strings")
    return _priority(candidate) > _priority(current)


def _priority(state: str) -> int:
    try:
        return _PRIORITY[state]
    except KeyError:
        raise ValueError("unknown safety state") from None


__all__ = ["preempts"]
