# Search Status Task 2 lifecycle implementation report

Date: 2026-09-22

Status: the bounded immutable lifecycle primitive and evidence reducer are implemented
and verified. The sole Python/SQL runtime lane is returned to root with no live process.
No SQL was needed for this pure primitive.

## Governing inputs and before state

- The full-release `.superpowers/sdd/search-status-task2-lifecycle-brief.md` was read
  first and matched SHA256
  `a767332378df8c0d951fc6726dfa4d9f0d782ea9202a7c97d2f26b60ad2461d9`.
- `.superpowers/sdd/search-status-task2-publication-blueprint.md` was read in full and
  matched SHA256
  `646c5f80d7f2116ff35e4a0afbe6b14d8ebf3d3075d135760d45a0507c8b6aac`.
- Both implementation targets were absent, including symlinks, before source
  preparation; their original before state is `/dev/null` and has no content hash.
- The accepted source-preparation starting hashes were
  `977581a0df779ab3064435ceccf7fb09ac8d5f59938bcfe607480a9431fc9df4`
  for the callable scaffold and
  `47b819f55ad960f1d2747c1bc2bdf4a6df128b3146e7911e5e8c5ea295e578e4`
  for the test contract.

## Behavioral RED evidence

Command:

```text
.venv/bin/python -m pytest tests/unit/search/test_status_lifecycle.py -q -m "not live_cloud and not reachy_hardware"
```

Completed terminal chunk `687056`, exit code 1:

```text
92 failed, 21 passed, 1 warning in 1.98s
```

Collection and imports succeeded. The required `unavailable`, `partial`, `validated`,
`rejected`, and publication-revision assertions failed against the deliberate scaffold.
The remaining failures were likewise behavioral validation/fencing failures; the invalid
route primitive reached the scaffold's placeholder attribute access, not a collection,
fixture, or setup failure.

The warning was the existing virtual-environment
`LangChainPendingDeprecationWarning` from
`.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17` concerning
the future default of `allowed_objects`. It was not suppressed. There were no skips or
deselections reported.

## Implemented behavior

- Exact, non-coercing UUID, integer, phase, key, receipt, validation-flag, datetime, and
  cross-field validation with the prescribed `TypeError`/`ValueError` split.
- Frozen slotted key and observation values with only the prescribed public fields.
- Receipt-first citation reduction and aware UTC/canonical UUID-byte display ordering.
- One synchronous lock, immutable snapshots, keyless `starting`, exact committed-key
  attachment, and a distinct incremented process revision for every accepted call.
- Opaque identity publication handles with issuer, epoch, self-identity, active-handle,
  expected-observation, and exact-key fences.
- Stable content-free `PermissionError("search_status_publication_rejected")` rejection
  without changing the observation, revision, or active writer.
- Keyed and keyless terminal/reset paths, including rejection of reset, foreign,
  superseded, post-reset, and operation-A callbacks over operation B.

No durable counter, admission sequence, receipt, cost, authorization, lease, mutable
handoff record, callback, provider call, async task, SQL, or workflow mapping was added.

## GREEN and final verification evidence

The first focused GREEN completed in chunk `d31ad6`, exit code 0:

```text
113 passed, 1 warning in 0.51s
```

Ruff then identified only mechanical import/format differences. Strict mypy already
passed in chunk `ff3040`. The requested formatting changes were applied with
`apply_patch`; tests were not weakened.

The complete final gate used the exact commands below.

Focused pytest:

```text
.venv/bin/python -m pytest tests/unit/search/test_status_lifecycle.py -q -m "not live_cloud and not reachy_hardware"
```

Chunk `64b85c`, exit code 0:

```text
113 passed, 1 warning in 0.55s
```

The same unsuppressed LangGraph pending-deprecation warning was reported. There were no
skips or deselections.

Ruff check:

```text
.venv/bin/python -m ruff check apps/core/src/tuntun_core/services/search/status_lifecycle.py tests/unit/search/test_status_lifecycle.py
```

Chunk `c2e59e`, exit code 0: `All checks passed!`

Ruff format check:

```text
.venv/bin/python -m ruff format --check apps/core/src/tuntun_core/services/search/status_lifecycle.py tests/unit/search/test_status_lifecycle.py
```

Chunk `d68208`, exit code 0: `2 files already formatted`.

Strict mypy:

```text
.venv/bin/python -m mypy --strict apps/core/src/tuntun_core/services/search/status_lifecycle.py
```

Chunk `34d581`, exit code 0: `Success: no issues found in 1 source file`.
Mypy also emitted the existing informational note that the `LocalAuthentication`,
`Quartz`, and `Security` module configuration sections were unused.

All commands completed directly; no long-running terminal session ID remained open.

## Final source-only review evidence

- Production imports are standard-library only.
- The only public value fields are the three prescribed key fields and four prescribed
  observation fields; the opaque handle retains only its five prescribed private
  identity fields.
- Forbidden SQL/provider/task/callback/lease/authority/content-bearing imports and
  fields were absent under static `rg` review.
- No source or test line exceeds 100 characters.
- The complete review artifact contains both new-file patches from `/dev/null`, with
  287 production lines and 1008 test lines, and was created through `apply_patch`.

Final SHA256 values:

- `apps/core/src/tuntun_core/services/search/status_lifecycle.py`:
  `c7b7340c6650d3c7c350817dfe80cf7ed71e83a64a06405d415174995d2e0cf3`
- `tests/unit/search/test_status_lifecycle.py`:
  `91ff4fbc4f9a0663a0cf7b35d85b911a04b109fc4873717f5b6224086f4a901f`
- `.superpowers/sdd/search-status-task2-lifecycle-review.diff`:
  `723617057600e341defcb1bf429c1f5cb3bf9db2cc7f9d997108052df4657274`

## Complete changed paths

- `apps/core/src/tuntun_core/services/search/status_lifecycle.py`
- `tests/unit/search/test_status_lifecycle.py`
- `.superpowers/sdd/search-status-task2-lifecycle-report.md`
- `.superpowers/sdd/search-status-task2-lifecycle-review.diff`

## Self-review and remaining concern

The implementation is bounded to the blueprint's pure process-local primitive. Every
mutation path validates the expected immutable observation and active opaque writer
while holding the same lock; all state assignment occurs only after checks succeed.
Equal-value publications construct a distinct snapshot and advance only the process
publication revision. Receipt facts take precedence without deriving money or trusting
unverified receipt identity.

This does not complete source-connected Search Status. Producer/reader installation,
durable start/close reconciliation, authenticated household audit history, retention,
deletion, and final workflow-disposition mapping remain later tasks. No unresolved
Task 2 primitive concern was found in the bounded test and static gates.

## R1 correction — non-null publication phase

Root's direct reproduction identified that the observation constructor's valid idle
shape `(key=None, phase=None)` was also reachable through `publish_phase`, whose producer
contract requires a non-null closed phase. Two regression tests were added first, from
both keyless `starting` and attached-key states. Each requires `TypeError`, exact snapshot
identity/revision preservation, and proof that the same legitimate writer can still
publish afterward.

Focused behavioral RED command:

```text
.venv/bin/python -m pytest tests/unit/search/test_status_lifecycle.py -q -k "publish_rejects_null_phase" -m "not live_cloud and not reachy_hardware"
```

Chunk `f17739`, exit code 1:

```text
2 failed, 113 deselected, 1 warning in 0.54s
```

The keyless case failed because null phase was accepted; the attached case failed because
the observation constructor produced `ValueError("keyed_phase_required")` instead of the
producer method's required `TypeError`. Collection, imports, and setup succeeded.

The minimal correction checks for null phase inside `publish_phase`, while holding the
lifecycle lock and before constructing or assigning an observation. The public
`SearchOperationObservation(process_epoch, revision, None, None)` idle/reset shape remains
valid and unchanged.

Focused GREEN used the same command. Chunk `79ce73`, exit code 0:

```text
2 passed, 113 deselected, 1 warning in 0.29s
```

The complete prescribed final gate then produced:

- pytest chunk `37be20`, exit 0: `115 passed, 1 warning in 0.91s`;
- Ruff check chunk `637971`, exit 0: `All checks passed!`;
- Ruff format chunk `f2cf4b`, exit 0: `2 files already formatted`;
- strict mypy chunk `855923`, exit 0: `Success: no issues found in 1 source file`.

The pytest warning remained the same unsuppressed LangGraph pending-deprecation warning;
the complete final run reported no skips or deselections. Mypy repeated the informational
unused-section note for `LocalAuthentication`, `Quartz`, and `Security`. No long-running
terminal session remains, no SQL was required, and the sole Python/SQL lane is returned.
