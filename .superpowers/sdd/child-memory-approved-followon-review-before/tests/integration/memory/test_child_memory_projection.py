from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import event
from tuntun_contracts.base import Sensitivity
from tuntun_contracts.memory import MemoryKind, MemoryQuery, MemoryReadContext

from tests.integration.memory.test_child_memory_decisions import _prepare
from tests.integration.memory.test_child_memory_proposal_authority import (
    _Harness,
    _replace_consent_through_real_service,
    child_runtime,
)

__all__ = ["child_runtime"]


async def _query_with_body_select_observer(
    harness: _Harness,
) -> tuple[tuple[object, ...], tuple[str, ...]]:
    body_selects: list[str] = []

    def observe(
        _connection: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        normalized = " ".join(statement.lower().split())
        if normalized.startswith("select") and "content_json" in normalized:
            body_selects.append(normalized)

    event.listen(harness.engine, "before_cursor_execute", observe)
    try:
        records = await harness.runtime.memory_queries.query(
            MemoryQuery(
                household_id=harness.household_id,
                subject_id=harness.child_id,
                kinds=(MemoryKind.PREFERENCE,),
                maximum_sensitivity=Sensitivity.RESTRICTED,
                limit=6,
            ),
            MemoryReadContext(
                household_id=harness.household_id,
                actor_subject_id=harness.guardian_id,
            ),
        )
    finally:
        event.remove(harness.engine, "before_cursor_execute", observe)
    return records, tuple(body_selects)


@pytest.mark.asyncio
async def test_recall_denies_before_body_after_new_child_consent_replaces_record_receipt(
    child_runtime: _Harness,
) -> None:
    staged, grant_id, _result_id, _proposal = await _prepare(child_runtime)
    await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant_id)

    child_runtime.clock.current += timedelta(seconds=1)
    replacement = await _replace_consent_through_real_service(
        child_runtime,
        child_runtime.guardian_id,
        1,
    )
    assert replacement.id != child_runtime.current_consent_id

    records, body_selects = await _query_with_body_select_observer(child_runtime)

    assert (records, body_selects) == ((), ())


@pytest.mark.asyncio
async def test_recall_denies_before_body_when_child_record_authority_is_missing(
    child_runtime: _Harness,
) -> None:
    staged, grant_id, result_id, _proposal = await _prepare(child_runtime)
    await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant_id)
    assert result_id is not None
    with child_runtime.engine.begin() as connection:
        deleted = connection.exec_driver_sql(
            "DELETE FROM memory_record_child_authorities WHERE memory_id=?",
            (str(result_id),),
        )
        assert deleted.rowcount == 1

    records, body_selects = await _query_with_body_select_observer(child_runtime)

    assert (records, body_selects) == ((), ())
