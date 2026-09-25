from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

_SEAL = object()
_ATTRIBUTE = "_tuntun_restore_projection_failure"


class RestoreReconciliationState:
    def __init__(self, operation_id: UUID) -> None:
        self.operation_id = operation_id
        self.publication_completed = False
        self.terminal_quarantined = False
        self.error: BaseException | None = None
        self.keepalive: object | None = None


_RESTORE_STATES: list[RestoreReconciliationState] = []


def register_restore_state(state: RestoreReconciliationState) -> None:
    _RESTORE_STATES.append(state)


def retire_restore_state(state: RestoreReconciliationState) -> None:
    if state.terminal_quarantined:
        raise RuntimeError("restore_quarantine_is_permanent")
    _RESTORE_STATES.remove(state)
    state.keepalive = None


@dataclass(frozen=True, slots=True)
class _ProjectionFailure:
    seal: object
    operation_id: UUID
    publication_completed: bool
    terminal_quarantined: bool


def mark_restore_failure(state: RestoreReconciliationState, error: BaseException) -> None:
    # The original reference precedes optional allocation and attribute attachment.
    state.error = error
    marker = _ProjectionFailure(
        _SEAL,
        state.operation_id,
        state.publication_completed,
        state.terminal_quarantined,
    )
    BaseException.__setattr__(error, _ATTRIBUTE, marker)


def restore_requires_reconciliation(error: BaseException) -> bool:
    # No tuple/snapshot/callback allocation precedes the fail-closed fallback.
    for state in _RESTORE_STATES:
        if state.error is error and (state.publication_completed or state.terminal_quarantined):
            return True
    try:
        marker = BaseException.__getattribute__(error, _ATTRIBUTE)
    except AttributeError:
        return False
    return (
        type(marker) is _ProjectionFailure
        and marker.seal is _SEAL
        and (marker.publication_completed or marker.terminal_quarantined)
    )
