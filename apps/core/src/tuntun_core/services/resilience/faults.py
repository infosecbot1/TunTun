from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal


class StorageUnavailableFailure(RuntimeError):
    pass


class KeyUnavailableFailure(RuntimeError):
    pass


class AuditIntegrityFailure(RuntimeError):
    pass


class ClockRegressionFailure(RuntimeError):
    pass


class TransientProviderFailure(RuntimeError):
    pass


class QueueSaturatedFailure(RuntimeError):
    pass


class FaultCategory(StrEnum):
    STORAGE_UNAVAILABLE = "storage_unavailable"
    KEY_UNAVAILABLE = "key_unavailable"
    AUDIT_INTEGRITY = "audit_integrity"
    CLOCK_REGRESSION = "clock_regression"
    TRANSIENT_PROVIDER = "transient_provider"
    QUEUE_SATURATED = "queue_saturated"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class FaultDecision:
    category: FaultCategory
    runtime_state: Literal["error_safe", "offline_essential"]
    offline_essentials_allowed: bool
    cloud_allowed: bool
    memory_mutation_allowed: bool
    auth_mutation_allowed: bool
    plaintext_fallback_allowed: bool = False


class FaultPolicy:
    """Map runtime failures to content-free, fail-closed capability decisions."""

    def decide(self, error: Exception) -> FaultDecision:
        if not isinstance(error, Exception):
            raise TypeError("fault policy requires an exception")
        category = _category(error)
        if category in {
            FaultCategory.STORAGE_UNAVAILABLE,
            FaultCategory.KEY_UNAVAILABLE,
            FaultCategory.AUDIT_INTEGRITY,
            FaultCategory.CLOCK_REGRESSION,
            FaultCategory.UNKNOWN,
        }:
            return FaultDecision(
                category=category,
                runtime_state="error_safe",
                offline_essentials_allowed=True,
                cloud_allowed=False,
                memory_mutation_allowed=False,
                auth_mutation_allowed=False,
            )
        return FaultDecision(
            category=category,
            runtime_state="offline_essential",
            offline_essentials_allowed=True,
            cloud_allowed=False,
            memory_mutation_allowed=False,
            auth_mutation_allowed=False,
        )


def _category(error: Exception) -> FaultCategory:
    if isinstance(error, StorageUnavailableFailure):
        return FaultCategory.STORAGE_UNAVAILABLE
    if isinstance(error, KeyUnavailableFailure):
        return FaultCategory.KEY_UNAVAILABLE
    if isinstance(error, AuditIntegrityFailure):
        return FaultCategory.AUDIT_INTEGRITY
    if isinstance(error, ClockRegressionFailure):
        return FaultCategory.CLOCK_REGRESSION
    if isinstance(error, TransientProviderFailure):
        return FaultCategory.TRANSIENT_PROVIDER
    if isinstance(error, QueueSaturatedFailure):
        return FaultCategory.QUEUE_SATURATED
    return FaultCategory.UNKNOWN
