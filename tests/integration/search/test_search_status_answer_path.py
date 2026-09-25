"""Owned answer-path ordering and receipts with bounded local response/reasoner leaves."""

import pytest
from tuntun_contracts.search import SearchAnswer
from tuntun_core.bootstrap.container import _ProductionSearchTurnAuthorityProvider
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.personalized_turn_context import ActiveSessionContext
from tuntun_core.services.search.normalizer import SourceNormalizer
from tuntun_core.services.search.operation_handoff import _SearchOperationClosed
from tuntun_core.services.search.receipts import (
    ControlledSearchReceiptStore,
    verify_search_accounting_in_uow,
)
from tuntun_core.services.search.source_gate import SourceGate
from tuntun_core.services.search.two_pass import TwoPassSearchOrchestrator
from tuntun_core.services.sessions.manager import SessionManager
from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator
from tuntun_core.workflows.conversation import ControlledSearchPlannedBranch

from tests.fixtures.search_answer_capture_observation import _observed_answer_fixture
from tests.fixtures.search_answer_direct_capture_probe import (
    _read_completed_answer,
    run_capture_child,
)
from tests.fixtures.search_answer_path import _provider_context, answer_fixture
from tests.integration.search.test_openai_search_adapter import provider_response
from tests.integration.search.test_search_status_budget_writes import database, route_clock

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


class _ObservedDispatch(RuntimeError):
    pass


class _ObservedValidation(RuntimeError):
    pass


class _Unreachable:
    async def answer(self, request):
        raise AssertionError("bounded validation must stop before reasoning")

    async def record(self, draft):
        raise AssertionError("bounded validation must stop before receipt")


class _ValidationFactory:
    def __init__(self, fixture):
        self.fixture = fixture

    def build_for(self, *, planned, citations):
        f = self.fixture

        class Resolver:
            async def resolve(self, hostname, port):
                return ("93.184.216.34",)

        return TwoPassSearchOrchestrator(
            search=f.adapter,
            source_gate=SourceGate(Resolver()),
            normalizer=SourceNormalizer(commitment_root=b"n" * 32, key_id="normalizer-v1"),
            citations=citations,
            reasoner=_Unreachable(),
            receipts=_Unreachable(),
            uow_factory=f.database.factory,
            budget_evidence=f.evidence,
            clock=f.clock,
            status_repository=f.repository,
        )


class _Dispatch:
    def __init__(self, fixture):
        self.fixture = fixture

    def build_for(self, **kwargs):
        return self

    async def run(self, *, request, **kwargs):
        return await self.fixture.adapter.search(request)


class _ReceiptFactory:
    def __init__(self, fixture, branch):
        self.fixture, self.branch = fixture, branch

    def build_for(self, *, planned, citations):
        f, branch = self.fixture, self.branch

        class Resolver:
            async def resolve(self, hostname, port):
                return ("127.0.0.1",) if branch == "no_sources" else ("93.184.216.34",)

        class Reasoner:
            async def answer(self, request):
                return SearchAnswer(
                    schema_version="1.0",
                    answer_text="Verified synthetic fact.",
                    citation_ids=("unknown-citation",)
                    if branch == "bad_citation"
                    else (request.excerpts[0].citation_id,),
                )

        f.receipts = ControlledSearchReceiptStore(
            uow_factory=f.database.factory,
            routes=f.routes,
            clock=f.clock,
            budget_evidence=f.evidence,
            commitment_root=b"r" * 32,
            commitment_key_id="answer-receipt-v1",
            status=f.bridge._worker_facet(),
            status_repository=f.repository,
        )
        return TwoPassSearchOrchestrator(
            search=f.adapter,
            source_gate=SourceGate(Resolver()),
            normalizer=SourceNormalizer(commitment_root=b"n" * 32, key_id="normalizer-v1"),
            citations=citations,
            reasoner=Reasoner(),
            receipts=f.receipts,
            uow_factory=f.database.factory,
            budget_evidence=f.evidence,
            clock=f.clock,
            status_repository=f.repository,
        )


async def test_genuine_policy_review_crosses_native_read_boundary(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async def forbidden(payload):
        raise AssertionError("review read cannot dispatch")

    async with answer_fixture(
        database, route_clock, catalog, budget_evidence, invoke=forbidden, orchestrators=_Dispatch
    ) as fixture:
        review = await fixture.policy_reviews.require_current(
            "openai", "gpt-5.6-sol", "web_search", route_clock.now()
        )
        assert review.review_version == 1


async def test_genuine_subject_projection_crosses_native_read_boundary(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async def forbidden(payload):
        raise AssertionError("subject read cannot dispatch")

    class UnusedIdentity:
        async def require_current_for_turn(self, turn_id):
            raise AssertionError("private subject regression establishes no identity context")

    async with answer_fixture(
        database, route_clock, catalog, budget_evidence, invoke=forbidden, orchestrators=_Dispatch
    ) as fixture:
        # Real manager/coordinator objects; this narrow private boundary does not
        # claim session admission, current identity, or physical-device behavior.
        sessions = SessionManager(
            TurnCoordinator(
                fixture.guard,
                object(),
                fixture.clock,
                privacy_authority=fixture.privacy,
                operations=fixture.tracker,
            )
        )
        authority = _ProductionSearchTurnAuthorityProvider(
            sessions=sessions,
            identity=UnusedIdentity(),
            profiles=fixture.identity_services.profiles,
            uow_factory=fixture.database.factory,
            privacy_authority=fixture.privacy,
            consent_evidence=fixture.identity_services.consent_evidence,
            clock=fixture.clock,
        )
        context = ActiveSessionContext(
            id=fixture.admission.context_session_id,
            household_id=fixture.adult.household_id,
        )
        assert await authority._subject_authority(
            context,
            fixture.adult.id,
            fixture.clock.now(),
        ) == (ProfileClass.ADULT, 1)


async def test_actual_dispatch_requires_acknowledged_first_pass(tmp_path):
    run_capture_child(tmp_path, "dispatch")


async def _run_actual_dispatch_requires_acknowledged_first_pass(
    database,
    route_clock,
    catalog,
    budget_evidence,
    *,
    subject_mode="unprepared",
    capture_evidence=None,
):
    assert subject_mode in {"unprepared", "captured"}
    fixture_scope = answer_fixture if subject_mode == "unprepared" else _observed_answer_fixture
    fixture_options = {"subject_mode": "captured"} if subject_mode == "captured" else {}
    seen = []

    async def invoke(payload):
        record = fixture.workflow._handoff.current
        slot = record.status
        seen.append(slot.cursor.phase)
        assert slot.cursor.phase == "first_pass", "dispatch preceded first-pass acknowledgment"
        assert slot.attempt is None
        assert slot.acknowledgment == "committed"
        assert slot.acknowledged._event == "first_pass_entered"
        raise _ObservedDispatch("bounded transport observation complete")

    async with fixture_scope(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=invoke,
        orchestrators=_Dispatch,
        **fixture_options,
    ) as fixture:
        if capture_evidence is not None:
            capture_evidence["fixture"] = fixture
        context = fixture.provider_context if subject_mode == "captured" else _provider_context()
        plan = await fixture.workflow.decide(fixture.admission.turn_id, context)
        assert type(plan) is ControlledSearchPlannedBranch, plan
        with pytest.raises(_ObservedDispatch) as stopped:
            await fixture.workflow.answer(fixture.admission.turn_id, plan)
        assert seen == ["first_pass"]
        # Real finish clears the cleanup handle; retain its actual failed disposition.
        record = fixture.workflow._handoff.current
        assert record.phase == "CLEANUP_FAILED" and record.lease is None
        assert "additional search cleanup failure: AssertionError" in stopped.value.__notes__
        if capture_evidence is not None:
            record = fixture.workflow._handoff.current
            slot = record.status
            capture_evidence["primary"] = stopped.value
            capture_evidence["local_originals"] = None
            capture_evidence["record"] = record
            capture_evidence["slot"] = slot
            capture_evidence["body_phase"] = record.phase
            capture_evidence["body_cursor"] = slot.cursor
            capture_evidence["finish_permit"] = slot.finish_permit
            capture_evidence["finish_attempt"] = slot.attempt
            capture_evidence["finish_settlement"] = (
                slot.attempt.settlement if slot.attempt is not None else None
            )
            capture_evidence["body_complete"] = True


@pytest.mark.parametrize("branch", ("answer", "no_sources", "bad_citation"))
async def test_all_actual_two_pass_branches_forward_owned_receipt(tmp_path, branch):
    run_capture_child(tmp_path, branch)


async def _run_all_actual_two_pass_branches_forward_owned_receipt(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    branch,
    *,
    subject_mode="unprepared",
    capture_evidence=None,
):
    assert subject_mode in {"unprepared", "captured"}
    fixture_scope = answer_fixture if subject_mode == "unprepared" else _observed_answer_fixture
    fixture_options = {"subject_mode": "captured"} if subject_mode == "captured" else {}

    async def invoke(payload):
        return provider_response()

    record_receipt = ControlledSearchReceiptStore.record
    observed = []

    async def observe(store, draft, **kwargs):
        assert set(kwargs) == {"handoff", "record", "ownership"}, "branch lost actual receipt owner"
        record = fixture.workflow._handoff.current
        assert kwargs["handoff"] is fixture.workflow._handoff and kwargs["record"] is record
        permit = kwargs["ownership"]
        assert permit._event == "bind_receipt" and permit._receipt_input
        assert permit._key == record.status.cursor.key
        assert permit._expected_revision == record.status.cursor.revision == 5
        assert permit._sources.provider_call_id == record.status.cursor.sources.provider_call_id
        assert permit._sources.cost_ledger_id == record.status.cursor.sources.cost_ledger_id
        result = await record_receipt(store, draft, **kwargs)
        observed.append(result)
        return result

    monkeypatch.setattr(ControlledSearchReceiptStore, "record", observe)
    async with fixture_scope(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=invoke,
        orchestrators=lambda f: _ReceiptFactory(f, branch),
        **fixture_options,
    ) as fixture:
        if capture_evidence is not None:
            capture_evidence["fixture"] = fixture
        context = fixture.provider_context if subject_mode == "captured" else _provider_context()
        plan = await fixture.workflow.decide(fixture.admission.turn_id, context)
        assert type(plan) is ControlledSearchPlannedBranch
        outcome = await fixture.workflow.answer(fixture.admission.turn_id, plan)
        assert len(observed) == 1
        expected = "answered_with_citations" if branch == "answer" else "no_accepted_public_sources"
        assert observed[0].decision_code == expected
        stored = await fixture.receipts.load_for_turn(fixture.admission.turn_id)
        assert stored == observed[0]
        assert outcome is not None
        slot = fixture.workflow._handoff.current.status
        if subject_mode == "unprepared":
            assert slot.cursor.phase == ("answered" if branch == "answer" else "rejected")
            assert slot.cursor.validation_entered and not slot.cursor.cleanup_complete
            # Source terminal truth is not D completion: its actual finish permit remains pending.
            assert slot.finish_attempted and slot.finish_permit is not None
        else:
            completed_sql = await _read_completed_answer(fixture, stored, branch)
            if capture_evidence is not None:
                capture_evidence["completed_sql"] = completed_sql
        if capture_evidence is not None:
            record = fixture.workflow._handoff.current
            slot = record.status
            capture_evidence["primary"] = None
            capture_evidence["local_originals"] = None
            capture_evidence["record"] = record
            capture_evidence["slot"] = slot
            capture_evidence["body_phase"] = record.phase
            capture_evidence["body_cursor"] = slot.cursor
            capture_evidence["finish_permit"] = slot.finish_permit
            capture_evidence["finish_attempt"] = slot.attempt
            capture_evidence["finish_settlement"] = (
                slot.attempt.settlement if slot.attempt is not None else None
            )
            capture_evidence["receipt"] = stored
            capture_evidence["outcome"] = outcome
            capture_evidence["body_complete"] = True


async def test_actual_source_validation_requires_settled_committed_ack(tmp_path):
    run_capture_child(tmp_path, "validation")


async def _run_actual_source_validation_requires_settled_committed_ack(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    *,
    subject_mode="unprepared",
    capture_evidence=None,
):
    assert subject_mode in {"unprepared", "captured"}
    fixture_scope = answer_fixture if subject_mode == "unprepared" else _observed_answer_fixture
    fixture_options = {"subject_mode": "captured"} if subject_mode == "captured" else {}

    async def invoke(payload):
        return provider_response()

    async with fixture_scope(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=invoke,
        orchestrators=_ValidationFactory,
        **fixture_options,
    ) as fixture:
        if capture_evidence is not None:
            capture_evidence["fixture"] = fixture
        context = fixture.provider_context if subject_mode == "captured" else _provider_context()
        plan = await fixture.workflow.decide(fixture.admission.turn_id, context)
        assert type(plan) is ControlledSearchPlannedBranch
        validate = SourceGate.validate

        async def observed(gate, candidate):
            slot = fixture.workflow._handoff.current.status
            assert slot.cursor.phase == "validating", (
                "source gate preceded validation acknowledgment"
            )
            assert slot.attempt is None and slot.acknowledgment == "committed"
            assert slot.acknowledged._event == "validation_entered"
            sources = slot.cursor.sources
            assert sources.reservation_id == plan.route.budget_reservation_id
            assert sources.route_authorization_id == plan.route.route_authorization_id

            def read(db):
                proof = verify_search_accounting_in_uow(
                    db,
                    reservation_id=plan.route.budget_reservation_id,
                    household_id=plan.route.household_id,
                    turn_id=plan.route.turn_id,
                    route=plan.route,
                    budget_evidence=fixture.evidence,
                    now=fixture.clock.now(),
                )
                assert (
                    proof.reservation_state,
                    proof.transport_phase,
                    proof.provider_call_outcome,
                ) == ("settled", "finished", "succeeded")
                assert (proof.provider_call_id, proof.cost_ledger_id) == (
                    sources.provider_call_id,
                    sources.cost_ledger_id,
                )

            async with fixture.database.factory() as original:
                await original.run_sync(read)
                await original.rollback()
            await validate(gate, candidate)
            raise _ObservedValidation("bounded genuine validation observation")

        monkeypatch.setattr(SourceGate, "validate", observed)
        with pytest.raises(_ObservedValidation) as stopped:
            await fixture.workflow.answer(fixture.admission.turn_id, plan)
        assert fixture.workflow._handoff.current.phase == "CLEANUP_FAILED"
        assert "additional search cleanup failure: AssertionError" in stopped.value.__notes__
        if capture_evidence is not None:
            record = fixture.workflow._handoff.current
            slot = record.status
            capture_evidence["primary"] = stopped.value
            capture_evidence["local_originals"] = None
            capture_evidence["record"] = record
            capture_evidence["slot"] = slot
            capture_evidence["body_phase"] = record.phase
            capture_evidence["body_cursor"] = slot.cursor
            capture_evidence["finish_permit"] = slot.finish_permit
            capture_evidence["finish_attempt"] = slot.attempt
            capture_evidence["finish_settlement"] = (
                slot.attempt.settlement if slot.attempt is not None else None
            )
            capture_evidence["body_complete"] = True


async def test_close_after_validation_commit_prevents_first_resolution(tmp_path):
    run_capture_child(tmp_path, "validation_close")


async def _run_close_after_validation_commit_prevents_first_resolution(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    *,
    subject_mode="unprepared",
    capture_evidence=None,
):
    from tests.integration.search.test_search_receipts import _accounting_snapshot

    assert subject_mode in {"unprepared", "captured"}
    fixture_scope = answer_fixture if subject_mode == "unprepared" else _observed_answer_fixture
    fixture_options = {"subject_mode": "captured"} if subject_mode == "captured" else {}

    resolved, originals, committed = [], [], []

    async def invoke(payload):
        return provider_response()

    class ObservedFactory(_ValidationFactory):
        def build_for(self, *, planned, citations):
            orchestrator = super().build_for(planned=planned, citations=citations)

            class Resolver:
                async def resolve(self, hostname, port):
                    resolved.append(hostname)
                    return ("93.184.216.34",)

            def original_factory():
                original = database.factory()
                originals.append(original)
                return original

            orchestrator._source_gate = SourceGate(Resolver())
            orchestrator._uow_factory = original_factory
            return orchestrator

    enter = TwoPassSearchOrchestrator._enter_validation

    async def close_after_validation(orchestrator, **kwargs):
        fence = await enter(orchestrator, **kwargs)
        record = kwargs["record"]
        original = originals[-1]
        assert original.transaction_outcome.state == "committed"
        assert original.transaction_outcome.exit_complete
        assert record.status.attempt is None
        assert record.status.cursor.phase == "validating"
        assert record.status.acknowledged._event == "validation_entered"
        finance = await _accounting_snapshot(
            async_uow_factory=database.factory, route=kwargs["route"]
        )
        committed.append((fence, finance))
        kwargs["handoff"]._request(record, "stop")
        return fence

    monkeypatch.setattr(TwoPassSearchOrchestrator, "_enter_validation", close_after_validation)
    async with fixture_scope(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=invoke,
        orchestrators=ObservedFactory,
        **fixture_options,
    ) as fixture:
        if capture_evidence is not None:
            capture_evidence["fixture"] = fixture
        context = fixture.provider_context if subject_mode == "captured" else _provider_context()
        plan = await fixture.workflow.decide(fixture.admission.turn_id, context)
        assert type(plan) is ControlledSearchPlannedBranch
        with pytest.raises(_SearchOperationClosed) as stopped:
            await fixture.workflow.answer(fixture.admission.turn_id, plan)
        assert len(committed) == 1
        fence, finance = committed[0]
        record = fixture.workflow._handoff.current
        assert (record.status.cursor.key, record.status.cursor.revision) == fence
        assert record.phase == "CLEANUP_FAILED"
        assert "additional search cleanup failure: AssertionError" in stopped.value.__notes__
        assert (
            await _accounting_snapshot(async_uow_factory=database.factory, route=plan.route)
            == finance
        )
        assert resolved == [], "closed validation owner reached the first resolver"
        if capture_evidence is not None:
            record = fixture.workflow._handoff.current
            slot = record.status
            capture_evidence["primary"] = stopped.value
            capture_evidence["local_originals"] = originals
            capture_evidence["record"] = record
            capture_evidence["slot"] = slot
            capture_evidence["body_phase"] = record.phase
            capture_evidence["body_cursor"] = slot.cursor
            capture_evidence["finish_permit"] = slot.finish_permit
            capture_evidence["finish_attempt"] = slot.attempt
            capture_evidence["finish_settlement"] = (
                slot.attempt.settlement if slot.attempt is not None else None
            )
            capture_evidence["accounting_snapshot"] = finance
            capture_evidence["fence"] = fence
            capture_evidence["body_complete"] = True


async def test_close_during_rejected_source_prevents_next_resolution(tmp_path):
    run_capture_child(tmp_path, "rejected_close")


async def _run_close_during_rejected_source_prevents_next_resolution(
    database,
    route_clock,
    catalog,
    budget_evidence,
    *,
    subject_mode="unprepared",
    capture_evidence=None,
):
    assert subject_mode in {"unprepared", "captured"}
    fixture_scope = answer_fixture if subject_mode == "unprepared" else _observed_answer_fixture
    fixture_options = {"subject_mode": "captured"} if subject_mode == "captured" else {}

    resolved = []

    async def invoke(payload):
        response = provider_response()
        response["output"][0]["action"]["sources"].append(
            {"type": "url", "url": "https://second.example.test/b"}
        )
        content = response["output"][1]["content"][0]
        content["text"] = "A current fact. A second fact."
        content["annotations"].append(
            {
                "type": "url_citation",
                "url": "https://second.example.test/b",
                "title": "Second source",
                "start_index": 16,
                "end_index": 30,
            }
        )
        return response

    class ClosingFactory(_ValidationFactory):
        def build_for(self, *, planned, citations):
            orchestrator = super().build_for(planned=planned, citations=citations)

            class ClosingResolver:
                async def resolve(self, hostname, port):
                    resolved.append(hostname)
                    assert len(resolved) == 1, "closed owner reached second source resolver"
                    fixture.workflow._handoff._request(fixture.workflow._handoff.current, "stop")
                    return ("127.0.0.1",)

            orchestrator._source_gate = SourceGate(ClosingResolver())
            return orchestrator

    async with fixture_scope(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=invoke,
        orchestrators=ClosingFactory,
        **fixture_options,
    ) as fixture:
        if capture_evidence is not None:
            capture_evidence["fixture"] = fixture
        context = fixture.provider_context if subject_mode == "captured" else _provider_context()
        plan = await fixture.workflow.decide(fixture.admission.turn_id, context)
        assert type(plan) is ControlledSearchPlannedBranch
        with pytest.raises(_SearchOperationClosed) as stopped:
            await fixture.workflow.answer(fixture.admission.turn_id, plan)
        assert resolved == ["public.example.test"]
        assert fixture.workflow._handoff.current.phase == "CLEANUP_FAILED"
        if capture_evidence is not None:
            record = fixture.workflow._handoff.current
            slot = record.status
            capture_evidence["primary"] = stopped.value
            capture_evidence["local_originals"] = None
            capture_evidence["record"] = record
            capture_evidence["slot"] = slot
            capture_evidence["body_phase"] = record.phase
            capture_evidence["body_cursor"] = slot.cursor
            capture_evidence["finish_permit"] = slot.finish_permit
            capture_evidence["finish_attempt"] = slot.attempt
            capture_evidence["finish_settlement"] = (
                slot.attempt.settlement if slot.attempt is not None else None
            )
            capture_evidence["body_complete"] = True
