from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

from tuntun_core.services.resilience.backpressure import PriorityLane
from tuntun_core.services.resilience.circuit_breaker import CircuitBreaker, MonotonicClock
from tuntun_core.services.resilience.faults import FaultPolicy
from tuntun_core.services.resilience.recovery import RestartRecovery

ProviderName = Literal["openai", "qwen"]
ProviderPurpose = Literal["cloud_stt", "cloud_reasoning", "cloud_tts", "web_search"]
ResilienceLaneName = Literal["reachy", "timer", "privacy", "restart"]

_PROVIDERS = frozenset({"openai", "qwen"})
_PURPOSES = frozenset({"cloud_stt", "cloud_reasoning", "cloud_tts", "web_search"})
_LANES = frozenset({"reachy", "timer", "privacy", "restart"})
_REQUIRED_PROVIDER_CIRCUITS = frozenset(
    {
        ("openai", "cloud_stt"),
        ("openai", "cloud_reasoning"),
        ("openai", "cloud_tts"),
        ("openai", "web_search"),
        ("qwen", "cloud_reasoning"),
    }
)


@dataclass(frozen=True, slots=True)
class ProviderCircuitKey:
    provider: ProviderName
    purpose: ProviderPurpose

    def __post_init__(self) -> None:
        if self.provider not in _PROVIDERS:
            raise ValueError("provider circuit provider unsupported")
        if self.purpose not in _PURPOSES:
            raise ValueError("provider circuit purpose unsupported")
        if self.provider == "qwen" and self.purpose != "cloud_reasoning":
            raise ValueError("qwen circuit supports reasoning only")


@dataclass(frozen=True, slots=True)
class ProductionResilienceRuntime:
    provider_circuit_breakers: Mapping[ProviderCircuitKey, CircuitBreaker]
    safety_lanes: Mapping[ResilienceLaneName, PriorityLane[str]]
    fault_policy: FaultPolicy
    restart_recovery: RestartRecovery | None = None
    c21_data_lifecycle_complete: bool = False

    def __post_init__(self) -> None:
        if type(self.fault_policy) is not FaultPolicy:
            raise TypeError("production resilience fault policy required")
        if type(self.c21_data_lifecycle_complete) is not bool:
            raise TypeError("C21 lifecycle completion marker must be boolean")
        if self.c21_data_lifecycle_complete:
            raise RuntimeError("C21 data-lifecycle completion must be wired by C21")
        for key, breaker in self.provider_circuit_breakers.items():
            if type(key) is not ProviderCircuitKey:
                raise TypeError("provider circuit key must be exact")
            if type(breaker) is not CircuitBreaker:
                raise TypeError("provider circuit breaker must be exact")
        if {
            (key.provider, key.purpose) for key in self.provider_circuit_breakers
        } != _REQUIRED_PROVIDER_CIRCUITS:
            raise ValueError("production provider circuit breakers incomplete")
        if set(self.safety_lanes) != _LANES:
            raise ValueError("production resilience lanes incomplete")
        for lane_name, lane in self.safety_lanes.items():
            if lane_name not in _LANES:
                raise ValueError("production resilience lane unsupported")
            if type(lane) is not PriorityLane:
                raise TypeError("production resilience lane must be exact")
        if self.restart_recovery is not None and type(self.restart_recovery) is not RestartRecovery:
            raise TypeError("restart recovery must be exact")


def build_production_resilience_runtime(
    *,
    clock: MonotonicClock,
    transient_provider_errors: tuple[type[Exception], ...],
) -> ProductionResilienceRuntime:
    provider_circuit_breakers: Mapping[ProviderCircuitKey, CircuitBreaker] = MappingProxyType(
        {
            ProviderCircuitKey(provider="openai", purpose="cloud_stt"): _provider_breaker(
                clock,
                transient_provider_errors,
            ),
            ProviderCircuitKey(provider="openai", purpose="cloud_reasoning"): _provider_breaker(
                clock,
                transient_provider_errors,
            ),
            ProviderCircuitKey(provider="openai", purpose="cloud_tts"): _provider_breaker(
                clock,
                transient_provider_errors,
            ),
            ProviderCircuitKey(provider="openai", purpose="web_search"): _provider_breaker(
                clock,
                transient_provider_errors,
            ),
            ProviderCircuitKey(provider="qwen", purpose="cloud_reasoning"): _provider_breaker(
                clock,
                transient_provider_errors,
            ),
        }
    )
    safety_lanes: Mapping[ResilienceLaneName, PriorityLane[str]] = MappingProxyType(
        {
            "reachy": PriorityLane(safety_capacity=64, work_capacity=256),
            "timer": PriorityLane(safety_capacity=64, work_capacity=256),
            "privacy": PriorityLane(safety_capacity=64, work_capacity=256),
            "restart": PriorityLane(safety_capacity=16, work_capacity=64),
        }
    )
    return ProductionResilienceRuntime(
        provider_circuit_breakers=provider_circuit_breakers,
        safety_lanes=safety_lanes,
        fault_policy=FaultPolicy(),
        restart_recovery=None,
        c21_data_lifecycle_complete=False,
    )


def _provider_breaker(
    clock: MonotonicClock,
    transient_provider_errors: tuple[type[Exception], ...],
) -> CircuitBreaker:
    return CircuitBreaker(
        clock=clock,
        transient_errors=transient_provider_errors,
        failure_threshold=2,
        recovery_timeout_seconds=30.0,
    )
