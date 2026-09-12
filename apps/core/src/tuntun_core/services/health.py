from __future__ import annotations

import asyncio
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol

from tuntun_core.workers.privacy_post_response_worker import PrivacyPostResponseHealthSnapshot

HealthStatus = Literal["healthy", "degraded", "unhealthy"]
FamilyImpactStatus = Literal["healthy", "degraded", "unhealthy", "absent"]
HealthFamily = Literal[
    "conversation",
    "policy_identity_memory",
    "home_control",
    "video_storage",
    "media_displays",
    "ai_workspace",
    "security_recovery",
]

_MAX_COMPONENTS = 32
_MAX_REASON_CODES = 64
_MAX_REASON_CODES_PER_COMPONENT = 8
_MAX_EVIDENCE_AGE_SECONDS = 300
_FAMILY_ORDER: tuple[HealthFamily, ...] = (
    "conversation",
    "policy_identity_memory",
    "home_control",
    "video_storage",
    "media_displays",
    "ai_workspace",
    "security_recovery",
)
_COMPONENT_ORDER = (
    "edge_daemon",
    "db_keys_migrations_audit",
    "models_wake_identity",
    "stt_llm_tts_qwen",
    "queues_disk",
    "privacy",
    "backup",
    "scheduler",
    "cost_budget",
    "unknown",
)
_COMPONENT_CONFIGS: dict[str, tuple[HealthFamily, str, str]] = {
    "edge_daemon": ("conversation", "reachy_edge_daemon", "voice_turns_unavailable"),
    "db_keys_migrations_audit": (
        "security_recovery",
        "sqlcipher_audit_chain",
        "local_state_untrusted",
    ),
    "models_wake_identity": (
        "policy_identity_memory",
        "wake_identity_models",
        "personalization_or_wake_unavailable",
    ),
    "stt_llm_tts_qwen": ("conversation", "cloud_reasoning_gate", "cloud_reasoning_degraded"),
    "queues_disk": (
        "security_recovery",
        "queue_and_disk_capacity",
        "operations_backlog_or_storage_unavailable",
    ),
    "privacy": (
        "security_recovery",
        "privacy_post_response_worker",
        "privacy_barrier_unresolved",
    ),
    "backup": (
        "security_recovery",
        "backup_service",
        "restore_point_unavailable",
    ),
    "scheduler": (
        "security_recovery",
        "maintenance_scheduler",
        "maintenance_jobs_unreliable",
    ),
    "cost_budget": (
        "security_recovery",
        "budget_ledger",
        "spend_guard_unavailable",
    ),
    "unknown": ("security_recovery", "unknown", "capability_unknown"),
}
_REQUIRED_COMPONENTS = frozenset(
    (
        "edge_daemon",
        "db_keys_migrations_audit",
        "models_wake_identity",
        "stt_llm_tts_qwen",
        "queues_disk",
        "privacy",
        "backup",
        "scheduler",
        "cost_budget",
    )
)
_PROBE_REASON_CODES = frozenset(
    (
        "qwen_gate_not_current",
        "component_missing",
        "duplicate_component",
        "evidence_future",
        "evidence_stale",
        "invalid_probe_contract",
        "invalid_probe_evidence",
        "invalid_probe_label",
        "privacy_backlog_nonzero",
        "privacy_durable_state_corrupt",
        "privacy_durable_state_unknown",
        "privacy_port_missing",
        "privacy_state_invalid",
        "privacy_state_unknown",
        "privacy_worker_stalled",
        "probe_failed",
        "probe_timeout",
    )
)
_EXTERNAL_VERSIONS = frozenset(("phase1-v1",))
_INTERNAL_VERSIONS = frozenset(("phase1-v1", "unknown"))


class Clock(Protocol):
    def now(self) -> datetime: ...


class ComponentHealthProbe(Protocol):
    async def snapshot(self) -> ComponentHealthSnapshot: ...


class PrivacyHealthPort(Protocol):
    def health_snapshot(self) -> PrivacyPostResponseHealthSnapshot: ...


@dataclass(frozen=True, slots=True)
class ComponentHealthSnapshot:
    family: HealthFamily
    component: str
    dependency: str
    status: HealthStatus
    evidence_at: datetime
    version: str
    failure_consequence: str
    reason_codes: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class FamilyImpact:
    family: HealthFamily
    status: FamilyImpactStatus
    reason_codes: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class HealthView:
    schema_version: Literal["tuntun.health-view.v1"]
    generated_at: datetime
    status: HealthStatus
    family_impacts: tuple[FamilyImpact, ...]
    components: tuple[ComponentHealthSnapshot, ...]
    reason_codes: tuple[str, ...]


class HealthService:
    def __init__(
        self,
        *,
        probes: Iterable[ComponentHealthProbe],
        privacy_worker: PrivacyHealthPort | None,
        clock: Clock,
        probe_timeout_seconds: float = 0.25,
    ) -> None:
        self._probes = tuple(probes)
        if len(self._probes) > _MAX_COMPONENTS - 1:
            raise ValueError("health component count exceeds bound")
        if type(probe_timeout_seconds) is not float and type(probe_timeout_seconds) is not int:
            raise TypeError("health probe timeout must be numeric")
        if probe_timeout_seconds <= 0 or probe_timeout_seconds > 5:
            raise ValueError("health probe timeout out of bounds")
        self._privacy_worker = privacy_worker
        self._clock = clock
        self._probe_timeout_seconds = float(probe_timeout_seconds)
        self._pending_probe_tasks: list[asyncio.Task[ComponentHealthSnapshot] | None] = [
            None for _ in self._probes
        ]

    async def view(self) -> HealthView:
        now = _require_aware_time(self._clock.now(), "health clock")
        components = await self._probe_components(now)
        privacy = self._privacy_snapshot(now)
        if privacy is not None:
            components.append(privacy)
        components = _mark_duplicates(components)
        components.extend(_missing_required_components(components, now))
        components = _sort_components(components)
        reason_codes = _view_reason_codes(components)
        family_impacts = _family_impacts(components)
        return HealthView(
            schema_version="tuntun.health-view.v1",
            generated_at=now,
            status=_aggregate_status(component.status for component in components),
            family_impacts=family_impacts,
            components=tuple(components),
            reason_codes=reason_codes,
        )

    async def _probe_components(self, now: datetime) -> list[ComponentHealthSnapshot]:
        active = await self._active_probe_tasks()
        if not active:
            return []
        done, pending = await asyncio.wait(
            {task for _, _, task in active},
            timeout=self._probe_timeout_seconds,
        )
        components: list[ComponentHealthSnapshot] = []
        for index, probe, task in active:
            if task in pending:
                components.append(
                    _internal_component(
                        _probe_component_hint(probe),
                        now,
                        "unhealthy",
                        ("probe_timeout",),
                    )
                )
                continue
            if task in done and self._pending_probe_tasks[index] is task:
                self._pending_probe_tasks[index] = None
            components.append(self._component_from_completed_probe_task(task, now))
        return components

    async def _active_probe_tasks(
        self,
    ) -> tuple[tuple[int, ComponentHealthProbe, asyncio.Task[ComponentHealthSnapshot]], ...]:
        active: list[tuple[int, ComponentHealthProbe, asyncio.Task[ComponentHealthSnapshot]]] = []
        created: list[tuple[int, asyncio.Task[ComponentHealthSnapshot]]] = []
        try:
            for index, probe in enumerate(self._probes):
                task = self._pending_probe_tasks[index]
                if task is None:
                    coroutine = probe.snapshot()
                    try:
                        task = asyncio.create_task(coroutine, name="health-probe")
                    except BaseException:
                        coroutine.close()
                        raise
                    task.add_done_callback(_observe_probe_task_terminal)
                    self._pending_probe_tasks[index] = task
                    created.append((index, task))
                active.append((index, probe, task))
        except BaseException:
            for index, task in created:
                task.cancel()
                if task.done():
                    _observe_probe_task_terminal(task)
                    if self._pending_probe_tasks[index] is task:
                        self._pending_probe_tasks[index] = None
            raise
        return tuple(active)

    def _component_from_completed_probe_task(
        self,
        task: asyncio.Task[ComponentHealthSnapshot],
        now: datetime,
    ) -> ComponentHealthSnapshot:
        try:
            snapshot = task.result()
        except asyncio.CancelledError:
            return _internal_component(
                "unknown",
                now,
                "unhealthy",
                ("probe_failed",),
            )
        except Exception:
            return _internal_component(
                "unknown",
                now,
                "unhealthy",
                ("probe_failed",),
            )
        return _sanitize_component_snapshot(snapshot, now)

    def _privacy_snapshot(self, now: datetime) -> ComponentHealthSnapshot | None:
        if self._privacy_worker is None:
            return None
        try:
            snapshot = self._privacy_worker.health_snapshot()
        except Exception:
            return _internal_component(
                "privacy",
                now,
                "unhealthy",
                ("privacy_state_unknown",),
            )
        return _component_from_privacy_snapshot(snapshot, now)


def _component_from_privacy_snapshot(
    snapshot: PrivacyPostResponseHealthSnapshot,
    now: datetime,
) -> ComponentHealthSnapshot:
    if (
        type(snapshot) is not PrivacyPostResponseHealthSnapshot
        or type(snapshot.backlog_size) is not int
        or snapshot.backlog_size < 0
        or type(snapshot.durable_state_known) is not bool
        or type(snapshot.durable_corrupt) is not bool
        or type(snapshot.cycle_stalled) is not bool
    ):
        return _internal_component("privacy", now, "unhealthy", ("privacy_state_invalid",))
    reason_codes: list[str] = []
    if not snapshot.durable_state_known:
        reason_codes.append("privacy_durable_state_unknown")
    if snapshot.durable_corrupt:
        reason_codes.append("privacy_durable_state_corrupt")
    if snapshot.cycle_stalled:
        reason_codes.append("privacy_worker_stalled")
    if snapshot.backlog_size != 0:
        reason_codes.append("privacy_backlog_nonzero")
    status: HealthStatus = "healthy"
    if snapshot.durable_corrupt or snapshot.cycle_stalled or not snapshot.durable_state_known:
        status = "unhealthy"
    elif reason_codes:
        status = "degraded"
    return _internal_component("privacy", now, status, tuple(reason_codes))


def _observe_probe_task_terminal(task: asyncio.Future[ComponentHealthSnapshot]) -> None:
    try:
        task.exception()
    except (asyncio.CancelledError, asyncio.InvalidStateError):
        return


def _sanitize_component_snapshot(
    snapshot: ComponentHealthSnapshot,
    now: datetime,
) -> ComponentHealthSnapshot:
    if type(snapshot) is not ComponentHealthSnapshot:
        return _internal_component(
            "unknown",
            now,
            "unhealthy",
            ("invalid_probe_contract",),
        )
    if (
        type(snapshot.component) is not str
        or snapshot.component not in _COMPONENT_CONFIGS
        or snapshot.component == "unknown"
    ):
        return _internal_component(
            "unknown",
            now,
            "unhealthy",
            ("invalid_probe_label",),
        )
    try:
        evidence_at = _require_aware_time(snapshot.evidence_at, "health evidence")
    except TypeError:
        return _internal_component(
            snapshot.component,
            now,
            "unhealthy",
            ("invalid_probe_evidence",),
        )
    if not _snapshot_labels_are_safe(snapshot):
        return _internal_component(
            snapshot.component,
            evidence_at,
            "unhealthy",
            ("invalid_probe_label",),
        )
    if evidence_at > now:
        return _external_component(
            snapshot.component,
            evidence_at,
            "unhealthy",
            snapshot.version,
            ("evidence_future",),
        )
    if (now - evidence_at).total_seconds() > _MAX_EVIDENCE_AGE_SECONDS:
        return _external_component(
            snapshot.component,
            evidence_at,
            "degraded",
            snapshot.version,
            ("evidence_stale",),
        )
    return _external_component(
        snapshot.component,
        evidence_at,
        snapshot.status,
        snapshot.version,
        tuple(dict.fromkeys(snapshot.reason_codes)),
    )


def _external_component(
    component: str,
    evidence_at: datetime,
    status: HealthStatus,
    version: str,
    reason_codes: tuple[str, ...],
) -> ComponentHealthSnapshot:
    family, dependency, consequence = _COMPONENT_CONFIGS[component]
    safe_version = version if type(version) is str and version in _EXTERNAL_VERSIONS else "unknown"
    return ComponentHealthSnapshot(
        family=family,
        component=component,
        dependency=dependency,
        status=status,
        evidence_at=evidence_at,
        version=safe_version,
        failure_consequence=consequence,
        reason_codes=reason_codes,
    )


def _internal_component(
    component: str,
    evidence_at: datetime,
    status: HealthStatus,
    reason_codes: tuple[str, ...],
) -> ComponentHealthSnapshot:
    safe_component = (
        component if type(component) is str and component in _COMPONENT_CONFIGS else "unknown"
    )
    family, dependency, consequence = _COMPONENT_CONFIGS[safe_component]
    safe_reason_codes = _safe_probe_reason_codes(reason_codes)
    if not safe_reason_codes and reason_codes:
        safe_reason_codes = ("invalid_probe_label",)
    return ComponentHealthSnapshot(
        family=family,
        component=safe_component,
        dependency=dependency,
        status=status,
        evidence_at=evidence_at,
        version="phase1-v1" if safe_component != "unknown" else "unknown",
        failure_consequence=consequence,
        reason_codes=safe_reason_codes,
    )


def _snapshot_labels_are_safe(snapshot: ComponentHealthSnapshot) -> bool:
    if type(snapshot.status) is not str or snapshot.status not in {
        "healthy",
        "degraded",
        "unhealthy",
    }:
        return False
    if type(snapshot.version) is not str or snapshot.version not in _EXTERNAL_VERSIONS:
        return False
    if type(snapshot.reason_codes) is not tuple:
        return False
    if len(snapshot.reason_codes) > _MAX_REASON_CODES_PER_COMPONENT:
        return False
    return len(_safe_probe_reason_codes(snapshot.reason_codes)) == len(snapshot.reason_codes)


def _safe_probe_reason_codes(reason_codes: object) -> tuple[str, ...]:
    if type(reason_codes) is not tuple:
        return ()
    return tuple(code for code in reason_codes if type(code) is str and code in _PROBE_REASON_CODES)


def _mark_duplicates(
    components: list[ComponentHealthSnapshot],
) -> list[ComponentHealthSnapshot]:
    counts = Counter(component.component for component in components)
    components_with_invalid = {
        component.component
        for component in components
        if component.reason_codes == ("invalid_probe_label",)
    }
    result: list[ComponentHealthSnapshot] = []
    for component in components:
        if (
            counts[component.component] > 1
            and component.component != "unknown"
            and component.component not in components_with_invalid
        ):
            result.append(
                _external_component(
                    component.component,
                    component.evidence_at,
                    "unhealthy",
                    component.version,
                    ("duplicate_component",),
                )
            )
        else:
            result.append(component)
    return result


def _missing_required_components(
    components: list[ComponentHealthSnapshot],
    now: datetime,
) -> tuple[ComponentHealthSnapshot, ...]:
    present = {component.component for component in components}
    missing: list[ComponentHealthSnapshot] = []
    for component in _COMPONENT_ORDER:
        if component not in _REQUIRED_COMPONENTS or component in present:
            continue
        if component == "privacy":
            missing.append(
                _internal_component("privacy", now, "unhealthy", ("privacy_port_missing",))
            )
        else:
            missing.append(_internal_component(component, now, "degraded", ("component_missing",)))
    return tuple(missing)


def _sort_components(
    components: list[ComponentHealthSnapshot],
) -> list[ComponentHealthSnapshot]:
    order = {component: index for index, component in enumerate(_COMPONENT_ORDER)}
    return sorted(
        components,
        key=lambda component: (
            order.get(component.component, len(order)),
            component.dependency,
            component.reason_codes,
        ),
    )


def _family_impacts(
    components: list[ComponentHealthSnapshot],
) -> tuple[FamilyImpact, ...]:
    result: list[FamilyImpact] = []
    for family in _FAMILY_ORDER:
        family_components = [component for component in components if component.family == family]
        if not family_components:
            result.append(FamilyImpact(family=family, status="absent", reason_codes=()))
            continue
        reasons = tuple(
            sorted(
                {
                    reason
                    for component in family_components
                    for reason in component.reason_codes
                    if reason in _PROBE_REASON_CODES
                }
            )
        )
        result.append(
            FamilyImpact(
                family=family,
                status=_aggregate_family_status(
                    component.status for component in family_components
                ),
                reason_codes=reasons,
            )
        )
    return tuple(result)


def _view_reason_codes(
    components: Iterable[ComponentHealthSnapshot],
) -> tuple[str, ...]:
    reasons = {
        f"{component.component}:{reason}"
        for component in components
        for reason in component.reason_codes
        if component.component in _COMPONENT_CONFIGS and reason in _PROBE_REASON_CODES
    }
    return tuple(sorted(reasons))[:_MAX_REASON_CODES]


def _probe_component_hint(probe: object) -> str:
    value = getattr(probe, "component", "unknown")
    if type(value) is str and value in _COMPONENT_CONFIGS:
        return value
    return "unknown"


def _aggregate_status(statuses: Iterable[HealthStatus]) -> HealthStatus:
    ordered = tuple(statuses)
    if any(status == "unhealthy" for status in ordered):
        return "unhealthy"
    if any(status == "degraded" for status in ordered):
        return "degraded"
    return "healthy"


def _aggregate_family_status(statuses: Iterable[HealthStatus]) -> HealthStatus:
    return _aggregate_status(statuses)


def _require_aware_time(value: datetime, label: str) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise TypeError(f"{label} must be timezone-aware")
    return value


def _is_safe_label(value: object) -> bool:
    return type(value) is str and (
        value in _COMPONENT_CONFIGS
        or value in _PROBE_REASON_CODES
        or value in _EXTERNAL_VERSIONS
        or value in _INTERNAL_VERSIONS
        or value in _FAMILY_ORDER
        or any(value in config for config in _COMPONENT_CONFIGS.values())
    )
