# Enrolled-face reader contract test report

Status: DONE

## Scope and files

Added only:

- `tests/unit/identity/test_enrolled_face_template_reader.py`
- `.superpowers/sdd/enrolled-face-reader-contract-test-report.md`

No production, integration, crypto, migration, dependency, or environment files were
changed by this subtask.

## Contract coverage

The new unit contract suite invokes the real `EnrolledFaceTemplateReader` and uses
narrow doubles only at its UoW, repository, clock, and consent-port boundaries.
Successful authorization inputs are complete production
`EnrolledFaceTemplateProjection`, `FaceTemplateCiphertext`, `Profile`, and
`ConsentReceipt` values rather than partial mappings or test-only substitutes.

Covered behaviors:

- `snapshot` does not sample trusted time until the asynchronous UoW lock has been
  acquired. The test holds an `asyncio.Lock`, observes entry with an
  `asyncio.Event`, changes the clock while entry is blocked, and uses no timing
  sleeps.
- `revalidate` samples a fresh time after its own UoW lock acquisition, rejects the
  exact half-open snapshot deadline, and performs no repository read after that
  denial.
- Snapshot and successful revalidation use distinct, nonnested UoWs. Successful
  revalidation keeps the original observation and expiry times rather than renewing
  authority.
- At repository read, profile reload, and the exact
  `require_current_in_uow` consent-port boundary, unrelated `TypeError`,
  `ValueError`, `RuntimeError`, and `MemoryError` instances propagate unchanged.
- At the same three boundaries, `asyncio.CancelledError`, `GeneratorExit`,
  `KeyboardInterrupt`, and `SystemExit` instances propagate unchanged.
- Expected `ConsentDenied` is translated to the controlled
  `EnrolledFaceTemplatesDenied("enrolled_face_templates_consent_invalid")`, with
  the original denial retained as its cause.

## TDD observation

The focused contract tests were written before this subtask made any implementation
change. The evolving implementation already satisfied them on the first execution,
so the initial observation was GREEN rather than a missing-behavior RED. No
production change was made or requested, and no assertion was weakened.

## Verification

All commands used the existing `.venv` from the worktree.

1. `.venv/bin/pytest -q tests/unit/identity/test_enrolled_face_template_reader.py`
   - Initial result: `28 passed, 1 warning in 0.30s`.
   - Final fresh result: `28 passed, 1 warning in 0.24s`.
   - The warning is the existing `LangChainPendingDeprecationWarning` from
     `langgraph/checkpoint/base/__init__.py`.
2. `.venv/bin/ruff check tests/unit/identity/test_enrolled_face_template_reader.py`
   - Result: `All checks passed!`
3. `.venv/bin/ruff format --check tests/unit/identity/test_enrolled_face_template_reader.py`
   - Result: `1 file already formatted`.
4. `.venv/bin/python -m py_compile tests/unit/identity/test_enrolled_face_template_reader.py`
   - Result: exit 0 with no output.
5. `git diff --check -- tests/unit/identity/test_enrolled_face_template_reader.py .superpowers/sdd/enrolled-face-reader-contract-test-report.md`
   - Result: exit 0 with no output.
6. `rg -n "asyncio\\.sleep|time\\.sleep" tests/unit/identity/test_enrolled_face_template_reader.py`
   - Result: no matches, confirming the lock-order tests contain no sleeps.

## Remaining issues and boundaries

No failing reader requirement was observed in this focused suite.

These are protocol tests, not proof of encrypted SQLCipher storage, migration-head
behavior, row projection bounds, consent HMAC authentication, guardian authority,
or codec plaintext lifetime. The implementation owner's real head-migrated
SQLCipher integration and crypto suites remain authoritative for those properties.
The consent double is intentionally limited to injecting or returning a complete
value at the reader's actual `require_current_in_uow` call boundary; it does not
claim to reproduce `ConsentService` authentication internals.

## Test-harness cleanup follow-up

After combined-review feedback, both lock/event tests now unconditionally await the
spawned task in `finally` using `asyncio.gather(..., return_exceptions=True)`, after
cancelling it when unfinished. An early assertion therefore cannot leave a task or
UoW lease running into a later test.

Fresh follow-up verification:

- `.venv/bin/pytest -q tests/unit/identity/test_enrolled_face_template_reader.py`
  - Result: `28 passed, 1 warning in 0.27s` (the same existing LangChain warning).
- `.venv/bin/ruff check tests/unit/identity/test_enrolled_face_template_reader.py`
  - Result: `All checks passed!`
- `.venv/bin/ruff format --check tests/unit/identity/test_enrolled_face_template_reader.py`
  - Result: `1 file already formatted`.
- `.venv/bin/python -m py_compile tests/unit/identity/test_enrolled_face_template_reader.py`
  - Result: exit 0 with no output.
