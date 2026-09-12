from __future__ import annotations

import importlib
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.bootstrap.container import production_installed_phase1_application
from tuntun_core.bootstrap.operational_views import (
    DiskCapacitySnapshot,
    OperationalViews,
    QueuesDiskComponentProbe,
    SqlQueueBacklogReader,
)
from tuntun_core.services.audit.retention_view import AuditRetentionViewQuery
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.privacy.post_response_jobs import PrivacyPostResponseJobDraft
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.usage import UsageQuery

pytest_plugins = ("tests.fixtures.provider_egress",)


class _DiskCapacity:
    def __init__(self, *, free_bytes: int, total_bytes: int = 10 * 1024 * 1024 * 1024) -> None:
        self._free_bytes = free_bytes
        self._total_bytes = total_bytes

    def usage_for(self, path: Path) -> DiskCapacitySnapshot:
        assert path.is_absolute()
        return DiskCapacitySnapshot(total_bytes=self._total_bytes, free_bytes=self._free_bytes)


class _FailingDiskCapacity:
    def usage_for(self, path: Path) -> DiskCapacitySnapshot:
        del path
        raise OSError("raw child private text")


@pytest.mark.asyncio
async def test_production_container_composes_operational_views_without_widening_health_ready(
    production_container: Any,
) -> None:
    views = production_container.operational_views
    assert type(views) is OperationalViews
    assert production_container.require_operational_views() is views

    usage = await views.usage.view(
        UsageQuery(month_key=singapore_month_key(production_container.core.clock.now()))
    )
    audit = await views.audit_retention.view(AuditRetentionViewQuery(limit=5))
    health = await views.health.view()
    runtime = await views.runtime_status.view()

    assert usage.schema_version == "tuntun.usage-view.v1"
    assert audit.schema_version == "tuntun.audit-retention-view.v1"
    assert health.schema_version == "tuntun.health-view.v1"
    assert runtime.schema_version == "tuntun.runtime-status-view.v1"

    components = {component.component: component for component in health.components}
    for component in (
        "db_keys_migrations_audit",
        "models_wake_identity",
        "stt_llm_tts_qwen",
        "queues_disk",
        "backup",
        "scheduler",
        "cost_budget",
    ):
        assert component in components
        assert components[component].reason_codes != ("component_missing",)

    assert components["db_keys_migrations_audit"].status == "healthy"
    assert runtime.microphone == "unknown"
    assert runtime.camera_processing == "unknown"
    assert runtime.cloud_transmission == "unknown"

    app = production_installed_phase1_application(
        object(),
        object(),
        SimpleNamespace(probes={"privacy": True}),
    )
    route_paths = {getattr(route, "path", "") for route in app.routes}
    assert "/health/ready" in route_paths
    assert all("/usage" not in path for path in route_paths)
    assert all("/audit" not in path for path in route_paths)
    assert all("/runtime" not in path for path in route_paths)


@pytest.mark.asyncio
async def test_privacy_enabled_operational_views_surface_worker_health_without_private_data(
    migrated_sqlcipher_engine: Any,
    clock: Any,
    tmp_path: Path,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    helper_name = "_build_privacy_enabled_production_container"
    builder = getattr(
        importlib.import_module("tests.integration.identity.test_production_container_wiring"),
        helper_name,
    )
    production = builder(
        tmp_path=tmp_path,
        async_uow_factory=factory,
        clock=clock,
    )
    try:
        privacy_runtime = production.privacy_post_response
        assert privacy_runtime is not None
        worker = privacy_runtime.worker
        await worker.drain_once()
        healthy = await production.require_operational_views().health.view()
        healthy_privacy = next(
            component for component in healthy.components if component.component == "privacy"
        )
        assert healthy_privacy.status == "healthy"
        assert healthy_privacy.reason_codes == ()

        assert worker.offer_draft_nowait(_privacy_job_draft(clock.now()))
        degraded = await production.require_operational_views().health.view()
        degraded_privacy = next(
            component for component in degraded.components if component.component == "privacy"
        )
        assert degraded_privacy.status == "degraded"
        assert degraded_privacy.reason_codes == ("privacy_backlog_nonzero",)
        rendered = repr(degraded)
        assert "raw child private text" not in rendered
        assert "sk-live-provider-secret" not in rendered
    finally:
        production.core_process_lease.release_after_shutdown()
        await factory.aclose()


@pytest.mark.asyncio
async def test_started_operational_views_fail_closed_for_catalog_only_cloud_and_missing_wake(
    production_container: Any,
) -> None:
    await production_container.start()
    try:
        health = await production_container.operational_views.health.view()
    finally:
        await production_container.stop()

    components = {component.component: component for component in health.components}

    assert components["stt_llm_tts_qwen"].status != "healthy"
    assert components["stt_llm_tts_qwen"].reason_codes == ("qwen_gate_not_current",)
    assert components["models_wake_identity"].status != "healthy"
    assert components["models_wake_identity"].reason_codes == ("probe_failed",)
    assert components["backup"].status != "healthy"
    assert components["backup"].reason_codes == ("probe_failed",)


@pytest.mark.asyncio
async def test_queues_disk_probe_reports_healthy_for_empty_queues_and_sufficient_private_disk(
    async_uow_factory: Any,
    route_clock: Any,
    tmp_path: Path,
) -> None:
    snapshot = await _queues_disk_probe(
        async_uow_factory,
        route_clock,
        tmp_path,
        _DiskCapacity(free_bytes=3 * 1024 * 1024 * 1024),
    ).snapshot()

    assert snapshot.component == "queues_disk"
    assert snapshot.status == "healthy"
    assert snapshot.reason_codes == ()


@pytest.mark.asyncio
async def test_queues_disk_probe_degrades_for_sql_backlog(
    async_uow_factory: Any,
    route_clock: Any,
    tmp_path: Path,
) -> None:
    await _insert_pending_privacy_queue_job(async_uow_factory, route_clock.now())

    snapshot = await _queues_disk_probe(
        async_uow_factory,
        route_clock,
        tmp_path,
        _DiskCapacity(free_bytes=3 * 1024 * 1024 * 1024),
    ).snapshot()

    assert snapshot.status == "degraded"
    assert snapshot.reason_codes == ("probe_failed",)


@pytest.mark.asyncio
async def test_queues_disk_probe_degrades_for_low_private_disk(
    async_uow_factory: Any,
    route_clock: Any,
    tmp_path: Path,
) -> None:
    snapshot = await _queues_disk_probe(
        async_uow_factory,
        route_clock,
        tmp_path,
        _DiskCapacity(free_bytes=512 * 1024 * 1024),
    ).snapshot()

    assert snapshot.status == "degraded"
    assert snapshot.reason_codes == ("probe_failed",)


@pytest.mark.asyncio
async def test_queues_disk_probe_fails_closed_on_query_or_disk_failure(
    async_uow_factory: Any,
    route_clock: Any,
    tmp_path: Path,
) -> None:
    async with async_uow_factory() as uow:

        def drop_table(transaction: Any) -> None:
            transaction.exec_driver_sql("DROP TABLE privacy_post_response_jobs")

        await uow.run_sync(drop_table)
        await uow.commit()

    query_failure = await _queues_disk_probe(
        async_uow_factory,
        route_clock,
        tmp_path,
        _DiskCapacity(free_bytes=3 * 1024 * 1024 * 1024),
    ).snapshot()
    disk_failure = await _queues_disk_probe(
        async_uow_factory,
        route_clock,
        tmp_path,
        _FailingDiskCapacity(),
    ).snapshot()

    assert query_failure.status == "unhealthy"
    assert query_failure.reason_codes == ("probe_failed",)
    assert disk_failure.status == "unhealthy"
    assert disk_failure.reason_codes == ("probe_failed",)
    assert "raw child private text" not in repr(disk_failure)


def _queues_disk_probe(
    async_uow_factory: Any,
    route_clock: Any,
    tmp_path: Path,
    disk: Any,
) -> QueuesDiskComponentProbe:
    state_root = tmp_path / "private-state-root"
    state_root.mkdir(mode=0o700, exist_ok=True)
    return QueuesDiskComponentProbe(
        queues=SqlQueueBacklogReader(async_uow_factory),
        disk=disk,
        state_root=state_root,
        clock=route_clock,
    )


def _privacy_job_draft(now: datetime) -> PrivacyPostResponseJobDraft:
    return PrivacyPostResponseJobDraft(
        job_id=UUID(int=710_001),
        activation_receipt_id=UUID(int=710_002),
        authority_generation=7,
        activation=PrivacyActivation(source="owner_console", turn_id=UUID(int=710_003)),
        receipt_state="degraded_local_blocked",
        local_authority_closed=True,
        edge_acknowledged=False,
        missing_ack_codes=("identity_buffers",),
        recovery_state="queued_job",
        created_at=now,
    )


async def _insert_pending_privacy_queue_job(
    async_uow_factory: Any,
    now: datetime,
) -> None:
    async with async_uow_factory() as uow:

        def insert(transaction: Any) -> None:
            transaction.exec_driver_sql(
                "INSERT INTO privacy_post_response_jobs "
                "(id,activation_receipt_id,authority_generation,source_code,turn_id,"
                "receipt_state,local_authority_closed,edge_acknowledged,missing_ack_codes,"
                "state,lease_owner,lease_fence,lease_heartbeat_at,leased_until,attempt_count,"
                "transport_reconciled,transport_receipt_id,budget_reconciled,budget_receipt_id,"
                "audit_appended,audit_receipt_id,recovery_state,"
                "created_at,completed_at,last_error) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(UUID(int=720_001)),
                    str(UUID(int=720_002)),
                    1,
                    "owner_console",
                    None,
                    "degraded_local_blocked",
                    1,
                    0,
                    "identity_buffers",
                    "pending",
                    None,
                    0,
                    None,
                    None,
                    0,
                    0,
                    None,
                    0,
                    None,
                    0,
                    None,
                    "queued_job",
                    utc_storage(now.astimezone(UTC)),
                    None,
                    None,
                ),
            )

        await uow.run_sync(insert)
        await uow.commit()
