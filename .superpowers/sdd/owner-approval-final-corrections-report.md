# Owner approval final corrections report

2026-09-22. Authoritative checkout:
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

## Scope and baseline

This bounded correction wave implements writer I1/I2 and reader I1 under
`.superpowers/sdd/owner-approval-final-corrections-brief.md`. Only the exact 18
released source/test paths and this report are writable. No Git writes, installs,
network, browser, live system, credentials, or installed database are used.

Root's pre-correction evidence is retained rather than rerun merely to rediscover:

- exact 18 before-copies: terminal handle `9f60e5`, all `cmp` checks equal;
- real three-case diagnostic: session `76297` -> terminal `ea7839`, exit 1,
  `3 failed, 1 warning in 2.65s`;
- full pre-correction aggregate: session `13880` -> terminal `a44971`, exit 0,
  `2808 passed, 2 warnings in 1245.23s`, plus the separate 36-case module.

The writer review and reader review were read in full before editing. No runtime
handle was live when ownership transferred. The exact observed root causes are:

1. alternate direct enrollment entry consumes the same staged grant and commits
   without the action receipt/first decision;
2. prepared replay/finalization branches return or transition durable receipts
   without invoking authenticated original-decision verification;
3. two test-only pre-exit wrappers can receive cancellation while parked and skip
   the real async-UoW `__aexit__`, stranding transaction ownership.

## TDD ledger

Runtime commands, live handles, terminal outputs, fixes, frozen hashes, and final
verification will be appended here as they occur. A live handle is never inferred
terminal from silence, and consumed source/test bytes are not edited during a run.

### I1 connected RED checkpoint

Command:

```text
.venv/bin/python -m pytest tests/integration/actions/test_owner_approval_final_boundaries.py::test_direct_enrollment_cannot_leave_a_real_staged_approval_pending tests/integration/actions/test_owner_approval_final_boundaries.py::test_direct_cancellation_cannot_bypass_a_real_staged_approval tests/integration/actions/test_owner_approval_final_boundaries.py::test_public_enrollment_request_rejects_real_consumed_context_for_staged_action -q --tb=short
```

Session `87705` -> terminal chunk `11125e`, exit 1: `4 failed, 1 warning in
6.98s`. Direct create committed with no approval event; both active-scope and
self-owned public-service cases failed with `DID NOT RAISE PermissionError`.
The cancellation case did not reach the boundary: constructing a second mapper
inserted the same authentic consent at the same timestamp and hit the real UNIQUE
constraint. That was a fixture error, not behavioral RED. The test helper was then
corrected to reuse the same authentic consent for create and cancellation staging;
production remained untouched.

Cancellation fixture follow-up command:

```text
.venv/bin/python -m pytest tests/integration/actions/test_owner_approval_final_boundaries.py::test_direct_cancellation_cannot_bypass_a_real_staged_approval -q --tb=short
```

Session `25715` -> terminal chunk `5c2e39`, exit 1: `1 failed, 1 warning in
3.55s`. It exposed a second fixture/schema omission before the boundary:
`IdentityActionDraft.modality` is required even for cancellation. The supported
existing producer supplies explicit `None`; the connected mapper was corrected
likewise. No production source had been edited.

Cancellation behavioral RED retry, same command: session `14341` -> terminal
chunk `95f8a7`, exit 1: `1 failed, 1 warning in 3.12s`; the direct cancellation
completed instead of raising. This is the genuine alternate-entry failure.

I1 GREEN used the same three-selector command as session `87705`: session `98622`
-> terminal chunk `2ace53`, exit 0: `4 passed, 1 warning in 3.61s`.

### I2 signed wrong-grant RED setup

Command:

```text
.venv/bin/python -m pytest tests/integration/actions/test_owner_approval_final_boundaries.py::test_real_prepared_replay_rejects_validly_signed_wrong_original_grant -q --tb=short
```

Session `92905` -> terminal chunk `22e18b`, exit 1: `1 failed, 1 warning in
1.41s`. It stopped at the real immutable-UPDATE trigger, before replay. The test
was corrected to preserve that trigger and use the already-established adversarial
delete/reinsert route with a newly validly signed wrong-grant decision envelope.

The corrected signed-evidence RED used the same literal command: session `94272`
-> terminal chunk `232168`, exit 1: `1 failed, 1 warning in 1.80s`. Replay reached
the production receipt-return branch and did not raise after a schema-valid,
authentically signed original decision was replaced with a different grant ID.

### I2 real external-branch RED checkpoint

Command:

```text
.venv/bin/python -m pytest 'tests/integration/storage/test_owner_overview_snapshots.py::test_actual_external_dispatch_counts_before_owner_finalization[finalize_damaged]' 'tests/integration/storage/test_owner_overview_snapshots.py::test_actual_external_dispatch_counts_before_owner_finalization[resume_damaged]' -q --tb=short
```

Session `72314` -> terminal chunk `04c696`, exit 1: `2 failed, 1 warning in
5.35s`. Both selected real damage intervals—continuing the initially dispatched
`external_pending` execution and resuming the already durable external result—
returned successfully instead of rejecting deleted original decision evidence.
The real provider was invoked once in each case. These failures preceded restoring
the new verification calls at both external branches. This diagnostic selected
only the two damaged parameters; it did not run or claim a healthy parameter.

### I1 damaged-schema and real absent-row compatibility

Command:

```text
.venv/bin/python -m pytest tests/integration/actions/test_owner_approval_final_boundaries.py::test_direct_enrollment_fails_closed_when_modern_action_table_is_missing -q --tb=short
```

Session `20592` -> terminal chunk `160e84`, exit 1: `1 failed, 1 warning in
2.93s`. With `action_proposals` safely renamed and restored in `finally`, the real
direct coordinator did not raise. This proved that treating table absence as
legacy failed open on a damaged modern schema; the database was restored before
the fixture scope closed.

The production adapter was corrected to fail closed when its mandatory modern
ownership table is absent. This checkout has no supported pre-migration-0004
identity construction: migration 0004 creates both the authentication and action
ownership stores, and the real Task 1 upgrade path applies it. Explicit legacy
compatibility is therefore the exact absent-row case while the store is present.
That case is exercised through the production-injected SQL adapter, not the
test-only no-action-store boundary.

Command:

```text
.venv/bin/python -m pytest tests/integration/actions/test_owner_approval_final_boundaries.py::test_direct_enrollment_fails_closed_when_modern_action_table_is_missing tests/integration/actions/test_owner_approval_final_boundaries.py::test_public_enrollment_preserves_real_sql_unstaged_row_absence -q --tb=short
```

Session `12597` -> terminal chunk `ad11fb`, exit 0: `2 passed, 1 warning in
2.97s`. The first case proves fail-closed modern-schema damage and unchanged
state. The second uses the actual SQL boundary with `action_proposals` present,
an independently authenticated request binding whose exact proposal row is absent,
and a real committed enrollment session. `FakeEnrollmentActionOwnership` remains
only the faithful unit model for a no-action-store legacy construction; production
compatibility no longer depends on that fake.

### I2 provider-link adjudication and connected GREEN

An initial proposed provider-link witness changed the durable claim before the
external-pending operation finalized. Its first unquoted selector was rejected by
zsh before pytest (`no matches found`) and consumed no source. The corrected command
was:

```text
.venv/bin/python -m pytest 'tests/integration/storage/test_owner_overview_snapshots.py::test_actual_external_dispatch_counts_before_owner_finalization[provider_mismatch]' -q --tb=short
```

Session `50514` -> terminal chunk `924b14`, exit 0: `1 passed, 1 warning in
1.87s`. An intentional diagnostic assertion then exposed the exact rejection:
session `97792` -> terminal chunk `77d05d`, exit 1: `1 failed, 1 warning in
2.46s`, with `PermissionError('prepared_mutation_claim_receipt_mismatch')`.
The existing prepared repository compares the exact retained provider during the
external-pending-to-executed transition. This was not a RED for the new proof.

A follow-up experiment changed the claim inside the trusted verification wrapper,
after the prepared read. The same quoted command was used with that temporary
fixture shape: session `32003` -> terminal chunk `71717a`, exit 1: `1 failed,
1 warning in 1.80s`; the later prepared state transition still rejected with
`prepared_mutation_claim_receipt_mismatch`, not the expected verifier error. That
hook mutation was adjudicated artificial and removed completely.

The genuine supported gap is already-executed replay, which returns before another
prepared state transition. The final witness first completes a real external
operation, then re-seals its retained claim with a schema-valid different provider,
and invokes the ordinary coordinator replay without any wrapper mutation.

```text
.venv/bin/python -m pytest 'tests/integration/storage/test_owner_overview_snapshots.py::test_actual_external_dispatch_counts_before_owner_finalization[replay_provider_mismatch]' -q --tb=short
```

Session `30525` -> terminal chunk `985591`, exit 1: `1 failed, 1 warning in
2.27s`; the ordinary replay `DID NOT RAISE PermissionError`. The read-only proof
now accepts the retained prepared `provider_name`, requires the external claim to
match it, and keeps local replay paired with `None`.

Before that additional adjudication, the minimal I1/I2 integration set was:

```text
.venv/bin/python -m pytest tests/integration/actions/test_owner_approval_final_boundaries.py tests/integration/storage/test_owner_overview_snapshots.py::test_actual_external_dispatch_counts_before_owner_finalization -q --tb=short
```

Session `90236` -> terminal chunk `502471`, exit 0: `12 passed, 1 warning in
25.10s`. The post-provider correction focused command was:

```text
.venv/bin/python -m pytest 'tests/integration/storage/test_owner_overview_snapshots.py::test_actual_external_dispatch_counts_before_owner_finalization[replay_provider_mismatch]' tests/integration/actions/test_owner_approval_final_boundaries.py tests/unit/api/test_owner_mutation_coordinator.py tests/unit/actions/test_approval_history.py -q --tb=short
```

Session `53531` -> terminal chunk `d59b4d`, exit 0: `132 passed, 1 warning in
18.55s`. This covers exact original grant comparison, authenticated marker-0
legacy `None`, all three prepared verification delegations (including both
external finalization routes), provider linkage, missing/bad evidence, unchanged
healthy replay bytes, and I1 alternate-entry rollback/canonical success.

### Reader I1 safe RED and GREEN

Command:

```text
.venv/bin/python -m pytest tests/integration/storage/test_owner_approval_views.py::test_pre_exit_gate_cancellation_always_delegates_real_exit_in_owner_task -q --tb=short
```

The first harness draft, session `56959` -> terminal chunk `a5c4ba`, exit 1,
`3 failed, 1 warning in 9.34s`, allowed its post-cancel probe to enter the globally
patched gate. The probe timed out and fixture shutdown reported an active
transaction; this was a test-harness error, not accepted behavioral RED. After
opening the gates before the probe, session `95108` -> terminal chunk `bc9f23`,
exit 1, `3 failed, 1 warning in 3.65s`; deadline and contender reached the intended
skip assertion, but the cleanup-error variant still applied its forced error to
the probe. Both drafts terminated; no handle or database was left live.

The final safe harness captures the reader UoW and delegates every other UoW,
including the reacquisition probe, directly to the saved real exit. Session
`23444` -> terminal chunk `eadd94`, exit 1: `3 failed, 1 warning in 2.86s`.
All three variants failed only `assert not skipped_before_rescue` after the same
owning task had performed emergency real-exit cleanup; the original cancellation
message, cleanup-error note, and fresh same-factory acquisition were already proven.

The shared primitive used by both original pre-exit wrappers was then corrected
to call the saved real exit in the same task on gate failure, preserve and re-raise
the primary exception, attach a cleanup-error note, and retain the contender's
post-exit publication gate.

```text
.venv/bin/python -m pytest tests/integration/storage/test_owner_approval_views.py::test_pre_exit_gate_cancellation_always_delegates_real_exit_in_owner_task tests/integration/storage/test_owner_approval_views.py::test_full_projected_pending_deadline_gates_empty_filtered_publication tests/integration/storage/test_owner_approval_views.py::test_queued_contender_waits_for_real_exit_but_can_run_before_public_return tests/integration/storage/test_owner_approval_views.py::test_cleanup_failure_or_cancellation_never_publishes_a_model -q --tb=short
```

Session `43219` -> terminal chunk `f39117`, exit 0: `8 passed, 1 warning in
8.42s`.

### Connected compatibility and neighboring coverage

The mandatory repository-authenticated marker-0 compatibility is exercised at
the actual prepared API boundary, not only by a unit fake. A real format-1
prepared proposal is converted to canonical marker 0 by deleting its request
evidence before changing the marker; the genuine grant is consumed and action
executed. Ordinary prepared replay returns the exact receipt while request/event
evidence remain absent and the complete observed state remains unchanged.

```text
.venv/bin/python -m pytest tests/integration/actions/test_owner_approval_final_boundaries.py::test_real_prepared_replay_preserves_authenticated_marker_zero_legacy -q --tb=short
```

Session `99798` -> terminal chunk `3422d9`, exit 0: `1 passed, 1 warning in
2.05s`.

Remaining directly affected neighboring modules were run with:

```text
.venv/bin/python -m pytest tests/unit/identity/test_enrollment.py tests/unit/actions/test_coordinator.py tests/unit/actions/test_external_coordinator.py tests/unit/actions/test_approval_history_coordinator.py tests/integration/actions/test_owner_approval_identity_history.py tests/integration/identity/test_enrollment_sql.py tests/integration/identity/test_production_container_wiring.py tests/integration/storage/test_owner_overview_snapshots.py::test_actual_external_dispatch_counts_before_owner_finalization -q --tb=short
```

Session `19338` -> terminal chunk `1b0d68`, exit 0: `146 passed, 1 warning in
36.56s`.

After the mechanical formatting pass, the compact boundary proof used:

```text
.venv/bin/python -m pytest tests/integration/actions/test_owner_approval_final_boundaries.py::test_direct_enrollment_fails_closed_when_modern_action_table_is_missing tests/integration/actions/test_owner_approval_final_boundaries.py::test_real_prepared_replay_preserves_authenticated_marker_zero_legacy 'tests/integration/storage/test_owner_overview_snapshots.py::test_actual_external_dispatch_counts_before_owner_finalization[replay_provider_mismatch]' tests/integration/storage/test_owner_approval_views.py::test_pre_exit_gate_cancellation_always_delegates_real_exit_in_owner_task -q --tb=short
```

Session `16196` -> terminal chunk `eab6c6`, exit 0: `6 passed, 1 warning in
8.74s`.

### Author static gates

The exact 16 paths that differ from the preserved 18-file before-copy were passed
literally to each Ruff command. The first check exposed an unsorted new container
import plus one long line; the first format check reported six files requiring
formatting. The import was corrected with `apply_patch`, then the mechanical
formatter command was:

```text
.venv/bin/ruff format apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py apps/core/src/tuntun_core/api/mutations.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/actions/approval_history.py apps/core/src/tuntun_core/services/actions/executor.py apps/core/src/tuntun_core/services/identity/enrollment.py tests/identity_support.py tests/integration/actions/test_owner_approval_final_boundaries.py tests/integration/actions/test_owner_approval_identity_history.py tests/integration/storage/test_owner_approval_views.py tests/integration/storage/test_owner_overview_snapshots.py tests/unit/actions/test_approval_history.py tests/unit/actions/test_approval_history_coordinator.py tests/unit/actions/test_coordinator.py tests/unit/actions/test_external_coordinator.py tests/unit/api/test_owner_mutation_coordinator.py
```

It exited 0: `6 files reformatted, 10 files left unchanged`.

Final Ruff check command:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py apps/core/src/tuntun_core/api/mutations.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/actions/approval_history.py apps/core/src/tuntun_core/services/actions/executor.py apps/core/src/tuntun_core/services/identity/enrollment.py tests/identity_support.py tests/integration/actions/test_owner_approval_final_boundaries.py tests/integration/actions/test_owner_approval_identity_history.py tests/integration/storage/test_owner_approval_views.py tests/integration/storage/test_owner_overview_snapshots.py tests/unit/actions/test_approval_history.py tests/unit/actions/test_approval_history_coordinator.py tests/unit/actions/test_coordinator.py tests/unit/actions/test_external_coordinator.py tests/unit/api/test_owner_mutation_coordinator.py
```

Terminal direct result, exit 0: `All checks passed!`.

Final format-check command (the same literal 16 paths):

```text
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py apps/core/src/tuntun_core/api/mutations.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/actions/approval_history.py apps/core/src/tuntun_core/services/actions/executor.py apps/core/src/tuntun_core/services/identity/enrollment.py tests/identity_support.py tests/integration/actions/test_owner_approval_final_boundaries.py tests/integration/actions/test_owner_approval_identity_history.py tests/integration/storage/test_owner_approval_views.py tests/integration/storage/test_owner_overview_snapshots.py tests/unit/actions/test_approval_history.py tests/unit/actions/test_approval_history_coordinator.py tests/unit/actions/test_coordinator.py tests/unit/actions/test_external_coordinator.py tests/unit/api/test_owner_mutation_coordinator.py
```

Session `47829` -> terminal chunk `f95528`, exit 0: `16 files already formatted`.

A fresh private mypy cache was created by:

```text
mktemp -d /private/tmp/owner-approval-final-corrections-mypy.XXXXXX
```

It returned `/private/tmp/owner-approval-final-corrections-mypy.NTLBMm`. Strict
command:

```text
.venv/bin/mypy --strict --cache-dir /private/tmp/owner-approval-final-corrections-mypy.NTLBMm apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py apps/core/src/tuntun_core/api/mutations.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/actions/approval_history.py apps/core/src/tuntun_core/services/actions/executor.py apps/core/src/tuntun_core/services/identity/enrollment.py
```

Session `81409` -> terminal chunk `71fbb4`, exit 0:
`Success: no issues found in 6 source files`. Mypy also emitted the existing note
`pyproject.toml: note: unused section(s): module = ['LocalAuthentication']`; it
was not hidden or suppressed.

The inherited warning in these pytest runs is the unchanged
`LangChainPendingDeprecationWarning` from
`.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17`
about the future `allowed_objects` default. It was not suppressed.

The expanded 70-module final covering gate is deliberately **ROOT PENDING** on
the final frozen bytes; it is not claimed as an author-pass gate here.

## Frozen handoff and self-review

All owned runtime handles are terminal. Sole Python/SQL execution ownership is
released to root. The following exact 18 released source/test paths are frozen;
the two paths that remain byte-identical to their before-copies are retained in
the manifest for a complete scope audit:

```text
d3c0a607fad8284c689d498aacfaed694f599fc9cd0f19c1009863cd46484b34  apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py
d9d9d4dbb9aefd7a2232d372b3a783c9e2f4c35dc1acdfba406fd8044f596144  apps/core/src/tuntun_core/api/mutations.py
404ba9f40c25121887112965e95efcff99c321d7e5af1ea955750a53361f5178  apps/core/src/tuntun_core/bootstrap/container.py
1e131023159abe6c30dd9287b161418b24b1b41632ad88b9f14ecfddaf9c1475  apps/core/src/tuntun_core/services/actions/approval_history.py
5bab7a72fe5b39bde9bc06e5b630cfad8757780fe7fe89ebfe81f75a5cd7c36b  apps/core/src/tuntun_core/services/actions/executor.py
36921f277f26dee51d03474c43e4022bbbc8b97418ac4a7c14ee0ac327fc241c  apps/core/src/tuntun_core/services/identity/enrollment.py
1c03fb08c3b540fa34c7fc8d7131601ef63a310a552fabc9b162f304fbf29053  tests/identity_support.py
90a48efb957e95309594196fae67f8dfa59209db48ae50c0ab83f4c3a0234f41  tests/integration/actions/test_owner_approval_action_history.py
ce339df4b941dc7610790cf1f96da4e9e67d9f65a5d21f2bb858fcc28527d1e9  tests/integration/actions/test_owner_approval_final_boundaries.py
5656b5d0eaa1f5671aa4e3cbd99be77e514859485df15405dfb858e5c99f8924  tests/integration/actions/test_owner_approval_identity_history.py
c0d3c46003e942cb8423efe95e2afd1db2104918c351ad3b60b64a35c54c71d7  tests/integration/storage/test_owner_approval_views.py
c30a0bc8c76c32858f030d43aa601be7bffb8d08805001cac3bcba4c54343b27  tests/integration/storage/test_owner_overview_snapshots.py
b2c69cbc433060eaf6ee0a05a2e455ae1aaf277fc960d414048ee5ddfb659dd9  tests/unit/actions/test_approval_history.py
0a0a43fbe13c822a0ebeee4f2afbcc67d9a871686f57393b76b548fb43ff464b  tests/unit/actions/test_approval_history_coordinator.py
4ce3a314f6283b2f156c159a4a5aa3b739783a82d45f75ec33e519a9f830516d  tests/unit/actions/test_coordinator.py
009811354f065bbaeb8f9c54d43c7c39de47ca3afba5b67fb7f4f26d0fc820de  tests/unit/actions/test_external_coordinator.py
0a5c627fae9e830bdc3cc1c3a512bc527fbc7b670fed4f74b281781d9fcc5b2e  tests/unit/api/test_owner_mutation_coordinator.py
9f40fc9ce499fa78d89eaf0dead863821fae4cb05fdf6037e78c70bfcb3e23b9  tests/unit/identity/test_enrollment.py
```

Before-copy-relative self-review found no unresolved correction-scope issue:

- I1 queries only the exact proposal identifier, fails closed if the mandatory
  modern ownership store is missing, runs before direct grant consumption, covers
  create/cancel/public active/public owned entry, and leaves canonical in-UoW
  execution untouched. Real table-present/row-absent enrollment remains supported.
- I2 reloads and validates the exact proposal and durable receipt, requires local
  absence or external exact claim/grant/provider/receipt linkage, then delegates
  original signed decision authentication with the exact original grant. All
  three prepared return/finalization branches call it without consuming, dispatching,
  writing evidence, or consulting a current provider registry. Authenticated
  marker-0 `None` returns remain explicitly compatible.
- Reader I1 changes test synchronization only. Both original race wrappers invoke
  the saved real exit in the owning task on gate cancellation/error, preserve the
  primary exception and cleanup note, and retain post-exit publication ordering.

Author correction status: **DONE, pending root's frozen-byte 70-module gate and
independent correction review.** This does not claim final owner-approval, Phase 1,
installed-system, or home-readiness acceptance.
