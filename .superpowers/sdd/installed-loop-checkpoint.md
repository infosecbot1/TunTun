# Installed service loop checkpoint

Status: ACCEPTED OFFLINE, uncommitted. Final integrated rereview Approved, no remaining findings. This is a service-loop/lifespan prerequisite, not a full-project completion claim.

## Accepted final state — read this before historical notes below

The single final fix wave resolved both late-success and bootstrap-before-identity races,
including the listener variant. Root final89 tests passed (52owner+34supervisor+3existing),
Ruff/format and strict typing all4files passed, whitespace clean. Two pytest warnings and
one mypy configuration note match the established baseline. No skips/deselections.
Final reviewer independently confirmed all4 final-v2 source hashes and CPython3.12
registry semantics, then Approved with no Critical/Important/Minor findings.

Same-loop lifespan/request ownership, actual-task cancellation/drain, current completion
and response-authorization gates, partial/native bootstrap ownership, terminal joins and
primary/secondary diagnostics are complete within the existing readiness-only service.
Already-authorized socket writes cannot be retrospectively withdrawn; I/O remains outside
application locks. Ambiguous registered native startup remains owned/waited. No alternate
interpreter portability or richer owner transport is claimed.

Accepted review: installed-loop-final-v2-diff.md and installed-loop-final-v2-hashes.json.
Evidence: installed-loop-root-verification.md, installed-loop-final-fix-report.md,
installed-loop-task-reviews.md. Plan checklist complete. All191 prior dirty paths remain
byte-identical; six expected new dirty paths,total197; HEAD unchanged and index empty.
No commits/staging/install or real-system actions. All implementers/reviewers/tests terminal.

Full goal remains active/incomplete; this turn made concrete progress. Home robot/VPN,
installed state/Keychain/provider and live transport have not been touched or verified.
Read-only VPN-off setup/device permission remains unanswered. No calendar ETA is justified.
Do not redispatch this accepted prerequisite or the earlier accepted backup/PTT work.

## Historical review/implementation notes

Authoritative root: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`; existing isolated worktree, empty index.
Before edits, all 191 dirty paths captured byte-for-byte in `installed-loop-baseline.json`
and `installed-loop-before/` by the scoped artifact helper. Earlier backup-list work
remains accepted; do not redispatch it.

## Scope and decisions

Production-connected persistent loop + one ASGI lifespan for the existing readiness-only
installed app. No owner API assembly, no parallel Edge ASGI server, no WSS ownership
change. Read full design/plan in `docs/superpowers/{specs,plans}/2026-09-20-installed-service-loop*`.
Small internal repair proceeds under user authority. Child reminder day365 conflicts and
terminal/browser authority handoff remain major-policy/protocol questions; not silently
changed. Audits: child-schedule-next-audit.md, profile-cli-next-audit.md,
owner-transport-next-audit.md (corrected), installed-loop-design-preflight.md.

## Active task boundaries

- Task 1 implementation finished; root independently ran its initial45 cases. Reviewer found secondary cleanup diagnostics lost; bounded fix (46 tests) approved in task-1-v2 review. Root then reproduced a partial Thread.start failure after target actually begins: _finished settled twice, unhandled InvalidStateError; acceptance HELD. `/root/installed_loop_partial_start_fix` owns source/unit tests and appended report, with deterministic running/delayed-target regressions. `/root/installed_loop_owner_review` awaits v3 package for rereview. No root probe thread remains live.
- Task 2 implementation finished; reviewer found nested diagnostic loss and primary transport error overwritten by close error. `/root/installed_loop_runtime_error_fix` finished both repairs; 30 new integration+3 approved existing cases pass, statics/typecheck pass. `/root/installed_loop_runtime_review` is rereviewing task-2-v2 immutable package and updated report. Runtime API remains unchanged from spec.
- Latest immutable review packages: installed-loop-task-1-v2-diff.md (will be superseded by partial-start fix), installed-loop-task-2-v2-diff.md; corresponding hashes adjacent. Complete report evidence in installed-loop-task-{1,2}-report.md.
- Required remaining gates: partial-start fix/TDD, Task1 v3 rereview, Task2 v2 rereview, root combined pytest/static/type checks, final integrated review, stable hashes/preservation audit and durable acceptance update.
- Last audit: all191 prior dirty files unchanged, HEAD unchanged/index empty. Earlier baseline warnings remain inherited; no new final-success warning exemption is implied.

## Final gate held — latest state

Task1v3 andTask2v2 independent reviews Approved; root combined82 tests, Ruff/format/strict
mypy all4files and whitespace checks passed. All4 final-v1 hashes stable,191 prior dirty
paths unchanged,total197 expected,HEAD/index unchanged. This does NOT close the final gate.

`/root/installed_loop_final_review` reviewed final-v1 and reproduced two Important issues:

1. Already-admitted HTTP work can return200 after lifespan failure, even with unhealthy
   owner before response generation/send. Need completion AND emission gating, including
   deterministic failure between those phases; avoid holding lock across blocking I/O.
2. Native thread can exist before Thread.ident publication. If Thread.start is interrupted
   in bootstrap wait, ident None is not proof of failed acquisition. Existing cleanup
   prematurely closes loop/settles _finished; resuming bootstrap gives InvalidStateError
   and unawaited coroutines. Need authoritative ownership/termination coordination and a
   paused-before-ident regression, not only delayed target after ident.

`/root/installed_loop_final_findings_fix` owns the single complete fix wave across all4
code/test files. No other writers. It will write installed-loop-final-fix-report.md with
TDD/full combined checks. Reviewer was asked to share exact synchronization probe.
After fix: regenerate final-v2 diff/hashes, root rerun combined/static, rereview with same
final reviewer, then (only if approved) update plan/ledgers/handoff and accept prerequisite.
No user authority expansion, real systems or major design change inferred.

## Baseline evidence

Three safe approved exact pytest nodes passed in 1.28s before edits:
factory export, factory forwarding and unchanged readiness-only composition boundary.
Command is in the plan/regression inventory. Output included inherited LangChain pending
deprecation and pytest provider_routes import-rewrite warnings. No live listeners or
Keychain used. Do not run the old fake-socket runtime regression: its storage probe reaches
real Keychain despite fake networking. Read installed-loop-regression-inventory.md.

## Boundaries and completion gates

No installs, dependencies, staging, commits, real sockets/services/browser subprocesses,
hardware/SSH/VPN, installed data/Keychain/credentials/provider/recording. In-process loops,
threads, fake sockets and private synthetic test data only. Current first-home-play
permission/VPN gates unchanged, no reliable calendar ETA. Full goal stays active.

Required gates: task1 review, task2 review, root combined pytest/static/type checks,
final integrated review, stable source hashes, prior-dirty preservation audit and durable
handoff. Never mark a task accepted based only on an implementer report.
