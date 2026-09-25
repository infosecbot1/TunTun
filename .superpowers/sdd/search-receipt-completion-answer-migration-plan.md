# Direct-answer durable completion migration implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task after ROOT's coherent-plan review and release. This is PLAN ONLY; no implementation or runtime is released here.

**Goal:** Intentionally migrate the captured `answer`, `no_sources`, and `bad_citation` branches from pending finish to genuine durable completion before answer return, preserving all other original bodies and strict failed-cleanup contracts.

**Architecture:** Observe actual finish, writer, original binding and acknowledgment without supplying their results. Read durable current/index rows and retained source tables in the actual writer transaction and in an independent native read transaction after answer returns. Keep the existing custody observer and child finalizer; split the obsolete common nonretirement requirement into the strict negative validator.

**Tech Stack:** Existing Python/pytest asyncio integration tests, genuine temporary SQLCipher database, current handoff/bridge/receipt store and native original transaction objects.

## Global constraints

- Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
- Only this Markdown plan is written during planning. No Python edits, imports/runtime, tests/collection, lint/format, Git, install/network/native/installed DB/auth/robot/VPN/delete actions.
- UNKNOWN73 is accepted historical evidence. Its three pending-success contracts are intentionally changed; its historical result is not an unchanged semantic oracle for them.
- `dispatch`, `validation`, `validation_close`, `rejected_close`, `factory_plan`, `unregistered`, scenario IDs, launch/finalization discipline and every default `subject_mode="unprepared"` body remain intact.
- No invented cursor, direct SQL mutation, replacement permit, synthetic transaction outcome, forced task completion, optional completion writer, or observer-provided authority.
- No assumptions about newly selected private fingerprint/witness names. This plan uses existing slot and permit mechanics and the normative writer signature only.
- ROOT owns runtime, review, integration and permission gates. This component does not authorize its execution or establish ordinary-close, source-tampering, predecessor-replacement or native-fault coverage by itself.

## Dependencies and source anchors

Production implementation must make `workflow.answer` await completion from its actual finishing task, after actual `OperationLease.finish_body`, through the same native original's commit, full exit and acknowledgment. Repository dependency is exactly:

```python
def mark_cleanup_complete_in_uow(self, uow, *, key, expected_revision, ownership) -> int:
    ...
```

The ellipsis above describes a separately owned interface, not implementation assigned here. Its real implementation must exist before the success observer can install. This plan neither installs a fallback nor changes the signature.

Relevant current anchors:

- `tests/integration/search/test_search_status_answer_path.py:260–343`: three-branch body; actual receipt observer at286–302; obsolete pending assertions at321–326; capture evidence at327–343.
- `tests/fixtures/search_answer_direct_capture_probe.py:200–252`: common native custody and lifetime checks; line218 is the shared `finish_attempted and not retired` assertion.
- Same file255–330: strict failed cleanup validator;333–375 success validator;378–389 pending-finish validator;421–477 scenario dispatch/validation;480–498 successful native finalization and second pending check.
- `tests/fixtures/search_answer_capture_observation.py:71–143`: existing sole factory-before-entry custody observer; do not duplicate or modify it.
- `tests/fixtures/search_answer_path.py:393–412,449–525`: existing graph and captured subject setup; unchanged.
- `services/search/operation_handoff.py:442–483,578–605` under `apps/core/src/tuntun_core/`: actual finishing owner, bind, acknowledgment and one-shot finish.
- `services/privacy/operation_lifetime.py:55–107`: actual `OperationLease.finish_body`.
- `services/search/status_writes.py:146–165,1658–1744,1841–1908`: existing slot, committed/full-exit retirement and actual weak task.
- `adapters/sqlcipher/search_status_repository.py:967–1098,1312–1350,1512–1560`: receipt source/current/index and durable selection. Completion cannot use `verify_bound_receipt_in_uow`, which intentionally requires cleanup=false.
- `tests/integration/search/test_search_status_budget_writes.py:284–298`: existing read-only deterministic `_snapshot_in_uow` utility, used only on this child's temporary database.

## Beforeimages

Full SHA-256 observations, checked during this planning turn:

```text
a30d7007e054ae498408aa4f833e4f5b3486167d39eeaa54e12607be2507de8a  tests/integration/search/test_search_status_answer_path.py
2aaa86d5e3a08863e4c74950093eab89c511d9708c4b94af6935186a01e65934  tests/fixtures/search_answer_direct_capture_probe.py
580c9d9362f464237afaad104ac290655e95f8fb152f86d4f7c19a00f9784880  tests/fixtures/search_answer_capture_observation.py
28668eec4c7585288097fa3fdb8a1a90edc0f868bac956f04d9848c715b6b754  tests/fixtures/search_answer_path.py
db705af0a99ce1e0e5a9485bab7cfc3ac41001c052a6ced28e7a0f7959fe7787  tests/integration/search/test_search_status_answer_components.py
14bc25e723e5e322ac0d8f804359b5f5f6c4351eaa02b9e1ddbf0a396dfb39fc  apps/core/src/tuntun_core/services/search/operation_handoff.py
d3c51a0cccee85416a479aab6256eb7bfbaf7f021aec91a85abb1ac3a221de9d  apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
bea4b00823d68edf04bdd1160d5a0d59842b8de4b693da0153b1dfa22f7cc2b2  apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
4b094dec81fd0e78c5813c7bc034704e675572d364372331f8a32c3ccce7e169  .superpowers/sdd/search-receipt-completion-root-design-adjudication.md
bc00b2bef3e3cec6e7a089383e32232fc4ff3263b703fd654b2d9f8e87096e91  .superpowers/sdd/search-receipt-completion-current-source-map.md
```

Additional exact line-range hashes (newline-preserving `sed -n 'START,ENDp' FILE | shasum -a 256`):

```text
b6b90af7def9e74575d7bb9d6b417b26931fbe839072b72492d477cfaa902cca  answer_path.py:260–343
2c03f9db22a873db4f35e32d29a58c4b941811a1732b1ef61389e1bdeb9bd8b0  direct_capture_probe.py:200–252
0c53a8d7b4bb4b995e9cd469361b0c088cad4f8091f0537d652be21c035660ac  direct_capture_probe.py:255–330
41ce976515f45371a42216ba7a626ce310fccf3ad4ddccb65868afe0f2e32458  direct_capture_probe.py:333–389
```

Revalidate implementation targets before execution. If production dependencies have intentionally changed, reconcile those dependency anchors against the coherent accepted plan; do not require their old full hashes after the production tasks run.

## Task 1: Migrate the captured success body and its separate validator together

**Modify only:**

- `tests/integration/search/test_search_status_answer_path.py`
- `tests/fixtures/search_answer_direct_capture_probe.py`

**Interfaces consumed:** normative repository completion writer; existing `OperationLease.finish_body`, `_OperationHandoff.finish`, `status_bind_transaction`, `status_acknowledge`; existing native transaction fields and slot retirement fields.

**Interfaces produced:** private child-only `_observe_completion`, `_completion_sql`, `_read_completed_answer`, `_check_completed_finish`; no production API, fixture setup or scenario changes.

- [ ] Save exact beforeimages of the two targets under ROOT's bounded evidence directory and confirm hashes above. Preserve other fixture/component files byte-for-byte.
- [ ] Add the following helpers to `search_answer_direct_capture_probe.py`, between `_same_items` and `_observe_native_tasks`. Imports remain inside helpers so parent import still loads only stdlib. All wrappers call the original method exactly once; their assertions do not create successful facts.

```python
def _completion_sql(uow, key):
    from tests.integration.search.test_search_status_budget_writes import _snapshot_in_uow

    current = dict(
        uow.exec_driver_sql(
            "SELECT * FROM search_status_current WHERE household_id=?",
            (key.household_id.bytes,),
        ).mappings().one()
    )
    index = dict(
        uow.exec_driver_sql(
            "SELECT * FROM search_status_route_index WHERE household_id=? "
            "AND operation_id=? AND admission_sequence=?",
            (key.household_id.bytes, key.operation_id.bytes, key.admission_sequence),
        ).mappings().one()
    )
    for row in (current, index):
        assert row["household_id"] == key.household_id.bytes
        assert row["operation_id"] == key.operation_id.bytes
        assert row["admission_sequence"] == key.admission_sequence
    return current, index, _snapshot_in_uow(uow)


def _observe_completion(patch, evidence):
    from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
    from tuntun_core.services.privacy.operation_lifetime import OperationLease
    from tuntun_core.services.search.operation_handoff import _OperationHandoff

    finish_body = OperationLease.finish_body
    finish = _OperationHandoff.finish
    bind = _OperationHandoff.status_bind_transaction
    acknowledge = _OperationHandoff.status_acknowledge
    complete = SqlSearchStatusRepository.mark_cleanup_complete_in_uow
    completion = {"finish_calls": 0, "body_calls": 0, "writer_calls": 0,
                  "bind_calls": 0, "ack_calls": 0}
    evidence["completion"] = completion

    def selected(handoff):
        fixture = evidence.get("fixture")
        return fixture is not None and handoff is fixture.workflow._handoff

    def observe_body(lease):
        if lease is not completion.get("lease"):
            return finish_body(lease)
        completion["body_calls"] += 1
        assert completion["body_calls"] == 1 and not lease._finished
        assert asyncio.current_task() is completion["task"]
        result = finish_body(lease)
        assert lease._finished
        return result

    def observe_finish(handoff, record, disposition):
        if not selected(handoff):
            return finish(handoff, record, disposition)
        completion["finish_calls"] += 1
        assert completion["finish_calls"] == 1 and disposition == "SUCCEEDED"
        assert handoff.current is record and record.lease is not None
        completion["lease"] = record.lease
        completion["task"] = asyncio.current_task()
        assert completion["task"] is not None
        permit = finish(handoff, record, disposition)
        assert completion["body_calls"] == 1 and completion["lease"]._finished
        assert permit is not None and record.status.finish_permit is permit
        assert permit._owner_kind == "finish" and permit._event == "mark_cleanup_complete"
        assert record.status.finish_owner_ref() is completion["task"]
        assert record.status.attempt.permit is permit
        completion["permit"] = permit
        completion["attempt"] = record.status.attempt
        completion["settlement"] = record.status.attempt.settlement
        completion["key"] = permit._key
        completion["revision"] = permit._expected_revision
        assert completion["revision"] == 6
        assert not completion["settlement"].done()
        return permit

    def observe_bind(handoff, record, permit, original):
        if selected(handoff) and permit is completion.get("permit"):
            completion["bind_calls"] += 1
            assert completion["bind_calls"] == 1 and permit is completion["permit"]
            assert asyncio.current_task() is completion["task"]
            fixture = evidence["fixture"]
            assert sum(item is original for item in fixture.capture_originals) == 1
            assert sum(item is original for item in fixture.capture_entries) == 1
            completion["original"] = original
        result = bind(handoff, record, permit, original)
        if selected(handoff) and permit is completion.get("permit"):
            assert record.status.attempt.original is original
            assert record.status.attempt.transaction_id == original.transaction_outcome.transaction_id
        return result

    def observe_complete(repository, uow, *, key, expected_revision, ownership):
        fixture = evidence.get("fixture")
        if fixture is None or repository is not fixture.repository:
            return complete(repository, uow, key=key, expected_revision=expected_revision,
                            ownership=ownership)
        completion["writer_calls"] += 1
        assert completion["writer_calls"] == 1
        assert ownership is completion["permit"]
        assert key == completion["key"] and expected_revision == completion["revision"]
        before = _completion_sql(uow, key)
        revision = complete(repository, uow, key=key, expected_revision=expected_revision,
                            ownership=ownership)
        after = _completion_sql(uow, key)
        assert revision == expected_revision + 1 == 7
        completion["before"] = before
        completion["after"] = after
        completion["written_revision"] = revision
        return revision

    def observe_ack(handoff, record, permit):
        if not selected(handoff) or permit is not completion.get("permit"):
            return acknowledge(handoff, record, permit)
        completion["ack_calls"] += 1
        assert completion["ack_calls"] == 1 and permit is completion["permit"]
        assert asyncio.current_task() is completion["task"]
        original, attempt = completion["original"], completion["attempt"]
        assert record.status.attempt is attempt and attempt.original is original
        assert attempt.claimed and attempt.candidate is not None
        assert attempt.transaction_id == original.transaction_outcome.transaction_id
        assert original.transaction_outcome.state == "committed"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        assert not completion["settlement"].done()
        result = acknowledge(handoff, record, permit)
        assert result == "committed"
        completion["acknowledgment"] = result
        _check_completed_finish(evidence)
        return result

    patch.setattr(OperationLease, "finish_body", observe_body)
    patch.setattr(_OperationHandoff, "finish", observe_finish)
    patch.setattr(_OperationHandoff, "status_bind_transaction", observe_bind)
    patch.setattr(_OperationHandoff, "status_acknowledge", observe_ack)
    patch.setattr(SqlSearchStatusRepository, "mark_cleanup_complete_in_uow", observe_complete)


async def _read_completed_answer(fixture, receipt, branch):
    slot = fixture.workflow._handoff.current.status
    assert slot.retired and slot.finish_attempted
    assert slot.cursor is slot.start is slot.finish_permit is slot.finish_owner_ref is None
    assert slot.attempt is slot.body_task is slot.acknowledged is None
    assert slot.route_removal is slot.route_removal_ack is None
    assert slot.acknowledgment == "committed"


    def read(uow):
        selected = fixture.repository.select_in_uow(
            uow, household_id=fixture.adult.household_id
        )
        assert selected is not None
        assert selected.turn_id == fixture.admission.turn_id
        assert selected.search_receipt_id == receipt.receipt_id
        assert selected.phase == ("answered" if branch == "answer" else "rejected")
        assert selected.revision == 7 and selected.validation_entered
        assert selected.operation_key is not None
        return _completion_sql(uow, selected.operation_key)

    async with fixture.database.factory() as original:
        result = await original.run_sync(read)
        await original.rollback()
    assert original.terminal_release_complete and original.transaction_outcome.exit_complete
    assert original.transaction_outcome.state == "rolled_back"
    return result


def _check_completed_finish(evidence):
    fixture = evidence["fixture"]
    slot = fixture.workflow._handoff.current.status
    completion = evidence["completion"]
    assert {name: completion[name] for name in
            ("finish_calls", "body_calls", "writer_calls", "bind_calls", "ack_calls")} == {
        "finish_calls": 1, "body_calls": 1, "writer_calls": 1,
        "bind_calls": 1, "ack_calls": 1,
    }
    assert completion["acknowledgment"] == "committed"
    assert slot.retired and slot.finish_attempted
    assert slot.cursor is slot.start is slot.finish_permit is slot.finish_owner_ref is None
    assert slot.attempt is slot.body_task is slot.acknowledged is None
    assert slot.route_removal is slot.route_removal_ack is None
    assert slot.acknowledgment == "committed"
    attempt = completion["attempt"]
    assert attempt.original is attempt.candidate is None
    assert attempt.claimed and not attempt.revoked
    assert attempt.permit is completion["permit"]
    signal = completion["settlement"]
    assert signal is attempt.settlement and signal.done() and not signal.cancelled()
    assert signal.result() is None
    original = completion["original"]
    assert original.terminal_release_complete and original.transaction_outcome.exit_complete
    assert original.transaction_outcome.state == "committed"
    assert sum(item is original for item in fixture.capture_originals) == 1
    assert sum(item is original for item in fixture.capture_entries) == 1
```

Observer task identity is checked only on the loop in finish/bind/ack. `observe_complete` executes in the native worker and must not call `asyncio.current_task()` there. The child owns the evidence references; these are diagnostic references, not newly retained production authority. Revisions6/7 are exact for these uncontended three bodies, not universal revisions for close/cause tests.

- [ ] In `_probe`, immediately after `observed = _observe_native_tasks(patch, evidence)`, add:

```python
        if scenario in _SUCCESS_SCENARIOS:
            _observe_completion(patch, evidence)
```

No negative scenario installs the new production-method wrappers. The existing observer remains the only native factory/entry observer.

- [ ] In the answer-path file, change only the existing probe import to:

```python
from tests.fixtures.search_answer_direct_capture_probe import (
    _read_completed_answer,
    run_capture_child,
)
```

- [ ] In the success body, replace exactly the obsolete block beginning `assert slot.cursor.phase ==` and ending `assert slot.finish_attempted and slot.finish_permit is not None` (current322–326) with:

```python
        if subject_mode == "unprepared":
            assert slot.cursor.phase == ("answered" if branch == "answer" else "rejected")
            assert slot.cursor.validation_entered and not slot.cursor.cleanup_complete
            # Source terminal truth is not D completion: its actual finish permit remains pending.
            assert slot.finish_attempted and slot.finish_permit is not None
        else:
            completed_sql = await _read_completed_answer(fixture, stored, branch)
            if capture_evidence is not None:
                capture_evidence["completed_sql"] = completed_sql
```

The unprepared arm is the exact original assertions/comment with one indentation level added. Every existing line before/after this block, including receipt recording ownership, decision checks, persisted receipt equality, evidence keys, `body_complete`, and all other functions, stays unchanged. Captured success therefore records `body_cursor`, `finish_permit`, `finish_attempt`, `finish_settlement` as None because real retirement cleared them; the separate observer retains actual completion evidence before that clearing. Do not populate those existing keys from a made-up or saved pre-retirement cursor.

- [ ] In `_check_common`, replace only:

```python
    assert slot.finish_attempted and not slot.retired
```

with:

```python
    assert slot.finish_attempted
```

The existing `slot.cursor is evidence["body_cursor"]` remains unconditional. Add these exact strict invariants immediately after `capture, record, slot = ...` in `_check_failed_cleanup`:

```python
    assert slot.finish_attempted and not slot.retired
    assert slot.cursor is evidence["body_cursor"] and slot.cursor is not None
    assert slot.start is not None and slot.finish_owner_ref is None
    assert not slot.cursor.cleanup_complete
    assert "completion" not in evidence and "completed_sql" not in evidence
```

All existing negative assertions remain unchanged: actual cleanup owner/error/settlement, exact primary and notes, original cursor/fence/accounting, held custody and same manager/finalizer error, native task results, active session/drain/binding, tracker cleanup fault and no finish permit/attempt. Negative nonretirement is mandatory before and after failed database finalization, never an optional shared check.

- [ ] In `_check_success`, add `assert slot.retired` after the existing escaped/primary assertion (retaining the observed slot), preserve all existing code through the assertion on receipt decision, then replace its four cursor/pending lines and final pending assertion with this complete tail:

```python
    assert evidence["body_cursor"] is None
    assert evidence["finish_attempt"] is evidence["finish_permit"] is None
    assert evidence["finish_settlement"] is None
    _check_completed_finish(evidence)
    completion = evidence["completion"]
    before_current, before_index, before_all = completion["before"]
    current, index, after_all = completion["after"]
    assert evidence["completed_sql"] == completion["after"]
    key, permit = completion["key"], completion["permit"]
    assert key.household_id == fixture.adult.household_id
    assert before_current["cleanup_complete"] == 0 and current["cleanup_complete"] == 1
    assert before_current["revision"] == before_index["revision"] == 6
    assert current["revision"] == index["revision"] == completion["written_revision"] == 7
    for row in (before_current, before_index, current, index):
        assert row["phase"] == expected_phase and row["validation_entered"] == 1
        assert row["turn_id"] == fixture.admission.turn_id.bytes
        assert row["receipt_id"] == receipt.receipt_id.bytes
        assert row["reservation_id"] == permit._sources.reservation_id.bytes
        assert row["route_authorization_id"] == permit._sources.route_authorization_id.bytes
    assert before_current["decision_audit_receipt_id"] is current["decision_audit_receipt_id"] is None
    assert before_current["context_session_id"] is current["context_session_id"] is None
    assert permit._sources.receipt_id == receipt.receipt_id
    assert permit._context_session_id == fixture.admission.context_session_id
    assert {k: v for k, v in before_current.items()
            if k not in {"revision", "cleanup_complete", "transitioned_at"}} == {
        k: v for k, v in current.items()
        if k not in {"revision", "cleanup_complete", "transitioned_at"}
    }
    assert current["transitioned_at"] >= before_current["transitioned_at"]
    assert {k: v for k, v in before_index.items() if k != "revision"} == {
        k: v for k, v in index.items() if k != "revision"
    }
    assert [(name, rows) for name, rows in before_all
            if name not in {"search_status_current", "search_status_route_index"}] == [
        (name, rows) for name, rows in after_all
        if name not in {"search_status_current", "search_status_route_index"}
    ]
    all_tables = dict(after_all)
    assert len(all_tables["provider_calls"]) == len(all_tables["cost_ledger"]) == 1
    assert len(all_tables["search_operation_subject_bindings"]) == 1
```

The exact source/accounting/runtime/subject/watermark preservation check comes from real SQL rows immediately before and after the completion call. The original receipt observer still proves exactly one receipt call; stored canonical receipt equality survives the independent read. The SQL snapshot additionally prevents completion from inserting or editing any other table. Current/index may be the only two changed tables, and all of their selected rows' fields are compared above. This fixture admits one operation and one route; do not weaken `.one()` or counts to accommodate unintended duplicates.

- [ ] Delete the obsolete `_check_pending_finish` function. In the successful database-finalizer branch, replace only its final `_check_pending_finish(evidence)` call with `_check_completed_finish(evidence)`. Preserve shutdown count, task result, engine/pool replacement, released process lease, absent DB/WAL/SHM and all negative finalization behavior exactly.

## Task 2: Narrow inverse preservation and finite qualification

**Files:** same two edited files; unchanged fixture/component files listed in Beforeimages.

- [ ] Produce the exact source diff against the saved beforeimages before running qualification. Review only the enumerated hunk set below; an unlisted hunk is a plan mismatch requiring ROOT reconciliation, not an invitation to broaden this migration.

Narrow inverse procedure on review copies (never revert the live worktree):

1. In the copied answer-path file, restore the single probe import to its original one-line import. Replace the single new `if subject_mode == "unprepared"` block with the four preserved assertions/comment dedented once. Delete only the new captured `else` arm. The entire copied file must hash to `a30d7007...2507de8a`. This proves all other branches and the default body are byte-identical, including receipt observation and evidence assignment.
2. In the copied probe file, remove only the four added helper definitions (`_completion_sql`, `_observe_completion`, `_read_completed_answer`, `_check_completed_finish`) and the success-only two-line installation. Restore the common assertion from `assert slot.finish_attempted` to `assert slot.finish_attempted and not slot.retired`; remove the five added negative assertions. Restore the original five-line `_check_success` tail, the exact original `_check_pending_finish` function from the beforeimage, and the single finalizer call name. The entire copied file must hash to `2aaa86d5...e01e65934`.
3. Verify untouched files against all three fixture/component hashes above. Do not use a broad whole-function inverse for the negative validator, `_probe`, or the default answer body: broad replacement would conceal unrelated edits.
4. Retain the beforeimage diff and inverse hash results as ROOT review evidence. Source-copy operations/inverses are execution-time work, not performed by this plan.

Exact original success validator tail for the inverse:

```python
    assert slot.cursor.phase == expected_phase and slot.cursor.validation_entered
    assert not slot.cursor.cleanup_complete and slot.cursor.terminal_source_kind == "receipt"
    assert slot.cursor.sources.receipt_id == slot.cursor.terminal_source_id == receipt.receipt_id
    _check_pending_finish(evidence)
    assert fixture.bridge._pending(slot) is None
```

Exact original pending helper for the inverse:

```python
def _check_pending_finish(evidence):
    slot = evidence["slot"]
    attempt = evidence["finish_attempt"]
    assert attempt is not None and slot.attempt is attempt
    assert slot.finish_permit is evidence["finish_permit"] is attempt.permit
    assert (
        attempt.permit._owner_kind == "finish" and attempt.permit._event == "mark_cleanup_complete"
    )
    assert attempt.original is attempt.transaction_id is attempt.candidate is None
    assert not attempt.claimed and not attempt.revoked
    assert attempt.settlement is evidence["finish_settlement"]
    assert not attempt.settlement.done() and not attempt.settlement.cancelled()
```

- [ ] ROOT runs the following finite positive partition using its established native runtime launcher and terminal-evidence protocol. The literal pytest selector suffix is fixed; do not perform collection or broad suite expansion as part of this component.

```text
tests/integration/search/test_search_status_answer_path.py::test_all_actual_two_pass_branches_forward_owned_receipt[answer]
tests/integration/search/test_search_status_answer_path.py::test_all_actual_two_pass_branches_forward_owned_receipt[no_sources]
tests/integration/search/test_search_status_answer_path.py::test_all_actual_two_pass_branches_forward_owned_receipt[bad_citation]
```

Expected: all three normally exiting child processes pass, each with exactly one actual successful finish and one completion writer/original/ack, revisions6→7, preserved terminal receipt and source/accounting data, SQL cleanup=true/session=NULL, cleared retired slot and actual native session/tracker/database release. A failure before these facts is a real RED, not allowed to skip, xfail, suppress, reinterpret as expected pending, or hide behind unchanged historical totals.

- [ ] ROOT runs exactly this separate negative-preservation partition:

```text
tests/integration/search/test_search_status_answer_path.py::test_actual_dispatch_requires_acknowledged_first_pass
tests/integration/search/test_search_status_answer_path.py::test_actual_source_validation_requires_settled_committed_ack
tests/integration/search/test_search_status_answer_path.py::test_close_after_validation_commit_prevents_first_resolution
tests/integration/search/test_search_status_answer_path.py::test_close_during_rejected_source_prevents_next_resolution
tests/integration/search/test_search_status_answer_components.py::test_actual_factory_preserves_shared_status_receipt_and_attempt_graph
tests/integration/search/test_search_status_answer_components.py::test_unregistered_real_registry_stops_actual_factory_before_reasoning
```

Expected: six passes with their original strict child failure/held-custody contracts, including nonretired cursor, cleanup=false, no finish owner/token/attempt, and identical primary and finalizer errors. A globally optional retired check does not qualify this partition.

- [ ] ROOT records component source hashes, exact3+6 selector identities, child normal exit and native terminal evidence. This plan does not run tests, claim new counts, change UNKNOWN73 records, or claim coherent completion acceptance. Integrate these results with separately owned real ordinary-close, native-fault/cause, source-integrity and adjacent predecessor partitions before any release conclusion.

## Self-review result

Source-only plan covers both target files, actual method/native observation, durable SQL and preserved source rows, before/after/finalizer retirement, unchanged unprepared and negative bodies through a narrow inverse, finite3+6 selectors and explicit dependencies. It chooses no private witness names, no constructor changes, no schema or restart policy, no production behavior, and no runtime release.
