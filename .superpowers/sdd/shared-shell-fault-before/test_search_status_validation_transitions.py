"""Activated bounded repository first-pass and validation integration tests.

Root reviewed source provenance and explicitly released this file for B1 runtime.
These tests do not establish workflow dispatch ordering, receipts, terminal
states, resource cleanup success, or production readiness.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, suppress
from copy import copy
from dataclasses import replace
from uuid import uuid4

import pytest
from sqlalchemy import event
from sqlalchemy.exc import DBAPIError
from tuntun_contracts.budget import BudgetSettlementRequest, WebSearchUsageUnits
from tuntun_contracts.search import WebModeDecision
from tuntun_core.services.providers.call_repository import ProviderCallRepository
from tuntun_core.services.providers.redaction_repository import RedactionReceiptRepository
from tuntun_core.services.search.receipts import (
    verify_persisted_search_receipt_in_uow,
    verify_search_accounting_in_uow,
)
from tuntun_core.services.search.route_authorization import (
    SqlSearchRouteAuthorizations,
    _require_issued_route_source_in_uow,
)
from tuntun_core.services.search.status_writes import _SourceIds
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.workflows.conversation import ControlledSearchPlannedBranch

from tests.fixtures.search_status_owned import _cursor, _owner
from tests.integration.search.test_search_status_bridge_transactions import WAIT_SECONDS
from tests.integration.search.test_search_status_budget_writes import (
    _ready,
    _snapshot,
    database,
    route_clock,
)
from tests.integration.search.test_search_status_route_writes import (
    _adapter,
    _persist,
    _reserved_route,
    _seal,
    _sql,
    _writes,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


@asynccontextmanager
async def _lifetime(database, clock, catalog, evidence):
    # The inline async fixture enters the body in this actual test task.
    # Only lifetime/native-resource drainage is performed here. Its deliberately
    # failing _NoResources is never replaced with a successful cleanup double.
    async with _owner(database, clock, catalog, evidence) as owner:
        primary = None
        try:
            yield owner
        except BaseException as error:
            primary = error
            raise
        finally:
            faults = []
            for original in owner.originals:
                try:
                    await original.aclose()
                except BaseException as error:
                    faults.append(error)
            cleanup = owner.record.cleanup
            if cleanup is not None:
                try:
                    slot = owner.record.status
                    assert slot is not None
                    if slot.attempt is not None:
                        owner.handoff.status_acknowledge(owner.record, slot.attempt.permit)
                    assert owner.record.lease is not None
                    owner.record.lease.suspend_body()
                    owner.handoff.status._suspend(slot)
                    signal = owner.record.producer_quiescent
                    assert signal is not None
                    if not signal.done():
                        signal.set_result(None)
                    assert cleanup.owner is not None
                    done, pending = await asyncio.wait((cleanup.owner,), timeout=WAIT_SECONDS)
                    assert done == {cleanup.owner} and not pending
                    assert cleanup.owner.result().error is not None
                except BaseException as error:
                    faults.append(error)
            if faults:
                if primary is None:
                    raise faults[0]
                # Invoke the built-in directly, never an exception override or repr.
                with suppress(BaseException):
                    BaseException.add_note(
                        primary, "Retained native resource drainage also failed."
                    )


async def _route(database, owner, *, consume=True):
    route = await _reserved_route(database, owner)
    permit = _seal(owner, route)
    adapter, originals = _adapter(database, owner)
    try:
        await _persist(adapter, owner, route, permit)
    finally:
        owner.originals.extend(originals)
    plan = ControlledSearchPlannedBranch(
        decision=WebModeDecision(
            schema_version="1.0",
            cloud_state="ONLINE_ALLOWED",
            web_mode="controlled",
            reason_code="validation_repository_fixture",
            reasoning_route_allowed=True,
            search_authorization=route,
        ),
        route=route,
        request_intent="synthetic bounded repository transition",
    )
    owner.handoff.publish_plan(owner.record, plan)
    assert owner.handoff.answer(route.turn_id, plan) is owner.record
    claim = None
    if consume:
        async with database.factory() as original:
            persisted, claim = await SqlSearchRouteAuthorizations().consume_for_adapter_in_uow(
                original, route.route_authorization_id, owner.clock.now()
            )
            assert persisted == route
            await original.commit()
    return route, claim


def _projections(db, household):
    current = db.exec_driver_sql(
        "SELECT operation_id,admission_sequence,revision,phase,validation_entered,"
        "reservation_id,route_authorization_id,receipt_id,cleanup_complete "
        "FROM search_status_current WHERE household_id=?",
        (household.bytes,),
    ).one()
    index = db.exec_driver_sql(
        "SELECT operation_id,admission_sequence,revision,phase,validation_entered,"
        "reservation_id,route_authorization_id,receipt_id "
        "FROM search_status_route_index WHERE household_id=?",
        (household.bytes,),
    ).one()
    assert tuple(current[:8]) == tuple(index)
    assert current[8] == 0
    return tuple(current), tuple(index)


async def _attempt(
    database, owner, permit, *, phase, validation, overrides=None, before=None, before_claim=None
):
    prior = _cursor(owner)
    repository = owner.repository
    original = database.factory()
    owner.originals.append(original)
    bound = False
    primary = None
    arguments = dict(
        key=permit._key,
        expected_revision=permit._expected_revision,
        phase=phase,
        validation_entered=validation,
        event=permit._event,
        ownership=permit,
    )
    arguments.update(overrides or {})
    try:
        async with original:
            owner.handoff.status_bind_transaction(owner.record, permit, original)
            bound = True
            if before_claim is not None:
                before_claim()

            def write(db):
                if before is not None:
                    before(db)
                revision = repository.transition_in_uow(db, **arguments)
                rows = _projections(db, permit._key.household_id)
                assert rows[0][:2] == (
                    permit._key.operation_id.bytes,
                    permit._key.admission_sequence,
                )
                assert rows[0][2:5] == (permit._expected_revision + 1, phase, int(validation))
                assert rows[0][5:8] == (
                    permit._sources.reservation_id.bytes,
                    permit._sources.route_authorization_id.bytes,
                    None,
                )
                return revision

            revision = await original.run_sync(write)
            assert revision == permit._expected_revision + 1
            assert _cursor(owner) == prior
            assert owner.handoff.status_acknowledge(owner.record, permit) == "unresolved"
            await original.commit()
            assert _cursor(owner) == prior
            assert owner.handoff.status_acknowledge(owner.record, permit) == "unresolved"
        # Full exit alone still cannot advance the loop-owned private cursor.
        assert _cursor(owner) == prior
    except BaseException as error:
        primary = error
        raise
    finally:
        if bound:
            try:
                acknowledgment = owner.handoff.status_acknowledge(owner.record, permit)
            except BaseException:
                if primary is None:
                    raise
                with suppress(BaseException):
                    BaseException.add_note(
                        primary, "Original transaction acknowledgment also failed."
                    )
    assert acknowledgment == "committed"
    assert original.transaction_outcome.state == "committed"
    assert original.transaction_outcome.exit_complete
    assert _cursor(owner) == (
        permit._key,
        permit._expected_revision + 1,
        phase,
        validation,
        False,
        permit._sources,
    )


async def _enter_first(database, owner):
    permit = owner.handoff.status_mutation(
        owner.record, event="first_pass_entered", sources=_cursor(owner)[5]
    )
    await _attempt(database, owner, permit, phase="first_pass", validation=False)
    return permit


async def _accounting(database, owner, route):
    now = owner.clock.now()
    evidence = owner.evidence

    def read(db):
        assert _require_issued_route_source_in_uow(db, route.route_authorization_id) == route
        return verify_search_accounting_in_uow(
            db,
            reservation_id=route.budget_reservation_id,
            household_id=route.household_id,
            turn_id=route.turn_id,
            route=route,
            budget_evidence=evidence,
            now=now,
        )

    async with database.factory() as original:
        result = await original.run_sync(read)
        await original.rollback()
    return result


async def _advance_accounting(database, owner, route, claim, stage="succeeded"):
    if stage == "claim_begun":
        return
    if stage == "unsent_released":
        await owner.guard._release_proven_unsent(route.budget_reservation_id, route.attempt_id)
        return
    await owner.guard.mark_sent(route.budget_reservation_id, route.attempt_id)
    if stage == "marked_sent":
        return
    calls = ProviderCallRepository(
        database.factory,
        owner.clock,
        RedactionReceiptRepository(database.factory, owner.clock),
        evidence=owner.evidence,
    )
    await calls.mark_network_invocation_starting(claim.provider_call_id)
    if stage == "network_unsettled":
        return
    outcome = stage if stage in {"failed", "cancelled", "ambiguous"} else "succeeded"
    usage = None
    if outcome == "succeeded":
        usage = owner.evidence.attest_provider_usage(
            call_id=claim.provider_call_id,
            route=route,
            category="web_search",
            accounting_basis="provider_reported_exact",
            billable_usage=WebSearchUsageUnits(
                category="web_search", input_tokens=1, output_tokens=1, web_search_calls=1
            ),
            provider_response_identifier="resp_repository_validation",
        )
    await calls.finish(claim.provider_call_id, outcome, route, usage)
    if stage == "finished_unsettled":
        return
    settlement = await owner.guard.settle(
        BudgetSettlementRequest(
            reservation_id=route.budget_reservation_id, attempt_id=route.attempt_id
        )
    )
    assert settlement.reservation_id == route.budget_reservation_id
    assert settlement.conservative_estimate_used is (outcome != "succeeded")


async def _validation_sources(database, owner, route):
    now = owner.clock.now()
    evidence = owner.evidence

    def read(db):
        assert _require_issued_route_source_in_uow(db, route.route_authorization_id) == route
        proof = verify_search_accounting_in_uow(
            db,
            reservation_id=route.budget_reservation_id,
            household_id=route.household_id,
            turn_id=route.turn_id,
            route=route,
            budget_evidence=evidence,
            now=now,
        )
        assert (proof.reservation_state, proof.transport_phase, proof.provider_call_outcome) == (
            "settled",
            "finished",
            "succeeded",
        )
        assert proof.provider_call_id is not None and proof.cost_ledger_id is not None
        assert proof.settled_at is not None
        assert (
            verify_persisted_search_receipt_in_uow(
                db, route=route, budget_evidence=evidence, now=now
            )
            is None
        )
        return proof.provider_call_id, proof.cost_ledger_id

    async with database.factory() as original:
        call_id, ledger_id = await original.run_sync(read)
        await original.rollback()
    return _SourceIds(
        reservation_id=route.budget_reservation_id,
        route_authorization_id=route.route_authorization_id,
        provider_call_id=call_id,
        cost_ledger_id=ledger_id,
    )


async def _settled(database, owner):
    route, claim = await _route(database, owner)
    await _enter_first(database, owner)
    await _advance_accounting(database, owner, route, claim)
    return route, await _validation_sources(database, owner, route)


async def _donor(database, clock, catalog, evidence):
    # Foreign mismatch IDs have actual retained producer sources, never fake rows.
    async with _lifetime(database, clock, catalog, evidence) as owner:
        _, sources = await _settled(database, owner)
        return sources


async def _target(database, owner, event_name):
    if event_name == "first_pass_entered":
        route, _ = await _route(database, owner)
        return route, _cursor(owner)[5], "first_pass", False
    route, sources = await _settled(database, owner)
    return route, sources, "validating", True


async def test_genuine_consumed_first_pass_then_settled_validation_is_atomic(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        route, claim = await _route(database, owner)
        proof = await _accounting(database, owner, route)
        assert (proof.reservation_state, proof.transport_phase, proof.provider_call_outcome) == (
            "reserved",
            "claim_begun",
            "started",
        )
        assert proof.provider_call_id == claim.provider_call_id and proof.cost_ledger_id is None
        first = await _enter_first(database, owner)
        assert _cursor(owner)[1] == 4
        await _advance_accounting(database, owner, route, claim)
        sources = await _validation_sources(database, owner, route)
        permit = owner.handoff.status_mutation(
            owner.record, event="validation_entered", sources=sources
        )
        assert (permit._key, permit._expected_revision) == (first._key, 4)
        await _attempt(database, owner, permit, phase="validating", validation=True)
        repository = owner.repository

        def verify_selected(db):
            # Repository evidence stays in the worker; native run_sync accepts
            # only its existing closed data-result vocabulary across the boundary.
            selected = repository.select_in_uow(db, household_id=route.household_id)
            assert selected is not None
            assert (selected.revision, selected.phase, selected.validation_entered) == (
                5,
                "validating",
                True,
            )
            assert (
                selected.reservation_id,
                selected.route_authorization_id,
                selected.provider_call_id,
                selected.cost_ledger_id,
            ) == (
                sources.reservation_id,
                sources.route_authorization_id,
                sources.provider_call_id,
                sources.cost_ledger_id,
            )
            assert selected.search_receipt_id is None and selected.decision_audit_receipt_id is None

        async with database.factory() as original:
            await original.run_sync(verify_selected)
            await original.rollback()


@pytest.mark.parametrize("bad", ("prior_phase", "no_route", "reservation", "route"))
async def test_first_pass_invalid_issuance_never_writes(
    database,
    route_clock,
    catalog,
    budget_evidence,
    bad,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        if bad == "prior_phase":
            await _ready(database, owner)
        elif bad == "no_route":
            await _reserved_route(database, owner)
        else:
            await _route(database, owner)
        sources = _cursor(owner)[5]
        if bad in {"reservation", "route"}:
            field = "reservation_id" if bad == "reservation" else "route_authorization_id"
            sources = replace(sources, **{field: uuid4()})
        before, prior = await _snapshot(database), _cursor(owner)
        with _sql(database) as statements, pytest.raises(PermissionError):
            owner.handoff.status_mutation(owner.record, event="first_pass_entered", sources=sources)
        assert _writes(statements) == []
        assert await _snapshot(database) == before and _cursor(owner) == prior


@pytest.mark.parametrize("event_name", ("first_pass_entered", "validation_entered"))
@pytest.mark.parametrize("bad", ("key", "revision", "copied_token", "foreign_task"))
async def test_captured_owner_and_fence_reject_without_writes(
    database,
    route_clock,
    catalog,
    budget_evidence,
    event_name,
    bad,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        _, sources, phase, validation = await _target(database, owner, event_name)
        permit = owner.handoff.status_mutation(owner.record, event=event_name, sources=sources)
        overrides = {}
        if bad == "key":
            overrides["key"] = replace(permit._key, operation_id=uuid4())
        elif bad == "revision":
            overrides["expected_revision"] = permit._expected_revision + 1
        supplied = copy(permit) if bad == "copied_token" else permit
        before, prior = await _snapshot(database), _cursor(owner)
        with _sql(database) as statements:
            if bad == "foreign_task":
                task = asyncio.create_task(
                    _attempt(database, owner, supplied, phase=phase, validation=validation)
                )
                try:
                    done, pending = await asyncio.wait((task,), timeout=WAIT_SECONDS)
                    assert done == {task} and not pending
                    with pytest.raises(PermissionError):
                        task.result()
                finally:
                    if not task.done():
                        task.cancel()
                    done, pending = await asyncio.wait((task,), timeout=WAIT_SECONDS)
                    assert done == {task} and not pending
                    if not task.cancelled():
                        task.exception()
            else:
                with pytest.raises(PermissionError):
                    await _attempt(
                        database,
                        owner,
                        supplied,
                        phase=phase,
                        validation=validation,
                        overrides=overrides,
                    )
        assert _writes(statements) == []
        assert await _snapshot(database) == before and _cursor(owner) == prior


@pytest.mark.parametrize("event_name", ("first_pass_entered", "validation_entered"))
async def test_real_close_before_worker_claim_fences_transition(
    database,
    route_clock,
    catalog,
    budget_evidence,
    event_name,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        _, sources, phase, validation = await _target(database, owner, event_name)
        permit = owner.handoff.status_mutation(owner.record, event=event_name, sources=sources)
        before, prior = await _snapshot(database), _cursor(owner)
        with _sql(database) as statements, pytest.raises(PermissionError):
            await _attempt(
                database,
                owner,
                permit,
                phase=phase,
                validation=validation,
                before_claim=lambda: owner.handoff._request(owner.record, "error"),
            )
        assert _writes(statements) == []
        assert await _snapshot(database) == before and _cursor(owner) == prior


@pytest.mark.parametrize(
    "stage",
    (
        "outstanding",
        "claim_begun",
        "marked_sent",
        "network_unsettled",
        "finished_unsettled",
        "failed",
        "cancelled",
        "ambiguous",
        "unsent_released",
    ),
)
async def test_validation_rejects_actual_incomplete_or_non_success_accounting(
    database,
    route_clock,
    catalog,
    budget_evidence,
    stage,
):
    donor = await _donor(database, route_clock, catalog, budget_evidence)
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        route, claim = await _route(database, owner, consume=stage != "outstanding")
        if stage != "outstanding":
            await _enter_first(database, owner)
            await _advance_accounting(database, owner, route, claim, stage)
        proof = await _accounting(database, owner, route)
        expected = {
            "outstanding": ("reserved", "not_claimed", None),
            "claim_begun": ("reserved", "claim_begun", "started"),
            "marked_sent": ("sent", "marked_sent", "started"),
            "network_unsettled": ("sent", "network_invocation_starting", "started"),
            "finished_unsettled": ("sent", "finished", "succeeded"),
            "failed": ("settled", "finished", "failed"),
            "cancelled": ("settled", "finished", "cancelled"),
            "ambiguous": ("settled", "finished", "ambiguous"),
            "unsent_released": ("released", "finished", "cancelled"),
        }[stage]
        assert (
            proof.reservation_state,
            proof.transport_phase,
            proof.provider_call_outcome,
        ) == expected
        sources = _SourceIds(
            reservation_id=route.budget_reservation_id,
            route_authorization_id=route.route_authorization_id,
            provider_call_id=proof.provider_call_id or donor.provider_call_id,
            cost_ledger_id=proof.cost_ledger_id or donor.cost_ledger_id,
        )
        before, prior = await _snapshot(database), _cursor(owner)
        with _sql(database) as statements, pytest.raises(PermissionError):
            permit = owner.handoff.status_mutation(
                owner.record, event="validation_entered", sources=sources
            )
            await _attempt(database, owner, permit, phase="validating", validation=True)
        assert _writes(statements) == []
        assert await _snapshot(database) == before and _cursor(owner) == prior


@pytest.mark.parametrize(
    "field",
    (
        "reservation_id",
        "route_authorization_id",
        "provider_call_id",
        "cost_ledger_id",
    ),
)
async def test_validation_rejects_each_foreign_genuine_source_id(
    database,
    route_clock,
    catalog,
    budget_evidence,
    field,
):
    donor = await _donor(database, route_clock, catalog, budget_evidence)
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        _, sources = await _settled(database, owner)
        sources = replace(sources, **{field: getattr(donor, field)})
        before, prior = await _snapshot(database), _cursor(owner)
        with _sql(database) as statements, pytest.raises(PermissionError):
            permit = owner.handoff.status_mutation(
                owner.record, event="validation_entered", sources=sources
            )
            await _attempt(database, owner, permit, phase="validating", validation=True)
        assert _writes(statements) == []
        assert await _snapshot(database) == before and _cursor(owner) == prior


async def test_validation_rejects_unexpected_receipt_key_without_fabricating_a_receipt(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        route, sources = await _settled(database, owner)
        permit = owner.handoff.status_mutation(
            owner.record, event="validation_entered", sources=sources
        )
        # Negative SQL corruption only: deliberately not a successful receipt.
        updated_at = utc_storage(owner.clock.now())

        def insert_corrupt(db):
            db.exec_driver_sql(
                "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
                (f"search.receipt.{route.turn_id}", "{}", updated_at),
            )

        async with database.factory() as original:
            await original.run_sync(insert_corrupt)
            await original.commit()
        before, prior = await _snapshot(database), _cursor(owner)
        with _sql(database) as statements, pytest.raises(PermissionError):
            await _attempt(database, owner, permit, phase="validating", validation=True)
        assert _writes(statements) == []
        assert await _snapshot(database) == before and _cursor(owner) == prior


@pytest.mark.parametrize("event_name", ("first_pass_entered", "validation_entered"))
@pytest.mark.parametrize("fault", ("current_zero", "index_zero", "index_abort"))
async def test_real_sql_fault_rolls_back_both_and_same_token_retry_keeps_fence(
    database,
    route_clock,
    catalog,
    budget_evidence,
    event_name,
    fault,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        _, sources, phase, validation = await _target(database, owner, event_name)
        permit = owner.handoff.status_mutation(owner.record, event=event_name, sources=sources)
        fence = (permit._key, permit._expected_revision, permit._sources)
        before, prior = await _snapshot(database), _cursor(owner)
        table = "search_status_current" if fault == "current_zero" else "search_status_route_index"
        action = "IGNORE" if fault.endswith("zero") else "ABORT, 'held index fault'"

        def inject(db):
            # Real SQLite faults inside this same original transaction. Rollback
            # removes this trigger as well as any first projection UPDATE.
            db.exec_driver_sql(
                f"CREATE TRIGGER held_validation_fault BEFORE UPDATE ON {table} "
                f"BEGIN SELECT RAISE({action}); END"
            )

        observed = []

        def after(connection, cursor, statement, parameters, context, executemany):
            normalized = " ".join(statement.upper().split())
            if normalized.startswith("UPDATE SEARCH_STATUS_"):
                observed.append((normalized.split()[1], cursor.rowcount))

        event.listen(database.engine, "after_cursor_execute", after)
        try:
            with pytest.raises((PermissionError, DBAPIError)):
                await _attempt(
                    database, owner, permit, phase=phase, validation=validation, before=inject
                )
        finally:
            event.remove(database.engine, "after_cursor_execute", after)
        if fault == "current_zero":
            assert observed == [("SEARCH_STATUS_CURRENT", 0)]
        elif fault == "index_zero":
            assert observed == [("SEARCH_STATUS_CURRENT", 1), ("SEARCH_STATUS_ROUTE_INDEX", 0)]
        else:
            assert observed == [("SEARCH_STATUS_CURRENT", 1)]
        original = owner.originals[-1]
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete
        assert owner.handoff.status_acknowledge(owner.record, permit) == "rolled_back"
        assert await _snapshot(database) == before and _cursor(owner) == prior
        async with database.factory() as read:
            trigger = await read.run_sync(
                lambda db: db.exec_driver_sql(
                    "SELECT name FROM sqlite_master WHERE type='trigger' "
                    "AND name='held_validation_fault'"
                ).scalar_one_or_none()
            )
            await read.rollback()
        assert trigger is None
        owner.handoff.status_retry(owner.record, permit)
        assert (permit._key, permit._expected_revision, permit._sources) == fence
        await _attempt(database, owner, permit, phase=phase, validation=validation)
        assert (permit._key, permit._expected_revision, permit._sources) == fence


@pytest.mark.parametrize("phase", ("first_pass", "validating"))
@pytest.mark.parametrize("change", ("none", "validation_bit", "source", "phase_jump"))
async def test_active_refresh_preserves_exact_phase_validation_and_sources(
    database,
    route_clock,
    catalog,
    budget_evidence,
    phase,
    change,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        if phase == "first_pass":
            await _route(database, owner)
            await _enter_first(database, owner)
        else:
            _, sources = await _settled(database, owner)
            entered = owner.handoff.status_mutation(
                owner.record, event="validation_entered", sources=sources
            )
            await _attempt(database, owner, entered, phase=phase, validation=True)
        prior, before = _cursor(owner), await _snapshot(database)
        sources = prior[5]
        if change == "source":
            sources = replace(sources, route_authorization_id=uuid4())
        next_phase = phase
        if change == "phase_jump":
            next_phase = "validating" if phase == "first_pass" else "first_pass"
        validation = not prior[3] if change == "validation_bit" else prior[3]

        async def refresh():
            permit = owner.handoff.status_mutation(
                owner.record, event="active_phase_refresh", sources=sources
            )
            await _attempt(database, owner, permit, phase=next_phase, validation=validation)

        if change == "none":
            await refresh()
            assert _cursor(owner) == (prior[0], prior[1] + 1, *prior[2:])
        else:
            with _sql(database) as statements, pytest.raises(PermissionError):
                await refresh()
            assert _writes(statements) == []
            assert await _snapshot(database) == before and _cursor(owner) == prior


@pytest.mark.parametrize("event_name", ("first_pass_entered", "validation_entered"))
@pytest.mark.parametrize("drift", ("current", "index", "source"))
async def test_negative_sql_drift_is_rejected_without_observer_repair(
    database,
    route_clock,
    catalog,
    budget_evidence,
    event_name,
    drift,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        route, sources, phase, validation = await _target(database, owner, event_name)
        permit = owner.handoff.status_mutation(owner.record, event=event_name, sources=sources)

        def corrupt(db):
            if drift == "source":
                result = db.exec_driver_sql(
                    "UPDATE runtime_settings SET value_json='{}' WHERE key=?",
                    (SqlSearchRouteAuthorizations._key(route.route_authorization_id),),
                )
            else:
                table = (
                    "search_status_current" if drift == "current" else "search_status_route_index"
                )
                result = db.exec_driver_sql(
                    f"UPDATE {table} SET revision=revision+1 WHERE household_id=?",
                    (route.household_id.bytes,),
                )
            assert result.rowcount == 1

        async with database.factory() as original:
            await original.run_sync(corrupt)
            await original.commit()
        before, prior = await _snapshot(database), _cursor(owner)
        with _sql(database) as statements, pytest.raises(PermissionError):
            await _attempt(database, owner, permit, phase=phase, validation=validation)
        assert _writes(statements) == []
        assert await _snapshot(database) == before and _cursor(owner) == prior
