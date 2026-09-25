# Entry partial fixture binding brief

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

Create ONLY tests/fixtures/search_route_entry_partial_capture_probe.py using the complete source below. ROOT owns caller extraction and tests/fixtures/search_route_entry_rollback_domain.py. The other worker owns the other domain fixture. Do not edit those paths, existing lifetime/factory/constructor probes, or any production source.

The helper require_rolled_back_entry(state) is mandatory. It returns validated database, body_task, evidence, entry, body, cleanup, task, primary, cancellation, original, outcome, attempt references only after strict same-ID rolled_back invariants. This is not an optional acceptance result; run every subsequent domain assertion. Parent imports stay standard-library only. No imports, runtime, collection, lint or formatting by workers. ROOT runs exact existing partial1 nodes after source approval.

## Complete implementation

```python
"""Recovered partial route entry with genuine failed-close custody."""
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

_SCENARIO = "partial_entry"
_PROBE_ROOTS: list[object] = []


def run_capture_child(tmp_path, scenario):
    assert scenario == _SCENARIO
    run_entry_capture_child(
        tmp_path, module_name=__name__, scenario=scenario, label="entry partial"
    )


def _require_partial_entry(state, genuine_methods):
    from uuid import UUID

    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
    from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
    from tests.fixtures.search_answer_direct_capture_probe import _same_items
    from tests.integration.search.test_search_owned_route_entry_faults import _EntryFault

    validated = require_rolled_back_entry(state)
    evidence, entry, body = validated["evidence"], validated["entry"], validated["body"]
    body_task, cleanup, task = validated["body_task"], validated["cleanup"], validated["task"]
    primary, cancellation = validated["primary"], validated["cancellation"]
    original, outcome, attempt = validated["original"], validated["outcome"], validated["attempt"]
    case = entry["case"]
    faults = evidence["partial_faults"]
    active, pause = evidence["partial_active"], evidence["partial_pause"]
    assert primary is faults["primary"]
    assert type(primary) is _EntryFault
    assert primary.args == ("private failure after real BEGIN",)
    secondary = faults["secondary"]
    assert type(secondary) is RuntimeError
    assert secondary.args == ("private first native exit failure",)
    assert secondary is not primary and secondary is not cancellation
    assert body["primary_notes"] == ("additional search cleanup failure: _EntryFault",)
    assert any("cleanup failure" in note for note in primary.__notes__)
    assert all("private first native exit failure" not in note for note in primary.__notes__)
    assert not attempt.bound and not attempt.claimed and not attempt.sealed
    assert not attempt.capture_started and not attempt.capture_stored

    _same_items(faults["methods"], genuine_methods)
    _same_items(evidence["partial_restored"], genuine_methods)
    _same_items(
        (UnitOfWork.__enter__, UnitOfWork.__exit__, AsyncUnitOfWork.aclose),
        genuine_methods,
    )
    (native,) = faults["entered"]
    assert type(native) is UnitOfWork
    _same_items(faults["exit_calls"], [native])
    assert faults["probe_errors"] == []
    (recovery,) = faults["recovered"]
    recovered_original, recovery_task, identity = recovery
    assert recovered_original is original and recovery_task is task
    assert type(identity) is UUID and identity.int != 0
    assert identity == outcome.transaction_id
    (pending_probe,) = case.pending_probes
    _same_items(pending_probe, (attempt, task))

    assert active["original"] is original and active["native"] is native
    assert active["task"] is task and active["cleanup"] is cleanup
    assert active["attempt"] is attempt and active["noted"] is original
    active_outcome = active["outcome"]
    assert active_outcome is not outcome
    assert active_outcome.state == "active" and active_outcome.exit_complete is False
    assert active_outcome.transaction_id == active["transaction_id"] == identity
    assert active["original_owner"] is active["factory_owner"] is task
    assert active["owns_lock"] is active["owner_claimed"] is active["locked"] is True
    assert active["released"] is False
    assert active["entry_settled"] is True
    assert active["bound"] is active["claimed"] is False and active["candidate"] is None
    assert active["settlement"] is active["pending"] is attempt.settlement
    assert active["settlement_done"] is False
    retained_lease, retained_cleanup, retained_producer, retained_phase = active["record"]
    assert retained_lease is entry["lease"] and retained_cleanup is cleanup
    assert retained_producer is entry["producer"]
    assert active["finish_attempted"] is False and active["finish_permit"] is None
    _same_items(active["factory_tasks"], (task,))
    (active_probe,) = active["probes"]
    assert active_probe is pending_probe
    assert active["paused"] is active["resume"] is False
    assert active["recovered"] == ()

    assert pause["task"] is body_task
    _same_items(pause["originals"], (original,))
    _same_items(pause["entered"], (native,))
    _same_items(pause["exit_calls"], (native,))
    assert pause["attempt"] is attempt and pause["noted"] is original
    assert pause["released"] is pause["finish_attempted"] is False
    _same_items(pause["record"][:3], (retained_lease, retained_cleanup, retained_producer))
    assert pause["record"][3] == retained_phase
    assert pause["paused"] is True and pause["resume"] is False
    assert pause["recovered"] == ()
    assert faults["paused"].is_set() and faults["resume"].is_set()
    native_outcome = native.transaction_outcome
    assert native.closed and not native.active
    assert native_outcome.transaction_id == identity
    assert native_outcome.state == "rolled_back" and native_outcome.exit_complete is True
    return None


async def _probe(root):
    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
    from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
    from tests.integration.search.test_search_owned_route_entry_faults import (
        _run_owned_route_partial_entry_recovers_before_owner_returns as run_body,
    )

    genuine_methods = (UnitOfWork.__enter__, UnitOfWork.__exit__, AsyncUnitOfWork.aclose)

    def require_domain(state):
        return _require_partial_entry(state, genuine_methods)

    await run_entry_capture_probe(
        root, run_body=run_body, require_domain=require_domain, retained_roots=_PROBE_ROOTS
    )


if __name__ == "__main__":
    scenario, raw_root = sys.argv[1:]
    assert scenario == _SCENARIO
    selected_root = Path(raw_root)
    assert selected_root.is_absolute() and selected_root.is_dir()
    asyncio.run(_probe(selected_root))
    print(json.dumps({"scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp()}))
```

## Delivery contract

Use apply_patch. Read back and self-review source, compare exact plan assembly. Report source-only implementation, changed path and SHA256, concerns, and that ROOT qualification is pending. Write .superpowers/sdd/search-route-entry-partial-implementation-report.md. No commits. No claims of pass/native cleanup. Return DONE or a specific concern. ROOT owns source review, formatting and all test evidence.
