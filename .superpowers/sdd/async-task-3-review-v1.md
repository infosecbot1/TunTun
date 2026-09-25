# Async repair Task 3 independent review — v1

Reviewed the exact `async-task-3-review-v1.diff`, task brief/report, approved repair plan, the three caller modules and four assigned test modules. Inspected prerequisite async interfaces only as needed. Review uses the pre-task working-tree baseline, not HEAD. No implementation or test files changed.

## Spec verdict

**Changes required.** Raw evidence verification now precedes P1R0 request/owner action/signing; default assembly/publication evidence resolvers select the owned async helper while injected verifiers remain supported. Publication pins the parsed candidate identity, passes that tuple to both verifier factories, checks the verified identity before tag/signing, and validates configured schema/registry paths. Approval/publication scopes drain terminal cleanup before their outer commands write signed outputs. Snapshot lifetimes span the awaited non-abandoning verification boundary. Operation failures remain primary with cleanup failures retained.

Assembly does not yet satisfy the requested no-final-output-before-terminal-cleanup boundary.

## Findings

### Critical

None.

### Important

**Delay assembly output promotion until terminal cleanup succeeds.** In `scripts/assemble_release.py:870`, `_cmd_assemble` calls `assemble(inputs, arguments.output)` before the terminal `await drain(context.close())` at line 877. The real `assemble` promotes its private staging directory to the final output at line 721. Consequently the complete candidate is visible while cleanup is pending and persists when cleanup fails or the command is cancelled during cleanup. A failed command therefore leaves an apparently completed candidate, and retrying the same output then encounters an existing directory. Keep the candidate in private staging until successful drained cleanup, promote only afterward, and remove only task-owned staging on failure/cancellation. Add real-assembly regressions for held, failed and repeatedly cancelled terminal cleanup; the current caller tests replace `assemble` with a failing/pending stub, so they cannot catch this ordering defect.

### Minor

None.

## Focused verification evidence

Accepted the root's reported combined matrix (248 passed in 51.37 seconds, one existing LangChain warning and stable code hashes); did not rerun those suites.

Ran one focused synthetic diagnostic through the existing `.venv/bin/python`, using the existing `assembly_fixture`, actual `_cmd_assemble` and actual `assemble`. Only context/loaders and evidence/package verification dependencies were synthetic. Files stayed in a private temporary directory, automatically removed afterward. The first case injected terminal cleanup failure; the second held cleanup and cancelled the command twice before releasing cleanup:

```text
{'case': 'failure', 'output_visible_during_cleanup': True}
{'terminal_error': 'RuntimeError', 'output_persists': True}
{'case': 'cancel', 'output_visible_during_cleanup': True}
{'terminal_error': 'CancelledError', 'output_persists': True}
```

The diagnostic also confirmed repeated cancellation stayed pending until cleanup was released. No production resources, real release operation, network, installs, git writes or external publication were used. The separately known Task 2 partial-construction cleanup issue is excluded from this review.

**Final verdict: not approved until the Important assembly promotion-order finding is fixed and verified.**
