# Lifecycle diagnostic — root review and verification

2026-09-22. This is diagnostic evidence for the owner-approval increment, not a
claim that the original aggregate timeout is fixed or that Phase 1 is complete.

## Scope and frozen inputs

HEAD remains `f779ee813929fdcf142d4adc681d2704c83f3a09`; index empty (2df573).
Original aggregate29544 is terminal36a877: 1 failed, 2882 passed. It must not be
polled again. Original failure precedes stop at the `entered` barrier.

Only diagnostic changes relative to the completed correction are in the failing
function of `tests/integration/identity/test_production_container_wiring.py`.
Before SHA256: `4bd875dae4324f53f97d25a163dd9f6b1f8efc3328dca4a2edb7143b95595131`.
Current SHA256: `0aca3abb122fb57350aeb2b20e28709c3dea63c2368aad173ff897623d774fa3`.
Root read complete before-relative delta4a08a0. New manifest
`owner-approval-lifecycle-root-inputs.sha256` preserves all122 original paths,
updates only this test digest and includes the separately accepted privacy E2E
fixture, for123 exact inputs. SHA256:
`cbc5b744cda34835b0847b5a647c98d03949f286206b2aac9d0dc3a9112d46aa`.
Root verification c34bb8: all123 match. Earlier manifests remain unchanged.

## Independent diagnostic review

Fresh source-only reviewer `/root/lifecycle_diagnostic_review` compared the exact
beforecopy and current file and confirmed both supplied hashes. Verdict: no
Critical, Important or Minor actionable findings in this bounded delta.

- Initial drain and second factory entry are separately recorded (1147–1154).
- Actual starting-task exception/await chain and only this factory's executor
  stacks are captured (1112–1142).
- Existing two-second timeout and every original ordering/safety assertion remain
  (1183–1196).
- Primary failure is annotated and re-raised (1197–1200).
- Original owned-task cleanup order is retained; non-cancellation gathered errors
  become visible (1202–1224).
- Timestamps add no awaits, task creation, readiness signals or scheduling gates.

Reviewer performed no runtime or file edits. This is a diagnostic source review,
not proof of the failure-output path, root cause, repair, or aggregate acceptance.

## Root source isolation audit

Root reads3dd6a9/305c86 show the wiring module overrides the generic fixture with
its own function-scoped real SQLCipher fixture. Its database is under each test's
`tmp_path`, and `engine.dispose()` runs in `finally`. The clock uses a fresh
function-scoped identity store. Application/state paths are UUID-namespaced.
No shared fixture lifetime or database pathname was found to explain the delay;
this does not exclude process-global lock/executor contention. Production
UoW ownership, factory close and startup/shutdown paths were read6b2a4f/74b15b;
no evidence justifies changing them for this failure.

## Diagnostic execution evidence

Author report `owner-approval-lifecycle-diagnostic-report.md` records exact
commands and all handle transitions:

- Unchanged containing module39798 ->91f8b6:44 passed,1 warning,17.65s.
- Instrumented selector18103 ->ed295e:1 passed,1 warning,0.72s; second factory
  entered0.031765s, cleanup0.033520s; release tuple(True,True,False).
- Exact original16-module prefix54597 ->afd411:442 passed,1 warning,139.85s;
  second factory entered0.416582s, cleanup0.422333s, same release tuple.

These passing probes do not explain the original aggregate failure.

Root authorized one differential diagnostic: collect the same69 modules in their
original order, then use standard built-in `--deselect` on only the suffix53
modules, retaining the original prefix442 executions. Root fully read the literal
command a92aaf and confirmed the installed pytest hook runs after collection
bf2ded. Expected2883 collected,2441 deselected,442 selected. This selection is
diagnostic-only and cannot replace or narrow the full acceptance gate.

Current LIVE52775/9373b5 belongs to `/root/owner_approval_lifecycle_diagnostic`,
which remains sole Python/SQL owner. Root has no runtime. No edits of imported
source while it runs. If the probe passes, release the lane for an instrumented,
unabridged69-module gate; if it fails, preserve the new causal evidence first.

## Remaining acceptance

No current full-gate pass exists after this diagnostic edit. The full increment
still requires its complete71-module verification scope (69+1+1), current input
checks, appropriate static checks and review reconciliation. The original
timeout must remain an explicitly recorded uncertainty unless evidence explains
it; a pass alone is not a claim of a production repair. Owner reads remain15/19.
Search implementation and all installed/live authority boundaries remain intact.
