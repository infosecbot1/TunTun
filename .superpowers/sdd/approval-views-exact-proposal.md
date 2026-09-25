# Owner-approval views exact source proposal

Unapplied source proposal for exactly two definitions in `tests/integration/storage/test_owner_approval_views.py`. It implements the accepted existing-primitives route from `approval-views-custody-design-v2.md`; it does not alter production code, shared legacy helpers/callers, HTTP tests, passkey-revocation tests, or fixture lifecycle authority.

Pinned current views source: `c0d3c46003e942cb8423efe95e2afd1db2104918c351ad3b60b64a35c54c71d7`. Corrected v2 and its independent review are separately preserved. The blocks below are the complete proposed imports/helpers and complete replacements for the two target definitions.

## Import additions and fixture registration

Retain all current imports because the rest of the module still uses the legacy runtime. Add only these imports and plugin registration:

```python
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_contracts.base import Sensitivity, canonical_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.provider import RouteAuthorization
from tuntun_core.adapters.sqlcipher.identity_repositories import (
    task1_revocation_accounting_repository_facades,
)
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.bootstrap.action_memory import (
    build_sqlcipher_action_memory_runtime,
    build_sqlcipher_lifecycle_external_action_provider,
    install_lifecycle_external_action_provider,
)
from tuntun_core.bootstrap.container import build_task1_identity_container
from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_runtime
from tuntun_core.domain.profile import ConsentPurpose
from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.providers.output_pipeline import OutputContext, ValidatedAssistantOutput
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt

from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import (
    owner_original,
    owner_sync_connection,
    require_owner_observation,
)
from tests.identity_support import build_test_budget_guard
from tests.integration.data_lifecycle.test_export_delete import (
    _CompletingManagedBackupCatalog,
    _profile_export_verifier,
    _profile_export_writer,
)
from tests.integration.storage import test_production_owner_passkeys as passkeys
from tests.integration.storage.test_owner_memory_mutations import (
    OwnerMemoryHarness,
    _provider_budget_sources,
)
from tests.owner_privacy_read_support import disabled_owner_privacy_read_bundles
from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources

pytest_plugins = ("tests.owner_lockout_support",)
```

`_insert_lifecycle_subject` remains in its existing import group. Existing `SimpleNamespace`, `Any`, `timedelta`, `uuid4`, and `utc_storage` imports are reused.

## Local accepted full-owner composition

Add these helpers beside the existing producer/staging helpers. They are separately named so no legacy definition is changed for any out-of-scope caller.

```python
async def _accepted_owner_memory_harness(case: Any, profile_class: str = "k2") -> Any:
    assert case.phase == "guest_identity_services_only_inputs"
    assert case.custody["factory"] is case.factory
    assert case.custody["originals"] == []
    assert not case.factory._registration_closed
    assert case.factory._commit_signals == {}
    before_facades = set(case.factory._repository_facades)
    assert (
        not {
            "provider_calls",
            "owner_lockout",
            "action_proposals",
            "action_receipts",
            "action_execution_claims",
            "action_results",
        }
        & before_facades
    )
    case.scope_authority.require_uow_factory(case.factory)
    assert case.clock.now() == passkeys._NOW

    engine = case.custody["engine"]
    database = SimpleNamespace(engine=engine, path=case.custody["paths"][0])
    private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, owner_id = passkeys._seed_owner_and_passkey(
        engine,
        private_key,
        custody=case.custody,
    )
    principal = passkeys._principal(household_id, owner_id)
    context = OwnerRequestContext(principal=principal)
    passkeys._seed_admin_session(engine, principal, custody=case.custody)
    passkeys._seed_webauthn_session_authority(engine, principal, custody=case.custody)
    child_id = uuid4()
    with owner_sync_connection(case.custody, commit=True) as connection:
        connection.exec_driver_sql(
            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
            (
                ProfileCrypto(
                    case.keys.profile.root_key,
                    key_id=case.keys.profile.key_id,
                ).seal_display_label(household_id, owner_id, 1, "Owner"),
                str(owner_id),
            ),
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=child_id,
            profile_class=profile_class,
            guardian_id=owner_id,
            guardian_generation=1,
            authority_generation=1,
            version=1,
        )
    assert case.custody["originals"] == []
    require_owner_observation(case.custody)

    budget_guard = build_test_budget_guard(case.factory, case.clock, case.keys)
    assert budget_guard._uow_factory is case.factory
    case.factory.register_repository_facades(
        task1_revocation_accounting_repository_facades(case.clock.now, budget_guard)
    )
    assert set(case.factory._repository_facades) - before_facades == {"provider_calls"}
    identity = build_task1_identity_container(
        case.factory,
        case.clock,
        case.keys,
        owner_lockout_authority=case.scope_authority,
        budget_guard=budget_guard,
        action_authorities_installed=True,
    )
    assert identity.uow_factory is case.factory
    assert identity.budget_guard is budget_guard
    services = identity.identity_services
    services.authentication.require_uow_factory(case.factory)
    services.enrollment_mutations.mutation_scope.require_uow_factory(case.factory)
    assert set(case.factory._repository_facades) - before_facades == {
        "provider_calls",
        "owner_lockout",
    }
    assert set(case.factory._commit_signals) == {
        "subject_revocation",
        "search_route_revocation",
    }

    before_action_facades = set(case.factory._repository_facades)
    actions = build_sqlcipher_action_memory_runtime(
        case.factory,
        case.clock,
        case.keys,
        identity_services=services,
        budget_evidence=BudgetEvidenceService(
            bytes(range(32)),
            "budget-evidence-v1",
            case.clock,
        ),
    )
    assert set(case.factory._repository_facades) - before_action_facades == {
        "action_proposals",
        "action_receipts",
        "action_execution_claims",
        "action_results",
    }
    assert actions.memory_proposals._authentication is services.authentication
    assert actions.child_memory_consents is services.consents
    assert actions.action_mutations._scope is services.enrollment_mutations.mutation_scope
    assert case.custody["originals"] == []
    assert not case.factory._registration_closed

    command = consent_support._runtime_grant_command(
        case.keys,
        household_id=household_id,
        guardian_id=owner_id,
        child_id=child_id,
        purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
    )
    consent = await services.consents.grant(
        command,
        consent_support._runtime_auth(command, case.clock.now()),
    )
    assert (
        await services.consents.require_current(
            child_id,
            ConsentPurpose.CHILD_DURABLE_MEMORY,
            case.clock.now(),
        )
        == consent
    )

    lifecycle = build_sqlcipher_lifecycle_external_action_provider(
        case.factory,
        case.clock,
        case.keys,
        budget_guard=budget_guard,
        receipts=actions.action_receipts,
        action_results=actions.action_results,
        memory_queries=actions.memory_queries,
        subject_revocations=identity.subject_revocation_cascade,
        backups=_CompletingManagedBackupCatalog(),
        profile_export_verifier=_profile_export_verifier(),
        profile_export_writer=_profile_export_writer(database.path.parent),
    )
    install_lifecycle_external_action_provider(actions.action_provider_registry, lifecycle)
    privacy_sources = disabled_owner_privacy_read_bundles(
        factory=case.factory,
        clock=case.clock,
        boundary=_reachy_access_sources(privacy_authority=None).boundary,
    )
    owner = build_owner_profile_mutation_runtime(
        household_id=household_id,
        async_uow_factory=case.factory,
        clock=case.clock,
        keys=case.keys,
        action_memory=actions,
        authentication=services.authentication,
        relying_party=WebAuthnRelyingParty(
            rp_id=passkeys._RP_ID,
            origin=passkeys._ORIGIN,
            rp_name="Tuntun",
        ),
        provider_budget_read_sources=_provider_budget_sources(),
        reachy_access_read_sources=privacy_sources.reachy_access,
        offline_read_sources=privacy_sources.offline,
        privacy_read_sources=privacy_sources.privacy,
    )
    harness = OwnerMemoryHarness(
        database,
        private_key,
        context,
        child_id,
        case.keys,
        case.clock,
        case.factory,
        identity,
        actions,
        owner,
        consent,
        None,
    )
    harness.custody = case.custody
    harness.proposal_id = await _accepted_stage_preference(harness)
    with owner_sync_connection(case.custody) as connection:
        assert (
            connection.exec_driver_sql("SELECT count(*) FROM authentication_grants").scalar_one()
            == 0
        )
        assert connection.exec_driver_sql("SELECT count(*) FROM memory_records").scalar_one() == 0
    require_owner_observation(case.custody)
    return harness


async def _accepted_stage_preference(harness: Any) -> Any:
    principal = harness.context.principal
    session_id, turn_id = uuid4(), uuid4()
    route = RouteAuthorization(
        authorization_id=uuid4(),
        request_id=uuid4(),
        attempt_id=uuid4(),
        purpose="cloud_reasoning",
        household_id=principal.household_id,
        subject_id=harness.child_id,
        session_id=session_id,
        turn_id=turn_id,
        provider="openai",
        model="gpt-5.6-sol",
        request_commitment=commit_private(
            harness.keys.action_parameters.root_key,
            harness.keys.action_parameters.key_id,
            "test.request",
            b"request",
        ),
        max_input_bytes=32000,
        max_input_units=8000,
        privacy_receipt_id=uuid4(),
        consent_receipt_ids=(harness.consent.id,),
        budget_reservation_id=uuid4(),
        maximum_sensitivity=Sensitivity.PERSONAL,
        expires_at=harness.clock.now() + timedelta(minutes=5),
    )
    turn = AssistantTurn.model_validate(
        {
            "answer_text": "Okay",
            "answer_language": "en",
            "memory_proposals": (
                {
                    "kind": "remember_preference",
                    "subject_ref": "subject:current",
                    "category": "voice",
                    "key": "detail",
                    "value": "brief",
                    "confidence_micros": 900000,
                    "reason": "asked",
                },
            ),
            "action_proposals": (),
            "uncertainty_micros": 100000,
        }
    )
    commitment = commit_private(
        harness.keys.receipt.root_key,
        harness.keys.receipt.key_id,
        "provider.response.assistant-turn.v1",
        canonical_bytes(turn),
    )
    receipt = harness.actions.provider_response_receipts._build_receipt(
        route,
        commitment,
        harness.clock.now(),
    )
    evidence._accepted_child_store_receipt(harness.custody, receipt)
    staged = await harness.actions.proposal_stager.stage(
        ValidatedAssistantOutput(
            turn=turn,
            route=route,
            response_receipt=VerifiedProviderResponseReceipt(receipt),
        ),
        OutputContext(
            household_id=principal.household_id,
            subject_id=harness.child_id,
            session_id=session_id,
            turn_id=turn_id,
        ),
    )
    (proposal_id,) = staged.memory_proposal_ids
    return proposal_id


def _accepted_producer(harness: Any) -> Any:
    principal = harness.context.principal
    session_id = getattr(harness, "owner_approval_action_session_id", None)
    if session_id is None:
        device_id, session_id = uuid4(), uuid4()
        with owner_sync_connection(harness.custody, commit=True) as connection:
            connection.exec_driver_sql(
                "INSERT INTO devices "
                "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
                "signing_key_id,last_sequence,paired_at,revoked_at) "
                "VALUES(?,?,?,?,?,?,0,?,NULL)",
                (
                    str(device_id),
                    str(principal.household_id),
                    "reachy-mini",
                    f"owner-approval-{device_id}",
                    b"o" * 32,
                    "owner-approval-action-test-v1",
                    utc_storage(harness.clock.now()),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO sessions "
                "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
                "last_activity_at,closed_at) VALUES(?,?,?,'active',?,?,?,NULL)",
                (
                    str(session_id),
                    str(principal.household_id),
                    str(device_id),
                    str(principal.subject_id),
                    utc_storage(harness.clock.now()),
                    utc_storage(harness.clock.now()),
                ),
            )
        harness.owner_approval_action_session_id = session_id
    return SimpleNamespace(
        factory=harness.factory,
        identity=harness.identity,
        runtime=harness.actions,
        clock=harness.clock,
        household=principal.household_id,
        actor=principal.subject_id,
        session=session_id,
    )


async def _accepted_stage_action(harness: Any, kind: str) -> Any:
    producer = _accepted_producer(harness)
    async with owner_original(harness.factory) as uow:
        try:
            draft = await _stage_action_in_uow(
                harness,
                uow,
                kind,
                producer=producer,
            )
            await uow.commit()
        except BaseException:
            await uow.rollback()
            raise
    outcome = uow.transaction_outcome
    assert outcome is not None and outcome.state == "committed"
    assert outcome.exit_complete and uow.terminal_release_complete
    return draft
```

`_accepted_stage_preference` preserves every original route/turn/commitment/receipt/output scalar and the public staging call. The accepted receipt helper is the sole replacement for the legacy raw block; it commits and closes/restores/verifies the FK-disabled connection before public staging. `_accepted_stage_action` calls the existing `_stage_action_in_uow` unchanged, so local source issuance, provenance attachment, staging, and commit remain one transaction.

## Complete five-kind definition replacement

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_actual_staging_projects_all_five_kinds_and_exact_filters_and_cursor(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        for kind in ("identity_enrollment", "budget", "provider", "sensitive_change"):
            await _accepted_stage_action(h, kind)

        reader = _reader(h)
        page = await reader.approvals(h.context, ApprovalFilter(limit=100))
        assert {item.kind for item in page.items} == {
            "memory",
            "identity_enrollment",
            "budget",
            "provider",
            "sensitive_change",
        }
        assert all(item.state == "pending" for item in page.items)
        assert [item.created_at for item in page.items] == sorted(
            item.created_at for item in page.items
        )
        assert len({item.approval_id for item in page.items}) == len(page.items)
        ordered = tuple(
            (
                item.created_at,
                target.key.namespace,
                target.key.request_id.bytes,
                target.key.version,
            )
            for item in page.items
            for target in (_cipher(h).open_request(h.context, item.approval_id, now=h.clock.now()),)
        )
        assert len({value[0] for value in ordered}) == 1
        assert ordered == tuple(sorted(ordered))
        assert {value[3] for value in ordered} == {1}

        by_kind = {item.kind: item for item in page.items}
        assert by_kind["memory"].count_impact == "single"
        assert by_kind["identity_enrollment"].count_impact == "single"
        assert {
            by_kind[kind].count_impact for kind in ("budget", "provider", "sensitive_change")
        } == {"unavailable"}
        elevated = {
            "confirmed",
            "pin_verified",
            "passkey_verified",
            "recovery_verified",
        }
        non_guardian_step_up: list[bool] = []
        for item in page.items:
            target = _cipher(h).open_request(
                h.context,
                item.approval_id,
                now=h.clock.now(),
            )
            signed = evidence._open(
                await evidence._accepted_action_sealed(
                    _accepted_producer(h),
                    target.key.namespace,
                    target.key.request_id,
                )
            )
            assert (item.risk, item.sensitivity, item.storage_impact) == (
                signed.risk,
                signed.sensitivity,
                signed.storage_impact,
            )
            assert signed.storage_impact == "unavailable"
            assert signed.direct_target_count in (None, 1)
            assert item.count_impact == (
                "single" if signed.direct_target_count == 1 else "unavailable"
            )
            if target.key.namespace == "action":
                expected_step_up = signed.required_assurance.value in elevated
                assert item.requires_step_up is expected_step_up
                non_guardian_step_up.append(expected_step_up)
        assert any(non_guardian_step_up)

        one = ApprovalFilter(limit=1)
        first = await reader.approvals(h.context, one)
        assert len(first.items) == 1 and first.next_cursor is not None
        first_key = (
            _cipher(h).open_request(h.context, first.items[0].approval_id, now=h.clock.now()).key
        )
        traversed = [
            (
                first.items[0].created_at,
                first_key.namespace,
                first_key.request_id.bytes,
                first_key.version,
            )
        ]
        cursor = first.next_cursor
        first_boundary = _cipher(h).open_cursor(h.context, one, cursor, now=h.clock.now())
        assert first_boundary.created_at == first.items[0].created_at
        assert first_boundary.key == first_key
        while cursor is not None:
            current = await reader.approvals(h.context, ApprovalFilter(limit=1, cursor=cursor))
            traversed.extend(
                (
                    item.created_at,
                    target.key.namespace,
                    target.key.request_id.bytes,
                    target.key.version,
                )
                for item in current.items
                for target in (
                    _cipher(h).open_request(
                        h.context,
                        item.approval_id,
                        now=h.clock.now(),
                    ),
                )
            )
            cursor = current.next_cursor
            if cursor is not None:
                current_key = (
                    _cipher(h)
                    .open_request(h.context, current.items[-1].approval_id, now=h.clock.now())
                    .key
                )
                boundary = _cipher(h).open_cursor(h.context, one, cursor, now=h.clock.now())
                assert boundary.created_at == current.items[-1].created_at
                assert boundary.key == current_key
        assert tuple(traversed) == ordered
        assert len(traversed) == len(set(traversed)) == len(page.items)

        pending = await reader.approvals(h.context, ApprovalFilter(state="pending", limit=100))
        assert len(pending.items) == len(page.items)
        approved = await reader.approvals(h.context, ApprovalFilter(state="approved", limit=100))
        assert approved.items == ()
        known_risk = next(item.risk for item in page.items if item.risk != "unavailable")
        selected_risk = await reader.approvals(
            h.context,
            ApprovalFilter(risk=known_risk, limit=100),
        )
        assert selected_risk.items
        assert {item.risk for item in selected_risk.items} == {known_risk}

        changed_principal = h.context.principal.model_copy(update={"admin_session_id": uuid4()})
        changed_context = type(h.context)(principal=changed_principal)
        with pytest.raises((PermissionError, ValueError)):
            await reader.approvals(
                changed_context,
                ApprovalFilter(limit=1, cursor=first.next_cursor),
            )

        for kind in (
            "memory",
            "identity_enrollment",
            "budget",
            "provider",
            "sensitive_change",
        ):
            selected = await reader.approvals(h.context, ApprovalFilter(kind=kind, limit=100))
            assert selected.items and {item.kind for item in selected.items} == {kind}
        unavailable = await reader.approvals(
            h.context,
            ApprovalFilter(risk="unavailable", limit=100),
        )
        assert unavailable.items and all(item.risk == "unavailable" for item in unavailable.items)
        unfiltered = await reader.approvals(h.context, ApprovalFilter(limit=100))
        assert any(item.risk == "unavailable" for item in unfiltered.items)
        with pytest.raises((PermissionError, ValueError)):
            await reader.approvals(
                h.context,
                ApprovalFilter(kind="provider", limit=1, cursor=first.next_cursor),
            )

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Complete identity create/cancel definition replacement

```python
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
async def test_identity_enrollment_create_and_cancellation_remain_distinct(
    lockout_case: Any,
) -> None:
    case = lockout_case

    async def exercise() -> None:
        h = await _accepted_owner_memory_harness(case)
        producer = _accepted_producer(h)
        context = evidence._context_for(producer)
        create = IdentityActionDraft(
            proposal_id=uuid4(),
            schema_version="1.0",
            resource_type="identity",
            resource_id=h.child_id,
            parameters_commitment=evidence._commitment(),
            uncertainty_micros=0,
            expires_at=h.clock.now() + timedelta(minutes=5),
            idempotency_key=uuid4(),
            action_name="identity.enroll",
            subject_id=h.child_id,
            modality="face",
            expected_profile_version=1,
            expected_consent_receipt_id=h.consent.id,
            reenrollment_days=365,
        )
        await evidence._accepted_action_attach(producer, create, context)
        await h.actions.action_proposals.stage(create, context)
        await _accepted_stage_action(h, "identity_enrollment")

        page = await _reader(h).approvals(
            h.context,
            ApprovalFilter(kind="identity_enrollment", limit=100),
        )

        assert len(page.items) == 2
        assert {item.summary for item in page.items} == {
            "approval.identity.enroll",
            "approval.identity.cancel",
        }

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Exact preservation boundary

The proposal changes only fixture input, owned setup/routing, `_sealed` to `_accepted_action_sealed`, and `_attach` to `_accepted_action_attach`. Both original assertion bodies are reproduced in full. The five-kind source-data comparisons remain inside the loop and use the same namespace/request ids. The identity-create source attachment remains committed before its separate public stage; cancellation remains one source/provenance/stage/commit original. The initial provider receipt remains the same signed historical fixture with no invented provider call, execution, passkey grant, enrolled fence, reconciliation, or authority row.

No code block was applied or executed. Proposal authoring used shell source reads/hashes and Markdown patching only; no Python, imports, collection, static checks, native/tests, or Git operations were run.
