from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from copy import copy
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from tuntun_contracts.identity import IdentityDecision, IdentityStatus
from tuntun_core.bootstrap.container import _ProductionSearchTurnAuthorityProvider
from tuntun_core.services.context_builder import ContextBuilder
from tuntun_core.services.persona_builder import PersonaBuilder
from tuntun_core.services.personalized_turn_context import (
    PersonalizedTurnContextProvider,
    SessionLanguageRegistry,
    TranscribedTurn,
)
from tuntun_core.services.privacy.operation_lifetime import CoverageFaultCode
from tuntun_core.services.search.workflow import ControlledSearchWorkflow
from tuntun_core.services.sessions.manager import SessionManager
from tuntun_core.services.sessions.turn_coordinator import (
    CoordinatorState,
    SafetyBlockedError,
    TurnCoordinator,
)
from tuntun_core.workflows.conversation import OfflineOnlyBranch

from tests.fixtures.search_answer_path import answer_fixture
from tests.integration.api.test_guest_bootstrap import _Budget, _Reachy
from tests.integration.search.test_production_search_subject_read import _seed_job
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


class _NoDispatch:
    def __init__(self, fixture):
        self.fixture = fixture

    def build_for(self, **kwargs):
        raise AssertionError("binding test cannot construct provider execution")


class _Identity:
    def __init__(self, decision):
        self.decision = decision
        self.calls = 0

    async def require_current_for_turn(self, turn_id):
        self.calls += 1
        return self.decision


class _Profiles:
    def __init__(self, inner):
        self.inner = inner
        self.calls = []
        self.after_projection = lambda: None
        self.hold = False
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def get_persona_projection(self, household, subject, now):
        self.calls.append(subject)
        result = await self.inner.get_persona_projection(household, subject, now)
        self.after_projection()
        if self.hold:
            self.entered.set()
            await self.release.wait()
        return result


def _verified(subject, now):
    return IdentityDecision(
        status=IdentityStatus.VERIFIED,
        subject_id=subject,
        reason_code="synthetic-trusted-composition",
        expires_at=now + timedelta(seconds=30),
    )


@asynccontextmanager
async def binding_case(database, route_clock, catalog, budget_evidence):
    async def forbidden(payload):
        raise AssertionError("binding test cannot dispatch a provider request")

    async with answer_fixture(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=forbidden,
        orchestrators=_NoDispatch,
        subject_mode="unprepared",
    ) as f:
        assert f.capture is None and f.provider_context is None
        assert f.bridge._subject_source is None and f.bridge._subject_preparation is None
        # Retire only the fixture's genuine empty admission before the real
        # manager opens a new turn under the same max_turns=1 tracker.
        assert f.workflow._handoff.current is None and f.bridge._slot is None
        fixture_binding = f.tracker.require_active_turn(
            household_id=f.admission.household_id, turn_id=f.admission.turn_id
        )
        f.tracker.seal_turn(fixture_binding).require_drained()
        f.tracker.retire_turn(fixture_binding)
        sessions = SessionManager(
            TurnCoordinator(
                _Budget(),
                _Reachy(),
                f.clock,
                privacy_authority=f.privacy,
                operations=f.tracker,
            )
        )
        admission = await sessions.open(f.adult.household_id, uuid4(), context_session_id=uuid4())
        identity = _Identity(_verified(f.adult.id, f.clock.now()))
        profiles = _Profiles(f.identity_services.profiles)
        source = _ProductionSearchTurnAuthorityProvider(
            sessions=sessions,
            identity=identity,
            profiles=profiles,
            uow_factory=database.factory,
            privacy_authority=f.privacy,
            consent_evidence=f.identity_services.consent_evidence,
            clock=f.clock,
            status=f.bridge,
        )
        f.bridge._configure_subject_source(source)
        provider = PersonalizedTurnContextProvider(
            sessions,
            identity,
            profiles,
            SessionLanguageRegistry(),
            ContextBuilder(PersonaBuilder.from_directory(Path("prompts"))),
            f.clock,
            search_subjects=source,
        )
        sessions.register_session_ended_handler(provider.on_session_ended)
        old = f.workflow
        workflow = ControlledSearchWorkflow(
            operations=f.tracker,
            resolve_admission=lambda turn: sessions.active,
            authority_provider=source,
            intent_builder=old._intent_builder,
            mode_policy=old._mode_policy,
            adapter_authorizer=old._adapter_authorizer,
            orchestrator_factory=old._orchestrator_factory,
            citation_registries=old._citation_registries,
            route_lifecycle=old._route_lifecycle,
            first_pass_wire_body_builder=old._first_pass_wire_body_builder,
            commitment_root=old._commitment_root,
            request_commitment_key_id=old._request_commitment_key_id,
            uow_factory=database.factory,
            status=f.bridge,
            status_repository=f.repository,
        )
        f.admission = admission
        f.workflow = workflow
        case = SimpleNamespace(
            f=f,
            sessions=sessions,
            identity=identity,
            profiles=profiles,
            source=source,
            provider=provider,
            workflow=workflow,
            admission=admission,
        )
        try:
            yield case
        finally:
            provider.on_turn_ended(admission.turn_id)
            record = workflow._handoff.current
            if record is not None and record.lease is not None:
                # No positive durable cleanup assertion. This test-owned body
                # performs no provider execution and every original is terminal.
                assert record.status.attempt is None or record.status.attempt.original is None
                record.lease.finish_body()
                record.lease = None
            async with asyncio.timeout(10):
                await sessions.finish(admission.turn_id)


async def _prepare(case):
    return await case.provider.prepare(
        case.admission.turn_id, TranscribedTurn("current synthetic weather", "en")
    )


class _AdmissionObserved(RuntimeError):
    pass


async def test_persona_a_and_actual_start_keep_a_when_identity_changes_to_b(
    database, route_clock, catalog, budget_evidence, monkeypatch
):
    observed = []
    cleanup_owners = []
    observed_expected_failure = False
    # This case intentionally fails after real start and invokes the fixture's
    # genuine unavailable-resource cleanup. Only this case expects blocked finish.
    with pytest.raises(
        SafetyBlockedError, match="^turn_safety_blocked:provider_operations_unproven$"
    ):
        async with binding_case(database, route_clock, catalog, budget_evidence) as c:
            context = await _prepare(c)
            captured = c.f.bridge._subject_for_context(c.admission.turn_id, context)
            assert captured.subject_id == c.f.adult.id
            assert c.profiles.calls == [c.f.adult.id]
            c.identity.decision = _verified(uuid4(), c.f.clock.now())
            original_close = c.workflow._route_lifecycle.close_owned_turn

            async def observe_real_cleanup(**kwargs):
                cleanup_owners.append(kwargs["cleanup"])
                await original_close(**kwargs)

            async def stop_after_start(turn, actual_context, record, authority):
                assert actual_context is context
                assert record.status.cursor.phase == "deciding"
                assert record.status.start._subject is captured
                assert authority.subject_id == captured.subject_id
                assert (
                    authority.subject_authority_generation == captured.subject_authority_generation
                )
                observed.append(authority)
                raise _AdmissionObserved("real original start observed")

            monkeypatch.setattr(
                c.workflow._route_lifecycle, "close_owned_turn", observe_real_cleanup
            )
            monkeypatch.setattr(c.workflow, "_decide", stop_after_start)
            with pytest.raises(_AdmissionObserved):
                await c.workflow.decide(c.admission.turn_id, context)
            observed_expected_failure = True
    assert observed_expected_failure
    assert len(observed) == 1 and c.identity.calls == 1
    assert c.f.bridge._subject_preparation is None
    assert len(cleanup_owners) == 1
    cleanup = cleanup_owners[0]
    assert cleanup.owner is not None and cleanup.owner.done()
    assert cleanup.settlement.done()
    error = cleanup.owner.result().error
    assert type(error) is AssertionError
    assert str(error) == "these fixtures never claim resource cleanup"
    assert cleanup.settlement.result().error is error
    record = c.workflow._handoff.current
    assert record.phase == "CLEANUP_FAILED" and record.lease is None
    assert record.cleanup is None and record.producer_quiescent is None
    assert c.f.tracker._fault is CoverageFaultCode.CLEANUP_REQUEST_FAILED
    assert len(observed) == 1
    coordinator = c.sessions._coordinator
    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
    assert c.f.tracker._fault is CoverageFaultCode.CLEANUP_REQUEST_FAILED
    assert all(task.done() for task in coordinator._background)
    assert all(task.done() for task in coordinator._cancelling.values())
    assert all(task.done() for task in c.sessions._operations.values())


@pytest.mark.parametrize("case", ("copy", "replace", "expired"))
async def test_copied_replaced_or_expired_context_never_creates_status(
    database, route_clock, catalog, budget_evidence, case
):
    async with binding_case(database, route_clock, catalog, budget_evidence) as c:
        context = await _prepare(c)
        if case == "copy":
            supplied = copy(context)
        elif case == "replace":
            supplied = replace(context)
        else:
            supplied = context
            c.f.clock.advance(31)
        before = await _snapshot(database)
        assert type(await c.workflow.decide(c.admission.turn_id, supplied)) is OfflineOnlyBranch
        assert c.workflow._handoff.current is None
        assert await _snapshot(database) == before
        assert c.identity.calls == 1


async def test_deliberate_guest_remains_guest_without_second_identity_observation(
    database, route_clock, catalog, budget_evidence
):
    async with binding_case(database, route_clock, catalog, budget_evidence) as c:
        c.identity.decision = IdentityDecision(
            status=IdentityStatus.UNKNOWN,
            subject_id=None,
            reason_code="deliberate-guest",
            expires_at=c.f.clock.now() + timedelta(seconds=30),
        )
        context = await _prepare(c)
        subject = c.f.bridge._subject_for_context(c.admission.turn_id, context)
        c.identity.decision = _verified(c.f.adult.id, c.f.clock.now())
        assert subject.kind == "guest" and subject.subject_id is None
        assert subject.subject_authority_generation is None and c.profiles.calls == []
        record = c.workflow._handoff.begin(c.admission.turn_id, provider_context=context)
        await c.workflow._start_status(record, ownership=c.workflow._handoff.status_start(record))
        assert record.status.start._subject is subject and c.identity.calls == 1
        with pytest.raises(PermissionError):
            c.workflow._handoff.begin(c.admission.turn_id, provider_context=context)
        assert c.f.bridge._subject_preparation is None


@pytest.mark.parametrize("case", ("generation", "delete", "expiry_after_begin"))
async def test_original_start_writer_denies_stale_capture_without_projection_or_watermark(
    database, route_clock, catalog, budget_evidence, case
):
    async with binding_case(database, route_clock, catalog, budget_evidence) as c:
        context = await _prepare(c)
        record = c.workflow._handoff.begin(c.admission.turn_id, provider_context=context)
        permit = c.workflow._handoff.status_start(record)
        if case == "generation":
            async with database.factory() as original:
                await original.run_sync(lambda tx: _advance_subject_generation(tx, c.f.adult.id))
                await original.commit()
            message = "search_subject_binding_stale"
        elif case == "delete":
            await _seed_job(c.f, subject_id=c.f.adult.id, state="open", expired=True)
            message = "search_subject_deletion_pending"
        else:
            c.f.clock.advance(31)
            message = "search_subject_binding_expired_or_mismatched"
        before = await _snapshot(database)
        with pytest.raises(PermissionError, match=f"^{message}$"):
            await c.workflow._start_status(record, ownership=permit)
        assert record.status.acknowledgment == "rolled_back"
        assert record.status.cursor is None
        assert await _snapshot(database) == before
        assert permit._subject.subject_id == c.f.adult.id
        assert permit._subject.subject_authority_generation == 1
        c.provider.on_turn_ended(c.admission.turn_id)
        assert record.status.start is permit and permit._subject is not None


def _advance_subject_generation(tx, subject):
    tx.exec_driver_sql(
        "UPDATE subjects SET authority_generation=authority_generation+1 WHERE id=?",
        (str(subject),),
    )


@pytest.mark.parametrize("decision", (None, "malformed"))
async def test_unknown_object_is_not_guest_and_preparation_is_released(
    database, route_clock, catalog, budget_evidence, decision
):
    async with binding_case(database, route_clock, catalog, budget_evidence) as c:
        c.identity.decision = decision
        with pytest.raises(PermissionError, match="search_identity_unavailable"):
            await _prepare(c)
        assert c.f.bridge._subject_preparation is None
        assert c.workflow._handoff.current is None


async def test_lease_exit_cancellation_releases_the_exact_bound_preparation(
    database, route_clock, catalog, budget_evidence, monkeypatch
):
    async with binding_case(database, route_clock, catalog, budget_evidence) as c:
        original_lease = SessionManager.active_context_lease

        @asynccontextmanager
        async def cancel_at_exit(manager, turn):
            async with original_lease(manager, turn) as session:
                yield session
            # Real lease has exited. Inject cancellation at the surrounding
            # exit boundary without leaking a real manager lease counter.
            raise asyncio.CancelledError()

        with monkeypatch.context() as fault:
            fault.setattr(SessionManager, "active_context_lease", cancel_at_exit)
            with pytest.raises(asyncio.CancelledError):
                await _prepare(c)
        assert c.f.bridge._subject_preparation is None
        assert c.sessions._context_leases == {}
