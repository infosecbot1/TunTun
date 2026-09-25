from __future__ import annotations

from uuid import uuid4

import pytest

from tests.fixtures.search_status_owned import _cursor, _owner
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)
from tests.integration.search.test_search_status_route_writes import (
    _adapter,
    _changed,
    _persist,
    _reserved_route,
    _seal,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


@pytest.mark.parametrize("damage", [None, "subject", "generation"])
async def test_actual_route_writer_matches_original_admitted_subject(
    database, route_clock, catalog, budget_evidence, damage
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        route = await _reserved_route(database, owner)
        assert route.subject_id == owner.subject.subject_id
        assert route.subject_authority_generation == owner.subject.subject_authority_generation
        if damage == "subject":
            route = _changed(route, subject_id=uuid4())
        elif damage == "generation":
            route = _changed(
                route,
                subject_authority_generation=owner.subject.subject_authority_generation + 1,
            )
        permit = _seal(owner, route)
        adapter, originals = _adapter(database, owner)
        before, cursor = await _snapshot(database), _cursor(owner)
        try:
            if damage is None:
                await _persist(adapter, owner, route, permit)

                def verify(tx):
                    observed = owner.repository.select_in_uow(tx, household_id=route.household_id)
                    assert observed.route_authorization_id == route.route_authorization_id
                    bound = owner.repository._subject_bindings.require(
                        tx,
                        key=observed.operation_key,
                        turn_id=route.turn_id,
                        admitted_at=observed.admitted_at,
                        route=route,
                    )
                    assert bound.subject_id == owner.subject.subject_id
                    assert bound.generation == owner.subject.subject_authority_generation

                original = database.factory()
                owner.originals.append(original)
                written = await _snapshot(database)
                async with original:
                    assert await original.run_sync(verify) is None
                    await original.rollback()
                assert original.terminal_release_complete
                assert original.transaction_outcome.state == "rolled_back"
                assert await _snapshot(database) == written
            else:
                with pytest.raises(PermissionError, match="^search_operation_subject_unavailable$"):
                    await _persist(adapter, owner, route, permit)
                assert await _snapshot(database) == before
                assert _cursor(owner) == cursor
            assert len(originals) == 1
            assert originals[0].terminal_release_complete
            assert originals[0].transaction_outcome.state == (
                "committed" if damage is None else "rolled_back"
            )
        finally:
            for original in originals:
                await original.aclose()
