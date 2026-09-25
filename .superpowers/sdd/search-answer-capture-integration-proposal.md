# Gap 4: existing-adult answer capture and unused binding source

Status: complete source proposal, not implemented or runtime-qualified. ROOT owns
all execution and adoption. This document changes no Python source. It supplements
gap 4 of `docs/superpowers/plans/2026-09-24-search-durable-subject-binding.md` and
preserves the process/custody requirements of the fixture compatibility appendix.
It does not complete gaps 1–3 or 5, the five inherited cleanup failures, or durable
admission activation.

## Decision and exact boundary

Keep `answer_fixture`'s default as an explicitly unprepared source fixture for its
existing specialized consumers. Add `subject_mode="captured"` for answer callers
that need real repository starts, and spell `subject_mode="unprepared"` explicitly
in `binding_case`. The default is a compatibility staging choice, not permission
for a positive repository start without capture: all positive answer selectors
listed below must adopt captured mode and pass the returned exact context.
Unconverted gap 5 callers remain an activation hold, not passing exceptions.

Captured mode uses the exact existing encrypted adult seeded by `answer_fixture`,
its real profile projection service, its real consent-evidence service, its same
open privacy authority, and the actual production capture source. The existing
passkey bootstrap and real consent-grant transactions remain. The synthetic input
is the upstream identity decision naming that stored adult; it is never an
installed-human authentication claim. There is no second subject or fake status,
snapshot, authorization, or consent result.

Unprepared mode does not call a capture helper, construct a manager, bind a source,
or prepare a context. Its original manual empty tracker admission remains.
`binding_case` seals/drains/retires exactly that unused admission, opens its own
real manager admission, and binds its own sole production source to an unused
bridge. It never replaces or clears a capture/source. Its preparation remains
under the test's control, including the identity/projection races.

The helper extension below is a separate existing-subject entry point using the
already qualified `CapturedSearchSubject` custody and close function. The current
new-subject helper, its default synthetic label, its five fault cases, and its
existing seven support tests are untouched. This avoids changing seeding semantics
for shared-owner conversions owned by other tasks.

This existing-adult entry point OWNS the new manager/session it creates and OWNS
its final finish/end-context barrier through the current close helper. It does
not borrow an already active session. ROOT's separate
`.superpowers/sdd/search-borrowed-session-capture-inventory.md` defines why the
native budget-drain/global/transport harnesses must retain their exact manager,
coordinator, tracker and cancellation ownership; this proposal cannot be used in
those harnesses unchanged.

## Required helper API extension: complete added bodies

Add these two functions to `tests/fixtures/search_subject_capture.py`, using its
existing imports/classes. No new production imports are required. `subject_id`
names an already committed subject; this helper performs no insert or consent
grant. It rereads the current profile after consent setup, so it does not assume
that the original in-memory seed object contains current consent/version data.
`profile_source` and `consent_evidence` are the actual passed identity services.

```python
async def prepare_existing_search_subject_capture(
    *,
    database,
    clock,
    bridge,
    tracker,
    admission,
    originals,
    subject_id,
    profile_source,
    consent_evidence,
    expected_display_label,
):
    assert type(database.factory) is AsyncUnitOfWorkFactory
    assert type(bridge) is _SearchStatusBridge and bridge.clock is clock
    assert type(tracker) is PrivacyOperationTracker
    assert type(admission) is SessionAdmission
    assert not admission.one_turn_context or admission.context_session_id == admission.turn_id
    assert type(subject_id) is UUID and subject_id.int != 0
    assert type(expected_display_label) is str and expected_display_label
    assert bridge._slot is None and bridge._subject_preparation is None
    assert bridge._subject_source is None
    privacy = tracker.authority
    assert type(privacy) is PrivacyAuthorityStore
    assert privacy.state_snapshot().process_epoch == bridge.process_epoch
    privacy.require_open()
    sessions = SessionManager(
        TurnCoordinator(
            _Budget(), _Reachy(), clock,
            privacy_authority=privacy, operations=tracker,
        )
    )
    custody = CapturedSearchSubject(
        database, clock, bridge, tracker, sessions, admission, privacy, originals
    )
    _CAPTURE_FIXTURE_CUSTODY.append(custody)
    try:
        async with asyncio.timeout(10):
            keys = task1_test_identity_keys()
            original = database.factory()
            custody.setup_originals.append(original)
            async with original:
                repository = SqlProfileRepository(
                    original, PrivateCommitmentService(keys.audit_payload)
                )
                adult = await repository.get_scoped(admission.household_id, subject_id)
                assert adult.id == subject_id and adult.household_id == admission.household_id
                assert adult.profile_class is ProfileClass.ADULT
                assert adult.active and adult.revoked_at is None
                assert adult.authority_generation >= 1
                crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
                assert crypto.open_display_label(
                    adult.household_id, adult.id, adult.version, adult.encrypted_display_label
                ) == expected_display_label
                await original.rollback()
            assert original.terminal_release_complete
            assert original.transaction_outcome.state == "rolled_back"
            custody.adult = adult
            opened = await sessions.open(
                admission.household_id,
                admission.turn_id,
                context_session_id=None
                if admission.one_turn_context
                else admission.context_session_id,
            )
            assert opened == admission
            custody.admission = opened
            identity = _SyntheticIdentity(opened.turn_id, adult.id, clock)
            source = _ProductionSearchTurnAuthorityProvider(
                sessions=sessions,
                identity=identity,
                profiles=profile_source,
                uow_factory=database.factory,
                privacy_authority=privacy,
                consent_evidence=consent_evidence,
                clock=clock,
                status=bridge,
            )
            custody.source = source
            bridge._configure_subject_source(source)
            provider = PersonalizedTurnContextProvider(
                sessions,
                identity,
                profile_source,
                SessionLanguageRegistry(),
                ContextBuilder(PersonaBuilder.from_directory(Path("prompts"))),
                clock,
                search_subjects=source,
            )
            custody.provider = provider
            sessions.register_session_ended_handler(provider.on_session_ended)
            context = await provider.prepare(
                opened.turn_id, TranscribedTurn("current synthetic weather", "en")
            )
            subject = bridge._subject_for_context(opened.turn_id, context)
            assert subject is not None and subject.subject_id == adult.id
            assert subject.subject_authority_generation == adult.authority_generation
            assert subject.profile_class is adult.profile_class
            assert subject.household_id == opened.household_id
            assert subject.context_session_id == opened.context_session_id
            assert identity.calls == 1
            custody.context, custody.subject = context, subject
            custody.setup_complete = True
            return custody
    except BaseException as error:
        custody.setup_error = error
        database.additional_cleanup_errors.append(error)
        with suppress(BaseException):
            BaseException.add_note(
                error, "Existing-subject capture roots retained; setup is not cleanup proof."
            )
        raise


@asynccontextmanager
async def existing_search_subject_capture(
    database,
    clock,
    bridge,
    tracker,
    admission,
    *,
    originals,
    subject_id,
    profile_source,
    consent_evidence,
    expected_display_label,
):
    capture = await prepare_existing_search_subject_capture(
        database=database,
        clock=clock,
        bridge=bridge,
        tracker=tracker,
        admission=admission,
        originals=originals,
        subject_id=subject_id,
        profile_source=profile_source,
        consent_evidence=consent_evidence,
        expected_display_label=expected_display_label,
    )
    primary = None
    try:
        yield capture
    except BaseException as error:
        primary = error
        raise
    finally:
        await close_search_subject_capture(capture, record=capture.record, primary=primary)
```

The existing close implementation remains authoritative. It registers the actual
finish task before waiting, keeps primary errors, and leaves shared cleanup errors
sticky. The read repository converts SQL rows inside its worker callback and
constructs `Profile` outside it; no custom SQL/domain object crosses `run_sync`.

## Complete answer fixture replacement

In `tests/fixtures/search_answer_path.py`, retain `_Authority` only for unprepared
mode and retain `_Intent`, `_grant`, `_LocalClient`, and all existing imports.
Add the `existing_search_subject_capture` import. Replace the existing
contextlib import with `from contextlib import asynccontextmanager, suppress`.
Replace the `answer_fixture` definition with the following complete five definitions. This
extracts setup without changing its real consent/review/index transactions.

```python
async def _answer_dependencies(database, clock, catalog, evidence, *, invoke):
    factory = database.factory
    now = clock.now()
    keys = task1_test_identity_keys()
    identities = RuntimeIdentities()
    reviews = SqlcipherCurrentProviderReviews(identities)
    guard = BudgetGuard(
        factory, clock, catalog, reviews, evidence,
        hard_limit=150_000_000, soft_limit=100_000_000,
    )
    install_task1_sqlcipher_repository_facades(factory, clock, keys, guard)
    privacy = PrivacyAuthorityStore(database.process_epoch)
    privacy.reopen_after_verified_owner(privacy.observe_closed_for_verified_owner())
    identity = build_task1_identity_container(
        factory, clock, keys, budget_guard=guard,
        search_feature_state="absent", privacy_authority=privacy,
    )
    services = identity.identity_services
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
        household_id=household, subject_id=subject, factor="passkey",
        capability="adult_self_consent", secret=_OWNER_PASSKEY_SECRET,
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
            lease=database.process_lease, factory=factory,
            database=database.path, epoch=database.process_epoch,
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
            clock=clock, transient_errors=(TimeoutError,),
            failure_threshold=2, recovery_timeout_seconds=30.0,
        ),
    )
    adapter = OpenAISearch(
        client=_LocalClient(invoke), execution=execution,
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
            uow_factory=factory, routes=routes, status=bridge._worker_facet(),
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
    database, clock, catalog, evidence, *, invoke, orchestrators,
    subject_mode="unprepared",
):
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
        f.workflow = _answer_workflow(
            f, orchestrators, _Authority(f), lambda turn: admission
        )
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
```

The single privacy opening above is the fixture's existing initialization of its
new authority. Neither capture helper nor binding_case reopens it. The existing
factory installation still precedes its first original allocation. Captured mode
does not manually admit a tracker turn. Its explicit context ID now correctly has
`one_turn_context=False`, so real session equality and context end are coherent.
Both branches keep the exact body exception across a secondary body-release
failure, note that failure, and register its exact object in the shared sticky
database hold. Without a body exception the exact cleanup exception propagates.
In captured mode the surrounding existing-subject context manager then receives
that original primary and runs the existing close helper; its actual finish task
and any additional cleanup failure remain subject to the same retained custody.

## Complete binding_case replacement

Replace only the function below in
`tests/integration/search/test_search_subject_binding.py`; retain its surrounding
imports, test bodies, `_Identity`, `_Profiles`, `_prepare`, and existing negative
cleanup expectations. The changed behavior is explicit unprepared mode and
assertions proving no source/capture was preinstalled. No subsequent cleanup or
failed-finish behavior is weakened.

```python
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
        assert f.bridge._subject_source is None
        assert f.bridge._subject_preparation is None
        assert f.workflow._handoff.current is None and f.bridge._slot is None
        fixture_binding = f.tracker.require_active_turn(
            household_id=f.admission.household_id, turn_id=f.admission.turn_id
        )
        f.tracker.seal_turn(fixture_binding).require_drained()
        f.tracker.retire_turn(fixture_binding)
        sessions = SessionManager(
            TurnCoordinator(
                _Budget(), _Reachy(), f.clock,
                privacy_authority=f.privacy, operations=f.tracker,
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
        assert f.bridge._subject_source is source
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
                assert record.status.attempt is None or record.status.attempt.original is None
                record.lease.finish_body()
                record.lease = None
            async with asyncio.timeout(10):
                await sessions.finish(admission.turn_id)
```

Its existing finalizer is shown verbatim in substance; it remains a bounded
binding-only fixture, including its deliberately unavailable resource cleanup.
It must not be relabeled durable cleanup proof. Extending its lifetime/failed
finish custody is a separate gate, not accomplished by source-mode selection.
In particular its copied `asyncio.timeout(10)` may cancel the finish waiter and
does not register the actual retained manager operation with database custody.
That existing finalizer is an explicit lifetime qualification hold; this proposal
does not claim it is qualified cleanup or that the release wrapper repairs it.

## Exact captured-answer caller migration

Each listed fixture call adds `subject_mode="captured"`. Each listed public
`decide`/authority call receives `fixture.provider_context` or `f.provider_context`
from that fixture's returned object. No frozen context helper is rebound globally,
and no equal/copy/replacement context is accepted as an alias for the original.

1. `test_search_status_answer_path.py`: all seven `answer_fixture` calls may use
   captured mode. Its five existing `workflow.decide(..., _provider_context())`
   calls change to `workflow.decide(..., fixture.provider_context)`. The two
   private-read tests need no public decide and retain their read assertions.
2. `test_search_status_answer_shells.py::_case`: its one fixture call uses captured
   mode; its initial `decide` uses `f.provider_context`. No shell original,
   cancellation, rowcount, source-rollback, acknowledgment, or exception assertion
   changes. Its explicit handoff answer uses the same resulting plan.
3. `test_search_status_answer_components.py`: first five fixture calls use captured
   mode; `_planned_and_citations` uses `f.provider_context`; the native privacy ID
   negative calls authority.prepare with that same exact context. The sixth test,
   `test_real_attempt_rejects_missing_privacy_receipt_and_releases_unsent_reservation`,
   stays explicitly `subject_mode="unprepared"`: it retires the empty admission
   and creates a different real runner session. It requires its separate gap 5
   proposal before synthetic authority can be removed there.
4. `test_controlled_search_workflow_composition.py`'s single `answer_fixture` call
   in `test_answer_consumes_only_minimized_request_and_turn_private_citations` uses
   captured mode and `f.provider_context` for its following decide. This is only
   this fixture consumer; `_workflow_fixture` belongs to gap 5.
5. The binding baseline `test_search_subject_binding_baseline.py` should spell
   `subject_mode="unprepared"`; it already retires the exact empty admission and
   configures its own source. `test_production_search_subject_read.py::_fixture`
   should also spell unprepared mode: corrupt-SQL private-read tests must not
   silently acquire an earlier source capture. Neither needs new capture here.

The seven answer-path fixture calls, five decide calls, first-five component
fixture calls, and one shell fixture call were identified by source reads, not by
test collection. Root must confirm exact selectors and final diff before runtime.
The default unprepared mode intentionally preserves all other actual consumers;
it does not claim their positive starts are compatible with future mandatory
durable admission. The handoff/engine/provider caller inventory belongs to gap 5.

## Focused extension oracle: complete proposed positive test

Add this narrowly bounded test alongside the answer fixture tests (ROOT chooses
the approved test path before implementation). It exercises captured mode without
starting a durable search operation, so normal session finish can be proven
independently of unavailable route cleanup. The callback returns only plain data.
Add `from dataclasses import replace` to that test module.

```python
async def test_answer_capture_uses_existing_encrypted_adult_and_exact_source(
    database, route_clock, catalog, budget_evidence
):
    async def forbidden(payload):
        raise AssertionError("capture compatibility test cannot dispatch")

    async with answer_fixture(
        database, route_clock, catalog, budget_evidence,
        invoke=forbidden, orchestrators=_Dispatch, subject_mode="captured",
    ) as f:
        capture = f.capture
        assert capture is not None and capture.setup_complete
        assert capture.adult is f.adult
        assert capture.source is f.bridge._subject_source
        assert f.workflow._authority_provider is capture.source
        assert capture.source._profiles is f.identity_services.profiles
        assert capture.source._consent_evidence is f.identity_services.consent_evidence
        assert capture.source_privacy is f.privacy is f.tracker.authority
        assert f.sessions is capture.sessions
        assert f.sessions.active is f.admission
        assert f.provider_context is capture.context
        assert f.bridge._subject_for_context(f.admission.turn_id, f.provider_context) is f.subject
        preparation = f.bridge._subject_preparation
        with pytest.raises(PermissionError):
            f.bridge._subject_for_context(f.admission.turn_id, replace(f.provider_context))
        assert f.bridge._subject_preparation is preparation
        assert f.bridge._subject_for_context(f.admission.turn_id, f.provider_context) is f.subject
        assert f.subject.subject_id == f.adult.id
        assert f.subject.subject_authority_generation == f.adult.authority_generation
        async with database.factory() as original:
            rows = await original.run_sync(
                lambda tx: tuple(
                    tuple(row) for row in tx.exec_driver_sql(
                        "SELECT id,household_id,encrypted_display_label FROM subjects"
                    ).fetchall()
                )
            )
            await original.rollback()
        assert original.terminal_release_complete
        assert rows == ((str(f.adult.id), str(f.adult.household_id), f.adult.encrypted_display_label),)
        authority = await capture.source.prepare(
            turn_id=f.admission.turn_id, provider_context=f.provider_context
        )
        assert authority.subject_id == f.adult.id
        assert authority.subject_authority_generation == f.subject.subject_authority_generation
        assert authority.reasoning.consent_receipt_ids
        assert f.workflow._handoff.current is None and f.bridge._slot is None
    assert capture.session_finished and capture.body_released
    assert capture.finish_task is not None and capture.finish_task.done()
    assert not capture.finish_task.cancelled()
    assert capture.finish_task.result() is None
    assert database.additional_cleanup_errors == []
```

Also retain the existing copied-context denial from the support tests. The new
test covers that denial on the existing-subject path without mutating the exact
live capture. No alternate snapshot may be manually constructed.

## Finite ROOT verification and unresolved dependencies

Run only after source adoption and the needed dependencies; no command in this
proposal was executed. Use ROOT's existing interpreter/environment, no bytecode
or pytest cache, disk floor, and 180-second process-group bound. Keep ordinary
database teardown under its exact original process lease.

First finite compatibility selection:

```text
tests/integration/search/test_search_subject_capture_fixture.py
tests/integration/search/test_search_subject_capture_fixture_faults.py
tests/integration/search/test_search_subject_binding_baseline.py
tests/integration/search/test_search_subject_binding.py
tests/integration/search/test_production_search_subject_read.py
tests/integration/search/test_search_status_answer_path.py::test_answer_capture_uses_existing_encrypted_adult_and_exact_source
```

The last selector presumes ROOT places the complete proposed test in that module,
where `_Dispatch`, `answer_fixture`, and the required fixtures already exist.
This selection proves only capture/source compatibility, not durable cleanup.

Required additional fault gate before accepting the new answer wrapper: four
child-contained cases, `subject_mode` in `captured`/`unprepared`, crossed with
presence/absence of a primary body sentinel. This gate is not supplied by the
existing five-case capture probe and must be implemented in a separately approved
fault-test patch before claiming the wrapper qualified. Each case must:

1. Enter an actual `_database_at` and actual `answer_fixture` with existing real
   catalog/evidence setup, keeping the exact database custody/pool/factory/lease.
   Do not start an operation, fake a finish task, or manufacture a route receipt.
2. Patch only `_release_answer_body` with an async wrapper that first awaits its
   saved original body and then raises a distinct cleanup sentinel. In the body
   raise the primary sentinel when selected. This isolates wrapper precedence
   from the deliberately unavailable durable-resource cleanup.
3. Catch the result outside the fixture. With a primary require identity with the
   primary sentinel and its `Answer fixture body release failed: RuntimeError`
   note. Without a primary require identity with the cleanup sentinel. In all
   four cases require that the exact cleanup sentinel is the first shared
   database error, retained once; no sentinel may replace or clear another hold.
4. In captured mode require the actual capture finish task is registered once,
   done, uncancelled, successful, and identical to `capture.finish_task`; this
   genuine successful session barrier still must not erase the earlier release
   error. Unprepared mode must still have no capture or fabricated finish task.
5. Call the actual database `__aexit__(None, None, None)` outside the expected-error
   handler and require the exact cleanup sentinel. Require unchanged pool,
   factory not closing/closed, `_shutdown_task is None`, empty custody shutdowns,
   exact retained custody and lease, lease still held, and database file present.
6. Retain these roots through normal child exit. The parent must reap the exact
   child, require normal exit, retain stderr, and verify inherited process-group
   containment under a <=45-second child bound and ROOT's 180-second group bound.
   Never clear the sticky error, dispose/unlink/release directly, or use `os._exit`.

This explicitly required fault gate covers both primary-preservation branches and
cleanup-without-primary propagation. It is proposed, unimplemented, and unrun.

After gap 5 real cleanup/resource ownership and the main durable slice are ready,
run separately bounded answer selections:

```text
tests/integration/search/test_search_status_answer_path.py
tests/integration/search/test_search_status_answer_shells.py
tests/integration/search/test_search_status_answer_components.py
tests/integration/search/test_controlled_search_workflow_composition.py::test_answer_consumes_only_minimized_request_and_turn_private_citations
```

Run scoped Ruff/format for actual changed paths and the main plan's production checks. Record
fresh results/hashes. Do not repeat or broaden runtime solely because this proposal
exists.

Unresolved dependencies are explicit:

- The existing `_NoResources` owner still raises for real durable cleanup.
  Captured-mode session finish must honestly fail and retain its sticky database
  hold when the operation cannot drain. The proposed `_release_answer_body` does
  not manufacture completion, retire an active tracker, swallow that failure, or
  clear custody. Therefore the answer-module gate cannot be claimed green from
  this proposal alone. Complete gap 5/real cleanup ownership or keep activation
  held; expected cleanup errors are not in-process DB cleanup evidence.
- All other answer-fixture consumers that retire or replace a real session,
  tracker, turn, or source require their own explicit gap 5 conversion. In
  particular, the engine harness, handoff turn replacement, and runner-native
  privacy negative cannot be globally switched to captured mode.
- Existing-subject setup/cleanup negative custody uses the same established
  sticky mechanism but needs focused fault qualification if implemented. The
  existing five negative probes do not by themselves cover the new SQL-read and
  real-profile-service setup path. Extend isolated probes in a separately
  authorized test patch; never induce sticky failure in a normal shared fixture
  and then clear it for teardown.
- `binding_case`'s existing cancelling finish timeout remains a lifetime hold.
  Its source-mode compatibility does not qualify shared database teardown after
  a failed or pending finish, and does not replace ROOT's required custody work.
- This is test-support authority provenance only. Full durable sidecar/schema,
  reverse closure, authenticated readers, migration lifetime, financial replay,
  installed identity, native safety, and Phase 1 acceptance remain held.
