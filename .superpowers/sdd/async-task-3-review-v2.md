# Async repair Task 3 independent review — v2

Date: 2026-09-20

## Scope and method

Reviewed `async-task-3-brief.md`, `async-task-3-report.md`, the v1 review,
`async-assembly-promotion-fix-report.md`, and the exact
`async-task-3-review-v2.diff` against its pre-task working-tree baseline, not HEAD.
Inspected the three caller modules, four assigned test modules, and prerequisite
async interfaces needed to assess ownership and cancellation. Applied the
requesting-code-review skill as the independently dispatched reviewer.

No implementation/test edits or test-suite reruns. This report is the only write.
The root owns the separate final integrated review and regression matrix.

## Spec verdict

**Approved.** The v1 Important assembly promotion-order finding is resolved.

- `scripts/assemble_release.py:840` keeps an owned private temporary directory
  alive around assembly and terminal cleanup. At line 883 the unchanged real
  `assemble` receives the private candidate path. Terminal `drain(context.close())`
  completes at line 890 before the destination check and final promotion at lines
  891–894. Denial, cleanup failure, or cancellation exits the private staging
  scope without promoting to the requested output.
- The initial destination check at `scripts/assemble_release.py:843` and the
  post-cleanup check at line 891 preserve an output already present at either
  check, including one created while cleanup was pending. No event-loop
  suspension occurs between successful drained cleanup and promotion.
- `scripts/approve_p1r0.py:186` awaits verification of the raw inputs before
  request construction at line 201 and owner approval. Its driver owns setup,
  use, and drained cleanup in one async scope; the outer command writes only
  after that scope returns successfully (`scripts/approve_p1r0.py:353–369`).
- Assembly/publication defaults select the async helper and retain the existing
  injected sync/async verifier boundary. Assembly frozen sources remain open
  around awaited verification (`scripts/assemble_release.py:567–596`);
  publication frozen sources and private snapshots likewise enclose awaited
  verification (`scripts/release_gate.py:210–284`).
- Publication parses and validates candidate identity, gives that exact tuple
  to the async dependency and read-only receipt factories, and checks the
  verified identity before tag verification/signing
  (`scripts/release_gate.py:755–825`). Configured schema and signer-registry
  paths are checked against the composition. The object fallbacks are removed.
- All owned caller scopes drain cleanup; operation errors remain primary when
  cleanup also fails. Publication authorization and verified-draft receipt
  writes occur after successful async scope completion. The verified-draft
  scope is a consistent lifecycle repair to the same caller module.

## Findings

### Critical

None.

### Important

None. The v1 assembly finding is closed.

### Minor

None.

## Quality and verification evidence

**Approved.** The fix is contained in the CLI orchestration and preserves direct
`assemble` behavior. The staging directory shares the destination filesystem,
so the final rename preserves the existing atomic promotion pattern. Cleanup
only owns the temporary staging root.

The new tests invoke both the actual `_cmd_assemble` and actual `assemble`;
only external verification/context dependencies are synthetic. The four cases
at `tests/release/test_candidate_assembly.py:437` cover held cleanup followed by
success, failure, repeated cancellation, and repeated cancellation plus cleanup
failure. They assert no final output during held cleanup, no output or staging
after unsuccessful completion, and schema-valid/hash-correct artifacts on
success. The denial/cleanup precedence test at line 496 and two existing-output
cases at line 519 cover the remaining reported regression conditions.

Accepted the implementer's reported seven real-assembly regression passes,
52 focused caller/assembly passes, and successful Ruff/format/compile checks.
Accepted the Task 3 report's focused mypy baseline comparison: the same four
pre-existing diagnostics before and after. These are reported evidence, not
independent reruns by this reviewer. No remaining named uncertainty warranted
another synthetic execution.

Independently read current files and checked SHA-256 values against the fix
report; all three matched:

```text
d693de54b1f74a2327a2d5c8765cae9dfad605e45cf45d573ecf8276955996e9  scripts/assemble_release.py
0caf47267ecdbbfa17792b3e56a2695c4bc92c30b07cb536e7f07308f896df99  tests/release/test_candidate_assembly.py
472e4b983cf2708d35825062faedaab508c08ce73bab59e1f91a1379b14f8295  tests/acceptance/test_release_async_callers.py
```

No installs, network, real DB/secrets/hardware/providers, real release commands,
git changes, publication, or deployment occurred. This approval covers the
Task 3 v2 caller package; Task 2 and whole-project release readiness remain
separate review/verification responsibilities.

**Final verdict: Task 3 v2 spec and quality approved, with no outstanding findings.**
