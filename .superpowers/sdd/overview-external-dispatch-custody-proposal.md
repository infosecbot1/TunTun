# Overview external-dispatch: complete test-only candidate

Status: source-only candidate for independent review and ROOT adjudication. ROOT has conceptually authorized these minor test-only composition choices, not this unseen exact implementation. No Python source edits, imports, statics, native execution, or success claims by the author. Do not apply during an active ROOT native batch.

## Scope, pins, and bounded decisions

Exactly one existing overview test definition / four parameter cases is replaced. Two existing test-helper classes/functions are amended, the existing allocation wrapper delegates extracted real composition, and two narrow test-local scope classes are added. No production API, fixture phase, native owner, engine, factory, schema, runtime policy, registration reopening, deadline increase, or robot/network effect is introduced.

- Target `tests/integration/storage/test_owner_overview_snapshots.py`: `8f3c5e0a592c629e6ac68f29755e69e624c7cd1d5f4a3e81fc96dea1e9000481`.
- Shared helper `tests/integration/actions/test_external_execution.py`: `ce7bfe7bae231add44e763d20ccba5acc8bf8d96e09a019f8720cf6bc91aaf83`.
- Owner support: `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8`.
- Custody helper: `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`.
- Real action coordinator: `08f226823c9840dd2bfcb100d557b63c0c9f604343f89d8aa59705e7e8a3a12c`.
- Real owner coordinator: `74f24e1bc519c2d1cb3e09eca6cf8c4d0a6b68d8341f5f996380bd7834de420d`.

Apply by exact named definitions/anchors, not whole-file replacement; disjoint migrations may proceed. All other target definitions, all existing scope/pause/preparation helpers, legacy helper signatures/defaults, and every other shared-helper test remain untouched.

The shared helper's legacy full-builder call currently lacks required owner_lockout_authority. This extraction deliberately preserves that existing wrapper call rather than broadening into its many other callers. No claim that those legacy callers pass is made; none should be executed as verification of this accepted migration.

## Import changes (complete)

```diff
*** Begin Patch
*** Update File: tests/integration/actions/test_external_execution.py
@@
 from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
 
+from tests.fixtures.owner_lockout_custody import owner_sync_connection
 from tests.identity_support import (
*** Update File: tests/integration/storage/test_owner_overview_snapshots.py
@@
-from tests.fixtures.owner_lockout_custody import owner_original, owner_sync_connection
+from tests import owner_lockout_support as lockout_support
+from tests.fixtures.owner_lockout_custody import (
+    owner_cleanup_note,
+    owner_original,
+    owner_sync_connection,
+)
@@
 from tests.integration.actions.test_external_execution import (
-    _build_environment,
     _claim_authenticator,
*** End Patch
```

The added custody import has no source import back to owner_lockout_support, metadata tests, or external-execution tests; no new cycle was found. Target's module alias references the same support module already imported for canonical helpers, not a second fixture/plugin instance.

## Shared-helper change 1: complete provider class replacement

In `tests/integration/actions/test_external_execution.py`, replace only `class _SqlObservingReachyProvider`, ending immediately before `class _SqlDeletingProfileExportProvider`. That neighboring deleting provider stays byte-identical.

The two optional parameters default to None. Legacy callers retain their raw engine route and dynamic global generation expectation; the new accepted caller explicitly supplies both. Receipt construction, calls/observed collections, result behavior, and receipt UUID allocation position are unchanged.

```python
class _SqlObservingReachyProvider:
    provider_name = "reachy_fake"
    action_names = frozenset({"reachy.gesture_test"})

    def __init__(
        self,
        engine: Engine,
        clock: _Clock,
        *,
        include_result: bool = False,
        custody: Any | None = None,
        expected_owner_generation: int | None = None,
    ) -> None:
        self._engine = engine
        self._clock = clock
        self._include_result = include_result
        self._custody = custody
        self._expected_owner_generation = expected_owner_generation
        self.calls: list[tuple[ValidatedActionProposal, AuthContext]] = []
        self.observed: list[_ObservedProviderIo] = []
        self._receipt_id = uuid4()

    async def execute(
        self,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
    ) -> ActionReceipt | ExternalActionCompletion:
        self.calls.append((proposal, auth))
        assert auth.grant_id is not None
        observed = _assert_sent_claim_is_durable_before_provider_io(
            self._engine,
            proposal=proposal,
            auth=auth,
            provider_name=self.provider_name,
            custody=self._custody,
            expected_owner_generation=self._expected_owner_generation,
        )
        self.observed.append(observed)
        receipt = ActionReceipt(
            receipt_id=self._receipt_id,
            proposal_id=proposal.draft.proposal_id,
            household_id=proposal.binding.household_id,
            action_name=proposal.draft.action_name,
            resource_scope=proposal.resource_scope,
            resource_id=proposal.draft.resource_id,
            idempotency_key=proposal.draft.idempotency_key,
            outcome="executed",
            reason_code="reachy_gesture_test_executed",
            occurred_at=self._clock.now(),
        )
        if not self._include_result:
            return receipt
        return ExternalActionCompletion(
            receipt=receipt,
            result=ActionResult(
                proposal_id=proposal.draft.proposal_id,
                idempotency_key=proposal.draft.idempotency_key,
                subject_id=auth.subject_id,
                grant_id=auth.grant_id,
                receipt_id=receipt.receipt_id,
                receipt=receipt,
                media_type="application/json",
                cache_control="no-store",
                document=MappingProxyType({"observed": "reachy-ok"}),
                expires_at=receipt.occurred_at + timedelta(minutes=10),
                filename="reachy-result.json",
            ),
        )
```

## Shared-helper change 2: exact allocation wrapper plus extracted composition

Replace only `def _build_environment` with these two complete definitions, immediately before existing `def _receipt_authenticator`. Both authenticator helper bodies remain unchanged: receipt offset29/action-receipt-integration-v1 and claim offset83/action-claim-integration-v1.

The wrapper's original signature and allocation prefix through the full identity construction are exact. make_provider is a delayed constructor, not an already-created provider: its invocation remains at the original point after action-result facade installation and before provider registry/executor/scope construction. Consequently the provider receipt UUID stays before the target's resource/idempotency/turn/draft UUIDs, with no added UUID call. Existing mutation_scope_factory is still called once, at the same original point after executor construction.

The extracted body preserves all collaborator construction order and values. Its descriptor installer is the legacy factory's actual registration method for old callers, but dict.update for the accepted caller. It never guesses a fallback service/factory or calls a supplied registry later during execution.

```python
def _build_environment(
    engine: Engine,
    *,
    include_result: bool = False,
    provider_kind: Literal["reachy", "profile_export_delete_target"] = "reachy",
    mutation_scope_factory: Callable[[AsyncUnitOfWorkFactory], object] | None = None,
    action_authorities_installed: bool = False,
    replay_policy: Literal["deny", "idempotent_resume"] = "deny",
) -> _ActionExecutionEnvironment:
    clock = _Clock()
    keys = task1_test_identity_keys()
    factory, factory_budget_guard = build_test_task1_accounting_factory(engine, clock, keys)
    identity = build_task1_identity_container(
        factory,
        clock,
        keys,
        budget_guard=factory_budget_guard,
        action_authorities_installed=action_authorities_installed,
    )

    def make_provider() -> _SqlActionProvider:
        if provider_kind == "profile_export_delete_target":
            return _SqlDeletingProfileExportProvider(engine, clock)
        return _SqlObservingReachyProvider(engine, clock, include_result=include_result)

    return _compose_environment(
        factory=factory,
        clock=clock,
        keys=keys,
        identity_services=identity.identity_services,
        provider_factory=make_provider,
        install_repository_facades=factory.register_repository_facades,
        mutation_scope_factory=mutation_scope_factory,
        replay_policy=replay_policy,
    )


def _compose_environment(
    *,
    factory: AsyncUnitOfWorkFactory,
    clock: Any,
    keys: Any,
    identity_services: Any,
    provider_factory: Callable[[], _SqlActionProvider],
    install_repository_facades: Callable[[Mapping[str, Any]], None],
    mutation_scope_factory: Callable[[AsyncUnitOfWorkFactory], object] | None = None,
    replay_policy: Literal["deny", "idempotent_resume"] = "deny",
) -> _ActionExecutionEnvironment:
    source_receipts = AuditActionSourceReceiptService(
        chain_key_id=keys.audit_chain.key_id,
        chain_root=keys.audit_chain.root_key,
        payload_key_id=keys.audit_payload.key_id,
        payload_root=keys.audit_payload.root_key,
        clock=clock,
    )
    provenance = ActionProposalProvenance(
        b"p" * 32,
        key_id="action-provenance-test-v1",
    )
    binding_verifier = ActionBindingVerifier()
    registry = ActionRegistry.default()
    audit = _RecordingAudit()
    approval_commitments = ApprovalEvidenceCommitments(
        PrivateCommitmentService(task1_test_identity_keys().action_parameters)
    )
    approval_evidence = ApprovalEvidenceRepository(commitments=approval_commitments)
    proposals = ActionProposalService(
        approval_evidence=approval_evidence,
        approval_commitments=approval_commitments,
        validator=ActionValidator(registry, ActionResourceScopeBuilder(), clock),
        provenance=provenance,
        source_evidence=_LocalSourceEvidence(source_receipts),
        crypto=ActionProposalCrypto(
            bytes(range(32)),
            source_key_id="action-parameters-root-test-v1",
        ),
        binding_verifier=binding_verifier,
        uow_factory=factory,
        audit=audit,
        audit_mapper=_ProposalAuditMapper(),
        clock=clock,
    )
    receipt_validator = ActionReceiptValidator()
    install_repository_facades(action_repository_facades())
    install_repository_facades(action_receipt_repository_facades(_receipt_authenticator()))
    install_repository_facades(
        action_claim_repository_facades(
            _claim_authenticator(),
            ActionExecutionClaimAuthorityService(
                proposals=proposals,
                authentication=identity_services.authentication,
                binding_verifier=binding_verifier,
                receipt_validator=receipt_validator,
            ),
        )
    )
    action_results = SqlOneTimeActionResultStore(
        factory,
        clock=clock,
        token_factory=lambda: "reachy-result-token-000000000000",
    )
    install_repository_facades(action_result_repository_facades(action_results))
    provider = provider_factory()
    providers = ActionProviderRegistry()
    providers.register_external(provider, replay_policy=replay_policy)
    executor = ActionExecutor(
        policy=identity_services.policy,
        policy_requests=ActionPolicyRequestFactory(registry, binding_verifier),
        providers=providers,
        receipt_validator=receipt_validator,
        clock=clock,
    )
    mutation_scope = (
        _MutationScope(factory)
        if mutation_scope_factory is None
        else mutation_scope_factory(factory)
    )
    coordinator = ActionMutationCoordinator(
        history=AcceptedActionApprovalHistory(
            evidence=approval_evidence,
            commitments=approval_commitments,
        ),
        proposals=proposals,
        authentication=identity_services.authentication,
        executor=executor,
        receipt_audits=_ReceiptAuditMapper(),
        claim_audits=ActionClaimAuditMapper(
            _Ids(),
            _Pseudonyms(),
            PrivateCommitmentService(keys.audit_payload),
        ),
        audit=audit,
        mutation_scope=mutation_scope,
    )
    return _ActionExecutionEnvironment(
        factory=factory,
        authentication=identity_services.authentication,
        proposals=proposals,
        provenance=provenance,
        source_receipts=source_receipts,
        action_results=action_results,
        provider=provider,
        coordinator=coordinator,
        audit=audit,
        mutation_scope=mutation_scope,
    )
```

## Shared-helper change 3: complete durable-before-provider observer

Replace only `def _assert_sent_claim_is_durable_before_provider_io`, ending immediately before `async def _load_finished_state`.

The accepted path checks exact engine identity and explicit positive integer generation, then enters the existing observed sync connection. It preserves one physical connection for the same four original queries, no await inside that window, and the complete original assertions before actual receipt creation. No cursor/connection escapes. The existing synchronously fetched mappings remain lexical data in this synchronous helper, not a run_sync return or a new native owner.

The generation expression is evaluated at the original assertion location, retaining dynamic _OWNER_GENERATION semantics for legacy callers. Accepted construction avoids the old global monkeypatch altogether. There is no installed-state read, raw-handle bypass, fabricated observed state, or manual cleanup.

```python
def _assert_sent_claim_is_durable_before_provider_io(
    engine: Engine,
    *,
    proposal: ValidatedActionProposal,
    auth: AuthContext,
    provider_name: str,
    custody: Any | None = None,
    expected_owner_generation: int | None = None,
) -> _ObservedProviderIo:
    assert auth.grant_id is not None
    if custody is not None:
        if engine is not custody["engine"]:
            raise AssertionError("provider observation requires the exact owned engine")
        if type(expected_owner_generation) is not int or expected_owner_generation < 1:
            raise AssertionError("provider observation requires an explicit owner generation")
    manager = engine.connect() if custody is None else owner_sync_connection(custody)
    with manager as connection:
        claim = (
            connection.exec_driver_sql(
                "SELECT proposal_id,grant_id,provider_name,state,receipt_id,sent_at,finished_at "
                "FROM action_execution_claims WHERE proposal_id=?",
                (str(proposal.draft.proposal_id),),
            )
            .mappings()
            .one()
        )
        stored_proposal = (
            connection.exec_driver_sql(
                "SELECT status,execution_receipt_id FROM action_proposals WHERE id=?",
                (str(proposal.draft.proposal_id),),
            )
            .mappings()
            .one()
        )
        receipt_count = connection.exec_driver_sql(
            "SELECT count(*) FROM action_receipts WHERE proposal_id=?",
            (str(proposal.draft.proposal_id),),
        ).scalar_one()
        grant = (
            connection.exec_driver_sql(
                "SELECT consumed_at,subject_authority_generation "
                "FROM authentication_grants WHERE id=?",
                (str(auth.grant_id),),
            )
            .mappings()
            .one()
        )

    assert _text(claim, "proposal_id") == str(proposal.draft.proposal_id)
    assert _text(claim, "grant_id") == str(auth.grant_id)
    assert _text(claim, "provider_name") == provider_name
    assert _text(claim, "state") == "sent"
    assert claim["receipt_id"] is None
    assert _text(claim, "sent_at")
    assert claim["finished_at"] is None
    assert _text(stored_proposal, "status") == "pending"
    assert stored_proposal["execution_receipt_id"] is None
    assert receipt_count == 0
    assert _text(grant, "consumed_at")
    assert _integer(grant, "subject_authority_generation") == (
        _OWNER_GENERATION if expected_owner_generation is None else expected_owner_generation
    )
    return _ObservedProviderIo(
        proposal_status=_text(stored_proposal, "status"),
        claim_state=_text(claim, "state"),
        receipt_count=cast(int, receipt_count),
        consumed_grant_generation=_integer(grant, "subject_authority_generation"),
    )
```

## Target helpers: two complete classes

In `tests/integration/storage/test_owner_overview_snapshots.py`, insert these classes immediately before existing `class _PauseAfterExternalDispatch`. Do not modify that pause helper or existing `_AcceptedProposalMutationScope`.

The action coordinator delegates its original real external-support _MutationScope(rt.factory). The owner coordinator delegates real AtomicMutationScope(rt.factory) and exposes unchanged active-UOW lookup. The same four collected real descriptor objects are bound to each newly yielded actual original. No wrapping/replacement UOW is yielded; underlying scope activation, exception propagation, token clearing, commit/rollback and terminal close remain real.

```python
class _AcceptedDispatchScope:
    """Bind collected real descriptors inside the delegate's actual original."""

    def __init__(self, delegate: Any, facades: dict[str, Any]) -> None:
        self._delegate = delegate
        self._facades = facades

    def bind(self, uow: Any) -> None:
        for name, descriptor in self._facades.items():
            setattr(uow, name, descriptor.bind(uow))

    @asynccontextmanager
    async def open(self) -> AsyncIterator[Any]:
        async with self._delegate.open() as uow:
            self.bind(uow)
            yield uow


class _AcceptedDispatchOwnerScope(_AcceptedDispatchScope):
    def __init__(self, factory: Any, facades: dict[str, Any]) -> None:
        super().__init__(AtomicMutationScope(factory), facades)

    def require_active_uow(self) -> Any:
        return self._delegate.require_active_uow()
```

## Target: complete decorated replacement (four cases)

Replace only the decorated `test_actual_external_dispatch_counts_before_owner_finalization` definition.

```python
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize(
    "completion_path",
    ("healthy", "finalize_damaged", "resume_damaged", "replay_provider_mismatch"),
)
async def test_actual_external_dispatch_counts_before_owner_finalization(
    persona_metadata_runtime,
    completion_path: str,
) -> None:
    rt = persona_metadata_runtime
    facades: dict[str, Any] = {}
    environment = external_support._compose_environment(
        factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        identity_services=rt.base.services,
        provider_factory=lambda: external_support._SqlObservingReachyProvider(
            rt.base.custody["engine"],
            rt.clock,
            custody=rt.base.custody,
            expected_owner_generation=rt.context.principal.owner_generation,
        ),
        install_repository_facades=facades.update,
        mutation_scope_factory=lambda factory: _AcceptedDispatchScope(
            external_support._MutationScope(factory), facades
        ),
    )
    assert set(facades) == {
        "action_proposals",
        "action_receipts",
        "action_execution_claims",
        "action_results",
    }
    resource_id, idempotency_key, turn_id = uuid4(), uuid4(), uuid4()
    proposal_context = ProposalContext(
        household_id=rt.household,
        subject_id=rt.owner,
        actor_subject_id=rt.owner,
        session_id=rt.context.principal.admin_session_id,
        turn_id=turn_id,
    )
    draft = DiagnosticActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        action_name="reachy.gesture_test",
        resource_type="reachy",
        resource_id=resource_id,
        parameters_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="overview-external-parameters-v1",
            value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        ),
        uncertainty_micros=0,
        expires_at=rt.clock.now() + timedelta(minutes=5),
        idempotency_key=idempotency_key,
        registered_asset_id="fixture-wave-v1",
    )
    intent_commitment = Commitment(
        algorithm="HMAC-SHA-256",
        key_id="overview-external-intent-v1",
        value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
    )
    mapped = MappedOwnerMutation(
        draft=draft,
        context=proposal_context,
        resource_scope=f"reachy:{resource_id}",
        intent_commitment=intent_commitment,
        display_text="Run overview external gesture test",
    )
    paused_actions = _PauseAfterExternalDispatch(environment.coordinator)
    coordinator = MutationCoordinator(
        proposals=environment.proposals,
        prepared_display=PreparedMutationDisplayCipher(
            bytes(range(32)),
            source_key_id="overview-external-display-v1",
            household_id=rt.household,
        ),
        mapper=_ChronologyMapper(mapped),
        authority=rt.service,
        clock=rt.clock,
        ids=_Ids(),
        uow_factory=_AcceptedDispatchOwnerScope(rt.factory, facades),
        actions=paused_actions,
    )

    async def exercise() -> None:
        task: asyncio.Task[Any] | None = None
        execution_worker: asyncio.Task[Any] | None = None
        primary: BaseException | None = None
        try:
            async with owner_original(rt.factory) as uow:
                environment.mutation_scope.bind(uow)
                source_receipt_id = await environment.source_receipts.issue_in_uow(
                    uow, proposal_context, origin="admin"
                )
                await uow.commit()
            environment.provenance.attach_local(
                draft,
                proposal_context,
                source_receipt_id=source_receipt_id,
                origin="admin",
            )
            prepared = await coordinator.prepare(rt.context, object(), idempotency_key)
            challenge = await environment.authentication.start(
                AuthenticationRequest(
                    subject_id=rt.owner,
                    binding=prepared.binding,
                    requested_assurance=AssuranceLevel.CONFIRMED,
                )
            )
            grant = await environment.authentication.verify(
                AuthenticationResponse(
                    challenge_id=challenge.challenge_id,
                    response="CONFIRM",
                    occurred_at=rt.clock.now(),
                )
            )
            task = lockout_support._tracked_worker(
                rt.factory,
                coordinator.execute(
                    rt.context,
                    object(),
                    idempotency_key,
                    grant.grant_id,
                ),
            )
            execution_worker = task
            await asyncio.wait_for(paused_actions.completed.wait(), timeout=5)
            async with owner_original(rt.factory) as uow:
                environment.mutation_scope.bind(uow)
                during_dispatch = await uow.run_sync(
                    lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
                )
                await uow.rollback()
            snapshot = overview_snapshot_from_data(during_dispatch)
            assert snapshot.pending_operation_count == 1
            assert snapshot.next_operation_change_at is None
            assert len(environment.provider.calls) == 1

            def read_durable_state(connection: Any) -> tuple[Any, ...]:
                return tuple(
                    connection.exec_driver_sql(
                        "SELECT pm.state,p.status,c.state,p.execution_receipt_id,c.receipt_id "
                        "FROM prepared_mutations pm "
                        "JOIN action_proposals p ON p.id=pm.proposal_id "
                        "JOIN action_execution_claims c ON c.id=pm.claim_id "
                        "WHERE pm.id=?",
                        (str(prepared.id),),
                    ).one()
                )

            durable_state = await _canonical_sql(rt.factory, read_durable_state)
            assert durable_state[:3] == ("external_pending", "executed", "succeeded")
            assert durable_state[3] == durable_state[4]

            if completion_path in {"healthy", "replay_provider_mismatch"}:
                paused_actions.release.set()
                receipt = await asyncio.wait_for(task, timeout=5)
                task = None
                assert receipt.proposal_id == prepared.proposal.draft.proposal_id
                if completion_path == "replay_provider_mismatch":
                    async with owner_original(rt.factory) as uow:
                        environment.mutation_scope.bind(uow)
                        claim = await uow.action_execution_claims.get_by_proposal(
                            prepared.proposal.draft.proposal_id
                        )
                        await uow.rollback()
                    assert claim is not None
                    mismatched = replace(claim, provider_name="substituted")
                    sealed = _claim_authenticator().seal(mismatched)

                    def replace_provider(connection: Any) -> int:
                        return connection.exec_driver_sql(
                            "UPDATE action_execution_claims SET provider_name=?,"
                            "claim_hmac_key_id=?,claim_hmac=? WHERE id=?",
                            (
                                mismatched.provider_name,
                                sealed.commitment.key_id,
                                base64.b64decode(sealed.commitment.value_b64, validate=True),
                                str(mismatched.claim_id),
                            ),
                        ).rowcount

                    updated = await _canonical_sql(rt.factory, replace_provider, commit=True)
                    assert updated == 1
                    with pytest.raises(
                        PermissionError, match="action_execution_claim_state_invalid"
                    ):
                        await coordinator.execute(
                            rt.context,
                            object(),
                            idempotency_key,
                            grant.grant_id,
                        )
                    assert len(environment.provider.calls) == 1
            else:

                def delete_evidence(connection: Any) -> int:
                    return connection.exec_driver_sql(
                        "DELETE FROM action_approval_event_evidence WHERE request_id=?",
                        (str(prepared.proposal.draft.proposal_id),),
                    ).rowcount

                deleted = await _canonical_sql(rt.factory, delete_evidence, commit=True)
                assert deleted == 1
                if completion_path == "finalize_damaged":
                    paused_actions.release.set()
                    with pytest.raises((PermissionError, ValueError)):
                        await asyncio.wait_for(task, timeout=5)
                    task = None
                else:
                    task.cancel()
                    with pytest.raises(asyncio.CancelledError):
                        await task
                    task = None
                    with pytest.raises((PermissionError, ValueError)):
                        await coordinator.execute(
                            rt.context,
                            object(),
                            idempotency_key,
                            grant.grant_id,
                        )
                assert (
                    await _canonical_sql(
                        rt.factory,
                        lambda connection: connection.exec_driver_sql(
                            "SELECT state FROM prepared_mutations WHERE id=?",
                            (str(prepared.id),),
                        ).scalar_one(),
                    )
                    == "external_pending"
                )
                assert len(environment.provider.calls) == 1
        except BaseException as error:
            primary = error
            raise
        finally:
            paused_actions.release.set()
            try:
                if task is not None:
                    await asyncio.wait_for(task, timeout=5)
            except BaseException as cleanup:
                if primary is None:
                    primary = cleanup
                    raise
                owner_cleanup_note(
                    primary, f"overview_dispatch_join_secondary:{type(cleanup).__name__}"
                )
            finally:
                if execution_worker is not None:
                    await lockout_support._settle_worker(
                        rt.factory, execution_worker, paused_actions.release, primary
                    )

    await _canonical_await(rt.factory, exercise())
```

## Preservation evidence and actual boundaries

Source/text checks performed without Python execution:

- Normalizing only injected identity_services, installer name, and delayed provider constructor restores the **entire** original common composition body exactly.
- Wrapper allocation prefix is exact; original signature/defaults remain exact. No legacy factory registration is reordered.
- Target retains all twelve original assertions and four raises contexts. It adds one exact set-of-four-descriptors assertion. Parameter names/values/order are unchanged.
- Provider produces its actual original receipt only after the actual four-query durable observation; no fabricated success, grant, authority, accepted history, receipt, or execution result is introduced.
- Original source receipts, local evidence verifier, proposal provenance/crypto, approval evidence/history, claim authority, policy/executor, audit mappers, result store/token factory, and replay policy deny are retained. The target supplies existing real identity services and the exact existing clock/key bundle instead of allocating a second container/factory/clock.

The original helper clock is explicitly aligned to the metadata clock before the old target's first operation. This candidate simply uses that exact metadata clock throughout and never advances it. It does not reuse the lifecycle test's expired-grant timing adaptation. Existing synthetic owner reader session provenance stays explicit; real local CONFIRMED grant issuance/consumption is not described as WebAuthn/family qualification.

The pause helper's completed event still follows real ActionMutationCoordinator.complete_post_commit, which has already committed the action receipt, succeeded claim, and executed proposal and exited that original. The owner coordinator is paused before its own finalization, outside an original. The parent therefore observes the original external_pending/executed/succeeded and matching-receipt boundary with pending1/no deadline/one provider call. Parent tamper/read operations occur only after that true event.

Inside provider execution, the action coordinator has exited its mark-sent original before calling the provider. The parent is only waiting for completed. Existing owner_sync_connection performs real require_owner_observation before and after its synchronous read window; if an original is actually still live, the gate fails rather than being bypassed. The provider then creates its unchanged receipt and real finalization proceeds.

All four original branches remain: healthy completion; validly re-MACed provider mismatch denied without second dispatch; committed accepted-evidence deletion causing live owner-finalization denial; and committed deletion followed by actual cancellation/CancelledError and real resumed execution denial. Exact UPDATE/DELETE inputs and rowcount1 checks remain. Damaged paths still assert external_pending and one provider call.

Task lifecycle: the actual execution child is registered through existing _tracked_worker. A separate execution_worker reference survives original task=None assignments after terminal awaits. Original five-second completed/result/finally waits remain. Finally releases the pause, preserves/notes primary versus secondary errors, and calls the real existing _settle_worker for the actual child before the accepted fixture finalizer. Both parent and child are tracked; no fake close/state flags, local factory.aclose, engine.dispose, orphaned callback, or global monkeypatch undo. The fixture remains the only native/factory lifetime owner.

SQL readbacks in the asynchronous controller are materialized tuples/scalars inside canonical SQL; mutation callbacks return rowcount and commit exactly once. The synchronous provider observer does not use a nested canonical worker. Auth internals and both actual scopes use the same observed factory; descriptor binding merely supplies real repositories on those originals.

## Review and verification requirements

The candidate is complete but not application-approved. Independently review the entire two-file change, legacy default extraction, construction/UUID order, engine identity/owner-generation route, scope identities, callback closed-data boundary, pause ordering and Stop/settlement paths. In particular do not treat source-only proof as demonstrated native release or assume the provider window is safe without the actual gate.

ROOT alone should apply the coherent helper+target patch after review, preserve beforeimages, prove whole-file reconstruction outside the named scopes, run statics, and execute the exact original four parameter nodes under accepted custody. Retain real failures/diagnostics; no artificial missing-helper RED and no prohibited legacy native fixtures. Do not broaden into include_result=True, deleting-provider execution, actual Reachy/network access, additional matrices, or unrelated legacy helper migrations. These four cases remain outstanding until actual terminal verification.

