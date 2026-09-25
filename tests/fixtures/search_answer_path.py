"""Bounded real SQL authority and workflow fixture; no production session claim."""

from contextlib import asynccontextmanager, suppress
from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from tuntun_contracts.base import Sensitivity
from tuntun_contracts.budget import LlmUsageUnits
from tuntun_contracts.policy import AssuranceLevel, AuthenticationRequest, AuthenticationResponse
from tuntun_core.adapters.openai.search import OpenAISearch
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
from tuntun_core.bootstrap.container import (
    _AsyncSqlcipherProviderReviewsForSearchPolicy,
    _SearchConsentRepository,
    _SqlSearchRoutePersistence,
    build_task1_identity_container,
    install_task1_sqlcipher_repository_facades,
)
from tuntun_core.bootstrap.search_process_binding import _SearchProcessBinding
from tuntun_core.domain.profile import ConsentPurpose, GrantConsent, Profile, ProfileClass
from tuntun_core.services.actions.parameter_binding import consent_parameters
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.providers.call_repository import ProviderCallRepository
from tuntun_core.services.providers.gateway import ProviderGateway
from tuntun_core.services.providers.privacy_admission import capture_privacy_permit
from tuntun_core.services.providers.redaction_repository import RedactionReceiptRepository
from tuntun_core.services.providers.review import (
    SqlcipherCurrentProviderReviews,
    commission_openai_provider_review_for_owner_attended_ceremony,
)
from tuntun_core.services.providers.search_output_validator import SearchOutputValidator
from tuntun_core.services.resilience import CircuitBreaker
from tuntun_core.services.search import workflow as workflow_module
from tuntun_core.services.search.consent_budget import SearchBudgetService
from tuntun_core.services.search.mode_policy import CloudPreflight, WebModePolicy
from tuntun_core.services.search.provider_execution import SearchProviderExecutionAuthority
from tuntun_core.services.search.route_authorization import (
    SearchRouteAdapterAuthorizer,
    SqlSearchRouteAuthoritativePrerequisites,
    SqlSearchRouteAuthorizations,
    StaticSearchPolicyVersion,
)
from tuntun_core.services.search.source_gate import SourceGate
from tuntun_core.services.search.status_writes import _SearchStatusBridge
from tuntun_core.services.sessions.manager import SessionAdmission

from tests.fixtures.search_status_owned import _NoResources
from tests.fixtures.search_subject_capture import existing_search_subject_capture
from tests.identity_support import task1_test_identity_keys
from tests.integration.identity.test_local_authentication import (
    _OWNER_PASSKEY_SECRET,
    _binding,
    _bootstrap,
)
from tests.integration.identity.test_profile_consent_migration import _insert_household
from tests.integration.search.test_controlled_search_workflow_composition import (
    _first_pass_wire_body,
    _provider_context,
)
from tests.integration.search.test_two_pass_search import Resolver
from tests.integration.storage.test_openai_speech_policy_worker_boundary import (
    PROJECT_ID,
    RuntimeIdentities,
)
from tests.security.search.test_redirect_gate import HeadTransport
from tests.unit.search.test_mode_policy import compliance_store

ROOT = b"w" * 32
KEY_ID = "search-wire-v1"


async def _grant(services, keys, clock, adult, purpose):
    parameters = {
        "disclosure_version": "phase1-disclosure-v1",
        "expected_latest_receipt_id": None,
        "guardian_generation": None,
        "policy_version": "phase1-v1",
        "purpose": purpose.value,
        "subject_id": str(adult.id),
    }
    binding = _binding(
        keys,
        household_id=adult.household_id,
        actor_id=adult.id,
        action_name="consent.grant",
        resource_type="consent",
        resource_id=adult.id,
        parameters=parameters,
    )
    command = GrantConsent(
        subject_id=adult.id,
        actor_id=adult.id,
        purpose=purpose,
        expected_latest_receipt_id=None,
        guardian_generation=None,
        action_binding=binding,
        policy_version="phase1-v1",
        disclosure_version="phase1-disclosure-v1",
    )
    assert consent_parameters(command) == parameters
    auth = services.authentication
    challenge = await auth.start(
        AuthenticationRequest(
            subject_id=adult.id,
            binding=binding,
            requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
        )
    )
    grant = await auth.verify(
        AuthenticationResponse(
            challenge_id=challenge.challenge_id,
            response=_OWNER_PASSKEY_SECRET,
            occurred_at=clock.now(),
        )
    )
    return await services.mutations.grant_consent(command, grant.grant_id)


class _Authority:
    def __init__(self, fixture):
        self.fixture = fixture

    async def prepare(self, *, turn_id, provider_context):
        f = self.fixture
        assert turn_id == f.admission.turn_id
        assert provider_context == _provider_context()
        async with f.database.factory() as original:
            adult = await original.profiles.get(f.adult.id)
            await original.rollback()
        cloud, _ = await f.consents.require_current(
            adult.id, ConsentPurpose.CLOUD_REASONING, f.clock.now()
        )
        f.privacy.require_open()
        generation = f.privacy.current_generation
        privacy_receipt = f.privacy.receipt_id_for(generation)
        return workflow_module.SearchTurnAuthorityContext(
            profile_class=adult.profile_class,
            identity_state="identified",
            household_id=adult.household_id,
            subject_id=adult.id,
            session_id=f.admission.context_session_id,
            turn_id=turn_id,
            subject_authority_generation=adult.authority_generation,
            privacy_generation=generation,
            provider="openai",
            model="gpt-5.6-sol",
            no_web_requested=False,
            cloud_preflight=CloudPreflight("ONLINE_ALLOWED", "online_allowed", True),
            first_pass_input_token_ceiling=2048,
            first_pass_output_token_ceiling=2048,
            reasoning=workflow_module.SearchReasoningAuthorityMaterial(
                household_id=adult.household_id,
                subject_id=adult.id,
                session_id=f.admission.context_session_id,
                turn_id=turn_id,
                max_input_bytes=65536,
                max_input_units=8000,
                privacy_receipt_id=privacy_receipt,
                consent_receipt_ids=(cloud,),
                redaction_receipt_id=privacy_receipt,
                maximum_sensitivity=Sensitivity.HOUSEHOLD,
                month_key=singapore_month_key(f.clock.now()),
                usage_ceiling=LlmUsageUnits(category="llm", input_tokens=8000, output_tokens=4096),
            ),
        )


class _Intent:
    def build(self, *, provider_context, authority):
        return workflow_module.SearchRequestIntent(
            turn_id=authority.turn_id,
            query_fragment="current synthetic weather",
            locale="en",
            freshness_need="current",
            result_cap=4,
        )


class _LocalClient:
    def __init__(self, invoke):
        self.responses = self
        self.invoke = invoke

    def with_options(self, *, max_retries):
        assert max_retries == 0
        return self

    async def create(self, **payload):
        return await self.invoke(payload)


async def _answer_dependencies(database, clock, catalog, evidence, *, invoke):
    factory = database.factory
    now = clock.now()
    keys = task1_test_identity_keys()
    identities = RuntimeIdentities()
    reviews = SqlcipherCurrentProviderReviews(identities)
    guard = BudgetGuard(
        factory,
        clock,
        catalog,
        reviews,
        evidence,
        hard_limit=150_000_000,
        soft_limit=100_000_000,
    )
    install_task1_sqlcipher_repository_facades(factory, clock, keys, guard)
    privacy = PrivacyAuthorityStore(database.process_epoch)
    privacy.reopen_after_verified_owner(privacy.observe_closed_for_verified_owner())
    identity = build_task1_identity_container(
        factory,
        clock,
        keys,
        budget_guard=guard,
        search_feature_state="absent",
        privacy_authority=privacy,
    )
    services = identity.identity_services
    # This switch owns experimental capabilities, not controlled route sources.
    # Preserve authentic schema/facade absence and controlled-route revocation.
    experimental = identity.transactional_subject_revocation_handlers["search_capabilities"]
    async with factory() as original:
        await experimental._stage.require_schema_and_facade_absent_in_uow(
            original, "search_capabilities", "search_0001_experimental_search"
        )
        await original.rollback()
    household, subject = uuid4(), uuid4()
    crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
    adult = Profile(
        id=subject,
        household_id=household,
        guardian_id=None,
        guardian_generation=0,
        profile_class=ProfileClass.ADULT,
        encrypted_display_label=crypto.seal_display_label(household, subject, 1, "Synthetic adult"),
        encrypted_persona_traits=None,
        current_consent_receipt_ids=(),
        active=True,
        authority_generation=1,
        version=1,
        next_reenrollment_reminder_at=None,
        created_at=now,
        updated_at=now,
        revoked_at=None,
    )
    async with factory() as original:
        await original.run_sync(lambda db: _insert_household(db, household, now))
        await original.profiles.insert(adult)
        await original.commit()
    await _bootstrap(services.authentication).provision_credential(
        household_id=household,
        subject_id=subject,
        factor="passkey",
        capability="adult_self_consent",
        secret=_OWNER_PASSKEY_SECRET,
    )
    web = await _grant(services, keys, clock, adult, ConsentPurpose.WEB_SEARCH)
    await _grant(services, keys, clock, adult, ConsentPurpose.CLOUD_REASONING)
    consents = _SearchConsentRepository(uow_factory=factory, consents=services.consents)
    assert await consents.require_current(subject, ConsentPurpose.WEB_SEARCH, now) == (web.id, 1)

    def commission(db):
        review = commission_openai_provider_review_for_owner_attended_ceremony(
            db,
            identities,
            source_capture=b"synthetic reviewed policy",
            hard_limit_response=(
                b'{"object":"project.spend_limit","threshold_amount":10000,'
                b'"currency":"USD","interval":"month",'
                b'"enforcement":{"status":"enforcing"}}'
            ),
            observed_project_id=PROJECT_ID,
            expected_provider_version=1,
            expires_at=now + timedelta(days=1),
            allow_attended_commissioning=True,
            now=now,
        )
        return review.review_version

    async with factory() as original:
        review = await original.run_sync(commission)
        await original.commit()
    assert review == 1
    bridge = _SearchStatusBridge(process_epoch=database.process_epoch, clock=clock)
    bridge._configure_process_binding(
        _SearchProcessBinding(
            lease=database.process_lease,
            factory=factory,
            database=database.path,
            epoch=database.process_epoch,
        )
    )
    repository = SqlSearchStatusRepository(
        budget_evidence=evidence, clock=clock, status=bridge._worker_facet()
    )
    async with factory() as original:
        await original.run_sync(repository.install_legacy_index_in_uow)
        await original.commit()
    citation_review = compliance_store(now=now)
    versions = StaticSearchPolicyVersion("search-policy-v1")
    prerequisites = SqlSearchRouteAuthoritativePrerequisites(
        provider_reviews=reviews,
        citation_compliance=citation_review,
        privacy_authority=privacy,
        policy_versions=versions,
    )
    routes = SqlSearchRouteAuthorizations()
    calls = ProviderCallRepository(
        factory, clock, RedactionReceiptRepository(factory, clock), evidence=evidence
    )
    gateway = ProviderGateway(object(), guard, calls, evidence, clock)
    execution = SearchProviderExecutionAuthority(
        uow_factory=factory,
        routes=routes,
        prerequisites=prerequisites,
        budget=guard,
        gateway=gateway,
        budget_evidence=evidence,
        clock=clock,
        commitment_root=ROOT,
        provider_circuit_breaker=CircuitBreaker(
            clock=clock,
            transient_errors=(TimeoutError,),
            failure_threshold=2,
            recovery_timeout_seconds=30.0,
        ),
    )
    adapter = OpenAISearch(
        client=_LocalClient(invoke),
        execution=execution,
        validator=SearchOutputValidator(
            clock=clock, commitment_root=ROOT, commitment_key_id=KEY_ID
        ),
    )
    tracker = PrivacyOperationTracker(privacy)
    admission = SessionAdmission(
        household, uuid4(), context_session_id=uuid4(), one_turn_context=False
    )
    f = SimpleNamespace(
        database=database,
        clock=clock,
        evidence=evidence,
        adult=adult,
        privacy=privacy,
        consents=consents,
        admission=admission,
        bridge=bridge,
        repository=repository,
        guard=guard,
        adapter=adapter,
        routes=routes,
        tracker=tracker,
        identity_services=services,
        identity_container=identity,
        provider_calls=calls,
        runtime_identities=identities,
        citation_compliance=citation_review,
        capture=None,
        provider_context=None,
        originals=[],
    )
    f.policy_reviews = _AsyncSqlcipherProviderReviewsForSearchPolicy(
        uow_factory=factory, provider_reviews=reviews
    )
    f.policy = WebModePolicy(
        clock=clock.now,
        consents=consents,
        budget=SearchBudgetService(
            guard, status=bridge._worker_facet(), status_repository=repository
        ),
        routes=_SqlSearchRoutePersistence(
            uow_factory=factory,
            routes=routes,
            status=bridge._worker_facet(),
            status_repository=repository,
        ),
        citation_compliance=citation_review,
        provider_reviews=f.policy_reviews,
        policy_versions=versions,
    )
    f.adapter_authorizer = SearchRouteAdapterAuthorizer(
        uow_factory=factory, routes=routes, prerequisites=prerequisites, clock=clock.now
    )
    return f


def _answer_workflow(f, orchestrators, authority_provider, resolve_admission):
    return workflow_module.ControlledSearchWorkflow(
        uow_factory=f.database.factory,
        status=f.bridge,
        status_repository=f.repository,
        operations=f.tracker,
        resolve_admission=resolve_admission,
        authority_provider=authority_provider,
        intent_builder=_Intent(),
        mode_policy=f.policy,
        adapter_authorizer=f.adapter_authorizer,
        orchestrator_factory=orchestrators(f),
        citation_registries=workflow_module.InMemoryCitationRegistryManager(
            source_gate=SourceGate(Resolver()), head_transport=HeadTransport(), clock=f.clock
        ),
        route_lifecycle=_NoResources(),
        first_pass_wire_body_builder=_first_pass_wire_body,
        commitment_root=ROOT,
        request_commitment_key_id=KEY_ID,
    )


async def _release_answer_body(f, *, captured):
    record = f.workflow._handoff.current
    if captured:
        f.capture.record = record
    if record is not None and record.lease is not None:
        if record.phase == "PENDING_PLAN":
            # The actual cleanup owner must run; this is not a completion receipt.
            with pytest.raises(
                AssertionError, match="^these fixtures never claim resource cleanup$"
            ):
                await f.workflow.close_turn(record.admission.turn_id, "cancel")
            assert record.phase == "CLEANUP_FAILED" and record.lease is None
        elif not captured:
            record.lease.finish_body()
    # In captured mode, the capture helper owns release and session finish.
    # A pending durable cleanup still fails there and produces a sticky DB hold.


async def _release_answer_body_preserving_primary(f, *, captured, primary):
    try:
        await _release_answer_body(f, captured=captured)
    except BaseException as cleanup:
        errors = f.database.additional_cleanup_errors
        if not any(error is cleanup for error in errors):
            errors.append(cleanup)
        if primary is None:
            raise
        with suppress(BaseException):
            BaseException.add_note(
                primary, f"Answer fixture body release failed: {type(cleanup).__name__}"
            )


@asynccontextmanager
async def answer_fixture(
    database,
    clock,
    catalog,
    evidence,
    *,
    invoke,
    orchestrators,
    subject_mode="unprepared",
):
    """Enter inline; captured mode owns a real session, not durable cleanup proof."""
    assert subject_mode in {"unprepared", "captured"}
    f = await _answer_dependencies(database, clock, catalog, evidence, invoke=invoke)
    f.subject_mode = subject_mode
    if subject_mode == "unprepared":
        admission = f.admission
        f.tracker.admit_turn(
            household_id=f.admission.household_id,
            turn_id=f.admission.turn_id,
            permit=capture_privacy_permit(f.privacy),
        )
        f.workflow = _answer_workflow(f, orchestrators, _Authority(f), lambda turn: admission)
        assert f.bridge._subject_source is None
        assert f.bridge._subject_preparation is None
        primary = None
        try:
            yield f
        except BaseException as error:
            primary = error
            raise
        finally:
            await _release_answer_body_preserving_primary(f, captured=False, primary=primary)
        return
    async with existing_search_subject_capture(
        database,
        clock,
        f.bridge,
        f.tracker,
        f.admission,
        originals=f.originals,
        subject_id=f.adult.id,
        profile_source=f.identity_services.profiles,
        consent_evidence=f.identity_services.consent_evidence,
        expected_display_label="Synthetic adult",
    ) as capture:
        f.capture = capture
        f.sessions = capture.sessions
        f.admission = capture.admission
        f.adult = capture.adult
        f.provider_context = capture.context
        f.subject = capture.subject

        def resolve_admission(turn):
            active = capture.sessions.active
            return active if active is not None and active.turn_id == turn else None

        f.workflow = _answer_workflow(f, orchestrators, capture.source, resolve_admission)
        primary = None
        try:
            yield f
        except BaseException as error:
            primary = error
            raise
        finally:
            await _release_answer_body_preserving_primary(f, captured=True, primary=primary)
