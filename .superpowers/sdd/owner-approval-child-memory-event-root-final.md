# Child memory signed decision history — root acceptance

2026-09-22. ACCEPTED SOURCE/OFFLINE for exactly the five paths in
owner-approval-child-memory-event-accepted.sha256. Uncommitted and undeployed.

## Scope and evidence

The existing child action-backed decision records its underlying memory decision
in the same caller transaction, using the actual original consumed grant and
the distinct review timestamp/action ID. Guardian need not equal child. Production
composition shares the existing exact evidence repository and signer. Existing
admission, rollback, legacy no-backfill, and immutable signed-event behavior remain.

Root main-read complete original packet/report and final test-only deltas.
Final v3 packet SHA-256:
04c56820c1388ed967b1d885607ea268ec1293313293cda8101b6df6b0328432.
Independent original review found I1/M1/M2; final bounded review
owner-approval-child-memory-event-review-v2.md (facd32d6) resolves all, Spec compliant
and Quality approved. Root read complete review in be6b82. Original-grant-time replay
is now tested in both pure and actual repository paths; fixture is explicitly not
a WebAuthn ceremony. No outstanding review finding.

## Terminal verification

- Author full two-module 250 passed, 1 warning, 687.07s, 31176 -> 57a9b3.
  This broad run PRECEDES the final replay-test/comment correction; the three
  production files are unchanged. It is NOT represented as one post-fix 250 run.
- Author final pure 36 passed e5a6ef; final formatted real replay 2 passed b4986c.
- Author companion owner memory mutations/action history/dependency gates:
  56 passed, 1 warning, 213.87s, 94145 -> 0a908b.
- Root corrected pure 36 passed, 86121 -> 5a0d66.
- Root fresh final changed integration nodes + production composition + dependency
  gates: 43 passed, 1 warning, 115.73s, 82566 -> c47b8c. Exact command below.
- Root latest combined child36 + closurepure38: 74 passed, 2.14s,
  71778 -> e51532; no warnings in that run.
- Root five-file Ruff ad75da and format446053 pass; strict three-production
  check84815 -> 555637 passed on the same final production bytes.
- Latest exact five hashes6daf40/8373b3 unchanged; original three beforecopies
  verified83e791. Existing linked isolation/HEAD/index verifiedac61e1.

```sh
.venv/bin/python -m pytest tests/integration/memory/test_child_memory_decisions.py::test_child_review_writes_underlying_signed_memory_decision tests/integration/memory/test_child_memory_decisions.py::test_real_child_decision_retains_both_signed_events_and_exact_result tests/integration/memory/test_child_memory_decisions.py::test_memory_review_retains_original_grant_time_before_transition tests/integration/memory/test_child_memory_decisions.py::test_canonical_legacy_memory_request_executes_without_backfill tests/integration/memory/test_child_memory_decisions.py::test_selected_memory_evidence_damage_denies_and_rolls_back_actual_mutation tests/integration/memory/test_child_memory_decisions.py::test_memory_event_insert_failure_observes_real_writes_then_rolls_back tests/integration/memory/test_child_memory_decisions.py::test_task_cancellation_after_real_memory_event_rolls_back_every_write tests/integration/memory/test_child_memory_decisions.py::test_coordinator_and_storage_replay_preserve_first_memory_decision tests/integration/memory/test_child_memory_decisions.py::test_fault_after_observed_consumption_rolls_back_every_write tests/integration/identity/test_production_container_wiring.py::test_production_container_exposes_action_memory_runtime_and_facades tests/integration/identity/test_production_container_wiring.py::test_production_container_installs_real_action_authority_revocation_handler tests/integration/identity/test_production_container_wiring.py::test_production_container_build_registers_timer_provider_once_on_action_registry tests/contract/test_dependency_direction.py -q --tb=short
```

The disclosed integration warning originates in the installed LangGraph
checkpoint dependency: LangChainPendingDeprecationWarning for future allowed_objects
defaults. No broad suppression or unrelated dependency change was made. The inherited
mypy unused LocalAuthentication configuration note remains separately disclosed.

## Preservation and limits

The three prior accepted manifests' action_memory.py entries are advanced only
to this reviewed child baseline 1f64af57; this is an incremental preserved change,
not permission to erase earlier work. New direct or closure bootstrap work must use
fresh beforecopies. This acceptance does not complete the direct memory writer,
lifecycle closures, approval-list GET, installed/home commissioning, or Phase 1.
All root/child runtime handles are terminal; full goal remains active.
