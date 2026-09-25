# Receipt Completion Bridge Mechanics Compatibility Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans only after ROOT reviews and releases this bounded migration. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Restore three regressed mechanics cases without changing their explicit SQL-unchanged contract, genuine receipt origin or negative finish/generation checks.

**Architecture:** Two scripted cleanup tests invoke their existing owned resource hooks directly instead of the newly persistence-owning `_direct_owned` orchestration. Exact generation, cursor and finish assertions retain the intentional distinction between bridge probe progress and durable SQL.

**Tech Stack:** Existing pytest/asyncio, genuine captured receipt setup, native original probe transactions and unchanged private handoff/bridge.

## Global Constraints

- This is a source-only diagnosis and test-migration plan, not runtime evidence or production release. Only this Markdown artifact is edited by the planner.
- ROOT owns Python edits and all runtime/imports/tests/collection/lint/format. No Git, network or installed-state action is proposed.
- Implement only inside the two test functions below. Do not change `_Resources`, `_ScriptedCleanup`, `_receipt_owner`, candidate helpers, production orchestration, database finalizers or any other test.
- Preserve genuine receipt insertion/proof and actual native original claim/commit/rollback/ack behavior. Do not inject a witness, fabricate a successful finish, mutate generations or patch production persistence into a no-op.
- These remain bridge-mechanics tests. Neither a probe `_Candidate` nor its acknowledged completion becomes proof of durable receipt cleanup or same-household replacement.

## Evidence and diagnosis

Reviewed identities:

```text
501837f9799cf4ab21452e9542c1ae7725e8369944a7c9c6914313c2ad530e41  tests/integration/search/test_search_status_bridge_transactions.py
7cd170e1b4fa5ef4391930e197d61bd9776349a83ec0a5b510cff3c6ab5d52e9  apps/core/src/tuntun_core/services/search/operation_handoff.py
d7d3111641a4574a0cc8364641200320497ed4b3e7f3fd8443b8b1aefd619202  .superpowers/sdd/search-receipt-completion-final-groups-first-terminal.json
```

ROOT's recorded regression terminal `b0a1a2` reports three failures, 28 passes,
one warning and three custody-teardown errors. The three primary failures trace to
the two receipt-dependent scripts below. The teardown errors follow their failed
script/coverage custody; do not clear those errors to make a run pass. This planner
performed no reproduction runtime.

`_receipt_cursor` at lines 631–754 produces a genuine inserted receipt and witness,
ending at durable and live revision6. `_receipt_apply_candidate` at lines 247–265
explicitly advances only the bridge probe using a real bound original; it does not
update current/index status SQL. `_receipt_sources` at lines 268–326 independently
authenticates the subject and snapshots receipt/current/index/sidecar. Those
identities and exact snapshot comparisons must remain.

The new production `_direct_owned` at handoff lines 957–977 calls
`_acknowledge_receipt_causes` after resource awaits. It is no longer a resource-only
helper. Source trace explains each reported failure:

| Existing selector | Intended mechanics state before follow/finish | Effect of new `_direct_owned` |
| --- | --- | --- |
| late generation `[before]` | cause2, ack0, bridge6, durable6 | Real writer advances and acknowledges cause2, invalidating `cause != ack`. |
| late generation `[after]` | cause2, ack1, bridge7, durable6 | Real writer correctly rejects bridge expected7 against durable6. |
| blocked finish `[generation]` | cause1, ack0, all resource hooks applied | Real writer acknowledges cause1, removing the intended negative finish gate. |

The `[scope]` sibling deliberately acknowledges cause1 through a probe but leaves
the resource bucket unapplied; its negative finish gate already passes and must
remain unchanged in meaning.

### Resource scope qualification

`_receipt_owner` constructs `_Resources()` for routes and citations (lines
201–209). These existing instances are explicitly mechanics-only hooks:
`close_owned_turn` checks actual cleanup ownership and identity, while `close_turn`
has no durable mutation. Therefore direct invocation preserves execution of the
same owned hook methods, not genuine durable `SearchRouteTurnLifecycle` cleanup.
Do not label these tests as real route-storage cleanup evidence. Genuine lifecycle
cleanup is independently exercised by the native/ordinary-close tests.

ROOT's proposed direct-method migration is appropriate within this documented
mechanics scope. Installing a real lifecycle here would introduce different SQL
effects and broaden the task. Keeping `_direct_owned` while weakening snapshots,
refreshing bridge revision from SQL, or allowing autoack would erase the intended
negative controls.

## Task 1: Exact two-script migration

File: `tests/integration/search/test_search_status_bridge_transactions.py`.
Only the following two function bodies may change; imports/helpers and other
`_direct_owned` call sites remain byte-identical.

- [ ] Verify the beforeimage and preserve ROOT's existing failure record.
- [ ] In `test_receipt_preserved_and_late_close_generation_needs_own_ack` (original line 1829), replace the block beginning `ack = handoff.status_acknowledge(record, first)` through the existing generation-inequality assertion with this complete block:

```python
            ack = handoff.status_acknowledge(record, first)
            assert ack == ("committed" if ordering == "after" else "rolled_back")
            expected_ack = int(ordering == "after")
            assert cleanup.acknowledged_cause_generation == expected_ack
            assert record.status.cause_generation == cleanup.cause_generation == 2
            assert record.status.acknowledged_cause_generation == expected_ack
            cursor = record.status.cursor
            assert cursor.revision == terminal.revision + expected_ack
            assert cursor.phase == terminal.phase == "answered"
            assert cursor.validation_entered and not cursor.cleanup_complete
            assert cursor.sources == terminal.sources
            assert cursor.terminal_source_kind == "receipt"
            assert cursor.terminal_source_id == terminal.terminal_source_id
            for wide, reason in cleanup.scopes.items():
                # Resource hooks only: this test owns probe acknowledgment.
                handoff._cleanup_owner(record, cleanup)
                await handoff.routes.close_owned_turn(
                    handoff=handoff, record=record, cleanup=cleanup, reason=reason
                )
                await handoff.citations.close_turn(
                    turn_id=record.admission.turn_id, reason=reason
                )
                cleanup.applied_scopes.add(wide)
            assert cleanup.applied_scopes == set(cleanup.scopes) == {False, True}
            assert record.status.cursor is cursor
            assert record.status.cause_generation == cleanup.cause_generation == 2
            assert (
                record.status.acknowledged_cause_generation
                == cleanup.acknowledged_cause_generation
                == expected_ack
            )
```

This makes the previous inequality stricter: generation2 must still be unacked
with exactly ack0/ack1. The same hooks execute in their existing insertion order,
and a scope is marked applied only after both awaited calls return successfully.
No exceptional resource branch is newly simulated; production error aggregation
remains independently covered and unchanged.

- [ ] Immediately after the existing `follow._expected_revision` assertion, add:

```python
            assert follow._cause_generation == 2
            assert follow._causes == frozenset({"error", "privacy_shield"})
```

- [ ] Immediately after the existing follow `_receipt_apply_candidate(...) == "committed"` assertion and before the existing `cursor.phase` assertion, add:

```python
            assert (
                record.status.cause_generation
                == record.status.acknowledged_cause_generation
                == cleanup.acknowledged_cause_generation
                == 2
            )
            assert record.status.cursor.sources == terminal.sources
            assert record.status.cursor.validation_entered
            assert not record.status.cursor.cleanup_complete
```

Retain all existing subsequent receipt terminal-source checks, real
`finish(record, "CLOSED")`, probe completion, weak-owner clearing, session finish,
exact durable snapshot equality and custody/failure propagation.

- [ ] In `test_finish_without_all_scopes_or_cause_ack_keeps_pending` (original line 1940), replace only its `else:` resource loop and the following two finish assertions with this complete block. Its existing `if blocked_by == "scope"` probe write stays byte-identical:

```python
            else:
                for wide, reason in cleanup.scopes.items():
                    # Resource hooks only: keep the generation deliberately unacked.
                    handoff._cleanup_owner(record, cleanup)
                    await handoff.routes.close_owned_turn(
                        handoff=handoff, record=record, cleanup=cleanup, reason=reason
                    )
                    await handoff.citations.close_turn(
                        turn_id=record.admission.turn_id, reason=reason
                    )
                    cleanup.applied_scopes.add(wide)
            assert record.status.cause_generation == cleanup.cause_generation == 1
            expected_ack = int(blocked_by == "scope")
            assert (
                record.status.acknowledged_cause_generation
                == cleanup.acknowledged_cause_generation
                == expected_ack
            )
            assert set(cleanup.scopes) == {False}
            assert cleanup.applied_scopes == (set() if blocked_by == "scope" else {False})
            cursor = record.status.cursor
            assert cursor.revision == terminal.revision + expected_ack
            assert cursor.phase == terminal.phase == "answered"
            assert cursor.validation_entered and not cursor.cleanup_complete
            assert cursor.sources == terminal.sources
            assert cursor.terminal_source_kind == "receipt"
            assert cursor.terminal_source_id == terminal.terminal_source_id
            assert handoff.finish(record, "CLOSED") is None
            assert record.lease is None and record.status.finish_permit is None
            assert record.status.finish_attempted and not record.status.retired
            assert record.status.finish_owner_ref is None
            assert record.status.completed_predecessor is None
            assert record.status.cursor is cursor
```

Retain `_open_replacement` and `_assert_pending_receipt_replacement` unchanged:
they must still prove real next admission cannot begin search, no subject authority
is fabricated, exact old slot/cursor identity remains, and authenticated persisted
receipt/current/index/sidecar bytes equal the original snapshot.

## Task 2: Preservation and finite ROOT qualification

- [ ] Source-check the two replacements and two assertion insertions. No candidate
  shape, permit, original outcome, witness or generation assignment was added.
  The only changed call target is the resource-only boundary in these two scripts.
- [ ] Narrow inverse preservation: in a comparison copy restore these two
  replacement blocks and remove only these two added assertion blocks. The full
  module must hash to `501837f9799cf4ab21452e9542c1ae7725e8369944a7c9c6914313c2ad530e41`.
  Do not use global replacement of `_direct_owned`, revert unrelated cases, or
  modify the module's genuine setup/teardown/custody helpers.
- [ ] ROOT uses its accepted bounded native launcher around this exact four-case
  payload (three previously failing plus the scope-negative sibling):

```sh
.venv/bin/python -m pytest tests/integration/search/test_search_status_bridge_transactions.py::test_receipt_preserved_and_late_close_generation_needs_own_ack tests/integration/search/test_search_status_bridge_transactions.py::test_finish_without_all_scopes_or_cause_ack_keeps_pending -q
```

Expected behavior: both late-generation orderings require their own explicit
follow-up probe acknowledgment before finish; both independent missing-gate cases
return no finish permit and reject next search; all four retain exact unchanged
durable receipt/status snapshots and clean real capture/session custody.

- [ ] ROOT reruns the exact existing regression node list from the recorded JSON,
  preserving its selection rather than silently broadening or dropping cases.
  The expected disposition is no regression/custody errors from these scripts;
  native-fault finalizer diagnosis is separate and not qualified by this patch.

## Handoff limits

Source-supported diagnosis is a mechanics/orchestration boundary mismatch, not
evidence of a production cause-generation or repository-CAS defect. ROOT runtime
must validate the proposed migration before any GREEN claim. The tests continue
to prove bridge ownership mechanics only; genuine durable close/completion/reuse
acceptance belongs to the separate SQL-backed suites. No implementation/runtime
was performed by this planner.
