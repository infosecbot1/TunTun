"""Fail-closed runtime resilience primitives."""

from tuntun_core.services.resilience.backpressure import (
    PriorityLane,
    PriorityLaneSnapshot,
    QueueClosedError,
    WorkQueueFullError,
)
from tuntun_core.services.resilience.circuit_breaker import (
    CircuitBreaker,
    CircuitBreakerPermit,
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
from tuntun_core.services.resilience.runtime import (
    ProductionResilienceRuntime,
    ProviderCircuitKey,
    ProviderName,
    ProviderPurpose,
    ResilienceLaneName,
    build_production_resilience_runtime,
)

__all__ = [
    "AuditIntegrityFailure",
    "CircuitBreaker",
    "CircuitBreakerPermit",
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
    "ProductionResilienceRuntime",
    "ProviderCircuitKey",
    "ProviderName",
    "ProviderPurpose",
    "QueueClosedError",
    "QueueSaturatedFailure",
    "ResilienceLaneName",
    "RestartRecovery",
    "RestartRecoveryError",
    "RestartRecoveryReport",
    "StorageUnavailableFailure",
    "TransientProviderFailure",
    "WorkQueueFullError",
    "build_production_resilience_runtime",
]
