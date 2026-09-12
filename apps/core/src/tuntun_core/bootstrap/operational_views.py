from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, cast

from tuntun_contracts.ports import ClockPort
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.operational_views import (
    SqlAuditRetentionReader,
    SqlProviderUsageLedger,
)
from tuntun_core.bootstrap.action_memory import require_backup_external_action_provider_ready
from tuntun_core.services.actions.provider_registry import ActionProviderRegistry
from tuntun_core.services.audit.retention_view import AuditRetentionViewService
from tuntun_core.services.audit.verifier import AuditVerifier
from tuntun_core.services.budget.catalog import PriceCatalog
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.health import (
    ComponentHealthProbe,
    ComponentHealthSnapshot,
    HealthFamily,
    HealthService,
    HealthStatus,
    PrivacyHealthPort,
)
from tuntun_core.services.runtime_status import RuntimeSignalPort, RuntimeStatusService
from tuntun_core.services.usage import ProviderUsageLedger, UsageService


class ReadinessDependency(Protocol):
    def require_ready(self) -> None: ...


_ComponentMetadata = tuple[HealthFamily, str, str]

_COMPONENT_METADATA: dict[str, _ComponentMetadata] = {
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
    "backup": ("security_recovery", "backup_service", "restore_point_unavailable"),
    "scheduler": ("security_recovery", "maintenance_scheduler", "maintenance_jobs_unreliable"),
    "cost_budget": ("security_recovery", "budget_ledger", "spend_guard_unavailable"),
}
_UNKNOWN_RUNTIME_ACTIVITY = object()
# Conservative detailed-view thresholds. Any durable SQL backlog is degraded, a large backlog is
# unhealthy, <1 GiB or <5% free disk is degraded, and <256 MiB or <1% free disk is unhealthy.
_QUEUE_BACKLOG_DEGRADED_THRESHOLD = 0
_QUEUE_BACKLOG_UNHEALTHY_THRESHOLD = 128
_QUEUE_BACKLOG_QUERY_BOUND = 10_000
_DISK_DEGRADED_FREE_BYTES = 1_024 * 1_024 * 1_024
_DISK_UNHEALTHY_FREE_BYTES = 256 * 1_024 * 1_024
_DISK_DEGRADED_FREE_RATIO_MICROS = 50_000
_DISK_UNHEALTHY_FREE_RATIO_MICROS = 10_000
_QUEUE_COUNT_QUERIES = (
    ("privacy_post_response_jobs", "state != 'completed'"),
    ("privacy_post_response_component_jobs", "state != 'completed'"),
    ("subject_revocation_outbox", "state != 'completed'"),
    ("subject_revocation_effects", "state != 'completed'"),
    ("lan_origin_cleanup_jobs", "state != 'completed'"),
)


@dataclass(frozen=True, slots=True)
class DiskCapacitySnapshot:
    total_bytes: int
    free_bytes: int

    def __post_init__(self) -> None:
        if type(self.total_bytes) is not int or type(self.free_bytes) is not int:
            raise TypeError("disk capacity values must be exact integers")
        if self.total_bytes <= 0 or self.free_bytes < 0 or self.free_bytes > self.total_bytes:
            raise ValueError("disk capacity values out of bounds")


class DiskCapacityReader(Protocol):
    def usage_for(self, path: Path) -> DiskCapacitySnapshot: ...


class QueueBacklogReader(Protocol):
    async def pending_count(self) -> int: ...


@dataclass(frozen=True, slots=True)
class LocalDiskCapacityReader:
    def usage_for(self, path: Path) -> DiskCapacitySnapshot:
        if not isinstance(path, Path) or not path.is_absolute():
            raise ValueError("disk capacity path must be the configured absolute state root")
        usage = shutil.disk_usage(path)
        return DiskCapacitySnapshot(
            total_bytes=int(usage.total),
            free_bytes=int(usage.free),
        )


@dataclass(frozen=True, slots=True)
class SqlQueueBacklogReader:
    uow_factory: AsyncUnitOfWorkFactory

    def __post_init__(self) -> None:
        if type(self.uow_factory) is not AsyncUnitOfWorkFactory:
            raise TypeError("queue backlog reader requires SQLCipher unit of work")

    async def pending_count(self) -> int:
        async with self.uow_factory() as uow:
            total = await uow.run_sync(_pending_queue_count)
            await uow.rollback()
        return total


@dataclass(frozen=True, slots=True)
class UsageLabelRegistry:
    providers: tuple[str, ...]
    models: tuple[str, ...]
    price_versions: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class OperationalViews:
    usage: UsageService
    audit_retention: AuditRetentionViewService
    health: HealthService
    runtime_status: RuntimeStatusService


@dataclass(frozen=True, slots=True)
class ReadinessComponentProbe:
    component: str
    dependencies: tuple[ReadinessDependency, ...]
    clock: ClockPort

    async def snapshot(self) -> ComponentHealthSnapshot:
        for dependency in self.dependencies:
            try:
                dependency.require_ready()
            except Exception:
                return _component_snapshot(
                    self.component,
                    self.clock,
                    "degraded",
                    ("probe_failed",),
                )
        return _component_snapshot(self.component, self.clock, "healthy", ())


@dataclass(frozen=True, slots=True)
class BackupComponentProbe:
    registry: ActionProviderRegistry
    clock: ClockPort
    restore_point_readiness: tuple[ReadinessDependency, ...] = ()

    @property
    def component(self) -> str:
        return "backup"

    async def snapshot(self) -> ComponentHealthSnapshot:
        try:
            require_backup_external_action_provider_ready(self.registry)
        except Exception:
            return _component_snapshot("backup", self.clock, "degraded", ("probe_failed",))
        if not self.restore_point_readiness:
            return _component_snapshot("backup", self.clock, "degraded", ("probe_failed",))
        if not _dependencies_ready(self.restore_point_readiness):
            return _component_snapshot("backup", self.clock, "degraded", ("probe_failed",))
        return _component_snapshot("backup", self.clock, "healthy", ())


@dataclass(frozen=True, slots=True)
class ProviderCatalogComponentProbe:
    price_catalog: PriceCatalog
    clock: ClockPort
    runtime_readiness: tuple[ReadinessDependency, ...] = ()

    @property
    def component(self) -> str:
        return "stt_llm_tts_qwen"

    async def snapshot(self) -> ComponentHealthSnapshot:
        required = {
            ("openai", "gpt-transcribe", "stt"),
            ("openai", "gpt-5.6-sol", "llm"),
            ("openai", "tts-1", "tts"),
            ("qwen", "qwen3.7-plus", "llm"),
        }
        present = {
            (record.provider, record.model, record.category) for record in self.price_catalog.prices
        }
        if not required <= present:
            return _component_snapshot(
                "stt_llm_tts_qwen",
                self.clock,
                "degraded",
                ("qwen_gate_not_current",),
            )
        if not self.runtime_readiness or not _dependencies_ready(self.runtime_readiness):
            return _component_snapshot(
                "stt_llm_tts_qwen",
                self.clock,
                "degraded",
                ("qwen_gate_not_current",),
            )
        return _component_snapshot("stt_llm_tts_qwen", self.clock, "healthy", ())


@dataclass(frozen=True, slots=True)
class WakeIdentityComponentProbe:
    identity_readiness: ReadinessDependency | None
    wake_readiness: tuple[ReadinessDependency, ...]
    clock: ClockPort

    @property
    def component(self) -> str:
        return "models_wake_identity"

    async def snapshot(self) -> ComponentHealthSnapshot:
        if self.identity_readiness is None:
            return _component_snapshot(
                "models_wake_identity",
                self.clock,
                "degraded",
                ("probe_failed",),
            )
        if not _dependency_ready(self.identity_readiness):
            return _component_snapshot(
                "models_wake_identity",
                self.clock,
                "degraded",
                ("probe_failed",),
            )
        if not self.wake_readiness or not _dependencies_ready(self.wake_readiness):
            return _component_snapshot(
                "models_wake_identity",
                self.clock,
                "degraded",
                ("probe_failed",),
            )
        return _component_snapshot("models_wake_identity", self.clock, "healthy", ())


@dataclass(frozen=True, slots=True)
class SqlAuditComponentProbe:
    uow_factory: AsyncUnitOfWorkFactory
    verifier: AuditVerifier
    clock: ClockPort

    @property
    def component(self) -> str:
        return "db_keys_migrations_audit"

    async def snapshot(self) -> ComponentHealthSnapshot:
        async with self.uow_factory() as uow:
            valid = await uow.run_sync(lambda tx: self.verifier.verify(cast(Any, tx)).valid)
            await uow.rollback()
        if valid:
            return _component_snapshot("db_keys_migrations_audit", self.clock, "healthy", ())
        return _component_snapshot(
            "db_keys_migrations_audit",
            self.clock,
            "unhealthy",
            ("probe_failed",),
        )


@dataclass(frozen=True, slots=True)
class QueuesDiskComponentProbe:
    queues: QueueBacklogReader
    disk: DiskCapacityReader
    state_root: Path
    clock: ClockPort

    def __post_init__(self) -> None:
        if not isinstance(self.state_root, Path) or not self.state_root.is_absolute():
            raise ValueError("queues_disk probe requires configured absolute state root")

    @property
    def component(self) -> str:
        return "queues_disk"

    async def snapshot(self) -> ComponentHealthSnapshot:
        try:
            backlog = await self.queues.pending_count()
            disk = self.disk.usage_for(self.state_root)
        except Exception:
            return _component_snapshot(
                "queues_disk",
                self.clock,
                "unhealthy",
                ("probe_failed",),
            )
        if type(backlog) is not int or backlog < 0:
            return _component_snapshot(
                "queues_disk",
                self.clock,
                "unhealthy",
                ("probe_failed",),
            )
        if backlog > _QUEUE_BACKLOG_UNHEALTHY_THRESHOLD or _disk_unhealthy(disk):
            return _component_snapshot(
                "queues_disk",
                self.clock,
                "unhealthy",
                ("probe_failed",),
            )
        if backlog > _QUEUE_BACKLOG_DEGRADED_THRESHOLD or _disk_degraded(disk):
            return _component_snapshot(
                "queues_disk",
                self.clock,
                "degraded",
                ("probe_failed",),
            )
        return _component_snapshot("queues_disk", self.clock, "healthy", ())


@dataclass(frozen=True, slots=True)
class ProductionRuntimeSignal:
    edge_dependencies: tuple[ReadinessDependency, ...] = ()
    privacy_state: str = "authority_unknown"

    @property
    def edge_listening(self) -> object:
        return _UNKNOWN_RUNTIME_ACTIVITY

    @property
    def identity_camera_active(self) -> object:
        return _UNKNOWN_RUNTIME_ACTIVITY

    @property
    def provider_egress_active(self) -> object:
        return _UNKNOWN_RUNTIME_ACTIVITY


def usage_label_registry_from_price_catalog(price_catalog: PriceCatalog) -> UsageLabelRegistry:
    if type(price_catalog) is not PriceCatalog:
        raise TypeError("usage label registry requires trusted price catalog")
    return UsageLabelRegistry(
        providers=tuple(sorted({record.provider for record in price_catalog.prices})),
        models=tuple(sorted({record.model for record in price_catalog.prices})),
        price_versions=tuple(sorted({record.pricing_version for record in price_catalog.prices})),
    )


def build_usage_view_service(
    *,
    ledger: ProviderUsageLedger,
    clock: ClockPort,
    price_catalog: PriceCatalog,
    soft_cap_micros_sgd: int,
    hard_cap_micros_sgd: int,
) -> UsageService:
    labels = usage_label_registry_from_price_catalog(price_catalog)
    return UsageService(
        ledger=ledger,
        clock=clock,
        allowed_providers=labels.providers,
        allowed_models=labels.models,
        allowed_price_versions=labels.price_versions,
        soft_cap_micros_sgd=soft_cap_micros_sgd,
        hard_cap_micros_sgd=hard_cap_micros_sgd,
    )


def build_production_operational_views(
    *,
    sqlcipher_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    budget_evidence: BudgetEvidenceService,
    price_catalog: PriceCatalog,
    soft_cap_micros_sgd: int,
    hard_cap_micros_sgd: int,
    audit_chain_keys: dict[str, bytes],
    identity_lifecycle: ReadinessDependency | None,
    budget_lifecycle: ReadinessDependency,
    timer_lifecycle: ReadinessDependency | None,
    action_provider_registry: ActionProviderRegistry | None,
    state_root: Path,
    reachy_readiness_dependencies: tuple[ReadinessDependency, ...] = (),
    privacy_worker: PrivacyHealthPort | None = None,
    disk_capacity_reader: DiskCapacityReader | None = None,
) -> OperationalViews:
    verifier = AuditVerifier(audit_chain_keys)
    usage_ledger = SqlProviderUsageLedger(
        sqlcipher_uow_factory,
        usage_evidence=budget_evidence,
        price_catalog=price_catalog,
        clock=clock,
    )
    usage = build_usage_view_service(
        ledger=usage_ledger,
        clock=clock,
        price_catalog=price_catalog,
        soft_cap_micros_sgd=soft_cap_micros_sgd,
        hard_cap_micros_sgd=hard_cap_micros_sgd,
    )
    audit_retention = AuditRetentionViewService(
        reader=SqlAuditRetentionReader(
            sqlcipher_uow_factory,
            verifier=verifier,
            clock=clock,
        ),
        clock=clock,
    )
    probes: list[ComponentHealthProbe] = [
        SqlAuditComponentProbe(sqlcipher_uow_factory, verifier, clock),
        QueuesDiskComponentProbe(
            queues=SqlQueueBacklogReader(sqlcipher_uow_factory),
            disk=LocalDiskCapacityReader()
            if disk_capacity_reader is None
            else disk_capacity_reader,
            state_root=state_root,
            clock=clock,
        ),
        ProviderCatalogComponentProbe(price_catalog, clock),
        WakeIdentityComponentProbe(identity_lifecycle, (), clock),
        ReadinessComponentProbe("cost_budget", (budget_lifecycle,), clock),
    ]
    if timer_lifecycle is not None:
        probes.append(ReadinessComponentProbe("scheduler", (timer_lifecycle,), clock))
    if action_provider_registry is not None:
        probes.append(BackupComponentProbe(action_provider_registry, clock))
    if reachy_readiness_dependencies:
        probes.append(
            ReadinessComponentProbe(
                "edge_daemon",
                reachy_readiness_dependencies,
                clock,
            )
        )
    health = HealthService(
        probes=tuple(probes),
        privacy_worker=privacy_worker,
        clock=clock,
        probe_timeout_seconds=1.0,
    )
    runtime_signal = ProductionRuntimeSignal(edge_dependencies=reachy_readiness_dependencies)
    runtime_status = RuntimeStatusService(
        health=health,
        runtime_signal=cast(RuntimeSignalPort, runtime_signal),
        clock=clock,
    )
    return OperationalViews(
        usage=usage,
        audit_retention=audit_retention,
        health=health,
        runtime_status=runtime_status,
    )


def _component_snapshot(
    component: str,
    clock: ClockPort,
    status: HealthStatus,
    reason_codes: tuple[str, ...],
) -> ComponentHealthSnapshot:
    family, dependency, failure_consequence = _COMPONENT_METADATA[component]
    return ComponentHealthSnapshot(
        family=family,
        component=component,
        dependency=dependency,
        status=status,
        evidence_at=clock.now(),
        version="phase1-v1",
        failure_consequence=failure_consequence,
        reason_codes=reason_codes,
    )


def _dependency_ready(dependency: ReadinessDependency) -> bool:
    try:
        dependency.require_ready()
    except Exception:
        return False
    return True


def _dependencies_ready(dependencies: tuple[ReadinessDependency, ...]) -> bool:
    return all(_dependency_ready(dependency) for dependency in dependencies)


def _pending_queue_count(transaction: Any) -> int:
    total = 0
    for table, predicate in _QUEUE_COUNT_QUERIES:
        remaining = _QUEUE_BACKLOG_QUERY_BOUND + 1 - total
        if remaining <= 0:
            raise RuntimeError("queue backlog bound exceeded")
        value = transaction.exec_driver_sql(
            f"SELECT count(*) FROM (SELECT 1 FROM {table} WHERE {predicate} LIMIT ?)",
            (remaining,),
        ).scalar_one()
        if type(value) is not int or value < 0:
            raise RuntimeError("queue backlog count invalid")
        total += value
        if total > _QUEUE_BACKLOG_QUERY_BOUND:
            raise RuntimeError("queue backlog bound exceeded")
    return total


def _disk_free_ratio_micros(snapshot: DiskCapacitySnapshot) -> int:
    return (snapshot.free_bytes * 1_000_000) // snapshot.total_bytes


def _disk_unhealthy(snapshot: DiskCapacitySnapshot) -> bool:
    return (
        snapshot.free_bytes < _DISK_UNHEALTHY_FREE_BYTES
        or _disk_free_ratio_micros(snapshot) < _DISK_UNHEALTHY_FREE_RATIO_MICROS
    )


def _disk_degraded(snapshot: DiskCapacitySnapshot) -> bool:
    return (
        snapshot.free_bytes < _DISK_DEGRADED_FREE_BYTES
        or _disk_free_ratio_micros(snapshot) < _DISK_DEGRADED_FREE_RATIO_MICROS
    )


__all__ = [
    "BackupComponentProbe",
    "DiskCapacityReader",
    "DiskCapacitySnapshot",
    "LocalDiskCapacityReader",
    "OperationalViews",
    "ProductionRuntimeSignal",
    "ProviderCatalogComponentProbe",
    "QueueBacklogReader",
    "QueuesDiskComponentProbe",
    "ReadinessComponentProbe",
    "SqlAuditComponentProbe",
    "SqlQueueBacklogReader",
    "UsageLabelRegistry",
    "WakeIdentityComponentProbe",
    "build_production_operational_views",
    "build_usage_view_service",
    "usage_label_registry_from_price_catalog",
]
