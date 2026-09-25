# Entry sql fixture binding brief

STATUS: RELEASED by ROOT after plan16d6f77c and independent review6e9ae5ce (Spec/Quality PASS, fully read be2c70). Only the exclusive paths below are released. Runtime remains ROOT-only and held until frozen source approval.

Plan: search-route-entry-partial-sql-capture-plan.md, SHA256 16d6f77c708f7a24794250abffa054c8790e9095382432a403c9e350a6ee288a.

## Global constraints, source witness, and gates

- Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`. All relative paths below resolve here.
- Only four Python files are in proposed scope: modify `tests/integration/search/test_search_owned_route_entry_faults.py`; create `tests/fixtures/search_route_entry_partial_capture_probe.py`; create `tests/fixtures/search_route_entry_sql_capture_probe.py`; create `tests/fixtures/search_route_entry_rollback_domain.py`. ROOT selected the fourth path during plan preflight to avoid duplicating roughly 150 identical invariant lines. This minor preapproved refinement has no effect on the immutable existing lifetime helper or accepted factory/constructor code.
- Shared runner, factory fixture, constructor fixture, production, other tests/helpers and UNKNOWN remain byte-identical. No runner clone, generic acceptance mode, additional factory/constructor observer, native recovery, replay, new snapshot/SQL query, or error suppression.
- Contributors perform no imports, collection, tests, lint, formatting, runtime, Git, install, network, native/installed-database, robot, VPN, or deletion actions. ROOT alone owns authorized runtime; at most two bounded independent groups concurrently. No Git operations are planned.
- Current accepted manifest `.superpowers/sdd/search-route-entry-constructor-source.sha256`: `af90b9bfd23fec17a19ad87b62585dbc98c485861b51b802f03d2059df78b7a7`. Caller and frozen beforeimage `.superpowers/sdd/entry-partial-sql-before/test_search_owned_route_entry_faults.py`: `04e55f967d671e0b753fb8c7b8f786984ca391331b0f3f9b6f5e2e49d87a2289`; ROOT's beforeimage comparison `6bc364` matched.
- Immutable fixtures: shared `ab8d24532376da0b05bebf18c98dee5a628cd071515c680ca8f2f02e1a0615e4`; factory `1d7bbe61af01383c0f4a29f6f8cdb13559d2b8029819266f93a635366333f537`; constructor `abbf6ba6f84a864c27dfaf2d6de6a823428d69fc0e8ad8aaba38d288198a0b74`.
- Original full assessment `.superpowers/sdd/search-route-entry-partial-sql-design-assessment.md` was `9eb5cd60b01ffc9688a9d966c46eee8cc90f4735d6569b8653ecfd62b4b1b2ad`, ROOT full read `30599d`; its topology section is now updated to the ROOT-selected fourth path and frozen at `b6dd4c341f31eb29b90467de9a965a3eca2f09950b82adecd254ba6e8b6fb1af`.
- Exact RED partial1: raw `.superpowers/sdd/search-route-entry-partial-baseline-terminal.json`, SHA `9ab6e6ec263f9af8225fb1206ce297f70b76c81df5df69765fba2440c83d3215`, `cddc4a`/session13355/terminal`36d5c0`, exit1, 1FAIL+1teardownERROR+known warning, 2.45s.
- Exact RED SQL7: raw `.superpowers/sdd/search-route-entry-sql-baseline-terminal.json`, SHA `873b7ba0f1fbea3d6d883d87fe19b7e0b97994244a6cb125e37cfcbd88ea8e75`, `a26719`/session53006/terminal`ed73fc`, exit1, 7FAIL+7teardownERROR+known warning, 12.65s. ROOT inspected all 51,313 output characters. Both runs are terminal.
- Those REDs establish completed original body/harness (SQL includes trigger drop), normal await-anext unwind, and actual capture.finish_task manager error `SafetyBlockedError("turn_safety_blocked:provider_operations_unproven")` caused by `RuntimeError("operation_coverage_unproven")`. They do not establish the proposed extra predicates, C-first custody, repaired-child behavior, or actual first-C database-finalizer refusal.
- Gates remain separate: independent plan review; ROOT full read and explicit four-path source release; independent frozen source review and whole-beforeimage reconstruction before runtime; ROOT qualification; independent source/evidence review before accepting 72 distinct nodes. ROOT's separately launched exact UNKNOWN baseline (`970301`/session80285) is now terminal `06b350`, exit1, 1FAIL+1ERROR+known warning in2.47s; raw SHA `4054e56f65b9db37766f04728c1a966ebd17deaddb34237154b1d848b0dcfa54`. ROOT reports the actual line330 pending-close guard and unchanged caller `04e55f96`. This separately observed negative boundary remains outside grouped8 source/test scope; its completion does not itself release Python work.


## Your exclusive path and requirements

Create ONLY tests/fixtures/search_route_entry_sql_capture_probe.py using the complete source below. ROOT owns caller extraction and tests/fixtures/search_route_entry_rollback_domain.py. The other worker owns the other domain fixture. Do not edit those paths, existing lifetime/factory/constructor probes, or any production source.

The helper require_rolled_back_entry(state) is mandatory. It returns validated database, body_task, evidence, entry, body, cleanup, task, primary, cancellation, original, outcome, attempt references only after strict same-ID rolled_back invariants. This is not an optional acceptance result; run every subsequent domain assertion. Parent imports stay standard-library only. No imports, runtime, collection, lint or formatting by workers. ROOT runs exact existing SQL7 nodes after source approval.

## Complete implementation

```python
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
        "owned_route_fault_provider_call_close", "injected owned route provider_call_close",
        "UPDATE provider_calls SET outcome='cancelled'",
    ),
    "reservation_release": (
        "owned_route_fault_reservation_release", "injected owned route reservation_release",
        "UPDATE budget_reservations SET state='released'",
    ),
    "marker_delete": (
        "owned_route_fault_marker_delete", "injected owned route marker_delete",
        "DELETE FROM idempotency_receipts WHERE id=?",
    ),
    "index_delete": (
        "owned_route_fault_index_delete", "injected owned route index_delete",
        "DELETE FROM search_status_route_index",
    ),
    "canonical_delete": (
        "owned_route_fault_canonical_delete", "injected owned route canonical_delete",
        "DELETE FROM runtime_settings WHERE key=?",
    ),
    "current_cas": (
        "owned_route_fault_current_cas", "injected owned route current_cas",
        "UPDATE search_status_current SET route_authorization_id=NULL",
    ),
    "outbox_insert": (
        "owned_route_fault_outbox_insert", "injected owned route outbox_insert",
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
        expected_trigger, expected_tag, expected_fragment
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
        assert all(sql_original is not retained for inventory, _, _ in evidence["inventories"]
                   for retained in inventory)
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
            database, clock, catalog, budget_evidence, patch, stage,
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
```

## Delivery contract

Use apply_patch. Read back and self-review source, compare exact plan assembly. Report source-only implementation, changed path and SHA256, concerns, and that ROOT qualification is pending. Write .superpowers/sdd/search-route-entry-sql-implementation-report.md. No commits. No claims of pass/native cleanup. Return DONE or a specific concern. ROOT owns source review, formatting and all test evidence.
