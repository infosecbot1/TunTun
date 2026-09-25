"""Transferred component tests with explicitly bounded production prerequisites.

The shared fixture's planned identity and this module's unprobed registry are
explicit bounds, not identified-speaker or settled-probe provenance. No case
claims a successful second-pass provider call or completed search cleanup.
"""

import json
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.base import Sensitivity, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.search import NormalizedSearchExcerpt
from tuntun_core.adapters.openai.search import (
    OpenAISearchReasoner,
    build_openai_search_reasoning_wire_request,
)
from tuntun_core.bootstrap.container import (
    _ProbeBoundSearchAdapterProviderReviews,
    _SqlCurrentOwnerGuardianRouteSubjectAuthority,
)
from tuntun_core.services.privacy.route_receipts import PrivacyRouteReceiptRepository
from tuntun_core.services.providers.attempts import AttemptRunner
from tuntun_core.services.providers.gateway import ProviderGateway
from tuntun_core.services.providers.route_authorization import (
    RouteAuthorizationService,
    SqlRoutePrerequisites,
)
from tuntun_core.services.providers.search_capability_probe import (
    SearchAdapterRegistry,
    SearchRegistrationDenied,
)
from tuntun_core.services.search.normalizer import SourceNormalizer
from tuntun_core.services.search.receipts import ControlledSearchReceiptStore
from tuntun_core.services.search.source_gate import SourceGate
from tuntun_core.services.search.two_pass import SearchReasoningInput
from tuntun_core.services.search.workflow import (
    AttemptBackedSearchOrchestratorFactory,
    AttemptBackedSearchReasoner,
    ExactBodySearchReasoningRedactionReceipts,
    SearchReasoningAuthorityContextFactory,
)
from tuntun_core.services.sessions.manager import SessionManager
from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator
from tuntun_core.workflows.conversation import ControlledSearchPlannedBranch

from tests.fixtures.search_answer_capture_observation import _observed_answer_fixture
from tests.fixtures.search_answer_direct_capture_probe import run_capture_child
from tests.fixtures.search_answer_path import (
    KEY_ID,
    ROOT,
    _LocalClient,
    _provider_context,
    answer_fixture,
)
from tests.integration.budget.test_turn_cancellation_drain import _SyntheticReachy
from tests.integration.search.test_search_status_budget_writes import database, route_clock
from tests.integration.search.test_two_pass_search import Resolver

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


async def _forbidden_provider(payload):
    raise AssertionError("unapproved provider I/O at component boundary")


class _BoundedUnprobedRegistry:
    """Assembly-only seam; deliberately supplies no capability attestation."""

    def __init__(self, adapter):
        self.adapter = adapter

    def get(self, provider):
        assert provider == "openai"
        return self.adapter


def _components(f):
    # Three exposure-only additions to answer_fixture are documented in the
    # preparation report. All referenced objects already belong to its graph.
    redaction_repository = f.provider_calls._receipts
    redactions = ExactBodySearchReasoningRedactionReceipts(
        repository=redaction_repository,
        commitment_root=ROOT,
        commitment_key_id=KEY_ID,
        policy_version="search-redaction-v1",
        maximum_sensitivity=Sensitivity.HOUSEHOLD,
    )
    privacy_receipts = PrivacyRouteReceiptRepository(
        f.database.factory,
        clock=f.clock,
        receipt_hmac_root=ROOT,
        receipt_hmac_key_id=KEY_ID,
    )
    authorizer = RouteAuthorizationService(
        f.database.factory,
        SqlRoutePrerequisites(
            f.clock,
            _SqlCurrentOwnerGuardianRouteSubjectAuthority(
                f.clock, profiles=f.identity_services.profiles
            ),
            f.identity_services.consent_hmac_verifier,
            f.runtime_identities,
            privacy_receipts=privacy_receipts,
        ),
        f.clock,
        privacy_authority=f.privacy,
    )
    coordinator = TurnCoordinator(
        f.guard,
        _SyntheticReachy(),
        f.clock,
        privacy_authority=f.privacy,
        operations=f.tracker,
    )
    runner = AttemptRunner(authorizer, f.guard, coordinator, f.clock, operations=f.tracker)
    gateway = ProviderGateway(authorizer, f.guard, f.provider_calls, f.evidence, f.clock)
    receipts = ControlledSearchReceiptStore(
        uow_factory=f.database.factory,
        routes=f.routes,
        clock=f.clock,
        budget_evidence=f.evidence,
        commitment_root=ROOT,
        commitment_key_id=KEY_ID,
        status=f.bridge._worker_facet(),
        status_repository=f.repository,
    )
    client = _LocalClient(_forbidden_provider)
    factory = AttemptBackedSearchOrchestratorFactory(
        search=_BoundedUnprobedRegistry(f.adapter),
        source_gate=SourceGate(Resolver()),
        normalizer=SourceNormalizer(commitment_root=ROOT, key_id=KEY_ID),
        receipts=receipts,
        uow_factory=f.database.factory,
        budget_evidence=f.evidence,
        clock=f.clock,
        status_repository=f.repository,
        wire_request_builder=build_openai_search_reasoning_wire_request,
        reasoner_builder=lambda execution: OpenAISearchReasoner(client=client, execution=execution),
        attempt_runner=runner,
        gateway=gateway,
        redaction_receipts=redactions,
        commitment_root=ROOT,
        request_commitment_key_id=KEY_ID,
    )
    f.components = SimpleNamespace(
        factory=factory,
        redactions=redactions,
        redaction_repository=redaction_repository,
        runner=runner,
        authorizer=authorizer,
        coordinator=coordinator,
        gateway=gateway,
        sessions=SessionManager(coordinator),
        receipts=receipts,
    )
    return factory


def _request(f, *, admission=None):
    admission = f.admission if admission is None else admission
    # Synthetic normalized input for this isolated component, not source-gate proof.
    excerpt = NormalizedSearchExcerpt(
        schema_version="1.0",
        citation_id="cit_000000000000000000000001",
        source_commitment=commit_private(ROOT, KEY_ID, "test.source", b"synthetic source"),
        domain_commitment=commit_private(ROOT, KEY_ID, "test.domain", b"example.org"),
        normalized_text="The synthetic source contains one bounded fact.",
        observed_at=f.clock.now(),
        valid_until=f.clock.now() + timedelta(minutes=1),
    )
    return SearchReasoningInput(
        turn_id=admission.turn_id,
        session_id=admission.context_session_id,
        locale="en",
        current_question="What bounded fact does the source contain?",
        excerpts=(excerpt,),
    )


async def _planned_and_citations(f, *, subject_mode="unprepared"):
    assert subject_mode in {"unprepared", "captured"}
    context = f.provider_context if subject_mode == "captured" else _provider_context()
    planned = await f.workflow.decide(f.admission.turn_id, context)
    assert type(planned) is ControlledSearchPlannedBranch
    citations = f.workflow._citation_registries.registry_for(
        session_id=planned.route.session_id,
        turn_id=planned.route.turn_id,
        provider_review_version=planned.route.provider_review_version,
        policy_version=planned.route.policy_version,
    )
    return planned, citations


async def _redaction_rows(f):
    async with f.database.factory() as original:
        rows = await original.run_sync(
            lambda db: tuple(
                tuple(row)
                for row in db.exec_driver_sql(
                    "SELECT id,purpose,input_hmac_key_id,input_hmac_b64,output_hmac_key_id,"
                    "output_hmac_b64,removed_categories_json,removed_count,policy_version,"
                    "maximum_sensitivity FROM redaction_receipts ORDER BY id"
                ).fetchall()
            )
        )
        await original.rollback()
    return rows


async def test_actual_factory_preserves_shared_status_receipt_and_attempt_graph(tmp_path):
    run_capture_child(tmp_path, "factory_plan")


async def _run_actual_factory_preserves_shared_status_receipt_and_attempt_graph(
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
    async with fixture_scope(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=_forbidden_provider,
        orchestrators=_components,
        **fixture_options,
    ) as f:
        if capture_evidence is not None:
            capture_evidence["fixture"] = f
        planned, citations = await _planned_and_citations(f, subject_mode=subject_mode)
        c = f.components
        orchestrator = c.factory.build_for(planned=planned, citations=citations)
        assert orchestrator._search is f.adapter
        assert orchestrator._uow_factory is f.database.factory
        assert orchestrator._status_repository is f.repository
        assert orchestrator._budget_evidence is f.evidence
        assert orchestrator._receipts is c.receipts
        assert c.receipts._uow_factory is f.database.factory
        assert c.receipts._status_repository is f.repository
        assert c.receipts._status is f.bridge._worker_facet()
        reasoner = orchestrator._reasoner
        assert type(reasoner) is AttemptBackedSearchReasoner
        assert reasoner._attempt_runner is c.runner
        assert reasoner._gateway is c.gateway
        assert reasoner._redaction_receipts is c.redactions
        assert c.runner._turn_attempts is c.coordinator
        assert c.runner._operations is f.tracker
        assert c.gateway.calls is f.provider_calls
        assert c.gateway._authorizations is c.authorizer
        assert c.redaction_repository is f.provider_calls._receipts
        assert await _redaction_rows(f) == ()
        if capture_evidence is not None:
            record = f.workflow._handoff.current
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
            capture_evidence["body_complete"] = True


async def test_unregistered_real_registry_stops_actual_factory_before_reasoning(tmp_path):
    run_capture_child(tmp_path, "unregistered")


async def _run_unregistered_real_registry_stops_actual_factory_before_reasoning(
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

    async with fixture_scope(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=_forbidden_provider,
        orchestrators=_components,
        **fixture_options,
    ) as f:
        if capture_evidence is not None:
            capture_evidence["fixture"] = f
        planned, citations = await _planned_and_citations(f, subject_mode=subject_mode)
        f.components.factory._search = SearchAdapterRegistry(
            runtime_identities=f.runtime_identities,
            provider_reviews=_ProbeBoundSearchAdapterProviderReviews(None),
            citation_reviews=f.citation_compliance,
            clock=f.clock,
            attestation_root=ROOT,
            attestation_key_id=KEY_ID,
        )
        with pytest.raises(
            SearchRegistrationDenied, match="^search_adapter_not_registered$"
        ) as stopped:
            f.components.factory.build_for(planned=planned, citations=citations)
        assert await _redaction_rows(f) == ()
        if capture_evidence is not None:
            record = f.workflow._handoff.current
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


async def test_canonical_no_tool_body_produces_real_bound_redaction_row(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with answer_fixture(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=_forbidden_provider,
        orchestrators=_components,
    ) as f:
        request = _request(f)
        payload, body = build_openai_search_reasoning_wire_request(request)
        assert body == canonical_mapping_bytes(payload)
        assert payload["tools"] == []
        assert payload["tool_choice"] == "none"
        assert payload["store"] is False
        assert json.loads(payload["input"][-1]["content"]) == {
            "current_question": request.current_question,
            "locale": "en",
            "normalized_citations": [
                {
                    "citation_id": request.excerpts[0].citation_id,
                    "normalized_text": request.excerpts[0].normalized_text,
                }
            ],
        }
        output = commit_private(ROOT, KEY_ID, "provider.request.cloud_reasoning", body)
        receipt_id = await f.components.redactions.record(
            request=request,
            request_body=body,
            request_commitment=output,
        )
        input_commitment = commit_private(ROOT, KEY_ID, "redaction.input.cloud_reasoning", body)
        assert await _redaction_rows(f) == (
            (
                str(receipt_id),
                "cloud_reasoning",
                KEY_ID,
                input_commitment.value_b64,
                KEY_ID,
                output.value_b64,
                "[]",
                0,
                "search-redaction-v1",
                "household",
            ),
        )
        privacy_id = f.privacy.receipt_id_for(f.privacy.current_generation)
        assert receipt_id != privacy_id
        async with f.database.factory() as original:
            await original.run_sync(
                lambda db: f.components.redaction_repository.require_bound_in_transaction(
                    db,
                    receipt_id=receipt_id,
                    purpose="cloud_reasoning",
                    output_commitment=output,
                    maximum_sensitivity=Sensitivity.HOUSEHOLD,
                )
            )
            with pytest.raises(PermissionError, match="^redaction_receipt_binding_mismatch$"):
                await original.run_sync(
                    lambda db: f.components.redaction_repository.require_bound_in_transaction(
                        db,
                        receipt_id=receipt_id,
                        purpose="cloud_reasoning",
                        output_commitment=commit_private(
                            ROOT, KEY_ID, "provider.request.cloud_reasoning", body + b" "
                        ),
                        maximum_sensitivity=Sensitivity.HOUSEHOLD,
                    )
                )
            await original.rollback()


async def test_redaction_commitment_mismatch_writes_no_receipt(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with answer_fixture(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=_forbidden_provider,
        orchestrators=_components,
    ) as f:
        request = _request(f)
        _, body = build_openai_search_reasoning_wire_request(request)
        with pytest.raises(
            PermissionError, match="^search reasoning redaction commitment mismatch$"
        ):
            await f.components.redactions.record(
                request=request,
                request_body=body,
                request_commitment=commit_private(
                    ROOT, KEY_ID, "provider.request.cloud_reasoning", body + b" "
                ),
            )
        assert await _redaction_rows(f) == ()


async def test_native_privacy_id_does_not_supply_redaction_authority(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with answer_fixture(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=_forbidden_provider,
        orchestrators=_components,
    ) as f:
        request = _request(f)
        _, body = build_openai_search_reasoning_wire_request(request)
        authority = await f.workflow._authority_provider.prepare(
            turn_id=f.admission.turn_id,
            provider_context=_provider_context(),
        )
        context = SearchReasoningAuthorityContextFactory(authority.reasoning).build(
            request,
            request_id=uuid4(),
            input_bytes=len(body),
            input_units=len(body),
            request_commitment=commit_private(
                ROOT, KEY_ID, "provider.request.cloud_reasoning", body
            ),
        )
        assert context.redaction_receipt_id == context.privacy_receipt_id
        async with f.database.factory() as original:
            with pytest.raises(PermissionError, match="^redaction_receipt_binding_mismatch$"):
                await original.run_sync(
                    lambda db: f.components.redaction_repository.require_bound_in_transaction(
                        db,
                        receipt_id=context.redaction_receipt_id,
                        purpose="cloud_reasoning",
                        output_commitment=context.request_commitment,
                        maximum_sensitivity=context.maximum_sensitivity,
                    )
                )
            await original.rollback()
        assert await _redaction_rows(f) == ()


async def test_real_attempt_rejects_missing_privacy_receipt_and_releases_unsent_reservation(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with answer_fixture(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=_forbidden_provider,
        orchestrators=_components,
    ) as f:
        c = f.components
        # The default fixture admitted a turn but never started an operation.
        # Retire only that genuinely empty tracker binding through its real API;
        # this is not retirement of a search-status owner or a D workaround.
        assert f.workflow._handoff.current is None
        unused = f.tracker.require_active_turn(
            household_id=f.adult.household_id,
            turn_id=f.admission.turn_id,
        )
        f.tracker.seal_turn(unused).require_drained()
        f.tracker.retire_turn(unused)
        # Real context admission, not durable speaker identity.
        admission = await c.sessions.open(f.adult.household_id, uuid4(), context_session_id=uuid4())
        try:
            async with c.sessions.active_context_lease(admission.turn_id) as active:
                assert active.id == admission.context_session_id
                assert active.household_id == f.adult.household_id
            authority = await f.workflow._authority_provider.prepare(
                turn_id=f.admission.turn_id,
                provider_context=_provider_context(),
            )
            material = replace(
                authority.reasoning,
                turn_id=admission.turn_id,
                session_id=admission.context_session_id,
            )
            request = _request(f, admission=admission)
            request_id = uuid4()
            reasoner = AttemptBackedSearchReasoner(
                wire_request_builder=build_openai_search_reasoning_wire_request,
                reasoner_builder=c.factory._reasoner_builder,
                attempt_runner=c.runner,
                gateway=c.gateway,
                context_factory=SearchReasoningAuthorityContextFactory(material),
                redaction_receipts=c.redactions,
                commitment_root=ROOT,
                request_commitment_key_id=KEY_ID,
                id_factory=lambda: request_id,
            )
            with pytest.raises(PermissionError, match="^route_invalidated:privacy$"):
                await reasoner.answer(request)

            def finance(db):
                row = (
                    db.exec_driver_sql(
                        "SELECT * FROM budget_reservations WHERE request_id=?", (str(request_id),)
                    )
                    .mappings()
                    .one()
                )
                # Verify authentic pricing evidence, not just an unsigned state.
                f.evidence.require_pricing_snapshot(row)
                assert row["state"] == "released"
                assert row["transport_phase"] == "finished"
                assert row["gateway_ordering_version"] == 1
                assert row["category"] == "llm"
                assert row["charged_micros_sgd"] is None
                assert row["settled_at"] is None
                assert row["reconciled_at"] is not None
                assert (
                    db.exec_driver_sql(
                        "SELECT count(*) FROM provider_calls WHERE budget_reservation_id=?",
                        (row["id"],),
                    ).scalar_one()
                    == 0
                )
                assert (
                    db.exec_driver_sql(
                        "SELECT count(*) FROM cost_ledger WHERE reservation_id=?", (row["id"],)
                    ).scalar_one()
                    == 0
                )

            async with f.database.factory() as original:
                await original.run_sync(finance)
                await original.rollback()
            assert c.coordinator.tracked_attempts(admission.turn_id) == frozenset()
            rows = await _redaction_rows(f)
            assert len(rows) == 1
            _, body = build_openai_search_reasoning_wire_request(request)
            assert (
                rows[0][5]
                == commit_private(
                    ROOT,
                    KEY_ID,
                    "provider.request.cloud_reasoning",
                    body,
                ).value_b64
            )
            assert UUID(rows[0][0]) != material.privacy_receipt_id
        finally:
            # This independent session has no controlled-search owner. Preserve
            # actual lifecycle failure/False; never replace cleanup with success.
            assert await c.sessions.finish(admission.turn_id) is True
