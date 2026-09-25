"""Unnoted route-factory failure with genuine failed-close custody.

Only the standard library is loaded by the parent-facing launcher. A normal child
exit contains sticky native failure; it never stands for successful cleanup.
"""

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

_SCENARIO = "factory_failure"
_PROBE_ROOTS: list[object] = []


def run_capture_child(tmp_path, scenario):
    assert scenario == _SCENARIO
    run_entry_capture_child(
        tmp_path,
        module_name=__name__,
        scenario=scenario,
        label="entry factory",
    )


def _require_factory_failure(state):
    from tuntun_core.services.search.operation_handoff import _Result
    from tuntun_core.services.search.status_writes import _SourceIds

    from tests.fixtures.search_answer_direct_capture_probe import _same_items, _terminal
    from tests.fixtures.search_status_owned import _cursor
    from tests.integration.search.test_search_owned_route_entry_faults import _EntryFault

    body_task = state["body_task"]
    evidence = state["evidence"]
    fixture = evidence["route_fixture"]
    entry, details, body, harness = (
        evidence["entry"],
        evidence["cleanup"],
        evidence["body"],
        evidence["harness"],
    )
    case, owner, record, slot = entry["case"], entry["owner"], entry["record"], entry["slot"]
    assert case is details["case"] is body["case"] is harness["case"]
    assert case.owner is fixture["owner"] is owner
    assert owner.record is record and record.status is case.slot is slot
    assert entry["body_task"] is harness["task"] is body_task
    assert fixture["route"] is entry["route"] is case.route
    assert fixture["adapter"] is entry["adapter"]
    assert fixture["signals"] is entry["signals"] is case.signals
    assert case.signals == case.network_calls == []
    assert fixture["owner_originals"] is owner.originals
    _same_items(owner.originals, entry["owner_items"])
    _same_items(fixture["adapter_originals"], entry["adapter_items"])
    assert owner.handoff._uow_factory is case.original_factory
    assert owner.handoff.routes is case.lifecycle
    assert case.producer_handoff_started and case.route_finished.is_set()
    assert not case.probe_unknown and case.pending_probes == []

    cleanup, task, settlement, primary = (
        details["cleanup"],
        details["cleanup_owner"],
        details["cleanup_settlement"],
        details["primary"],
    )
    assert case.cleanup is harness["cleanup"] is cleanup
    assert cleanup.owner is task and cleanup.settlement is settlement
    _terminal(task)
    assert task is not body_task and task.exception() is None
    assert settlement.done() and not settlement.cancelled()
    result = task.result()
    assert type(result) is _Result
    assert result is settlement.result() is body["owner_result"] is body["settlement_result"]
    assert result.error is primary is body["primary"] is case.factory_fault
    assert type(primary) is _EntryFault and primary.args == ("private factory failure",)
    _same_items(case.route_errors, [primary])
    _same_items(case.route_tasks, [task])
    _same_items(case.factory_tasks, [task])
    cancellation = case.body_primary
    assert details["body_primary"] is cancellation and cancellation is not primary
    assert type(cancellation) is asyncio.CancelledError
    assert cancellation.args == ("original body cancellation",)
    assert tuple(getattr(cancellation, "__notes__", ())) == body["primary_notes"]
    assert body["primary_notes"] == ("additional search cleanup failure: _EntryFault",)

    assert case.originals is harness["originals"] and case.originals == []
    (attempt,) = case.preparations
    assert body["attempt"] is attempt and attempt.owner is task
    assert attempt.cursor is entry["cursor"] is body["cursor"] is slot.cursor
    assert attempt.start is slot.start
    assert attempt.original is attempt.candidate is attempt.capture is attempt.ownership is None
    assert attempt.source_fence is attempt.expected_sources is attempt.transaction_id is None
    assert not attempt.entry_settled and not attempt.bound and not attempt.capture_started
    assert not attempt.capture_stored and not attempt.sealed and not attempt.claimed
    assert attempt.settlement is not settlement
    assert attempt.settlement.done() and not attempt.settlement.cancelled()
    assert attempt.settlement.result() is None
    token, acknowledgment = slot.route_removal_ack
    assert token is attempt.token and acknowledgment == "no_transaction"
    assert slot.acknowledged is entry["acknowledged"]
    assert slot.acknowledgment == entry["acknowledgment"]
    assert _cursor(owner) == case.cursor
    assert case.cursor[1:] == (
        3,
        "reserved",
        False,
        False,
        _SourceIds(
            reservation_id=case.route.budget_reservation_id,
            route_authorization_id=case.route.route_authorization_id,
        ),
    )
    assert body["before"] is not None

    assert cleanup.started and cleanup.setup_error is None
    assert not cleanup.fallback_started and cleanup.fallback_driver is None
    assert cleanup.scopes == {False: "cancel"} and cleanup.applied_scopes == set()
    assert cleanup.causes == slot.causes == {"cancel"}
    assert cleanup.cause_generation == slot.cause_generation == 1
    assert cleanup.acknowledged_cause_generation == slot.acknowledged_cause_generation == 0
    assert record.phase == body["phase"] == "CLEANUP_FAILED" and record.closing
    assert record.lease is record.cleanup is record.plan is record.producer_quiescent is None
    assert slot.body_task is slot.attempt is slot.route_removal is slot.finish_permit is None
    assert slot.finish_attempted and not slot.retired
    assert entry["lease"] is not None
    producer = entry["producer"]
    assert producer.done() and not producer.cancelled() and producer.result() is None
    assert evidence["body_complete"] is evidence["harness_complete"] is True

    inventories = evidence["inventories"]
    for _, originals, outcomes in inventories:
        for original, outcome in zip(originals, outcomes, strict=True):
            assert original.transaction_outcome == outcome
            assert outcome.state in {"committed", "rolled_back"} and outcome.exit_complete


async def _probe(root):
    from tests.integration.search.test_search_owned_route_entry_faults import (
        _run_owned_route_factory_failure_abandons_only_unnoted_attempt as run_body,
    )

    await run_entry_capture_probe(
        root,
        run_body=run_body,
        require_domain=_require_factory_failure,
        retained_roots=_PROBE_ROOTS,
    )


if __name__ == "__main__":
    scenario, raw_root = sys.argv[1:]
    assert scenario == _SCENARIO
    selected_root = Path(raw_root)
    assert selected_root.is_absolute() and selected_root.is_dir()
    asyncio.run(_probe(selected_root))
    print(json.dumps({"scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp()}))
