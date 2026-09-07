"""Fail-closed runtime resilience primitives."""

from tuntun_core.services.resilience.backpressure import (
    PriorityLane,
    PriorityLaneSnapshot,
    QueueClosedError,
    WorkQueueFullError,
)
from tuntun_core.services.resilience.circuit_breaker import (
    CircuitBreaker,
    CircuitBreakerSnapshot,
    CircuitClockError,
    CircuitOpenError,
    CircuitState,
)
from tuntun_core.services.resilience.faults import (
    AuditIntegrityFailure,
    ClockRegressionFailure,
    FaultCategory,
    FaultDecision,
    FaultPolicy,
    KeyUnavailableFailure,
    QueueSaturatedFailure,
    StorageUnavailableFailure,
    TransientProviderFailure,
)
from tuntun_core.services.resilience.recovery import (
    RestartRecovery,
    RestartRecoveryError,
    RestartRecoveryReport,
)

__all__ = [
    "AuditIntegrityFailure",
    "CircuitBreaker",
    "CircuitBreakerSnapshot",
    "CircuitClockError",
    "CircuitOpenError",
    "CircuitState",
    "ClockRegressionFailure",
    "FaultCategory",
    "FaultDecision",
    "FaultPolicy",
    "KeyUnavailableFailure",
    "PriorityLane",
    "PriorityLaneSnapshot",
    "QueueClosedError",
    "QueueSaturatedFailure",
    "RestartRecovery",
    "RestartRecoveryError",
    "RestartRecoveryReport",
    "StorageUnavailableFailure",
    "TransientProviderFailure",
    "WorkQueueFullError",
]
