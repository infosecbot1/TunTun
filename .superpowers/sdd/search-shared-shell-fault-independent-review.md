# Shared shell fault containment — independent review

Spec verdict: **PASS, source-only, bounded five-path repair**.

Quality verdict: **PASS; no actionable source defect identified**.

Reviewed the complete new probe and parent, all three existing-file diffs against
`shared-shell-fault-before/`, the approved repair plan, and the actual capture,
database finalizer, status acknowledgment, cleanup settlement, route drain and
validation lifetime helpers. Re-read ROOT's formatted probe/route source and
verified final hashes below. This reviewer did not implement these five files.
No Python, imports, tests, lint, formatting, Git or network operations were run.
ROOT reported lint PASS and began the eleven-case gate; its runtime outcome was
not assumed. Source approval does not establish GREEN or receipt activation.

## Spec evidence

- Scope is exact: four UNKNOWN cases, six native failed-cleanup cases, and one
  postcondition case map one-to-one to the eleven parent IDs. Existing changes
  only narrow the three mixed parameterizations, remove three fully migrated
  two-case functions, and remove unused imports. Budget `[False-committed]` /
  `[True-committed]`, route `[committed-True]`, and assertion `[worker_barrier]`
  retain their original bodies and IDs. No production/shared-owner/capture-helper
  change is part of this delta; both immutable helper hashes match the plan.
- Probe `94–175` and `261–310` retain real COMMIT-before-delivery-error seams,
  exact primary identity/arguments, native UNKNOWN/exit state, restored same-task
  same-original reclose, unresolved acknowledgment, retry/resume refusal, cursor
  and count checks. Budget retains secondary-note sanitization and foreign-task
  rejection plus bounded drain; route retains native lock and repeated close
  checks. The budget original finally and route `_case` finally remain genuine.
- Probe `177–258` and `313–377` preserve before/after claim ordering, rollback
  versus commit, inserts/claims/write counts, acknowledgment and full bound-source
  or pre-snapshot assertions. Route inspects the already-delivered acknowledgment
  before finalizer re-acknowledgment. Every later fenced reserve/persist/retry/
  resume assertion remains. Budget retains its nested finally sequence; route
  calls unchanged `_close_originals_and_drain_cleanup` in finally.
- Probe `380–403` invokes unchanged `_target` and `_attempt`, retaining real
  consumed first-pass or settled validation sources, actual mutation permit,
  before-claim request, PermissionError, empty writes and full snapshot/cursor
  equality. Unchanged `_lifetime` performs the original native drain, same-owner
  acknowledgment, lease/status suspension, producer signal and bounded real task
  wait; its intentional owner-original extension remains unchanged.
- Probe `406–462` preserves the postcondition's exact intentional AssertionError
  through actual `async with _case`, scoped native close fault, same-task close
  observer, captured-original/finalizer list, complete physical exit and unlocked
  factory. The expected primary is checked by identity outside the exception
  scope, so unrelated assertions cannot satisfy the case. The actual capture
  note and separate pending-status RuntimeError are required. No acknowledgment,
  retry or cleanup request is introduced on this path.
- Probe `563–590` correctly requires UNKNOWN's attempt settlement DONE/None while
  its logical attempt/original remains unresolved. This matches production
  `status_writes.py::_ack` (`1739–1743`), which settles non-active native outcomes
  independently of logical resolution. Postcondition settlement/ack fields are
  observed read-only, not forced to match UNKNOWN. All five pending-status paths
  require the exact error and no finish task/body release.
- Probe `68–84`, `591–622` and `666–675` retain actual cleanup tasks/results/errors,
  exact `AssertionError("these fixtures never claim resource cleanup")`, pending
  cleanup settlement, sticky `CLEANUP_FAILED`/tracker fault, and the actual finish
  task's identical `SafetyBlockedError("turn_safety_blocked:provider_operations_unproven")`.
  Production `_capture` returns `_Result`; settlement is completed by `_wait`,
  which these original drain paths do not call. Thus pending is intentional.
  Budget/route error order is cleanup then finish; validation is finish then
  observed cleanup. All task inventories are cleanup-owner then finish-task.
- Probe `523–562` retains distinct route-local, owner, setup and observation
  collections without merging them or erasing validation's existing ownership.
  Native original identities/outcomes and complete post-fault SQL/cursor are
  rechecked at `625–683`. Error/task identity order, source/provider/session/
  tracker/capture/database roots, active admission, no retirement, unchanged
  registration, held process lease and no shutdown survive the genuine database
  finalizer refusal (`685–697`). Read-only observation originals enter their own
  list before entry and must have completed native release. No reset, fault clear,
  cleanup-success double, or replacement original is used to establish proof.
- Parent `30–64` runs the exact eleven scenarios using the current interpreter,
  `-B`, bytecode-disabled environment, absolute PYTHONPATH, repository cwd and
  inherited process group. Bounded timeout kill/reap always fails. Success needs
  exact normally reaped child PID, zero exit inside and outside Popen, exact
  scenario/PID/PGID JSON and persistent database. Probe `701–710` emits success
  only after its assertions; global roots remain retained through normal exit.

## Quality and remaining qualification

No broadened exception oracle or fabricated native outcome was found. Expected
exceptions are scoped to actual operations/exits and additionally checked by
identity/type/arguments where required. Source branch selection is bounded by an
explicit scenario allowlist. Original helper reuse avoids replacing manager or
resource semantics, while separate witnesses make post-finalizer mutation visible.

The intentional failure cases do not claim successful cleanup; exact child exit
is the containment boundary. ROOT still owns the new eleven-case runtime gate,
the three-module-plus-parent regression gate, and any broader frozen qualification.
An unexpected runtime error/order is diagnostic evidence, not permission to loosen
these assertions. Receipt integration remains unreleased and outside this review.

## Frozen SHA-256

| Reviewed path | Final SHA-256 |
| --- | --- |
| `tests/fixtures/search_shared_shell_fault_probe.py` | `06ed9bbfdeb80f77fa28838190255aa27a74a90ffd82488ec6309d657c21798b` |
| `tests/integration/search/test_search_shared_shell_capture_faults.py` | `4273c17c059b171ab526642a3c81214f0604e445ca418f44559414e691b75e06` |
| `tests/integration/search/test_search_status_budget_shell.py` | `4903d83363daae443bb006885fbdf3751239dd08b9855a928d7d62e6684f6a29` |
| `tests/integration/search/test_search_status_route_shell.py` | `95f37520eee5187553ca2d7517489e9159e1f0857bee91854119d9f4cdf119dd` |
| `tests/integration/search/test_search_status_validation_transitions.py` | `ecdcfc37226065b3f5443ccf2235a23528870008322a4640090dc3c2536a9e3d` |
| unchanged `tests/fixtures/search_subject_capture.py` | `a80e9f94b55926692d0b05f18d44e9b1ea7e3fe47535c4d0853d1489f4d6182b` |
| unchanged `tests/fixtures/search_status_owned.py` | `d00c915034c012a607822e625637e698a4047f784a1414ceb6b682c782da3fcd` |

The three checked beforeimage hashes match the plan: budget
`3d35ab1b03e1f159d7aee64dc024ca050ab1a0b1cdd24bfe153c499c9bdb6690`,
route `63fb10c77824337a579a07a8fda23fd1861ef0dc4bf9d72167a5c6f79ebf6183`,
validation `327d9777f8cb7be23c4fb4449dfc05f413ee2335dc4bd8902c66ffa9266035fb`.
The author handoff's pre-format probe/route hashes are superseded by the final
ROOT freeze above; no semantic repair was claimed for formatting.
