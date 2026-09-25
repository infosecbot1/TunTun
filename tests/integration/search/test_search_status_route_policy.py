"""Genuine scratch route integration, activated after exact root handoff.

Actual same-task owners, signed reservation sources and original transactions
provide bounded route evidence. Missing prerequisites and fixture corrections
are reported separately from behavioral RED. These cases do not commission
live consent, provider activation, public retry or complete lifecycle cleanup.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, contextmanager, nullcontext
from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import event
from sqlalchemy.engine import Connection, Engine
from tuntun_contracts.base import canonical_bytes
from tuntun_contracts.budget import BudgetReservation
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.services.search.citation_compliance import CitationPresentationComplianceStore
from tuntun_core.services.search.mode_policy import CloudPreflight, SearchDenied, WebModePolicy
from tuntun_core.services.search.operation_handoff import _OperationHandoff, _SearchOperationClosed
from tuntun_core.services.search.receipts import verify_search_accounting_in_uow
from tuntun_core.services.search.status_writes import _SourceIds
from tuntun_core.services.storage_time import parse_utc_storage

from tests.fixtures.search_route_policy_capture_probe import run_capture_child
from tests.fixtures.search_status_owned import _cursor, _owner
from tests.integration.search.test_search_status_budget_shell import _worker_loop_action
from tests.integration.search.test_search_status_budget_writes import (
    _ready,
    _snapshot,
    database,
    route_clock,
)
from tests.integration.search.test_search_status_route_writes import (
    _adapter,
    _assert_bound,
    _close_originals_and_drain_cleanup,
    _commitment,
    _no_preparation,
    _sql,
    _writes,
)
from tests.unit.search.test_mode_policy import (
    ConsentRepo,
    PolicyVersions,
    ProviderReviews,
    compliance_store,
    context,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


class _PrimaryFailure(RuntimeError):
    def add_note(self, note):
        raise AssertionError("must bypass overridden primary add_note")


class _SecondaryFailure(RuntimeError):
    def __str__(self):
        raise AssertionError("must not render private secondary payload")

    def __repr__(self):
        raise AssertionError("must not represent private secondary payload")


def _forbidden(*args, **kwargs):
    raise AssertionError("unexpected new policy, review, route or financial work")


@asynccontextmanager
async def _case(database, route_clock, catalog, budget_evidence, monkeypatch, *, hard=150_000_000):
    task = asyncio.current_task()
    async with _owner(database, route_clock, catalog, budget_evidence, hard=hard) as owner:
        originals = []
        state = SimpleNamespace(
            owner=owner,
            routes=[],
            reservations=[],
            reserve_calls=[],
            releases=[],
            clock_samples=[],
            ids=[],
            citation_calls=[],
            cleanup=None,
            route_fault=None,
            release_fault=None,
            substitute=None,
        )
        try:
            await _ready(database, owner)
            adapter, originals = _adapter(database, owner)
            state.adapter, state.originals = adapter, originals
            entry = route_clock.now()
            state.entry = entry
            consents = ConsentRepo(expected_now=entry)
            reviews = ProviderReviews(review_version=17)
            citation = compliance_store(now=entry)
            state.consents, state.reviews, state.citation = consents, reviews, citation
            state.context = context(
                household_id=owner.record.admission.household_id,
                subject_id=owner.subject.subject_id,
                subject_authority_generation=owner.subject.subject_authority_generation,
                turn_id=owner.record.admission.turn_id,
                session_id=owner.record.admission.context_session_id,
                request_commitment=_commitment("actual-policy"),
                input_token_ceiling=1,
                output_token_ceiling=1,
            )
            reserve = owner.service.reserve_one_call
            release = owner.service.release_unsent_one_call
            persist = adapter.persist_issued
            require_citation = CitationPresentationComplianceStore.require_current

            def policy_clock():
                now = route_clock.now()
                state.clock_samples.append(now)
                return now

            def new_id():
                value = uuid4()
                state.ids.append(value)
                return value

            async def reserve_observed(**kwargs):
                assert asyncio.current_task() is task
                assert kwargs["handoff"] is owner.handoff and kwargs["record"] is owner.record
                assert state.clock_samples == [entry]
                state.reserve_calls.append(kwargs)
                # Advance AFTER policy entry, BEFORE genuine preparation/source creation.
                route_clock.advance(5)
                result = await reserve(**kwargs)
                assert type(result) is BudgetReservation
                permit, acknowledgment = owner.handoff._status_reservation_attempt(owner.record)
                assert acknowledgment == "committed"
                assert permit._sources.reservation_id == result.reservation_id
                assert owner.originals[-1].transaction_outcome.exit_complete
                state.reservations.append(result)
                state.after_reservation = _cursor(owner)
                # A separate advance proves issue time is sampled after acknowledgment.
                route_clock.advance(2)
                return result if state.substitute is None else state.substitute(result)

            async def release_observed(reservation_id, attempt_id, *, now):
                assert asyncio.current_task() is task
                state.releases.append((reservation_id, attempt_id, now))
                scope = nullcontext() if state.release_fault is None else state.release_fault()
                with scope:
                    return await release(reservation_id, attempt_id, now=now)

            async def persist_observed(route, *, handoff, record, ownership):
                assert asyncio.current_task() is task
                assert handoff is owner.handoff and record is owner.record
                assert ownership._route_input == canonical_bytes(route)
                assert state.reservations[0].reservation_id == route.budget_reservation_id
                state.routes.append((route, ownership))
                scope = nullcontext() if state.route_fault is None else state.route_fault()
                with scope:
                    return await persist(route, handoff=handoff, record=record, ownership=ownership)

            def citation_observed(store, provider, purpose, now):
                if store is citation:
                    state.citation_calls.append((provider, purpose, now))
                return require_citation(store, provider, purpose, now)

            state.policy = WebModePolicy(
                clock=policy_clock,
                consents=consents,
                budget=owner.service,
                routes=adapter,
                citation_compliance=citation,
                provider_reviews=reviews,
                policy_versions=PolicyVersions("phase1-policy-fixture"),
                id_factory=new_id,
            )
            with monkeypatch.context() as observations:
                observations.setattr(owner.service, "reserve_one_call", reserve_observed)
                observations.setattr(owner.service, "release_unsent_one_call", release_observed)
                observations.setattr(adapter, "persist_issued", persist_observed)
                observations.setattr(
                    CitationPresentationComplianceStore, "require_current", citation_observed
                )
                yield state
        finally:
            # Fault/observation contexts unwind before exact-original recovery.
            assert asyncio.current_task() is task
            try:
                if state.cleanup is not None:
                    assert state.routes
                    await _close_originals_and_drain_cleanup(
                        owner,
                        state.routes[0][1],
                        originals,
                        state.cleanup,
                    )
                else:
                    for original in originals:
                        await original.aclose()
            finally:
                for original in owner.originals:
                    await original.aclose()


async def _decide(case):
    return await case.policy.decide(
        CloudPreflight("ONLINE_ALLOWED", "online", True),
        case.context,
        handoff=case.owner.handoff,
        record=case.owner.record,
    )


def _reviews_unchanged(case):
    assert case.consents.lookup_calls == 1
    assert case.reviews.calls == [("openai", "gpt-5.6-sol", "web_search", case.entry)]
    assert case.citation_calls == [("openai", "web_search", case.entry)]
    assert len(case.reserve_calls) == 1 and len(case.reservations) == 1


async def _accounting(database, case, state, *, route_present=False):
    owner, reservation = case.owner, case.reservations[0]

    def read(tx):
        row = (
            tx.exec_driver_sql(
                "SELECT * FROM budget_reservations WHERE id=?",
                (str(reservation.reservation_id),),
            )
            .mappings()
            .one()
        )
        assert row["state"] == state
        assert row["attempt_id"] == str(reservation.attempt_id)
        assert row["request_id"] == str(reservation.request_id)
        proof = verify_search_accounting_in_uow(
            tx,
            reservation_id=reservation.reservation_id,
            household_id=owner.record.admission.household_id,
            turn_id=owner.record.admission.turn_id,
            route=None,
            budget_evidence=owner.evidence,
            now=owner.clock.now(),
        )
        assert proof.reservation_state == state
        assert proof.reservation_outcome == reservation.outcome
        assert proof.reserved_micros_sgd == reservation.amount_micros_sgd
        assert proof.provider_call_id is None and proof.cost_ledger_id is None
        assert proof.charged_micros_sgd is None
        assert tx.exec_driver_sql("SELECT count(*) FROM provider_calls").scalar_one() == 0
        assert tx.exec_driver_sql("SELECT count(*) FROM cost_ledger").scalar_one() == 0
        count = 1 if route_present else 0
        assert (
            tx.exec_driver_sql("SELECT count(*) FROM search_status_route_index").scalar_one()
            == count
        )
        assert (
            tx.exec_driver_sql(
                "SELECT count(*) FROM runtime_settings "
                "WHERE key LIKE 'search.route.authorization.%'"
            ).scalar_one()
            == count
        )
        current = tx.exec_driver_sql("SELECT * FROM search_status_current").mappings().one()
        assert current["reservation_id"] == reservation.reservation_id.bytes
        assert current["revision"] == (3 if route_present else 2)
        assert current["phase"] == ("deciding" if state == "denied" else "reserved")
        assert (current["validation_entered"], current["cleanup_complete"]) == (0, 0)
        if route_present:
            route = case.routes[0][0]
            raw = tx.exec_driver_sql(
                "SELECT value_json FROM runtime_settings WHERE key=?",
                (f"search.route.authorization.{route.route_authorization_id}",),
            ).scalar_one()
            assert raw.encode() == canonical_bytes(route)
            index = tx.exec_driver_sql("SELECT * FROM search_status_route_index").mappings().one()
            for column in (
                "household_id",
                "operation_id",
                "admission_sequence",
                "turn_id",
                "revision",
                "phase",
                "validation_entered",
                "reservation_id",
                "route_authorization_id",
            ):
                assert current[column] == index[column]
            assert current["route_authorization_id"] == route.route_authorization_id.bytes
        else:
            assert current["route_authorization_id"] is None
        if state == "released":
            assert row["transport_phase"] == "finished" and row["reconciled_at"] is not None
        return dict(row)

    async with database.factory() as original:
        return await original.run_sync(read)


@contextmanager
def _route_fault(monkeypatch, case, stage, primary):
    run, commit, driver_commit = AsyncUnitOfWork.run_sync, AsyncUnitOfWork.commit, Connection.commit

    async def callback(original, operation):
        await run(original, operation)
        # Genuine callback inserted source/index and captured candidate before failure.
        assert original is case.originals[0]
        assert _cursor(case.owner) == case.after_reservation
        raise primary

    async def lost_commit(original):
        await commit(original)
        raise primary

    def unknown_commit(connection):
        driver_commit(connection)
        raise primary

    def fail(*args, **kwargs):
        raise primary

    def incomplete_close(connection):
        raise _SecondaryFailure("private-native-close-sentinel")

    with monkeypatch.context() as patch:
        if stage in {"rollback", "rollback_incomplete"}:
            patch.setattr(AsyncUnitOfWork, "run_sync", callback)
        elif stage in {"committed", "committed_incomplete"}:
            patch.setattr(AsyncUnitOfWork, "commit", lost_commit)
        elif stage in {"unknown", "unknown_incomplete"}:
            patch.setattr(Connection, "commit", unknown_commit)
        elif stage == "entry":
            patch.setattr(Engine, "connect", fail)
        elif stage == "bind":
            patch.setattr(_OperationHandoff, "status_bind_transaction", fail)
        else:
            raise AssertionError("unrecognized fault")
        if stage.endswith("_incomplete"):
            patch.setattr(Connection, "close", incomplete_close)
        yield


async def test_policy_issues_once_after_genuine_reservation_acknowledgment(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
):
    """policy decision snapshot precedes real reservation and route time."""
    async with _case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        decision = await _decide(case)
        route, permit = case.routes[0]
        assert decision.search_authorization == route and decision.web_mode == "controlled"
        assert case.clock_samples == [case.entry, case.entry + timedelta(seconds=7)]
        assert route.issued_at == case.clock_samples[1]
        assert route.expires_at == route.issued_at + timedelta(seconds=30)
        assert len(case.ids) == 4 and len(case.routes) == 1 and case.releases == []
        _reviews_unchanged(case)
        row = await _accounting(database, case, "reserved", route_present=True)
        assert parse_utc_storage(row["created_at"]) == case.entry + timedelta(seconds=5)
        assert parse_utc_storage(row["created_at"]) <= route.issued_at
        assert case.owner.handoff._status_route_attempt(case.owner.record) == (permit, "committed")
        original = case.originals[0]
        assert original.transaction_outcome.state == "committed"
        assert original.transaction_outcome.exit_complete and len(case.originals) == 1
        await _assert_bound(database, case.owner, route, permit)


async def test_policy_cancelled_callback_retains_exact_private_continuation_before_close(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
):
    """private same-body seam ONLY; public escaped-failure close is not entered."""
    async with _case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        primary = asyncio.CancelledError("actual route callback cancellation")
        case.route_fault = lambda: _route_fault(monkeypatch, case, "rollback", primary)
        with pytest.raises(asyncio.CancelledError) as caught:
            await _decide(case)
        assert caught.value is primary
        route, permit = case.routes[0]
        assert case.releases == []
        assert case.owner.handoff._status_route_attempt(case.owner.record) == (
            permit,
            "rolled_back",
        )
        original = case.originals[0]
        assert (
            original.transaction_outcome.state == "rolled_back"
            and original.transaction_outcome.exit_complete
        )
        assert _cursor(case.owner) == case.after_reservation
        await _accounting(database, case, "reserved")
        sealed = permit._route_input
        clock_samples, ids = tuple(case.clock_samples), tuple(case.ids)
        case.route_fault = None
        with _no_preparation(monkeypatch, case.owner) as patch:
            # Instrumented instance methods must also be fenced, not only class methods.
            patch.setattr(case.owner.service, "reserve_one_call", _forbidden)
            patch.setattr(case.policy, "_id_factory", _forbidden)
            patch.setattr(case.consents, "require_current", _forbidden)
            patch.setattr(case.reviews, "require_current", _forbidden)
            patch.setattr(case.citation, "require_current", _forbidden)
            result = await case.adapter._resume_issued(
                handoff=case.owner.handoff,
                record=case.owner.record,
            )
        assert canonical_bytes(result) == sealed == canonical_bytes(route)
        assert (result.issued_at, result.expires_at) == (route.issued_at, route.expires_at)
        assert tuple(case.clock_samples) == clock_samples and tuple(case.ids) == ids
        assert case.routes[1][1] is permit and len(case.originals) == 2
        assert (
            case.originals[1] is not original
            and original.transaction_outcome.state == "rolled_back"
        )
        assert case.owner.handoff._status_route_attempt(case.owner.record) == (permit, "committed")
        assert case.releases == []
        _reviews_unchanged(case)
        await _assert_bound(database, case.owner, route, permit)


async def test_policy_completed_rollback_releases_exact_real_reservation_once_and_abandons(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
):
    """successful genuine unsent release blocks all later route insertion."""
    async with _case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        primary = _PrimaryFailure("route callback failed")
        case.route_fault = lambda: _route_fault(monkeypatch, case, "rollback", primary)
        with pytest.raises(_PrimaryFailure) as caught:
            await _decide(case)
        assert caught.value is primary
        route, permit = case.routes[0]
        assert case.owner.handoff._status_route_attempt(case.owner.record) == (
            permit,
            "rolled_back",
        )
        assert len(case.releases) == 1
        assert case.releases[0][:2] == (route.budget_reservation_id, route.attempt_id)
        release_original = case.owner.originals[-1]
        assert release_original.transaction_outcome.state == "committed"
        assert release_original.transaction_outcome.exit_complete
        await _accounting(database, case, "released")
        assert _cursor(case.owner) == case.after_reservation
        before = await _snapshot(database)
        case.route_fault = None
        with _no_preparation(monkeypatch, case.owner), pytest.raises(PermissionError):
            await case.adapter._resume_issued(handoff=case.owner.handoff, record=case.owner.record)
        assert len(case.releases) == 1 and len(case.reservations) == 1
        assert await _snapshot(database) == before
        await _accounting(database, case, "released")


_POLICY_PENDING_CAPTURE_SCENARIOS = {
    "unknown": "route_unknown",
    "unknown_incomplete": "route_unknown_incomplete",
    "committed_incomplete": "route_committed_incomplete",
    "rollback_incomplete": "route_rollback_incomplete",
}


@pytest.fixture
def _policy_nonaffirmative_inputs(request, stage):
    if stage in _POLICY_PENDING_CAPTURE_SCENARIOS:
        return None
    return tuple(
        request.getfixturevalue(name)
        for name in ("database", "route_clock", "catalog", "budget_evidence", "monkeypatch")
    )


@pytest.mark.parametrize(
    "stage",
    (
        "committed",
        "unknown",
        "unknown_incomplete",
        "committed_incomplete",
        "rollback_incomplete",
        "entry",
        "bind",
    ),
)
async def test_policy_nonaffirmative_rollback_never_releases_on_escaped_error(
    tmp_path,
    stage,
    _policy_nonaffirmative_inputs,
):
    if stage in _POLICY_PENDING_CAPTURE_SCENARIOS:
        run_capture_child(tmp_path, _POLICY_PENDING_CAPTURE_SCENARIOS[stage])
    else:
        await _run_policy_nonaffirmative_rollback_never_releases_on_escaped_error(
            *_policy_nonaffirmative_inputs, stage
        )


async def _run_policy_nonaffirmative_rollback_never_releases_on_escaped_error(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    stage,
    *,
    capture_evidence=None,
):
    """native facts govern finance; unknown writes may really be committed."""
    async with _case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        if capture_evidence is not None:
            capture_evidence["case"] = case
        primary = _PrimaryFailure("route native failure")
        case.route_fault = lambda: _route_fault(monkeypatch, case, stage, primary)
        with pytest.raises(_PrimaryFailure) as caught:
            await _decide(case)
        assert caught.value is primary and case.releases == []
        route, permit = case.routes[0]
        original = case.originals[0]
        assert len(case.originals) == 1
        pending = stage.endswith("_incomplete")
        assert original.transaction_outcome.exit_complete is not pending
        assert database.factory._transaction_lock.locked() is pending
        expected = (
            "unknown"
            if stage.startswith("unknown")
            else ("committed" if stage.startswith("committed") else "rolled_back")
        )
        # Entry never obtained a claimed/bound original; its native state is not route authority.
        if stage != "entry":
            assert original.transaction_outcome.state == expected
        if stage == "committed":
            assert case.owner.handoff._status_route_attempt(case.owner.record) == (
                permit,
                "committed",
            )
        else:
            with pytest.raises(PermissionError):
                case.owner.handoff._status_route_attempt(case.owner.record)
            assert _cursor(case.owner) == case.after_reservation
        # Driver hooks restored by persist wrapper; close SAME object/task BEFORE any reader.
        if capture_evidence is not None:
            slot = case.owner.record.status
            attempt = slot.attempt
            capture_evidence["pre_reclose"] = dict(
                primary=primary,
                original=original,
                attempt=attempt,
                permit=permit,
                candidate=attempt.candidate,
                settlement=attempt.settlement,
                acknowledged=slot.acknowledged,
                acknowledgment=slot.acknowledgment,
                cursor=slot.cursor,
                outcome=original.transaction_outcome,
                writer_locked=database.factory._transaction_lock.locked(),
                primary_notes=tuple(getattr(primary, "__notes__", ())),
            )
        await original.aclose()
        assert original.transaction_outcome.exit_complete
        assert not database.factory._transaction_lock.locked()
        persisted = stage.startswith(("committed", "unknown"))
        await _accounting(database, case, "reserved", route_present=persisted)
        if stage == "committed":
            await _assert_bound(database, case.owner, route, permit)
        elif stage.startswith("unknown"):
            assert original.transaction_outcome.state == "unknown"
            assert _cursor(case.owner) == case.after_reservation
            # Actual committed SQL above is NOT rollback or in-memory authority.
            with pytest.raises(PermissionError):
                await case.adapter._resume_issued(
                    handoff=case.owner.handoff, record=case.owner.record
                )
        assert case.releases == []
        if capture_evidence is not None:
            owner = case.owner
            record = owner.record
            slot = record.status
            attempt = slot.attempt
            capture_evidence.update(
                primary=primary,
                owner=owner,
                record=record,
                slot=slot,
                route=route,
                permit=permit,
                original=original,
                adapter_originals=case.originals,
                owner_originals=owner.originals,
                attempt=attempt,
                candidate=attempt.candidate,
                settlement=attempt.settlement,
                outcome=original.transaction_outcome,
                body_cursor=slot.cursor,
                body_phase=record.phase,
                acknowledged=slot.acknowledged,
                acknowledgment=slot.acknowledgment,
                primary_notes=tuple(getattr(primary, "__notes__", ())),
            )
            capture_evidence["body_complete"] = True


async def test_policy_closed_owner_blocks_release_despite_real_complete_rollback(
    tmp_path,
):
    run_capture_child(tmp_path, "closed_owner")


async def _run_policy_closed_owner_blocks_release_despite_real_complete_rollback(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    *,
    capture_evidence=None,
):
    """actual close owner drains with its real fixture error, never fake success."""
    async with _case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        if capture_evidence is not None:
            capture_evidence["case"] = case
        primary, run = _PrimaryFailure("closed route callback"), AsyncUnitOfWork.run_sync

        def request_close():
            case.cleanup = case.owner.handoff._request(case.owner.record, "error")

        @contextmanager
        def fault():
            with _worker_loop_action(request_close) as pause:

                async def callback(original, operation):
                    def close_after_real_work(tx):
                        operation(tx)
                        pause()
                        raise primary

                    return await run(original, close_after_real_work)

                with monkeypatch.context() as patch:
                    patch.setattr(AsyncUnitOfWork, "run_sync", callback)
                    yield

        case.route_fault = fault
        with pytest.raises(_PrimaryFailure) as caught:
            await _decide(case)
        assert caught.value is primary and case.cleanup is not None
        route, permit = case.routes[0]
        original = case.originals[0]
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete
        assert case.owner.record.status.acknowledged is permit
        assert case.owner.record.status.acknowledgment == "rolled_back"
        with pytest.raises(_SearchOperationClosed):
            case.owner.handoff._status_route_attempt(case.owner.record)
        assert case.releases == []
        await _accounting(database, case, "reserved")
        # _case finally signals quiescence and bounded-drains the EXISTING cleanup owner.
        if capture_evidence is not None:
            owner = case.owner
            record = owner.record
            slot = record.status
            capture_evidence.update(
                primary=primary,
                owner=owner,
                record=record,
                slot=slot,
                cleanup=case.cleanup,
                route=route,
                permit=permit,
                original=original,
                adapter_originals=case.originals,
                owner_originals=owner.originals,
                body_cursor=slot.cursor,
                body_phase=record.phase,
                acknowledged=slot.acknowledged,
                acknowledgment=slot.acknowledgment,
            )
            capture_evidence["body_complete"] = True


async def test_policy_genuine_denied_reservation_stops_before_route_and_release(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
):
    """denial bind is not no_web decision-audit proof or a Gate B waiver."""
    async with _case(database, route_clock, catalog, budget_evidence, monkeypatch, hard=1) as case:
        with monkeypatch.context() as patch:
            patch.setattr(_OperationHandoff, "status_route", _forbidden)
            patch.setattr(
                "tuntun_core.services.search.mode_policy.SearchRouteAuthorization", _forbidden
            )
            with pytest.raises(SearchDenied, match="^search_budget_denied$"):
                await _decide(case)
        reservation = case.reservations[0]
        assert reservation.outcome == "deny_hard_limit"
        assert case.routes == [] and case.originals == [] and case.releases == []
        assert len(case.ids) == 2
        assert _cursor(case.owner)[1:] == (
            2,
            "deciding",
            False,
            False,
            _SourceIds(reservation_id=reservation.reservation_id),
        )
        await _accounting(database, case, "denied")
        _reviews_unchanged(case)


@pytest.mark.parametrize("change", ("request_id", "attempt_id", "reservation_id", "uuid", "duck"))
async def test_policy_genuine_first_substitution_never_releases_arbitrary_identifier(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    change,
):
    """return-only substitutions are negative inputs, never positive finance."""
    async with _case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        substitutions = []

        def substitute(real):
            if change == "uuid":
                value = uuid4()
            elif change == "duck":
                value = SimpleNamespace(**real.model_dump())
            else:
                data = real.model_dump()
                data[change] = uuid4()
                value = BudgetReservation.model_validate(data)
                assert type(value) is BudgetReservation and getattr(value, change) != getattr(
                    real, change
                )
            substitutions.append(value)
            return value

        case.substitute = substitute
        with pytest.raises((PermissionError, TypeError)):
            await _decide(case)
        assert len(substitutions) == 1
        assert case.routes == [] and case.originals == [] and case.releases == []
        assert _cursor(case.owner) == case.after_reservation
        with pytest.raises(PermissionError):
            case.owner.handoff._status_route_attempt(case.owner.record)
        await _accounting(database, case, "reserved")


async def test_policy_valid_substituted_pricing_fails_real_source_proof_before_insert(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
):
    """genuine same-ID rollback may abandon only that actual reservation."""
    async with _case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        substitutions = []

        def substitute(real):
            data = real.model_dump()
            data["pricing_version"] = "valid-but-substituted-pricing-version"
            value = BudgetReservation.model_validate(data)
            assert value.pricing_version != real.pricing_version
            substitutions.append(value)
            return value

        case.substitute = substitute
        with (
            _sql(database) as statements,
            pytest.raises(PermissionError, match="search_route_budget_attempt_mismatch"),
        ):
            await _decide(case)
        assert len(substitutions) == 1 and len(case.routes) == 1 and len(case.originals) == 1
        route, permit = case.routes[0]
        assert route.pricing_version == substitutions[0].pricing_version
        assert case.owner.handoff._status_route_attempt(case.owner.record) == (
            permit,
            "rolled_back",
        )
        original = case.originals[0]
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete
        # No route source INSERT or index/CAS write; reservation work is genuine.
        route_key = f"search.route.authorization.{route.route_authorization_id}"
        assert not any(
            sql.startswith("INSERT") and route_key in parameters for sql, parameters in statements
        )
        assert not any("SEARCH_STATUS_ROUTE_INDEX" in sql for sql in _writes(statements))
        assert len(case.releases) == 1
        real = case.reservations[0]
        assert case.releases[0][:2] == (real.reservation_id, real.attempt_id)
        assert _cursor(case.owner) == case.after_reservation
        await _accounting(database, case, "released")


@pytest.mark.parametrize("stage", ("write", "commit", "cancel"))
async def test_policy_real_release_failure_keeps_primary_and_only_opaque_secondary_note(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    stage,
):
    """real unsent checks run before failed financial write/commit."""
    async with _case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        primary = _PrimaryFailure("original route failure")
        secondary = _SecondaryFailure("PRIVATE-RELEASE-PAYLOAD-SENTINEL")
        case.route_fault = lambda: _route_fault(monkeypatch, case, "rollback", primary)
        verified, updates = [], []
        release_locked = case.owner.guard._release_unsent_locked
        owner_task = asyncio.current_task()
        assert owner_task is not None

        @contextmanager
        def release_fault():
            def checked(db, reservation_id, attempt_id, now):
                # Call the original verifier+writer. The update seam below is reached
                # only after genuine reserved/allowed/not-claimed/no-provider-call checks.
                result = release_locked(db, reservation_id, attempt_id, now)
                row = db.exec_driver_sql(
                    "SELECT state,transport_phase FROM budget_reservations WHERE id=?",
                    (str(reservation_id),),
                ).one()
                assert tuple(row) == ("released", "finished")
                verified.append((reservation_id, attempt_id))
                return result

            def fail_update(connection, cursor, statement, parameters, ctx, executemany):
                sql = " ".join(statement.upper().split())
                if sql.startswith("UPDATE BUDGET_RESERVATIONS SET STATE='RELEASED'"):
                    updates.append(tuple(parameters))
                    if stage == "write":
                        # Real implementation has already passed its source proof branch.
                        raise secondary

            def fail_commit(connection):
                assert verified and updates
                raise secondary

            event.listen(database.engine, "before_cursor_execute", fail_update)
            try:
                with (
                    _worker_loop_action(
                        lambda: owner_task.cancel("release worker cancellation")
                    ) as pause,
                    monkeypatch.context() as patch,
                ):

                    def checked_and_paused(*args):
                        result = checked(*args)
                        if stage == "cancel":
                            pause()
                        return result

                    patch.setattr(case.owner.guard, "_release_unsent_locked", checked_and_paused)
                    if stage == "commit":
                        patch.setattr(Connection, "commit", fail_commit)
                    yield
            finally:
                event.remove(database.engine, "before_cursor_execute", fail_update)

        case.release_fault = release_fault
        with pytest.raises(_PrimaryFailure) as caught:
            await _decide(case)
        assert caught.value is primary and len(case.releases) == 1 and len(updates) == 1
        reservation = case.reservations[0]
        assert case.releases[0][:2] == (reservation.reservation_id, reservation.attempt_id)
        assert bool(verified) is (stage in {"commit", "cancel"})
        notes = getattr(primary, "__notes__", ())
        assert notes and all(type(note) is str for note in notes)
        assert all("PRIVATE-RELEASE-PAYLOAD-SENTINEL" not in note for note in notes)
        assert all("private" not in note.lower() for note in notes)
        assert len(case.reservations) == 1 and len(case.originals) == 1
        # No retry; failed commit is before native commit, then actual rollback/exit.
        for original in case.owner.originals:
            assert original.transaction_outcome.exit_complete
        await _accounting(database, case, "reserved")
