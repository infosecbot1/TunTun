"""Seven original SQL route faults with genuine failed-close custody."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

from tests.fixtures.search_route_entry_capture_lifetime import (
    run_entry_capture_child,
    run_entry_capture_probe,
)
from tests.fixtures.search_route_entry_rollback_domain import require_rolled_back_entry

_SQL_FAULTS = {
    "provider_call_close": (
        "owned_route_fault_provider_call_close",
        "injected owned route provider_call_close",
        "UPDATE provider_calls SET outcome='cancelled'",
    ),
    "reservation_release": (
        "owned_route_fault_reservation_release",
        "injected owned route reservation_release",
        "UPDATE budget_reservations SET state='released'",
    ),
    "marker_delete": (
        "owned_route_fault_marker_delete",
        "injected owned route marker_delete",
        "DELETE FROM idempotency_receipts WHERE id=?",
    ),
    "index_delete": (
        "owned_route_fault_index_delete",
        "injected owned route index_delete",
        "DELETE FROM search_status_route_index",
    ),
    "canonical_delete": (
        "owned_route_fault_canonical_delete",
        "injected owned route canonical_delete",
        "DELETE FROM runtime_settings WHERE key=?",
    ),
    "current_cas": (
        "owned_route_fault_current_cas",
        "injected owned route current_cas",
        "UPDATE search_status_current SET route_authorization_id=NULL",
    ),
    "outbox_insert": (
        "owned_route_fault_outbox_insert",
        "injected owned route outbox_insert",
        "INSERT INTO runtime_settings",
    ),
}
_PROBE_ROOTS: list[object] = []


def run_capture_child(tmp_path, scenario):
    assert type(scenario) is str and scenario in _SQL_FAULTS
    run_entry_capture_child(
        tmp_path, module_name=__name__, scenario=scenario, label=f"entry SQL {scenario}"
    )


def _require_sql_fault(state, stage):
    from threading import get_ident
    from uuid import UUID

    from sqlalchemy import event
    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork

    validated = require_rolled_back_entry(state)
    database, body_task = validated["database"], validated["body_task"]
    evidence, entry, body = validated["evidence"], validated["entry"], validated["body"]
    primary = validated["primary"]
    original, outcome, attempt = validated["original"], validated["outcome"], validated["attempt"]
    case = entry["case"]
    assert type(stage) is str and stage in _SQL_FAULTS
    assert evidence["sql_stage"] == stage
    fault = evidence["sql_fault"]
    expected_trigger, expected_tag, expected_fragment = _SQL_FAULTS[stage]
    assert fault["stage"] == stage
    assert (fault["trigger"], fault["tag"], fault["fragment"]) == (
        expected_trigger,
        expected_tag,
        expected_fragment,
    )
    assert fault["engine"] is database.engine is state["engine"]
    assert fault["installed"] is True
    removed = evidence["sql_listener_after_remove"]
    assert removed["listener"] is fault["listener"]
    assert removed["engine"] is database.engine and removed["task"] is body_task
    assert removed["present"] is False
    assert not event.contains(database.engine, "handle_error", fault["listener"])
    (handled,) = fault["handled"]
    statement, original_error, worker_thread = handled
    assert type(statement) is str and expected_fragment in statement
    assert expected_tag in str(original_error)
    assert type(worker_thread) is int and type(fault["body_thread"]) is int
    assert fault["body_thread"] == get_ident()
    assert worker_thread != fault["body_thread"]
    assert body["primary_notes"] == (
        f"additional search cleanup failure: {type(primary).__name__}",
    )
    assert case.pending_probes == []
    assert attempt.bound and attempt.claimed and attempt.sealed
    assert attempt.capture_started and attempt.capture_stored

    transactions = evidence["sql_transactions"]
    assert type(transactions) is list and len(transactions) == 3
    assert tuple(item["role"] for item in transactions) == ("consume", "install", "drop")
    sql_originals = tuple(item["original"] for item in transactions)
    assert len({id(item) for item in sql_originals}) == 3
    for item in transactions:
        assert set(item) == {"role", "original", "outcome", "task"}
        sql_original, sql_outcome = item["original"], item["outcome"]
        assert item["task"] is body_task
        assert type(sql_original) is AsyncUnitOfWork and sql_original is not original
        assert all(
            sql_original is not retained
            for inventory, _, _ in evidence["inventories"]
            for retained in inventory
        )
        assert sql_original.transaction_outcome is sql_outcome
        assert sql_outcome is not None
        assert type(sql_outcome.transaction_id) is UUID and sql_outcome.transaction_id.int != 0
        assert sql_outcome.state == "committed" and sql_outcome.exit_complete is True
        assert sql_original.terminal_release_complete is True
        assert sql_original._sync is sql_original._task_owner is None
        assert not sql_original._owns_lock and not sql_original._owner_claimed
    assert len({item["outcome"].transaction_id for item in transactions}) == 3
    assert all(item["outcome"].transaction_id != outcome.transaction_id for item in transactions)
    dropped = evidence["sql_drop"]
    assert dropped["trigger"] == expected_trigger and dropped["task"] is body_task
    assert dropped["original"] is transactions[2]["original"]
    assert dropped["outcome"] is transactions[2]["outcome"]
    return None


async def _probe(root, stage):
    from tests.integration.search.test_search_owned_route_entry_faults import (
        _run_owned_route_sql_fault_rolls_back_every_destructive_stage,
    )

    assert type(stage) is str and stage in _SQL_FAULTS

    async def run_body(database, clock, catalog, budget_evidence, patch, *, capture_evidence):
        await _run_owned_route_sql_fault_rolls_back_every_destructive_stage(
            database,
            clock,
            catalog,
            budget_evidence,
            patch,
            stage,
            capture_evidence=capture_evidence,
        )

    def require_domain(state):
        return _require_sql_fault(state, stage)

    await run_entry_capture_probe(
        root, run_body=run_body, require_domain=require_domain, retained_roots=_PROBE_ROOTS
    )


if __name__ == "__main__":
    scenario, raw_root = sys.argv[1:]
    assert type(scenario) is str and scenario in _SQL_FAULTS
    selected_root = Path(raw_root)
    assert selected_root.is_absolute() and selected_root.is_dir()
    asyncio.run(_probe(selected_root, scenario))
    print(json.dumps({"scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp()}))
