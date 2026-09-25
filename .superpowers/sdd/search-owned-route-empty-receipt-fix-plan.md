# Owned no-cursor receipt exclusion implementation plan

## Root implementation release — 2026-09-23

Root fully read final316-line packet (6f85ab), compared against adopted complete
empty-proof requirement, actual repository/bridge branches and all-table snapshot
helper. Scope/type/callable self-review found no unresolved design conflict or
placeholder. Selected read-only any-row exclusion over parsing or deletion;
no major policy/schema/auth change. User delegated this small internal decision.
Both no-cursor histories are required; existing positives remain unchanged.

Root6507448 is terminal; no root handles remain. After explicit message handoff,
/root/owned_route_empty_receipt_fix exclusively owns the two named files and ALL
Python/test/static runtime until explicit all-terminal handback. Root/reviewers
are source-only. Use TDD and the subagent-driven-development implementer contract;
do not spawn children. Historical source-only wording below is superseded by this
release. No Git/externals/installed/provider/Reachy/VPN permissions are added.

> **For agentic workers:** Use superpowers:executing-plans when root explicitly releases implementation/runtime ownership. This packet is source-only until root reads and self-reviews it. No production/test file has been changed and no runtime verification is claimed by this packet.

**Goal:** Reject owned route cleanup's no-cursor empty classification whenever any row exists at the admitted turn's canonical receipt key.

**Architecture:** Add a read-only existence predicate beside the existing no-cursor current/index absence predicates. Exercise both genuine never-started and rolled-back-start admissions through the actual `_owner`/`_request` cleanup, observing the real capture exception, rollback, full native release and acknowledgement.

**Tech Stack:** Existing local Python environment, pytest/asyncio, migrated private SQLCipher, SQLAlchemy and the existing native UoW/bridge.

## Global constraints

- Work only in `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
- This packet does not release implementation or runtime. Root must first read it and explicitly transfer exclusive source/test/runtime ownership.
- Change exactly the two source/test paths below; preserve all existing positive empty and already-released tests.
- No Git mutations, installs, network, external services, robot/provider operations, installed database, credentials, schema, authorization, signing-policy or receipt parser changes.
- Use `apply_patch` for every edit and artifact, including exact before-images, reports and diff artifacts. Do not use shell redirection or shell file writes.
- Do not fabricate positive permits, candidates, native outcomes, cursors or cleanup completion. Native recovery must occur within the actual cleanup task. Fixture teardown may not rescue an original.
- Full Phase 1 remains open. This correction does not implement Gate B/D, historical/consent cleanup or receipt/terminal completion.

## Evidence and bounded scope

The adopted design requires no-cursor empty cleanup to prove absence for the admitted operation and turn. `_route_removal_capture` currently checks admitted-operation/turn absence in `search_status_current` and `search_status_route_index`, but does not inspect `search.receipt.{turn}`. `_route_capture_relation` returns for no-cursor empty, so that omission survives to sealing and `checked_empty` acknowledgement. The cursor-present `_prove` already rejects receipt presence inconsistent with its cursor.

The minimal predicate is `SELECT 1 ... WHERE key=?` with the existing `_RECEIPT_PREFIX`. Any row is disqualifying; its payload is never parsed. A malformed payload is a negative corruption fixture, not a forged positive receipt. The existing `SearchStatusSourceUnavailable("coverage_mismatch")` matches neighboring whole-set absence checks.

Root's pre-fix combined run is terminal: handle 7448, terminal chunk dbc36e, exit 1, 635 passed / 15 failed / 1 warning, 245.09 seconds. All 15 failing names were present in the earlier baseline and all 20 frozen source hashes matched cc3973. Root reported no remaining live handles. Preserve that baseline attribution; a scoped green result does not erase those failures.

## Task 1: Add the behavioral regression, then the missing predicate

**Files:**

- Modify `tests/integration/search/test_search_owned_route_empty_released.py`.
- Modify `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py`.

**Interfaces:** Consume existing `_owner`, `_cursor`, `status_start`, `status_bind_transaction`, `status_acknowledge`, `_request`, `failed`, `capture_route_removal_in_uow`, native `transaction_outcome`/`terminal_release_complete`, and `_status_ack_route_original`. Produce no new runtime API.

- [ ] After root's explicit release, read both current files, save their exact entire contents with `apply_patch` to `.superpowers/sdd/search-owned-route-empty-receipt-fix-before/` preserving the two relative paths, and write `manifest.md` in that directory with original paths and SHA256 values. Obtain hashes with `shasum -a 256` and verify each before-image hash matches its source. Recheck the insertion anchors below against current source; stop for root if concurrent changes overlap.

- [ ] Apply the complete test change below, leaving production unchanged.

Add these imports to the existing sorted import groups (all existing imports remain):

```python
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.search_status_repository import SearchStatusSourceUnavailable
from tuntun_core.services.storage_time import utc_storage

from tests.integration.search.test_search_owned_route_capture_authority import (
    _trace_sql,
    _writes,
)
```

Append the following complete test after the existing tests. Its observers forward every genuine operation unchanged; no observer manufactures an error or a successful result.

```python
@pytest.mark.parametrize("stage", ("never_started", "rolled_back_start"))
async def test_owned_no_cursor_orphan_receipt_rejects_empty_capture(
    database, route_clock, catalog, budget_evidence, monkeypatch, stage
):
    with _owner(database, route_clock, catalog, budget_evidence) as owner:
        handoff, record = owner.handoff, owner.record
        slot = record.status
        assert slot is not None
        async with database.factory() as original:
            await original.run_sync(owner.repository.install_legacy_index_in_uow)
            await original.commit()

        if stage == "rolled_back_start":
            start = handoff.status_start(record)
            original = database.factory()
            async with original:
                handoff.status_bind_transaction(record, start, original)

                def write_start(tx):
                    owner.repository.start_in_uow(
                        tx,
                        household_id=start._household_id,
                        operation_id=start._operation_id,
                        turn_id=start._turn_id,
                        context_session_id=start._context_session_id,
                        admitted_at=start._admitted_at,
                        ownership=start,
                    )

                await original.run_sync(write_start)
                await original.rollback()
            assert handoff.status_acknowledge(record, start) == "rolled_back"
            assert original.transaction_outcome.state == "rolled_back"
            assert original.transaction_outcome.exit_complete is True
            assert original.terminal_release_complete is True
            assert original._task_owner is None and original._sync is None
        assert _cursor(owner) is None

        receipt_key = f"search.receipt.{record.admission.turn_id}"

        def insert_orphan(tx):
            assert tx.exec_driver_sql("SELECT 1 FROM search_status_current").first() is None
            assert tx.exec_driver_sql("SELECT 1 FROM search_status_route_index").first() is None
            assert tx.exec_driver_sql(
                "SELECT 1 FROM runtime_settings WHERE key=?", (receipt_key,)
            ).first() is None
            tx.exec_driver_sql(
                "INSERT INTO runtime_settings(key,value_json,version,updated_at) "
                "VALUES(?,?,1,?)",
                (receipt_key, "not-json", utc_storage(route_clock.now())),
            )

        async with database.factory() as original:
            await original.run_sync(insert_orphan)
            await original.commit()
        before = await _snapshot(database)
        lifecycle = routes.SearchRouteTurnLifecycle(
            uow_factory=database.factory,
            revocation_effects=routes.SearchRouteRevocationEffects(
                routes.SearchRouteRevocationOutbox()
            ),
            clock=route_clock.now,
        )
        owned_close = lifecycle.close_owned_turn
        native_factory = handoff._uow_factory
        real_capture = owner.repository.capture_route_removal_in_uow
        real_ack = handoff._status_ack_route_original
        originals, attempts, factory_tasks, route_tasks = [], [], [], []
        capture_errors, capture_returns, capture_states = [], [], []
        route_errors, route_returns, acknowledgments, network_calls = [], [], [], []

        class NoNetwork:
            async def resolve(self, hostname, port):
                network_calls.append("resolve")
                raise AssertionError("orphan receipt cleanup must not resolve sources")

            async def head(self, *args, **kwargs):
                network_calls.append("head")
                raise AssertionError("orphan receipt cleanup must not contact sources")

        network = NoNetwork()
        handoff.citations = InMemoryCitationRegistryManager(
            source_gate=SourceGate(network), head_transport=network, clock=route_clock
        )
        handoff.routes = lifecycle

        def observe_factory():
            assert asyncio.current_task() is cleanup.owner
            attempt = slot.route_removal
            assert attempt is not None and attempt.original is None and attempt.cursor is None
            assert attempt.owner is cleanup.owner
            attempts.append(attempt)
            factory_tasks.append(asyncio.current_task())
            original = native_factory()
            assert type(original) is AsyncUnitOfWork
            originals.append(original)
            return original

        def observe_capture(db, *, preparation):
            attempt = slot.route_removal
            assert attempt is attempts[0] and attempt.token is preparation
            assert attempt.original is originals[0]
            assert attempt.entry_settled and attempt.bound and attempt.cursor is None
            outcome = db.transaction_outcome
            assert outcome is not None and outcome.state == "active"
            assert not outcome.exit_complete and not originals[0].terminal_release_complete
            assert outcome.transaction_id == attempt.transaction_id
            with _trace_sql(db) as statements:
                try:
                    result = real_capture(db, preparation=preparation)
                except BaseException as error:
                    capture_errors.append(error)
                    raise
                else:
                    capture_returns.append(result)
                    return result
                finally:
                    assert _writes(statements) == []
                    capture_states.append(
                        (
                            attempt.capture_started,
                            attempt.capture_stored,
                            attempt.sealed,
                            attempt.claimed,
                            attempt.candidate,
                        )
                    )

        def observe_ack(record, cleanup, token):
            assert asyncio.current_task() is cleanup.owner
            result = real_ack(record, cleanup, token)
            acknowledgments.append(result)
            return result

        async def observe_route(*, handoff, record, cleanup, reason):
            assert asyncio.current_task() is cleanup.owner
            route_tasks.append(asyncio.current_task())
            completion = _cleanup_completion_state(slot, cleanup)
            try:
                await owned_close(handoff=handoff, record=record, cleanup=cleanup, reason=reason)
            except BaseException as error:
                route_errors.append(error)
                raise
            else:
                route_returns.append(None)
            finally:
                assert _cleanup_completion_state(slot, cleanup) == completion
                assert _cursor(owner) is None

        monkeypatch.setattr(handoff, "_uow_factory", observe_factory)
        monkeypatch.setattr(owner.repository, "capture_route_removal_in_uow", observe_capture)
        monkeypatch.setattr(handoff, "_status_ack_route_original", observe_ack)
        monkeypatch.setattr(lifecycle, "close_owned_turn", observe_route)
        cleanup = handoff._request(record, "cancel")
        assert cleanup.owner is not None and cleanup.owner is not asyncio.current_task()
        primary = asyncio.CancelledError("orphan receipt producer cancellation")
        with pytest.raises(asyncio.CancelledError) as caught:
            try:
                raise primary
            except asyncio.CancelledError as error:
                await handoff.failed(record, error)
                raise
        assert caught.value is primary
        assert cleanup.owner.done() and not cleanup.owner.cancelled()
        assert cleanup.settlement.done()
        assert len(originals) == len(attempts) == 1
        assert factory_tasks == route_tasks == [cleanup.owner]
        original = originals[0]
        outcome = original.transaction_outcome
        assert outcome is not None and type(outcome.transaction_id) is UUID
        assert outcome.transaction_id.int != 0
        assert outcome.transaction_id == attempts[0].transaction_id
        assert outcome.state == "rolled_back" and outcome.exit_complete is True
        assert original.terminal_release_complete is True
        assert original._task_owner is None and original._sync is None
        assert await _snapshot(database) == before

        # RED must expose the actual erroneous checked_empty acknowledgement,
        # after the real native transaction has already rolled back and exited.
        assert acknowledgments == ["rolled_back"], (
            f"orphan receipt was classified as empty: {acknowledgments!r}"
        )
        assert len(capture_errors) == 1 and capture_returns == []
        rejection = capture_errors[0]
        assert type(rejection) is SearchStatusSourceUnavailable
        assert rejection.reason == "coverage_mismatch"
        assert route_errors == [rejection] and route_returns == []
        assert capture_states == [(True, False, False, False, None)]
        result = cleanup.settlement.result()
        assert result is cleanup.owner.result() and result.error is rejection
        assert getattr(primary, "__notes__", ()) == [
            "additional search cleanup failure: SearchStatusSourceUnavailable"
        ]
        attempt = attempts[0]
        assert attempt.settlement.done() and attempt.original is None
        assert attempt.capture is None and attempt.candidate is None
        assert attempt.ownership is None and not attempt.sealed and not attempt.claimed
        assert slot.route_removal is None
        assert slot.route_removal_ack == (attempt.token, "rolled_back")
        assert _cursor(owner) is None
        assert slot.acknowledged_cause_generation == cleanup.acknowledged_cause_generation == 0
        assert cleanup.applied_scopes == set()
        assert slot.finish_permit is None and not slot.retired
        assert record.lease is None and record.cleanup is None
        assert network_calls == []
```

The snapshot covers every user table, including the orphan receipt itself, source/status tables, accounting and outbox. SQL tracing separately proves capture performs no writes. All transaction release assertions run in the test body before `_owner` exits; that fixture only releases the privacy lifetime lease and cannot supply native recovery. The immediate route observer compares cause/scopes/completion state across both success and rejection, before outer cleanup finishes.

- [ ] Run the exact RED command with production unchanged:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_owned_route_empty_released.py::test_owned_no_cursor_orphan_receipt_rejects_empty_capture --tb=short -m 'not live_cloud and not reachy_hardware'
```

Expected: two behavioral failures showing `acknowledgments == ["checked_empty"]` where `["rolled_back"]` is required. Both native rollback/full release and full database equality must already have passed. A fixture/import/observer error is not accepted as RED; repair only demonstrated test-construction mistakes, retain the assertions and rerun before changing production. Record every actual failure, command, handle, duration and warning.

- [ ] Insert this exact production predicate after the existing no-cursor `search_status_route_index` absence check and before its `else:` cursor-present branch in `_route_removal_capture`:

```python
                _require(
                    _read_one(
                        uow,
                        "SELECT 1 FROM runtime_settings WHERE key=?",
                        (f"{_RECEIPT_PREFIX}{turn_id}",),
                    )
                    is None,
                    "coverage_mismatch",
                )
```

This is the complete production change; `_RECEIPT_PREFIX` and `_read_one` already exist. Formatting the UUID in the f-string uses its canonical `str(turn_id)` representation, matching existing `_prove`.

- [ ] Run the same two-case command GREEN, then the exact combined scoped GREEN command (all seven owned-route modules):

```sh
.venv/bin/pytest -q tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_owned_route_entry_faults.py tests/integration/search/test_search_owned_route_capture_authority.py tests/integration/search/test_search_owned_route_delivery.py tests/integration/search/test_search_owned_route_empty_released.py tests/integration/search/test_search_owned_route_candidate_gap.py tests/integration/search/test_search_owned_route_preservation.py --tb=short -m 'not live_cloud and not reachy_hardware'
```

Expected: two new negative cases pass along with all existing scoped cases, including the three positive empty and two already-released cases. Record actual totals rather than assuming a collection count. Root specifically requested this seven-module rerun and use of its existing 650-case baseline evidence; do not repeat the long native/consumer run unless a change, failure or new concern warrants it. Every returned live handle must be polled to terminal; silence is not a reason to terminate/restart.

- [ ] Run exact two-file Ruff and repository-file mypy checks:

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py tests/integration/search/test_search_owned_route_empty_released.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py tests/integration/search/test_search_owned_route_empty_released.py
MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
```

Formatting only these files is allowed if needed; rerun their Ruff checks after formatting. Diagnose any test or static failure without weakening the contract. Report material deviations from this packet to root.

- [ ] Review both before-relative diffs using read-only `diff -u` with the exact saved before-image and current file paths. Persist the exact captured diff text with `apply_patch` in `.superpowers/sdd/search-owned-route-empty-receipt-fix.diff`. Save `.superpowers/sdd/search-owned-route-empty-receipt-fix-report.md` with: two changed paths; before/after SHA256; behavioral RED evidence; focused and combined scoped GREEN results; Ruff/mypy commands and outcomes; native release evidence; complete live-handle accounting; deviations; root's unchanged combined baseline failures; remaining Phase 1 scope. Do not call a baseline failure fixed without evidence.

- [ ] Hand exclusive source/test/runtime ownership back to root, stating every handle is terminal. Root independently reads the final before-relative diff/report and performs any fresh verification it requires. No Git operation is authorized.

## Source-only self-review

The branch condition is exact: zero canonical routes/indexes plus `cursor is None`. No cursor is invented from SQL. Both no-cursor admission histories use genuine starts/rollbacks or genuine no-start, and the only corruption write is a canonical receipt row after coverage installation. No signed source producer is needed to prove that *any* row invalidates absence. Observers preserve the original exception object and real native acknowledgement. The first intended RED assertion exposes `checked_empty` specifically, after release checks, rather than failing on outer cleanup's already-known pending-completion limitation. Cursor-present proof, real empty capture, already-released route removal and sent preservation remain covered by the unchanged scoped suite. No new production types, APIs, dependencies or imports are required.
