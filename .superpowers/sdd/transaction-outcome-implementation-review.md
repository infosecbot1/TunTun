# Original transaction outcome — independent implementation review

2026-09-23. Source-only independent review of the bounded prerequisite.

## Verdicts and findings

- Spec compliance: PASS for `transaction-outcome-contract.md`.
- Code quality: PASS within the exact scoped implementation.
- Critical findings: none.
- Important findings: none.
- Minor findings: none.

No source or test change is requested by this review. These verdicts do not
approve the future Search Status bridge, producer integration, or full Task 3.

## Scope and provenance

Reviewed the full contract, implementation report, and exact dirty-before review
package. The package was read once; the initially truncated output was completed
with a bounded range read of the missing portion. Subsequent source checks were
limited to locating evidence and checking the concrete cleanup/cancellation
integration risks below. No Git writes, imports, Python, SQL, Node, runtime tests,
network operations, or production/test edits were performed. This report is the
only file written.

Independently calculated SHA256 values match the supplied artifacts:

```text
7dcb23158a9af1b8988b2c9a4e5d2a3770290b873860a8c7e15b38e06ca7ed36  transaction-outcome-contract.md
14a792a5d880faebbe622bfa150693e4ffa691d4ceffb9a26e822d845f1f07f9  transaction-outcome-review-package.md
58b4dec526db40eee402939b82fdaed20e0e84981872b9726fc7f70776872518  services/transactions/protocols.py
1280ff9480dd838fd84d77c179d1556254c12d7f2fdccfebe7d483d3219045cb  adapters/sqlcipher/unit_of_work.py
abd65d2e5e3f08169923e4fe3d96ff1193abf6a59490a037e6240d69795d0968  adapters/sqlcipher/async_unit_of_work.py
010aa71ef4f3655db875b5b76790200bbcc534d3e6f42f6a3d0709b0d6ba540a  tests/integration/storage/test_transaction_outcomes.py
```

Production references below are under `apps/core/src/tuntun_core/`; test
references are under `tests/integration/storage/` in the supplied worktree.

## Source evidence

- Exact value and optional interface: `services/transactions/protocols.py:15`
  defines only the three requested fields in a frozen/slotted dataclass. Its
  validation at line 22 rejects UUID/string subclasses, nil UUIDs, non-bools,
  unknown states, and active-plus-complete. The separate runtime-checkable
  source protocol at line 40 leaves both broad structural protocols unchanged
  (lines 46 and 65). Nothing grants write authority from an outcome value.
- Original identity and coherent observations:
  `adapters/sqlcipher/unit_of_work.py:60` creates the lock and internal UUID once.
  The accessor at line 64 returns the immutable snapshot. Updates replace that
  snapshot under a short lock, without holding it across driver calls. No caller
  identity argument or extra connection is introduced.
- Unknown-state monotonicity: `unit_of_work.py:68` records unknown before a
  terminal driver call and captures whether its prior state was active. Commit
  and rollback at lines 154 and 163 establish known outcomes only on a normal
  return with that prior-active condition. A failed commit followed by another
  successful commit or rollback consequently remains unknown. Existing rollback
  `_finished` behavior remains intact. Close at line 74 preserves known or
  unknown terminal states and defensively turns an otherwise active close into
  unknown. Failed BEGIN remains not_started, not rollback evidence.
- Cancellation is separate from transaction effect:
  `adapters/sqlcipher/async_unit_of_work.py:126` reads the actual sync snapshot
  and masks exit completion while sync is retained. The unchanged terminal
  worker handling at line 157 drains the original operation before propagating
  cancellation; the recorded state therefore survives either successful commit
  plus cancellation or failed commit plus cancellation. The outcome accessor
  does not infer commit from `active == False` or call loop-affine ownership code.
- Complete exit and same-task recovery: `async_unit_of_work.py:268` refuses
  release while SQL is unclosed, caches the original value before clearing
  `_sync`, and keeps the cached exit false through owner/lock/source release.
  Source release at line 289 is outside the `_owns_lock` branch. The original
  `_task_owner` is cleared only after this stage returns, and the completion
  flag makes subsequent close a no-op. The unchanged `aclose` at line 428 and
  task guard at line 212 reject foreign-task retries before executing recovery,
  including when the writer lock has already been released. A callback exception
  cannot by itself publish complete exit. The production factory owner-release
  implementation at line 597 simply clears its owner; no new generic callback
  retry API or observer takeover authority was added.
- Compatibility and retained governing behavior: the scoped diff does not
  modify fixed-signal delivery or quarantine rules. The targeted reads of
  `_terminal_call`, `_finish_exit`, entry, commit, `aclose`, task checks, and the
  factory owner callback establish that the new observations fit their existing
  cancellation and cleanup paths. The modified source-release ordering still
  drops retained source references only after actual SQL close and writer unlock.

## Test review and limits

The new test source checks real migrated-database effects for successful commit,
explicit/implicit/exception rollback, async cancellation, and close/release
recovery. Scripted helpers are limited to ambiguous driver and failed-entry
paths. Relevant evidence includes:

- `test_transaction_outcomes.py:75`, `:97`, and `:121`: original identity,
  immutable earlier snapshots, actual row presence/absence, no-entry close,
  distinct IDs, and repeated close.
- Lines 141, 164, 183, and 222: unknown remains unknown after later successful
  terminal work; failed rollback and failed BEGIN cannot manufacture rollback
  proof; close failure requires a later successful close.
- Lines 241, 286, 293, and 310: exact content-free shape, runtime validation,
  immutability, optional protocol, and unchanged broad protocols.
- Lines 336, 369, 419, 465, and 517: worker/facade identity, retained post-exit
  values, successful commit cancellation, cancelled insert rollback, pre-close
  failure retaining ownership, and cancelled failed commit remaining unknown.
  Cancellation tests use explicit Events and inspect original effects/state.
- Line 581: commit/rollback crossed with owner/result-source release failures;
  SQL-complete versus facade-incomplete distinction; retained original task;
  foreign-task rejection; same-task retry; and idempotent completed close.

Root reports baseline 173 passing tests; prerequisite API absence 37 failures;
behavioral post-unlock cleanup RED with 35 passes and 2 failures; then 210 full
regression passes and a final 37 focused passes after formatting/helper changes.
Root also reports final Ruff check/format on four files and mypy on three source
files, with one existing unsuppressed LangChain warning. This reviewer did not
run or independently inspect raw runtime transcripts, so those execution counts
and TDD chronology remain attributed evidence. The reviewed source supports the
claimed behavioral coverage; source review alone does not establish runtime
success.

The future private bridge still must bind its exact original UoW/source and ID,
require a usable terminal outcome plus completed exit, and acknowledge at most
once. No inference about deployed/live readiness, broader Search Status work,
or reconstruction of old-process outcomes is made here.
