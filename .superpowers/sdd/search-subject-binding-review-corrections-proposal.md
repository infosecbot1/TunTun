# Exact checkpoint proposal

## Beforeimage result

4bbc0b: all eight canonical beforeimage modules loaded; same exact node fails at final close with search_status_pending_recovery. No working file swapped.

## Existing compatibility test correction

Add CoverageFaultCode to its existing operation_lifetime import; retain route_lifecycle from tuple position 6 instead of underscore. Replace ONLY its final await workflow.close_turn with:

```python
    with pytest.raises(PermissionError, match="^search_status_pending_recovery$") as caught:
        await workflow.close_turn(TURN_ID, "cancel")
    assert len(route_lifecycle.owned_calls) == 1
    handoff, record, cleanup = route_lifecycle.owned_calls[0]
    assert handoff is workflow._handoff and record is handoff.current
    assert cleanup.owner is not None and cleanup.owner.done()
    assert cleanup.settlement.done()
    assert cleanup.owner.result().error is caught.value
    assert cleanup.settlement.result().error is caught.value
    assert record.lease is None and record.cleanup is None
    assert record.status.cursor.phase == "deciding"
    assert record.status.retired is False
    assert handoff.operations._fault is CoverageFaultCode.CLEANUP_REQUEST_FAILED
```

## New graph regression (run RED before guard)

Append to existing owned test_search_status_graph.py:

```python

@pytest.mark.asyncio
async def test_install_rejects_genuine_foreign_runtime_and_prebound_producer(
    tmp_path, migrated_sqlcipher_engine, clock, monkeypatch
):
    async with (
        _production(tmp_path, migrated_sqlcipher_engine.engine, clock) as (home, home_factory),
        _production(tmp_path, migrated_sqlcipher_engine.engine, clock) as (foreign, foreign_factory),
    ):
        assert home_factory is not foreign_factory
        assert home.core_process_lease.path.parent != foreign.core_process_lease.path.parent
        with (
            _forbid_composition_dispatch(monkeypatch, home),
            _forbid_composition_dispatch(monkeypatch, foreign),
        ):
            own_runtime = _compose(home)
            foreign_runtime = _compose(foreign)
            source = foreign_runtime.workflow._authority_provider
            provider = PersonalizedTurnContextProvider(
                foreign.session_manager, source._identity, source._profiles,
                SessionLanguageRegistry(),
                ContextBuilder(PersonaBuilder.from_directory(Path("prompts"))), clock,
                search_subjects=source,
            )
            # Normal constructor inputs, not mutation of runtime/provider fields.
            recipient = container_module.ProductionContainer(
                core=home.core, core_process_lease=home.core_process_lease,
                budget_reconciler=home.budget_reconciler,
                startup_turn_recovery=home.startup_turn_recovery,
                budget_lifecycle=home.budget_lifecycle,
                turn_coordinator=home.turn_coordinator, session_manager=home.session_manager,
                task1_identity=home.task1_identity, identity_lifecycle=home.identity_lifecycle,
                privacy_post_response=home.privacy_post_response,
                controlled_search=foreign_runtime, resilience=home.resilience,
                search_status_lifecycle=home._search_status_lifecycle,
                search_status_bridge=home._search_status_bridge,
                search_status_repository=home._search_status_repository,
            )
            home_handlers = home.session_manager._session_end_handlers
            foreign_handlers = foreign.session_manager._session_end_handlers
            foreign_preparation = source._status._subject_preparation
            foreign_slot = source._status._slot
            with pytest.raises(TypeError, match="^production search receiving root mismatch$"):
                recipient.install_simulated_guest_app(
                    ports=_Ports(), completed_audio=_CompletedAudio(), household_id=uuid4(),
                    device_id=uuid4(), loopback_host="127.0.0.1",
                    context_provider=provider, provider_egress=_provider_egress(),
                    turn_context_factory=object(),
                )
            assert recipient.simulated_guest_app is None
            assert home.controlled_search is own_runtime
            assert source._context_producer is provider
            assert source._status._subject_preparation is foreign_preparation
            assert source._status._slot is foreign_slot
            assert home.session_manager._session_end_handlers == home_handlers
            assert foreign.session_manager._session_end_handlers == foreign_handlers
            assert home._search_status_bridge._subject_preparation is None
            assert home._search_status_bridge._slot is None
```

## Receiving-root guard

Insert immediately before authority._binding_status() in installer, before any producer allocation/binding:

```python
            if (
                self.task1_identity is None
                or self.privacy_post_response is None
                or authority._sessions is not self.session_manager
                or authority._clock is not self.core.clock
                or authority._uow_factory is not self.core.sqlcipher_uow_factory
                or authority._status is not self._search_status_bridge
                or authority._privacy_authority is not self.privacy_post_response.authority
                or authority._consent_evidence
                is not self.task1_identity.identity_services.consent_evidence
                or search_workflow._uow_factory is not self.core.sqlcipher_uow_factory
                or search_workflow._status_repository is not self._search_status_repository
                or search_workflow._operations is not self.core.operations
                or search_workflow._handoff.status is not self._search_status_bridge
                or search_workflow._handoff._uow_factory is not self.core.sqlcipher_uow_factory
                or search_workflow._handoff._status_repository is not self._search_status_repository
                or search_workflow._handoff.operations is not self.core.operations
            ):
                raise TypeError("production search receiving root mismatch")
```
