# Complete child-memory exact-code proposal

Markdown-only candidate against producer `f181d2f92a6c8a96438b34c44676b3b4eb3af2776d3fefb5955d2e9651c2bc83`, support `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`, legacy child `ae043d51c95ce1f4cf751a80547d6c54e12fc82673d4435de95f35d5952fc01a`. ROOT-approved bounded design only; ROOT retains source application, imports/statics/pure controls and all native execution.

## Exact import additions

Add the following imports to `tests/integration/storage/test_owner_approval_evidence_producers.py`. Existing imported helpers/fixtures remain untouched; this proposal does not perform unrelated import cleanup.

```python
from tests.fixtures.owner_lockout_custody import (
    owner_sync_connection,
    require_owner_observation,
)
from tests.integration.memory import test_child_memory_proposal_authority as child_support
```

## Complete accepted-only helper additions

Insert the following complete helpers immediately before the selected test. Their dependencies are the two import additions plus existing producer imports. The child module is used only as the unchanged source of its clock, model types and genuine cryptographic helpers; its fixture and ownership entry points are not called.

```python
async def _accepted_child_production(case, profile_class):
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

    child_clock = child_support._Clock()
    guard = build_test_budget_guard(case.factory, child_clock, case.keys)
    assert guard._uow_factory is case.factory
    case.factory.register_repository_facades(
        task1_revocation_accounting_repository_facades(child_clock.now, guard)
    )
    assert set(case.factory._repository_facades) - before_facades == {"provider_calls"}
    identity = build_task1_identity_container(
        case.factory,
        child_clock,
        case.keys,
        owner_lockout_authority=case.scope_authority,
        budget_guard=guard,
        action_authorities_installed=True,
    )
    assert identity.uow_factory is case.factory
    assert identity.budget_guard is guard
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
    runtime = build_sqlcipher_action_memory_runtime(
        case.factory,
        child_clock,
        case.keys,
        identity_services=services,
        budget_evidence=BudgetEvidenceService(bytes(range(32)), "budget-evidence-v1", child_clock),
    )
    assert set(case.factory._repository_facades) - before_action_facades == {
        "action_proposals",
        "action_receipts",
        "action_execution_claims",
        "action_results",
    }
    assert runtime.memory_proposals._authentication is services.authentication
    assert runtime.child_memory_consents is services.consents
    assert runtime.action_mutations._scope is services.enrollment_mutations.mutation_scope
    assert case.custody["originals"] == []
    assert not case.factory._registration_closed

    household_id, guardian_id, child_id = uuid4(), uuid4(), uuid4()
    current_consent_id, session_id, turn_id = uuid4(), uuid4(), uuid4()
    expires_at = child_support._NOW + timedelta(days=365)
    signer = child_support.HmacReceiptSigner(case.keys.receipt.root_key, key_id=case.keys.receipt.key_id)
    commitment_key_id, receipt_hmac = signer.sign_fields(
        "subject_consent_receipt",
        child_support._subject_consent_receipt_fields(
            household_id=household_id,
            subject_id=child_id,
            purpose=child_support.ConsentPurpose.CHILD_DURABLE_MEMORY,
            actor_id=guardian_id,
            guardian_id=guardian_id,
            guardian_generation=1,
            granted=True,
            policy_version="phase1-v1",
            disclosure_version="phase1-disclosure-v1",
            created_at=child_support._NOW,
            expires_at=expires_at,
        ),
    )

    def seed(connection):
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (str(household_id), b"household", "Asia/Singapore", utc_storage(child_support._NOW)),
        )
        for subject_id, seeded_profile_class, parent_id, parent_generation in (
            (guardian_id, "adult", None, 0),
            (child_id, profile_class, guardian_id, 1),
        ):
            connection.exec_driver_sql(
                "INSERT INTO subjects "
                "(id,household_id,guardian_id,guardian_generation,profile_class,"
                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
                "active,authority_generation,version,next_reenrollment_reminder_at,"
                "created_at,updated_at,revoked_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(subject_id),
                    str(household_id),
                    None if parent_id is None else str(parent_id),
                    parent_generation,
                    seeded_profile_class,
                    b"p" * 28,
                    None,
                    b"[]",
                    1,
                    1,
                    1,
                    None,
                    utc_storage(child_support._NOW),
                    utc_storage(child_support._NOW),
                    None,
                ),
            )
        connection.exec_driver_sql(
            "INSERT INTO consent_receipts "
            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
            "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
            "created_at,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(current_consent_id),
                str(household_id),
                str(child_id),
                str(guardian_id),
                str(guardian_id),
                1,
                child_support.ConsentPurpose.CHILD_DURABLE_MEMORY.value,
                1,
                "phase1-v1",
                "phase1-disclosure-v1",
                commitment_key_id,
                receipt_hmac,
                utc_storage(child_support._NOW),
                utc_storage(expires_at),
            ),
        )
        connection.exec_driver_sql(
            "UPDATE subjects SET current_consent_receipt_ids=? WHERE id=?",
            (f'["{current_consent_id}"]'.encode("ascii"), str(child_id)),
        )

    await lockout_support._canonical_sql(case.factory, seed, commit=True)
    return SimpleNamespace(
        factory=case.factory,
        runtime=runtime,
        household_id=household_id,
        guardian_id=guardian_id,
        child_id=child_id,
        current_consent_id=current_consent_id,
        session_id=session_id,
        turn_id=turn_id,
        clock=child_clock,
        consents=services.consents,
        keys=case.keys,
        custody=case.custody,
    )


def _accepted_child_store_receipt(custody, receipt):
    # A signed historical orphan is intentional; this is not provider dispatch.
    primary = None
    diagnostic_start = len(custody["diagnostics"])

    def retain_cleanup(error):
        nonlocal primary
        if not any(error is existing for existing in custody["errors"]):
            custody["errors"].append(error)
        if not any(error is existing for existing in custody["diagnostics"]):
            custody["diagnostics"].append(error)
        if primary is None:
            primary = error
        elif error is not primary:
            owner_cleanup_note(
                primary, f"child_receipt_cleanup_secondary:{type(error).__name__}"
            )

    try:
        with owner_sync_connection(custody) as connection:
            try:
                assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
                connection.commit()
                # finally is already active before OFF is attempted.
                connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
                connection.commit()
                assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 0
                connection.commit()
                connection.exec_driver_sql("BEGIN IMMEDIATE")
                connection.exec_driver_sql(
                    "INSERT INTO provider_response_receipts "
                    "(id,request_id,attempt_id,authorization_id,household_id,subject_id,session_id,"
                    "turn_id,provider,model,output_schema_version,response_hmac_key_id,"
                    "response_hmac_b64,receipt_hmac_key_id,receipt_hmac_b64,produced_at) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        str(receipt.receipt_id),
                        str(receipt.request_id),
                        str(receipt.attempt_id),
                        str(receipt.authorization_id),
                        str(receipt.household_id),
                        str(receipt.subject_id),
                        str(receipt.session_id),
                        str(receipt.turn_id),
                        receipt.provider,
                        receipt.model,
                        receipt.output_schema_version,
                        receipt.response_commitment.key_id,
                        receipt.response_commitment.value_b64,
                        receipt.receipt_hmac_key_id,
                        receipt.receipt_hmac_b64,
                        utc_storage(receipt.produced_at),
                    ),
                )
                connection.commit()
            except BaseException as error:
                primary = error
            finally:
                try:
                    connection.rollback()
                except BaseException as error:
                    retain_cleanup(error)
                # Attempt ON even if rollback failed. Any failure remains sticky.
                try:
                    connection.exec_driver_sql("PRAGMA foreign_keys=ON")
                    connection.commit()
                    assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
                    connection.commit()
                except BaseException as error:
                    retain_cleanup(error)
            if primary is not None:
                raise primary.with_traceback(primary.__traceback__)
    except BaseException as error:
        if primary is None:
            # Context entry/exit failure, including release failure.
            retain_cleanup(error)
        elif error is not primary:
            retain_cleanup(error)
    finally:
        # owner_sync_connection retains close errors in diagnostics even when
        # terminal observation subsequently succeeds. Make these sticky too.
        for error in tuple(custody["diagnostics"][diagnostic_start:]):
            retain_cleanup(error)
        try:
            require_owner_observation(custody)
        except BaseException as error:
            retain_cleanup(error)
    if primary is not None:
        raise primary.with_traceback(primary.__traceback__)


def _accepted_child_provider_output(harness):
    keys = harness.keys
    route = child_support.RouteAuthorization(
        authorization_id=uuid4(),
        request_id=uuid4(),
        attempt_id=uuid4(),
        purpose="cloud_reasoning",
        household_id=harness.household_id,
        subject_id=harness.child_id,
        session_id=harness.session_id,
        turn_id=harness.turn_id,
        provider="openai",
        model="gpt-5.6-sol",
        request_commitment=child_support.commit_private(
            keys.action_parameters.root_key,
            keys.action_parameters.key_id,
            "test.request",
            b"request",
        ),
        max_input_bytes=32_000,
        max_input_units=8_000,
        privacy_receipt_id=uuid4(),
        consent_receipt_ids=(harness.current_consent_id,),
        budget_reservation_id=uuid4(),
        maximum_sensitivity=child_support.Sensitivity.PERSONAL,
        expires_at=child_support._NOW + timedelta(minutes=5),
    )
    turn = child_support.AssistantTurn.model_validate(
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
                    "confidence_micros": 900_000,
                    "reason": "asked",
                },
            ),
            "action_proposals": (),
            "uncertainty_micros": 100_000,
        }
    )
    response_commitment = child_support.commit_private(
        keys.receipt.root_key,
        keys.receipt.key_id,
        "provider.response.assistant-turn.v1",
        child_support.canonical_bytes(turn),
    )
    receipt = harness.runtime.provider_response_receipts._build_receipt(  # type: ignore[attr-defined]
        route,
        response_commitment,
        child_support._NOW,
    )
    # Provider-call persistence is outside this test's memory boundary. Seed a real,
    # production-signed receipt while deliberately omitting the unrelated call graph.
    _accepted_child_store_receipt(harness.custody, receipt)
    return (
        child_support.ValidatedAssistantOutput(
            turn=turn,
            route=route,
            response_receipt=child_support.VerifiedProviderResponseReceipt(receipt),
        ),
        child_support.OutputContext(
            household_id=harness.household_id,
            subject_id=harness.child_id,
            session_id=harness.session_id,
            turn_id=harness.turn_id,
        ),
    )


async def _accepted_child_mapped_draft(
    harness,
    output: child_support.ValidatedAssistantOutput,
    context: child_support.OutputContext,
) -> tuple[MemoryProposalDraft, ProposalContext]:
    async with owner_original(harness.factory) as uow:
        verified = await harness.runtime.provider_response_receipts.require_exact_turn_in_uow(
            uow,
            output.response_receipt.receipt_id,
            output.route,
            output.turn,
        )
        mapper = await harness.runtime.proposal_stager._mapper_factory.create(  # type: ignore[attr-defined]
            uow,
            verified,
            output,
            context,
        )
        draft = mapper.map_memory(
            output.turn.memory_proposals[0],
            context.household_id,
            context.subject_id,
            context.session_id,
            context.turn_id,
            index=0,
        )
        await uow.rollback()
    return draft, ProposalContext(
        household_id=context.household_id,
        subject_id=context.subject_id,
        actor_subject_id=context.subject_id,
        session_id=context.session_id,
        turn_id=context.turn_id,
    )

```

## Exact selected replacement

Replace only the original decorated child rollback test with:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
@pytest.mark.parametrize("profile_class", ("k2", "n1"))
async def test_actual_child_authority_insert_rolls_back_with_failed_evidence(
    lockout_case, profile_class
):
    case = lockout_case

    async def prepare():
        return await _accepted_child_production(case, profile_class)

    child_runtime = await lockout_support._canonical_await(case.factory, prepare())
    require_owner_observation(case.custody)
    output, output_context = _accepted_child_provider_output(child_runtime)
    require_owner_observation(case.custody)

    async def exercise():
        draft, context = await _accepted_child_mapped_draft(
            child_runtime, output, output_context
        )

        def poison(tx):
            tx.exec_driver_sql(
                "CREATE TRIGGER poison BEFORE INSERT ON memory_approval_request_evidence "
                "BEGIN SELECT RAISE(ABORT,'poison child evidence'); END"
            )

        await lockout_support._canonical_sql(case.factory, poison, commit=True)
        with pytest.raises(IntegrityError, match="poison child evidence"):
            await child_runtime.runtime.memory_proposals.stage(draft, context)
        async with owner_original(child_runtime.factory) as uow:
            for table in (
                "memory_proposals",
                "memory_proposal_child_authorities",
                "memory_approval_request_evidence",
            ):
                assert (
                    await uow.run_sync(
                        lambda tx, table=table: tx.exec_driver_sql(
                            f"SELECT COUNT(*) FROM {table}"
                        ).scalar_one()
                    )
                    == 0
                )
            await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Source preservation and error-flow report

- The base remains `guest_identity_services_only_inputs` on the existing issued installation, recorded factory and scope authority. All accounting, full identity (`action_authorities_installed=True`) and full memory constructors run before the first original. Existing ordinary helper is not reused or changed. Real facade, signal, factory, authentication/consent and mutation-scope identities remain asserted; the four action additions are exact.
- Original child `_Clock` supplies every new operational collaborator; `case.clock` is unchanged. Six IDs preserve household/guardian/child/consent/session/turn order. Exactly five seed SQL executions retain all original values, real consent HMAC fields and pointer bytes. The loop target is renamed `seeded_profile_class` to avoid shadowing the enclosing selected class. Seed commit is owned and completes before receipt production.
- Provider route UUID order, all original route limits/commitments, validated AssistantTurn, response commitment, real receipt construction and output/context values are copied from the original body; only namespace qualification, existing key-bundle access and persistence ownership change. The exact 16-column receipt INSERT and ordered values are preserved. No session/provider-call/owner row is added.
- Synchronous persistence uses default `owner_sync_connection(custody)`, exact ON proof, committed bookkeeping, OFF proof, explicit BEGIN, one INSERT and real commit. Its enclosing finally is active before OFF, individually attempts real rollback and ON write/readback/commit, and never awaits or returns a connection/Row. A rollback failure does not prevent an ON attempt. Successful receipt commit remains durable.
- Body failure remains the identical primary object when cleanup succeeds; ordinary body failures are not made sticky. Each rollback/restoration failure is retained by identity in errors and diagnostics, with secondary notes on the original primary. A context/release failure becomes sticky. Existing context close diagnostics are also promoted to sticky errors, including close errors followed by apparently successful terminal observation. The final explicit observation runs on success and error paths. No failure clears custody history, retries insertion/uncertain commit, closes manually or authorizes physical cleanup after failed proof.
- Phase one is the tracked canonical prepare/seed worker. The synchronous receipt interval follows its settled return and native proof. Phase two is the tracked canonical verifier/mapper/poison/public-stage/read worker. `_canonical_sql` opens an owned original on that current worker; it does not spawn another canonical worker.
- Mapper body retains actual persisted receipt verification, actual mapper factory/current profile, original index and draft/context fields, and explicit rollback. Trigger follows valid mapping. Public stage retains exact IntegrityError and poison message. All three global unfiltered zero counts remain in original order, followed by read rollback. Both k2/n1 remain exactly two parametrized cases.
- Shared legacy fixture, helpers, production policy, custody implementation, ordinary tests, finalizer and richer family/enrollment/provider authority are untouched. The harness has no engine or raw handle. No native callbacks return Row/Result/services; callbacks return None or scalar counts.
- Per approved design, this is an intentional committed historical orphan, not provider execution or clean foreign-key-check proof. Actual source application, lint/import checks, modeled cleanup controls, independent exact review and both real SQLCipher cases remain ROOT work. No runtime or static acceptance is claimed by this document.

