from __future__ import annotations

import asyncio
import copy
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.bootstrap.container import CoreContainer
from tuntun_core.services.privacy.authority_store import (
    PrivacyAuthorityObservation,
    PrivacyAuthorityStore,
)
from tuntun_core.services.privacy.operation_lifetime import (
    CoverageFaultCode,
    PrivacyOperationTracker,
)
from tuntun_core.services.privacy.post_response_jobs import PrivacyPostResponseJobRow
from tuntun_core.services.providers.defaults import load_provider_defaults
from tuntun_core.services.providers.privacy_admission import capture_privacy_permit
from tuntun_core.workers.privacy_post_response_worker import PrivacyRecoveryReceipt

from tests.integration.privacy.global_reconciliation_support import NativeCase, make_native_case

pytest_plugins = ("tests.fixtures.provider_routes", "tests.fixtures.budget")


@pytest.mark.asyncio
@pytest.mark.parametrize("replacement", ["duck", "subclass"])
@pytest.mark.parametrize("check", ["scope", "proof"])
async def test_current_graph_rejects_substituted_core_even_with_virtual_noop(
    case: NativeCase,
    replacement: str,
    check: str,
) -> None:
    observed = case.authority.state_snapshot()
    scope = case.boundary.issue_scope(
        target=_job(generation=observed.generation),
        observation=observed,
        deadline=asyncio.get_running_loop().time() + 30,
    )
    proof = await case.boundary.budget_proof(scope)
    original = case.boundary._core

    class Derived(CoreContainer):
        def require_sqlcipher_factory_binding(self, factory: object) -> None:
            pass

    if replacement == "duck":
        substitute = SimpleNamespace(
            **{name: getattr(original, name) for name in CoreContainer.__slots__}
        )
        substitute.require_sqlcipher_factory_binding = lambda factory: None
    else:
        substitute = object.__new__(Derived)
        for name in CoreContainer.__slots__:
            setattr(substitute, name, getattr(original, name))
    case.boundary._core = substitute
    try:
        with pytest.raises(RuntimeError, match="privacy_reconciliation_composition_invalid"):
            if check == "scope":
                case.boundary.require_current(scope)
            else:
                proof.require_current(reconciler=case.reconciler)
    finally:
        case.boundary._core = original
    case.boundary.require_current(scope)
    proof.require_current(reconciler=case.reconciler)


@pytest.mark.asyncio
@pytest.mark.parametrize("owner", ["all_duck", "core", "guard", "repository", "reconciler"])
async def test_current_graph_preserves_exact_factory_and_every_owner_identity(
    case: NativeCase,
    owner: str,
) -> None:
    observed = case.authority.state_snapshot()
    scope = case.boundary.issue_scope(
        target=_job(generation=observed.generation),
        observation=observed,
        deadline=asyncio.get_running_loop().time() + 30,
    )
    proof = await case.boundary.budget_proof(scope)
    original = case.core.sqlcipher_uow_factory
    foreign = AsyncUnitOfWorkFactory(original._engine)
    holders = {
        "core": (case.core, "sqlcipher_uow_factory"),
        "guard": (case.core.budget_guard, "_uow_factory"),
        "repository": (case.core.provider_call_repository, "_uow_factory"),
        "reconciler": (case.reconciler, "_uow_factory"),
        "boundary": (case.boundary, "_uow_factory"),
        "proof": (proof, "_uow_factory"),
    }
    selected = tuple(holders.values()) if owner == "all_duck" else (holders[owner],)
    changed = []
    try:
        substitute = (lambda: original()) if owner == "all_duck" else foreign
        for obj, attr in selected:
            previous = getattr(obj, attr)
            object.__setattr__(obj, attr, substitute)
            changed.append((obj, attr, previous))
        with pytest.raises(RuntimeError, match="privacy_reconciliation_composition_invalid"):
            case.boundary.require_current(scope)
        with pytest.raises(RuntimeError, match="privacy_reconciliation_composition_invalid"):
            proof.require_current(reconciler=case.reconciler)
    finally:
        for obj, attr, value in reversed(changed):
            object.__setattr__(obj, attr, value)
        await foreign.aclose()
    case.boundary.require_current(scope)
    proof.require_current(reconciler=case.reconciler)


def test_exact_core_slots_disallow_instance_checker_override(case: NativeCase) -> None:
    assert type(case.core) is CoreContainer
    with pytest.raises(AttributeError):
        case.core.require_sqlcipher_factory_binding = lambda factory: None


NOW = datetime(2026, 8, 27, 1, 2, 3, 4, tzinfo=UTC)


class _Reachy:
    async def stop_all(self, turn_id: UUID | None) -> object:
        del turn_id
        return object()


@pytest_asyncio.fixture
async def case(
    route_uow_factory: Any,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
    provider_route_request: Any,
) -> Any:
    native = make_native_case(
        factory=route_uow_factory,
        clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        provider_defaults=load_provider_defaults(Path("config/providers/default.yaml")),
        route_request=provider_route_request,
        reachy=_Reachy(),
    )
    try:
        yield native
    finally:
        await native.aclose()


def _job(*, generation: int = 1) -> PrivacyPostResponseJobRow:
    return PrivacyPostResponseJobRow(
        job_id=uuid4(),
        activation_receipt_id=uuid4(),
        authority_generation=generation,
        activation=PrivacyActivation(source="watchdog", turn_id=uuid4()),
        receipt_state="degraded_local_blocked",
        local_authority_closed=True,
        edge_acknowledged=False,
        missing_ack_codes=("reachy",),
        state="processing",
        lease_owner=uuid4(),
        lease_fence=1,
        lease_heartbeat_at=NOW,
        leased_until=NOW,
        attempt_count=1,
        transport_reconciled=False,
        transport_receipt_id=None,
        budget_reconciled=False,
        budget_receipt_id=None,
        audit_appended=False,
        audit_receipt_id=None,
        recovery_state="queued_job",
        created_at=NOW,
        completed_at=None,
        last_error=None,
    )


def _receipt(observation: PrivacyAuthorityObservation) -> PrivacyRecoveryReceipt:
    return PrivacyRecoveryReceipt(
        receipt_id=uuid4(),
        idempotency_key=f"privacy-global:{uuid4()}",
        source="periodic_recovery",
        authority_generation=observation.generation,
        local_authority_closed=True,
        created_at=NOW,
    )


def _open(case: NativeCase) -> None:
    case.authority.reopen_after_verified_owner(case.authority.state_snapshot())


def _admit(case: NativeCase):
    return case.tracker.admit_turn(
        household_id=uuid4(),
        turn_id=uuid4(),
        permit=capture_privacy_permit(case.authority),
    )


async def _wait_for_tracker_waiter(
    case: NativeCase,
    *,
    excluding: frozenset[int] = frozenset(),
) -> frozenset[int]:
    async def observe() -> frozenset[int]:
        while True:
            identities = frozenset(case.tracker._waiters)
            if identities and identities.isdisjoint(excluding):
                return identities
            await asyncio.sleep(0)

    return await asyncio.wait_for(observe(), timeout=1.0)


@pytest.mark.asyncio
async def test_open_producing_caller_is_denied_and_unusable_job_scope_can_be_issued(
    case: NativeCase,
) -> None:
    _open(case)
    binding = _admit(case)
    lease = case.tracker.enter(binding)
    try:
        with pytest.raises(RuntimeError, match="operation_self_join"):
            case.boundary.require_caller_not_producing(asyncio.current_task())
    finally:
        lease.finish_body()

    case.tracker.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
    scope = case.boundary.issue_scope(
        target=_job(),
        observation=None,
        deadline=asyncio.get_running_loop().time() + 1.0,
    )
    open_scope = case.boundary.issue_scope(
        target=_job(),
        observation=case.authority.state_snapshot(),
        deadline=asyncio.get_running_loop().time() + 1.0,
    )
    assert open_scope.observation is not None and not open_scope.observation.closed
    for unusable in (scope, open_scope):
        with pytest.raises((RuntimeError, PermissionError, TypeError)):
            await case.boundary.drain(unusable)


@pytest.mark.asyncio
async def test_budget_proof_waits_for_suspended_body_and_retained_child(
    case: NativeCase,
) -> None:
    _open(case)
    binding = _admit(case)
    lease = case.tracker.enter(binding)
    retained = asyncio.get_running_loop().create_future()
    lease.attachments.retain(retained)
    lease.suspend_body()
    case.authority.close_and_capture()
    observed = case.authority.state_snapshot()
    scope = case.boundary.issue_scope(
        target=_job(generation=observed.generation),
        observation=observed,
        deadline=asyncio.get_running_loop().time() + 1.0,
    )

    waiter = asyncio.create_task(case.boundary.budget_proof(scope))
    try:
        first_waiters = await _wait_for_tracker_waiter(case)
        assert not waiter.done()
        lease.resume_body()
        lease.finish_body()
        await _wait_for_tracker_waiter(case, excluding=first_waiters)
        assert not waiter.done()
        retained.set_result(None)
        proof = await waiter
        assert proof.scope is scope
        proof.require_current(reconciler=case.reconciler)
        await asyncio.to_thread(proof.require_native_current)
    finally:
        if not retained.done():
            retained.cancel()
        if not waiter.done():
            waiter.cancel()
        await asyncio.gather(waiter, return_exceptions=True)


@pytest.mark.asyncio
async def test_scope_rejects_foreign_boundary_and_copy(case: NativeCase) -> None:
    observed = case.authority.state_snapshot()
    scope = case.boundary.issue_scope(
        target=_job(generation=observed.generation),
        observation=observed,
        deadline=asyncio.get_running_loop().time() + 1.0,
    )
    copied = copy.copy(scope)
    assert copied is not scope
    with pytest.raises(RuntimeError, match="privacy_effect_scope_invalid"):
        case.boundary.require_current(copied)

    foreign = object.__new__(type(case.boundary))
    with pytest.raises((AttributeError, RuntimeError, TypeError)):
        foreign.require_current(scope)


@pytest.mark.asyncio
async def test_issuance_validates_target_observation_shape_and_deadline(case: NativeCase) -> None:
    loop = asyncio.get_running_loop()
    closed = case.authority.state_snapshot()
    _open(case)
    opened = case.authority.state_snapshot()

    open_scope = case.boundary.issue_scope(
        target=_job(generation=opened.generation),
        observation=opened,
        deadline=loop.time() + 1.0,
    )
    assert type(open_scope).__name__ == "PrivacyEffectScope"
    with pytest.raises((PermissionError, RuntimeError)):
        case.boundary.require_current(open_scope)

    for malformed in (
        replace(opened, generation=opened.generation + 1),
        replace(opened, closed=True),
    ):
        with pytest.raises((TypeError, ValueError)):
            case.boundary.issue_scope(
                target=_job(),
                observation=malformed,
                deadline=loop.time() + 1.0,
            )
    with pytest.raises(TypeError, match="privacy_effect_observation_invalid"):
        case.boundary.issue_scope(
            target=_job(),
            observation=PrivacyAuthorityObservation(
                opened.process_epoch,
                opened.closed,
                True,
                opened.raw_word,
            ),
            deadline=loop.time() + 1.0,
        )
    for invalid in (True, float("inf"), float("nan")):
        with pytest.raises(ValueError, match="privacy_effect_deadline_invalid"):
            case.boundary.issue_scope(
                target=_job(),
                observation=None,
                deadline=invalid,
            )
    with pytest.raises(TimeoutError, match="privacy_effect_scope_expired"):
        case.boundary.issue_scope(
            target=_job(),
            observation=None,
            deadline=loop.time() - 1.0,
        )
    expiring = case.boundary.issue_scope(
        target=_job(generation=opened.generation),
        observation=opened,
        deadline=loop.time() + 0.02,
    )
    await asyncio.sleep(0.03)
    with pytest.raises(TimeoutError, match="privacy_effect_scope_expired"):
        await case.boundary.drain(expiring)
    with pytest.raises(TypeError, match="privacy_effect_target_invalid"):
        case.boundary.issue_scope(
            target=object(),  # type: ignore[arg-type]
            observation=closed,
            deadline=loop.time() + 1.0,
        )
    with pytest.raises(PermissionError, match="privacy_effect_observation_closed_required"):
        case.boundary.issue_scope(
            target=_receipt(opened),
            observation=opened,
            deadline=loop.time() + 1.0,
        )
    with pytest.raises(PermissionError, match="privacy_effect_observation_closed_required"):
        case.boundary.issue_scope(
            target=_receipt(closed),
            observation=None,
            deadline=loop.time() + 1.0,
        )


@pytest.mark.asyncio
async def test_proof_rejects_foreign_reconciler_copy_and_reclosed_generation(
    case: NativeCase,
    route_uow_factory: Any,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
    provider_route_request: Any,
) -> None:
    observed = case.authority.state_snapshot()
    scope = case.boundary.issue_scope(
        target=_job(generation=observed.generation),
        observation=observed,
        deadline=asyncio.get_running_loop().time() + 1.0,
    )
    proof = await case.boundary.budget_proof(scope)
    with pytest.raises(RuntimeError, match="operation_affinity"):
        await asyncio.to_thread(case.boundary.require_current, scope)
    await asyncio.to_thread(proof.require_native_current)

    owner_loop = scope._loop
    foreign_loop = asyncio.new_event_loop()
    object.__setattr__(scope, "_loop", foreign_loop)
    try:
        with pytest.raises(RuntimeError, match="privacy_effect_scope_loop_invalid"):
            case.boundary.require_current(scope)
    finally:
        object.__setattr__(scope, "_loop", owner_loop)
        foreign_loop.close()

    foreign = make_native_case(
        factory=route_uow_factory,
        clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        provider_defaults=load_provider_defaults(Path("config/providers/default.yaml")),
        route_request=provider_route_request,
        reachy=_Reachy(),
    )
    try:
        with pytest.raises(RuntimeError, match="privacy_effect_scope_invalid"):
            foreign.boundary.require_current(scope)
        with pytest.raises(RuntimeError, match="privacy_global_proof_invalid"):
            proof.require_current(reconciler=foreign.reconciler)
        copied = copy.copy(proof)
        assert copied is not proof
        with pytest.raises(RuntimeError, match="privacy_global_proof_invalid"):
            copied.require_current(reconciler=case.reconciler)
    finally:
        await foreign.aclose()

    case.authority.reopen_after_verified_owner(observed)
    case.authority.close_and_capture()
    assert case.authority.is_closed
    with pytest.raises((PermissionError, RuntimeError)):
        case.boundary.require_current(scope)
    with pytest.raises((PermissionError, RuntimeError)):
        proof.require_current(reconciler=case.reconciler)
    with pytest.raises((PermissionError, RuntimeError)):
        await asyncio.to_thread(proof.require_native_current)


@pytest.mark.asyncio
async def test_boundary_retains_exact_accounting_owners_and_rejects_graph_drift(
    case: NativeCase,
) -> None:
    observed = case.authority.state_snapshot()
    scope = case.boundary.issue_scope(
        target=_job(generation=observed.generation),
        observation=observed,
        deadline=asyncio.get_running_loop().time() + 1.0,
    )
    assert case.boundary._guard is case.core.budget_guard
    assert case.boundary._uow_factory is case.core.sqlcipher_uow_factory

    original_tracker = case.core.operations
    case.core.operations = PrivacyOperationTracker(case.authority)
    try:
        with pytest.raises(RuntimeError, match="privacy_reconciliation_composition_invalid"):
            case.boundary.require_current(scope)
    finally:
        case.core.operations = original_tracker

    original_guard = case.core.budget_guard
    case.core.budget_guard = object()
    try:
        with pytest.raises(RuntimeError, match="privacy_reconciliation_composition_invalid"):
            case.boundary.require_current(scope)
    finally:
        case.core.budget_guard = original_guard

    original_uow = case.core.sqlcipher_uow_factory
    case.core.sqlcipher_uow_factory = object()
    try:
        with pytest.raises(RuntimeError, match="privacy_reconciliation_composition_invalid"):
            case.boundary.require_current(scope)
    finally:
        case.core.sqlcipher_uow_factory = original_uow


@pytest.mark.asyncio
async def test_composition_rejects_foreign_graph_owners(
    case: NativeCase,
    route_uow_factory: Any,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
    provider_route_request: Any,
) -> None:
    foreign = make_native_case(
        factory=route_uow_factory,
        clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        provider_defaults=load_provider_defaults(Path("config/providers/default.yaml")),
        route_request=provider_route_request,
        reachy=_Reachy(),
    )
    boundary_type = type(case.boundary)
    try:
        attempts = (
            {
                "core": foreign.core,
                "sessions": case.sessions,
                "coordinator": case.coordinator,
                "reconciler": case.reconciler,
            },
            {
                "core": case.core,
                "sessions": foreign.sessions,
                "coordinator": case.coordinator,
                "reconciler": case.reconciler,
            },
            {
                "core": case.core,
                "sessions": case.sessions,
                "coordinator": foreign.coordinator,
                "reconciler": case.reconciler,
            },
            {
                "core": case.core,
                "sessions": case.sessions,
                "coordinator": case.coordinator,
                "reconciler": foreign.reconciler,
            },
        )
        for attempt in attempts:
            with pytest.raises((TypeError, RuntimeError)):
                boundary_type.from_production_core(**attempt)
    finally:
        await foreign.aclose()


def test_composition_rejects_foreign_guard_uow_authority_and_unbound_tracker(
    case: NativeCase,
) -> None:
    boundary_type = type(case.boundary)

    original_guard = case.reconciler._guard
    case.reconciler._guard = object()
    try:
        with pytest.raises((TypeError, RuntimeError)):
            boundary_type.from_production_core(
                core=case.core,
                sessions=case.sessions,
                coordinator=case.coordinator,
                reconciler=case.reconciler,
            )
    finally:
        case.reconciler._guard = original_guard

    original_uow = case.reconciler._uow_factory
    case.reconciler._uow_factory = object()
    try:
        with pytest.raises((TypeError, RuntimeError)):
            boundary_type.from_production_core(
                core=case.core,
                sessions=case.sessions,
                coordinator=case.coordinator,
                reconciler=case.reconciler,
            )
    finally:
        case.reconciler._uow_factory = original_uow

    original_authority = case.coordinator._privacy_authority
    case.coordinator._privacy_authority = PrivacyAuthorityStore(uuid4())
    try:
        with pytest.raises((TypeError, RuntimeError)):
            boundary_type.from_production_core(
                core=case.core,
                sessions=case.sessions,
                coordinator=case.coordinator,
                reconciler=case.reconciler,
            )
    finally:
        case.coordinator._privacy_authority = original_authority

    original_tracker = case.core.operations
    case.core.operations = PrivacyOperationTracker(None)
    try:
        with pytest.raises((TypeError, RuntimeError)):
            boundary_type.from_production_core(
                core=case.core,
                sessions=case.sessions,
                coordinator=case.coordinator,
                reconciler=case.reconciler,
            )
    finally:
        case.core.operations = original_tracker
