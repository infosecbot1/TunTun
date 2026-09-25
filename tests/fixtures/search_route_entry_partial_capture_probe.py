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
