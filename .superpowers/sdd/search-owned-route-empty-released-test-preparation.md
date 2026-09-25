# Genuine empty and already-released route test preparation

2026-09-23. Root-owned source preparation. Apply the complete Python block to
`tests/integration/search/test_search_owned_route_empty_released.py` during the
owned-route implementation task, before its production changes. No positive
authority, transaction outcome or source capture is manufactured here.

The cases complement the already installed real unsent/consumed/sent and entry
failure checkpoint. Terminal receipt preservation remains a separately tracked
integration requirement; these cases do not claim to cover it.

```python
from __future__ import annotations

import asyncio
from uuid import UUID

import pytest
from tuntun_core.services.search import route_authorization as routes
from tuntun_core.services.search.source_gate import SourceGate
from tuntun_core.services.search.status_writes import _SourceIds
from tuntun_core.services.search.workflow import InMemoryCitationRegistryManager

from tests.fixtures.search_status_owned import _cursor, _owner, start_deciding
from tests.integration.search.test_search_route_persistence import (
    _cleanup_completion_state,
    _close_through_actual_cleanup,
    _real_route,
)
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


@pytest.mark.parametrize("stage", ("never_started", "rolled_back_start", "deciding"))
async def test_owned_empty_route_is_read_only_and_fully_released(
    database, route_clock, catalog, budget_evidence, monkeypatch, stage
):
    with _owner(database, route_clock, catalog, budget_evidence) as owner:
        if stage == "deciding":
            await start_deciding(database, owner)
        else:
            async with database.factory() as original:
                await original.run_sync(owner.repository.install_legacy_index_in_uow)
                await original.commit()
            if stage == "rolled_back_start":
                start = owner.handoff.status_start(owner.record)
                original = database.factory()
                async with original:
                    owner.handoff.status_bind_transaction(owner.record, start, original)

                    def write(tx):
                        owner.repository.start_in_uow(
                            tx,
                            household_id=start._household_id,
                            operation_id=start._operation_id,
                            turn_id=start._turn_id,
                            context_session_id=start._context_session_id,
                            admitted_at=start._admitted_at,
                            ownership=start,
                        )

                    await original.run_sync(write)
                    await original.rollback()
                assert owner.handoff.status_acknowledge(owner.record, start) == "rolled_back"
                assert original.terminal_release_complete is True
                assert _cursor(owner) is None

        before = await _snapshot(database)
        before_cursor = _cursor(owner)
        handoff, record = owner.handoff, owner.record
        slot = record.status
        assert slot is not None
        lifecycle = routes.SearchRouteTurnLifecycle(
            uow_factory=database.factory,
            revocation_effects=routes.SearchRouteRevocationEffects(
                routes.SearchRouteRevocationOutbox()
            ),
            clock=route_clock.now,
        )
        owned = getattr(lifecycle, "close_owned_turn", None)
        assert callable(owned), "mandatory owned route lifecycle is missing"
        native_factory = handoff._uow_factory
        originals, returned = [], []

        class NoNetwork:
            async def resolve(self, hostname, port):
                raise AssertionError("empty route cleanup must not resolve sources")

            async def head(self, *args, **kwargs):
                raise AssertionError("empty route cleanup must not contact sources")

        network = NoNetwork()
        handoff.citations = InMemoryCitationRegistryManager(
            source_gate=SourceGate(network), head_transport=network, clock=route_clock
        )
        handoff.routes = lifecycle

        def native_original():
            assert asyncio.current_task() is cleanup.owner
            original = native_factory()
            originals.append(original)
            return original

        async def observe_owned(*, handoff, record, cleanup, reason):
            assert asyncio.current_task() is cleanup.owner
            completion = _cleanup_completion_state(slot, cleanup)
            await owned(handoff=handoff, record=record, cleanup=cleanup, reason=reason)
            assert _cleanup_completion_state(slot, cleanup) == completion
            assert _cursor(owner) == before_cursor
            assert slot.route_removal is None
            assert len(originals) == 1
            outcome = originals[0].transaction_outcome
            assert outcome is not None and type(outcome.transaction_id) is UUID
            assert outcome.transaction_id.int != 0 and outcome.state == "rolled_back"
            assert outcome.exit_complete is True
            assert originals[0].terminal_release_complete is True
            assert originals[0]._task_owner is None and originals[0]._sync is None
            returned.append(outcome.transaction_id)

        monkeypatch.setattr(handoff, "_uow_factory", native_original)
        monkeypatch.setattr(lifecycle, "close_owned_turn", observe_owned)
        cleanup = handoff._request(record, "cancel")
        assert cleanup.owner is not None
        primary = asyncio.CancelledError("genuine empty route producer cancellation")
        with pytest.raises(asyncio.CancelledError) as caught:
            try:
                raise primary
            except asyncio.CancelledError as error:
                await handoff.failed(record, error)
                raise
        assert caught.value is primary
        assert cleanup.owner.done() and not cleanup.owner.cancelled()
        assert cleanup.settlement.done() and len(returned) == 1
        assert slot.route_removal is None and _cursor(owner) == before_cursor
        assert not slot.retired and slot.finish_permit is None
        assert slot.acknowledged_cause_generation == 0
        assert cleanup.acknowledged_cause_generation == 0
        assert await _snapshot(database) == before


@pytest.mark.parametrize("consumed", (False, True))
async def test_owned_already_released_unsent_route_removes_only_owned_sources(
    database, route_clock, catalog, budget_evidence, monkeypatch, consumed
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner,
        route,
        adapter,
        signals,
    ):
        call_id = None
        async with database.factory() as original:
            if consumed:
                _, claim = await routes.SqlSearchRouteAuthorizations().consume_for_adapter_in_uow(
                    original, route.route_authorization_id, route_clock.now()
                )
                call_id = claim.provider_call_id
            await original.run_sync(
                lambda tx: routes._release_proven_unsent_search_route_budget_in_transaction(
                    tx, route, route_clock.now()
                )
            )
            await original.commit()
        before = dict(await _snapshot(database))
        removed = _SourceIds(
            reservation_id=route.budget_reservation_id, provider_call_id=call_id
        )
        await _close_through_actual_cleanup(
            database, owner, route, route_clock, monkeypatch, removed_sources=removed
        )
        after = dict(await _snapshot(database))
        assert after["budget_reservations"] == before["budget_reservations"]
        assert after["provider_calls"] == before["provider_calls"]
        assert after["cost_ledger"] == before["cost_ledger"]
        assert signals == ["search_route_revocation"]
        async with database.factory() as original:
            events = await routes.SearchRouteRevocationOutbox().pending_in_uow(original)
            assert len(events) == 1
            assert events[0].revoked_route_authorization_ids == (route.route_authorization_id,)
            selected = await original.run_sync(
                lambda tx: tuple(
                    tx.exec_driver_sql(
                        "SELECT phase,revision,cleanup_complete,route_authorization_id "
                        "FROM search_status_current WHERE household_id=?",
                        (route.household_id.bytes,),
                    ).one()
                )
            )
            assert selected == ("closing", 4, 0, None)
```

Verification: add this file to the native seven-case checkpoint selection.
Before production, all five new executions must fail with the missing owned
lifecycle assertion, not fixture/import errors. After production, all five
must exercise the actual owner and native full release checks.
