# Child-memory production wiring oracle report

Status: **DONE_WITH_CONCERNS**

## Scope and root cause

- Ownership was limited to `tests/integration/identity/test_production_container_wiring.py`
  and this report. No production file was edited and no Git write was performed.
- The production registry already registers a single `MemoryLocalActionProvider` for exactly
  `memory.approve`, `memory.edit_approve`, and `memory.reject` in addition to the existing
  backup, lifecycle, and timer providers.
- The failure was an outdated test oracle: `PRODUCTION_ACTION_PROVIDER_NAMES` omitted those
  three implemented actions. The production registry differed from the expected exact set only
  by those names.
- Source inspection confirmed `MemoryLocalActionProvider` stores the composed
  `LocalMemoryProposalService` in `_decisions` and the composed
  `ProductionActionReceiptFactory` in `_receipts`. The registry creates a registration for each
  declared action that retains the same provider object.

## Test changes

- Added the three memory action names to `PRODUCTION_ACTION_PROVIDER_NAMES`; both existing
  exact-set assertions remain exact equality assertions.
- Added `MEMORY_ACTION_NAMES` for the three required actions.
- In the primary production wiring test, asserted for every required memory action that:
  - the resolved provider has exact type `MemoryLocalActionProvider`;
  - `provider._decisions is production.action_memory.memory_proposals`;
  - `provider._receipts is production.action_memory.action_receipts`.

## RED/GREEN and verification evidence

1. Initial attempted RED command:

   ```text
   uv run --offline --no-sync pytest tests/integration/identity/test_production_container_wiring.py::test_production_container_exposes_action_memory_runtime_and_facades -q
   ```

   Result: command could not initialize the user-level uv cache because the managed sandbox
   denied access to `/Users/smishra9/.cache/uv/sdists-v9/.git`. No dependency install or network
   access was attempted.

2. Focused RED, using the already-provisioned repository virtual environment:

   ```text
   .venv/bin/python -m pytest tests/integration/identity/test_production_container_wiring.py::test_production_container_exposes_action_memory_runtime_and_facades -q
   ```

   Result: **1 failed, 1 warning in 0.72s**. The exact-set assertion reported only
   `memory.approve`, `memory.edit_approve`, and `memory.reject` as extra items in the actual set.

3. Focused GREEN after the minimal oracle correction:

   ```text
   .venv/bin/python -m pytest tests/integration/identity/test_production_container_wiring.py::test_production_container_exposes_action_memory_runtime_and_facades -q
   ```

   Result: **1 passed, 1 warning in 0.69s**.

4. Required complete test-file run:

   ```text
   .venv/bin/python -m pytest tests/integration/identity/test_production_container_wiring.py -q
   ```

   Result: **35 passed, 1 warning in 12.12s**.

5. Ruff lint and formatting verification:

   ```text
   .venv/bin/ruff check tests/integration/identity/test_production_container_wiring.py && .venv/bin/ruff format --check tests/integration/identity/test_production_container_wiring.py
   ```

   Result: **All checks passed; 1 file already formatted**.

6. Whitespace/diff validation:

   ```text
   git diff --check -- tests/integration/identity/test_production_container_wiring.py
   ```

   Result: exit 0 with no output.

## Concerns and freeze

- The one pytest warning is pre-existing and originates in the installed `langgraph` dependency:
  `LangChainPendingDeprecationWarning` about the future default of `allowed_objects`. It is
  unrelated to this correction.
- The brief uses the phrase “receipt repository,” while the actual production provider dependency
  is a `ProductionActionReceiptFactory`; the assertion deliberately follows the implementation's
  real `_receipts` attribute and verifies identity with `action_memory.action_receipts`.
- The worktree was already broadly dirty, including this test file. Those pre-existing changes
  were preserved. This task added only the scoped oracle/import/assertion delta described above.
- Source and test are frozen after the complete test and Ruff runs. No commit was created.
