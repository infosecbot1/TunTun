from __future__ import annotations

import asyncio
import dataclasses
from contextlib import suppress
from pathlib import Path
from typing import Any
from uuid import UUID, uuid5

import pytest
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.bootstrap import container as container_module
from tuntun_core.bootstrap.container import ProductionContainer
from tuntun_core.config.paths import ApplicationPaths
from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
from tuntun_core.services.audit.privacy_receipts import PrivacyAuditReceiptAdapter
from tuntun_core.services.privacy.component_reconciliation import (
    ACK_NAMES,
    PrivacyComponentAckReceipt,
    PrivacyComponentAckRequest,
)
from tuntun_core.services.privacy.post_response_jobs import (
    PrivacyPostResponseEffectReceipt,
    privacy_global_effect_idempotency_key,
)
from tuntun_testing.openai_runtime_identity import (
    installed_test_production_openai_runtime_identity,
)

from tests.fixtures.provider_egress import (
    _copy_provider_defaults_to_private_path,
    _ProductionReachySafety,
    _UnusedTimerPromptPlayer,
)
from tests.identity_support import StaticTask1IdentityKeyProvider

pytest_plugins = ("tests.fixtures.provider_egress",)


class _RecordingAckPort:
    def __init__(self, component: str) -> None:
        self._component = component
        self.requests: list[PrivacyComponentAckRequest] = []

    async def acknowledge_privacy_component(
        self,
        request: PrivacyComponentAckRequest,
    ) -> PrivacyComponentAckReceipt:
        assert request.component_code == self._component
        self.requests.append(request)
        safety = None
        if request.component_code == "reachy":
            safety = SafetyReceipt(
                turn_id=request.turn_id,
                playback_stopped=True,
                motion_stopped=True,
                buffers_cleared=True,
            )
        return PrivacyComponentAckReceipt(
            job_id=request.job_id,
            component_code=request.component_code,
            authority_generation=request.authority_generation,
            idempotency_key=request.idempotency_key,
            downstream_receipt_id=uuid5(request.job_id, request.idempotency_key),
            reachy_safety_receipt=safety,
        )


class _GlobalAudit:
    """Use concrete job audit plus the existing scope-free global receipt seam."""

    def __init__(self, concrete: PrivacyAuditReceiptAdapter) -> None:
        self._concrete = concrete

    async def append_privacy_once(
        self,
        job: Any,
        *,
        idempotency_key: str,
    ) -> PrivacyPostResponseEffectReceipt:
        return await self._concrete.append_privacy_once(job, idempotency_key=idempotency_key)

    async def append_global_privacy_recovery_once(
        self,
        receipt: Any,
        *,
        idempotency_key: str,
    ) -> PrivacyPostResponseEffectReceipt:
        assert idempotency_key == privacy_global_effect_idempotency_key(
            receipt.idempotency_key,
            "audit",
        )
        return PrivacyPostResponseEffectReceipt(
            job_id=receipt.receipt_id,
            effect_name="audit",
            authority_generation=receipt.authority_generation,
            idempotency_key=idempotency_key,
            downstream_receipt_id=uuid5(receipt.receipt_id, idempotency_key),
        )


def _privacy_audit(factory: Any, clock: Any) -> _GlobalAudit:
    concrete = PrivacyAuditReceiptAdapter(
        factory,
        AsyncAuditLedger(AuditLedger("runtime-privacy-v1", bytes(range(32, 64)), clock)),
        clock=clock,
        audit_commitment_root=bytes(range(32)),
        audit_commitment_key_id="runtime-privacy-payload-v1",
    )
    return _GlobalAudit(concrete)


def _build_container(
    tmp_path: Path,
    async_uow_factory: Any,
    route_clock: Any,
    catalog: Any,
    budget_evidence: Any,
    *,
    enabled: bool,
) -> tuple[ProductionContainer, dict[str, _RecordingAckPort]]:
    state_root = tmp_path / ("privacy-enabled" if enabled else "privacy-disabled")
    application_paths = ApplicationPaths.create(state_root)
    defaults = _copy_provider_defaults_to_private_path(state_root)
    ports = {name: _RecordingAckPort(name) for name in ACK_NAMES}
    with installed_test_production_openai_runtime_identity(
        container_module,
        application_paths,
    ):
        production = ProductionContainer.build(
            reachy=_ProductionReachySafety(),
            sqlcipher_uow_factory=async_uow_factory,
            timer_prompt_player=_UnusedTimerPromptPlayer(),
            task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
            clock=route_clock,
            price_catalog=catalog,
            budget_evidence=budget_evidence,
            provider_defaults_path=defaults,
            privacy_post_response_enabled=enabled,
            privacy_component_ports=ports if enabled else None,
            privacy_audit_appender=(
                _privacy_audit(async_uow_factory, route_clock) if enabled else None
            ),
        )
    return production, ports


def test_enabled_graph_retains_prospective_initial_closed_and_shares_one_source(
    tmp_path: Path,
    async_uow_factory: Any,
    route_clock: Any,
    catalog: Any,
    budget_evidence: Any,
) -> None:
    expected_initial = route_clock.now()
    production, _ports = _build_container(
        tmp_path,
        async_uow_factory,
        route_clock,
        catalog,
        budget_evidence,
        enabled=True,
    )
    try:
        runtime = production.privacy_post_response
        assert runtime is not None
        source = runtime.authority.observations
        assert source is not None
        initial = source.snapshot()
        assert initial.origin == "initial_closed"
        assert initial.authority == runtime.authority.state_snapshot()
        assert initial.authority_observed_at == expected_initial
        route_clock.advance(5)
        assert source.snapshot().authority_observed_at == expected_initial
        source.require_authority(runtime.authority)
        assert runtime.component_reconciler._observations is source
        assert runtime.worker._observation_store is source
        assert runtime.supervisor._observation_store is source
        assert tuple(field.name for field in dataclasses.fields(type(runtime))) == (
            "authority",
            "finish_registry",
            "job_repository",
            "component_reconciler",
            "worker",
            "supervisor",
            "lifecycle",
        )
    finally:
        production.core_process_lease.release_after_shutdown()


def test_disabled_graph_has_no_authority_or_observation_source(
    tmp_path: Path,
    async_uow_factory: Any,
    route_clock: Any,
    catalog: Any,
    budget_evidence: Any,
) -> None:
    production, _ports = _build_container(
        tmp_path,
        async_uow_factory,
        route_clock,
        catalog,
        budget_evidence,
        enabled=False,
    )
    try:
        assert production.privacy_post_response is None
        assert production.core.operations.authority is None
    finally:
        production.core_process_lease.release_after_shutdown()


@pytest.mark.asyncio
async def test_real_supervisor_then_startup_and_periodic_global_flows_update_shared_source(
    tmp_path: Path,
    async_uow_factory: Any,
    route_clock: Any,
    catalog: Any,
    budget_evidence: Any,
) -> None:
    sentinel = asyncio.create_task(
        asyncio.Event().wait(),
        name="privacy-unrelated-test-sentinel",
    )
    await asyncio.sleep(0)
    assert not sentinel.done()
    try:
        production, ports = _build_container(
            tmp_path,
            async_uow_factory,
            route_clock,
            catalog,
            budget_evidence,
            enabled=True,
        )
        runtime = production.privacy_post_response
        body_error: BaseException | None = None
        try:
            assert runtime is not None
            source = runtime.authority.observations
            assert source is not None
            before = source.snapshot()

            receipt = await runtime.supervisor.activate(
                PrivacyActivation(source="owner_console", turn_id=UUID(int=404))
            )
            await runtime.finish_registry.wait_finished(receipt.receipt_id)
            assert runtime.finish_registry.query(receipt.receipt_id) is receipt
            after_activation = source.snapshot()
            assert receipt.local_authority_closed is True
            assert after_activation.revision > before.revision
            assert all(
                item is not None and item.downstream_receipt_id is not None
                for item in after_activation.components
            )
            assert {
                item.request.job_id for item in after_activation.components if item is not None
            } == {runtime.authority.job_id_for(after_activation.authority.generation)}

            startup = await runtime.worker.recover_before_ready()
            assert startup is not None
            after_startup = source.snapshot()
            assert runtime.worker.startup_global_sweep_count == 1
            assert after_startup.revision > after_activation.revision

            periodic = await runtime.worker.global_reconcile_once(
                runtime.authority,
                "periodic_recovery",
            )
            after_periodic = source.snapshot()
            assert periodic.authority_generation == after_periodic.authority.generation
            assert after_periodic.revision > after_startup.revision
            assert source is runtime.authority.observations
            assert runtime.worker.unsafe_backlog_size() == 0
            assert runtime.finish_registry.unobserved_barrier_errors == ()

            assert all(len(port.requests) == 3 for port in ports.values())
            batches = tuple(
                tuple(ports[name].requests[index] for name in ACK_NAMES) for index in range(3)
            )
            activation_job_id = runtime.authority.job_id_for(receipt.authority_generation)
            assert {request.job_id for request in batches[0]} == {activation_job_id}
            assert {request.job_id for request in batches[1]} == {startup.receipt_id}
            assert startup.receipt_id != receipt.receipt_id
            assert {request.job_id for request in batches[2]} == {periodic.receipt_id}
            assert all(
                tuple(request.component_code for request in batch) == ACK_NAMES for batch in batches
            )
        except BaseException as error:
            body_error = error

        cleanup_error: BaseException | None = None
        lease_error: BaseException | None = None
        try:
            if runtime is not None:
                await runtime.lifecycle.stop()
                assert runtime.worker.unsafe_backlog_size() == 0
                assert runtime.finish_registry.unobserved_barrier_errors == ()
        except BaseException as error:
            cleanup_error = error
        finally:
            try:
                production.core_process_lease.release_after_shutdown()
            except BaseException as error:
                lease_error = error

        failures = tuple(
            error for error in (body_error, cleanup_error, lease_error) if error is not None
        )
        if len(failures) == 1:
            raise failures[0]
        if failures:
            raise BaseExceptionGroup("privacy composition test and cleanup failed", failures)
        assert not sentinel.done()
    finally:
        sentinel.cancel()
        with suppress(asyncio.CancelledError):
            await sentinel
