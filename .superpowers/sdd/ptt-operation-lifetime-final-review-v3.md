# Connected PTT operation lifetime — final review v3

2026-09-21. Bounded rereview of the sole Important final-v2 finding and its
correction, at base/HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`.

## Verdicts

**Spec: approved. Quality: approved.**

The Important eager-factory rejection finding from final-review-v2 is resolved.
No Critical, Important, or new Minor finding remains in this corrective delta.
The unchanged components, including Task 6 and the installed EOF regression,
retain their earlier scoped assessments. Combined with that prior review, there
is no outstanding actionable review finding on this frozen connected increment.

Root still owns full-gate completion, original-914-ID and immutable405-path audits,
and final acceptance. This is not full Phase 1, search/router, global privacy,
hardware, provider, home or live qualification. The inherited LangChain warning
and unused platform mypy note remain as previously disclosed.

## Resolution and preservation

`operation_tasks.py:83–93` now cancels the private startup gate on factory failure.
It closes the native wrapper only while `getcoroutinestate` is `CORO_CREATED`.
A wrapper already suspended in an eager Task remains owned by that Task and
resumes through the cancelled gate into its own `finally`. When the owner identity
was not returned, `ATTACHMENT_FAILED` is latched before original disposal, so
unproved ownership cannot become a healthy drain.

The existing `disposed` latch precedes both original close and the optional nested
hook (`:54–69`). Synchronous rejection handling and later wrapper finalization
therefore cannot run either twice. Hook failures are contained and fault coverage;
the bare re-raise preserves the exact initial factory error or cancellation.
The gate cannot admit the original operation after rejection. There is no Task
discovery, direct-Task factory bypass, retry, new admission API or timeout change.

The tracked ensure path's change at `:187–189` is necessary, not an unrelated
refactor: this installed Python's `ensure_future` catches `RuntimeError` from
`loop.create_task` and closes the supplied coroutine before the local helper can
handle rejection. Independently inspected the actual stdlib source and confirmed
that behavior. Using `asyncio.create_task` only after input normalization avoids
that hidden live-wrapper close while still calling the same current-loop factory
once. Its real-Future identity path, synchronous nonawaitable validation, raw
untracked ensure branch and no-attachments/no-hook create branch are unchanged.
The updated design and plan explicitly describe that narrow normalization.

The actual guard continues delegating to this helper, and phase close uses the
same helper with its existing fallback. The new sticky coverage fault prevents
even a successful later fallback from silently erasing the unknown started-owner
coverage. Previously reviewed original-resource disposal, scalar-primary
precedence and transport-Future retention paths are unchanged.

## Behavioral evidence

The added regression at `tests/unit/poc/test_session_deadlines.py:196–325` uses
actual eager asyncio Tasks as witnesses, not substitute completion signals.
Its 24 cases cover RuntimeError and CancelledError; eager creation then rejection
and ordinary preallocation rejection; tracked create, tracked ensure, actual
guard delegation and explicit untracked hook mode; successful and failing hooks.

Before failure-only teardown, it asserts exact primary identity, one factory call,
one original close, one applicable hook invocation, no original execution, real
terminal cancelled witness state, closed wrapper and the expected failed/healthy
drain distinction. The original coroutine probe delegates to a native coroutine
and counts close calls. Test cleanup restores the factory and consumes every
witness even on RED. Its later cleanup cannot make the success assertions pass.
The ordinary preallocation controls specifically reject an unnecessary sticky
attachment fault; failing-hook controls preserve their source-close fault.

Independently parsed the saved JUnit evidence, without rerunning suites:

| Artifact | Cases | Failures | Errors | Skips |
| --- | ---: | ---: | ---: | ---: |
| `/private/tmp/ptt-eager-rejection-red-20260921-02.xml` | 24 | 12 | 0 | 0 |
| `/private/tmp/ptt-eager-rejection-green-20260921-02.xml` | 40 | 0 | 0 | 0 |
| `/private/tmp/ptt-eager-rejection-covering-20260921-01.xml` | 679 | 0 | 0 | 0 |

The implementation report records the intermediate two ensure/RuntimeError
failures and the final correction rather than hiding that failed iteration.
It also records passing scoped Ruff/format/strict-helper-mypy/full-diffcheck.
Root separately reports passing 22-file Ruff/format and 13-source strict mypy.
These execution results are saved/reported evidence; this reviewer did not
duplicate their suites or statics. No additional unresolved doubt required a
fresh diagnostic on the revised implementation.

## Independent scope and hash checks

Read the v3 brief first, then the corrective brief/report, prior finding and
current helper/test/spec/plan. Reconstructed all four v2 files from the frozen v2
unified packet and its captured before-files entirely in memory, and asserted
each reconstructed SHA-256 against the v2 manifest before comparing it to v3.

The exact delta is the helper's import, rejection branch and normalized creation
call; one test import and the new 24-case test; and the matching small spec/plan
amendments. No existing test definition or assertion was removed or weakened.
The two full manifests contain the same 24 paths; precisely these four changed,
and all other 20 hashes remain identical to final-v2.

Independently ran the manifest check:

```sh
jq -r '.[] | "\(.sha256)  \(.path)"' .superpowers/sdd/ptt-operation-lifetime-final-v3-hashes.json | shasum -a 256 -c
```

**All 24 current paths matched; exit 0.** The exact full manifest is identified
below, so its unchanged 20 entries link directly to the earlier integrated review.

```text
a8a83158b987e8e305898ec3f2fb633cc6e6277c2b72c4be70be59f658b50800  apps/core/src/tuntun_core/services/poc/operation_tasks.py
2eae77789397f7a90dac8c9f9b4871414187da607744027a8a6ce661015d2fae  tests/unit/poc/test_session_deadlines.py
0e01d81d8810100127b624b3d9bf93aa110dbe7ed2522cb2a2cd78a2b10bae0d  docs/superpowers/specs/2026-09-21-ptt-operation-lifetime-design.md
c1bbeb1ac1c6da11cb843c43eca67811bea549ff2f14b1ae6b60baab49635d66  docs/superpowers/plans/2026-09-21-ptt-operation-lifetime.md
cac77dc0ed222170fbb0197b2d9656a0535ce1aafeb418eee8f54d81e3845dbb  .superpowers/sdd/ptt-operation-lifetime-final-v3-hashes.json
7ae2829b9139e0ed5210286d3cc95682f00df9fe4752a11e91def1c740253646  .superpowers/sdd/ptt-operation-lifetime-final-v3-diff.md
74b33424555c7ce71844491d240174e1ba1539fbe2876eebc2dac51e1502dd42  .superpowers/sdd/ptt-operation-lifetime-eager-rejection-v1-diff.md
```

This report is the only authored file. No source/test changes, Git commands,
installs, network/provider/hardware/credential/database actions, process discovery,
root-gate polling or broad suite reruns were performed during this rereview.
