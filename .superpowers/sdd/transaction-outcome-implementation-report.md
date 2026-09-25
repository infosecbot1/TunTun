# Original transaction outcome — implementation and runtime evidence

2026-09-23. Implemented by root with independently prepared test source.
SOURCE/OFFLINE scoped verification; independent implementation review pending.
This is a prerequisite for private Search Status transaction acknowledgement,
not the ownership bridge, producer integration, natural cancellation timing
repair, installed/home readiness, or full Phase 1 acceptance.

## Requirement and implementation

Contract: `transaction-outcome-contract.md` SHA256
`7dcb23158a9af1b8988b2c9a4e5d2a3770290b873860a8c7e15b38e06ca7ed36`.
Independent contract review `transaction-outcome-contract-review.md` c14f5a48
closed I1 after the explicit post-unlock recovery amendment. Root read the
complete initial report and appended amended-contract disposition.

The three production files implement the frozen/slotted content-free value and
separate read protocol, coherent sync state observations under a short lock,
unknown-before-driver-call with ambiguity preserved through later calls, and
retained original async ID/state after cancellation and SQL exit. Existing broad
protocols remain unchanged. Async exit completion waits for owner, writer lock
and result-source release; the bounded terminal-release flag makes completed
close a no-op. Failed post-unlock result release retains the actual original
task and retries that stage independently of `_owns_lock`. No new SQL, scheduler,
lease, callback API, dependency, listener, audit policy or provider operation.

The initial implementation deliberately kept the preexisting source-release
placement while adding the observation interface. That enabled the independently
prepared test to reach and reproduce the actual old lost-task cleanup behavior.
The subsequent fix moves only source-release/owner-clear ordering and retains
the existing after-unlock requirement. No test assertion was weakened.

## Runtime ownership and exact evidence

Root ran every command below while sole Python/SQL runtime owner; accounting
implementer explicitly stayed source-only. All root handles are terminal.
Runtime explicitly returned to accounting implementer after final gate81972;
root is now SOURCE-ONLY. No tests should be started without a new handback.

1. Before changes:
   `.venv/bin/python -m pytest tests/integration/storage/test_transactions.py tests/integration/storage/test_async_transactions.py -q`
   handle71211, b34b17 -> output8832c4 -> terminal06991b EXIT0:
   **173 passed, 1 warning, 28.09s**.
2. Test-first API absence:
   `.venv/bin/python -m pytest tests/integration/storage/test_transaction_outcomes.py -q --tb=short`
   handle83155, 0e7b87 -> terminal5799e8 EXIT1:
   **37 failed, 1 warning, 4.35s**. Missing property/value API, not collection or
   syntax failure. One fault-injected task re-raised its driver error in cleanup
   after the missing-accessor assertion; all processes still reached terminal.
   This establishes the prerequisite gap, not 37 independently reached behavior
   defects. Test source was prepared before any production implementation.
3. Same command after real outcome interface/state implementation but before
   moving old result-source-release cleanup:
   handle58998, 031dcb -> terminal28f23d EXIT1:
   **35 passed, 2 failed, 1 warning, 4.49s**. Both failures are the genuine
   post-unlock cleanup regression, commit/rollback variants: `_task_owner` is
   None while source release remains failed/pending. This is behavioral RED.
4. After narrow ownership-order fix:
   `.venv/bin/python -m pytest tests/integration/storage/test_transaction_outcomes.py tests/integration/storage/test_transactions.py tests/integration/storage/test_async_transactions.py -q --tb=short`
   handle3649, f67fc4 -> output33cf27 -> terminal9c7948 EXIT0:
   **210 passed, 1 warning, 29.93s**.
5. Initial Ruff found B009 for the prepared test's constant getattr. Root changed
   the helper to the genuine TransactionOutcomeSource protocol/direct property,
   removed Any return annotations, updated the module description, and applied
   only Ruff's format diff0457a3 through apply_patch. Production change after
   the 210 gate was set-literal formatting only in protocols.py; adapter logic
   did not change.
6. Final combined command (all joined with &&):
   `.venv/bin/ruff check apps/core/src/tuntun_core/services/transactions/protocols.py apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py tests/integration/storage/test_transaction_outcomes.py`
   `.venv/bin/ruff format --check` with those same four paths;
   `.venv/bin/mypy` with the same three production paths;
   `.venv/bin/python -m pytest tests/integration/storage/test_transaction_outcomes.py -q --tb=short`.
   handle81972, 25c678 -> terminale7fe69 EXIT0: Ruff all checks passed, four files
   already formatted, mypy success on three source files, **37 passed, 1 warning,
   4.07s**. Mypy reports existing unused config sections for LocalAuthentication,
   Quartz, Security. Every pytest command retains the existing LangChain pending
   deprecation warning; nothing was suppressed.

## Scope/provenance and exact frozen source

Before-images: `.superpowers/sdd/transaction-outcome-before/` contains exact
protocols.py, unit_of_work.py, async_unit_of_work.py; all three cmp checks passed
before edits. Their hashes are 4dd0c210, 3fce834e and a59eecb5 respectively.
Prepared test handed back at059fa4de; full preparation report46b4b7c8 root-read.
Exact dirty-before/final review package:
`transaction-outcome-review-package.md` SHA256
`14a792a5d880faebbe622bfa150693e4ffa691d4ceffb9a26e822d845f1f07f9`.
No Git writes; HEAD f779ee813929fdcf142d4adc681d2704c83f3a09 unchanged.
Scoped `git diff --check` is clean.

```text
58b4dec526db40eee402939b82fdaed20e0e84981872b9726fc7f70776872518  apps/core/src/tuntun_core/services/transactions/protocols.py
1280ff9480dd838fd84d77c179d1556254c12d7f2fdccfebe7d483d3219045cb  apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py
abd65d2e5e3f08169923e4fe3d96ff1193abf6a59490a037e6240d69795d0968  apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py
010aa71ef4f3655db875b5b76790200bbcc534d3e6f42f6a3d0709b0d6ba540a  tests/integration/storage/test_transaction_outcomes.py
```

## Self-review and limits

The new value is observation, never authority by itself. The future private
bridge must bind the actual claimed UoW identity, wait for known terminal outcome
plus complete exit, and acknowledge its candidate once. Unknown remains unknown
even if a later rollback succeeds or a row is absent. No old-process operation
can be reconstructed from this UUID. Source values contain no SQL/task/error.

Scoped tests exercise real scratch SQLCipher for successful effects, cancellations
and close/release failures, and real UnitOfWork with scripted driver faults for
ambiguous terminal failures. No live robot/provider/installed database used.
The full Search Status repository, private permits, all actual producers,
recovery, pending Gate B audit contract, owner API/UI and commissioning remain
required. No broader completion is inferred from these 210/37 tests.
