# Family consent verifier runtime repair report

## Scope and outcome

Task 2 repaired the production family-consent verifier's event-loop lifetime without changing
the receipt authority rules, the global release-runtime behavior, the SQLCipher factory loop
guard, or any public CLI/API surface. `_PersistedFamilyConsentReceiptVerifier` now owns the
dedicated release runtime supplied by composition, derives its consent service from that
runtime, retains one lazy `asyncio.Runner` for all reads, and closes the runtime on that same
Runner. Composition registers both the verifier and runtime and rejects close from a running
event loop before mutating either ownership list.

This report is limited to the repair. It does not claim overall goal completion or physical,
release, or deployment readiness.

## Root cause

The real `ConsentService` retained one `AsyncUnitOfWorkFactory`, but the verifier created and
closed a new Runner on every `verify()` call. The factory permanently binds to the first
running event loop, so a later verification reached the same factory from a different loop and
failed closed. The unregistered verifier also had no way to shut the factory executor down on
its owning loop.

## TDD evidence

RED command:

```text
.venv/bin/python -m pytest tests/integration/storage/test_family_consent_release_runtime.py -q --tb=short
```

Before the production change, the real SQLCipher/production-composition test failed on the
later call with `PermissionError: family consent receipt rejected` at
`scripts/release_ceremony_composition.py:204`: `1 failed, 1 warning in 1.15s`.

GREEN focused results:

- Real SQLCipher runtime suite: `13 passed, 1 warning in 5.40s`.
- Family-action composition acceptance suite: `12 passed, 1 warning in 1.16s`.
- The real reuse test performs the exact two-pass child sequence `A, B, A, B` through one
  production-created verifier.
- Fresh persisted authority is re-read after an initial success for replacement, revocation,
  guardian generation change, guardian reassignment, wrong receipt ID, expiry, wrong policy,
  and HMAC corruption. A denial followed by a valid receipt also succeeds on the retained
  Runner, demonstrating that denial neither caches nor terminates authority reads.
- Lifecycle coverage includes successful, denied, and unused construction; verification after
  close; idempotent composition close; factory closed/no active transaction; Runner loop
  closure; running-loop verify/close rejection without an unawaited-coroutine warning; and
  preservation of the original runtime shutdown error when Runner cleanup also fails.

## Final verification

Required Task 2 command:

```text
.venv/bin/python -m pytest tests/integration/storage/test_family_consent_release_runtime.py tests/acceptance/test_release_ceremony_family_actions.py tests/acceptance/test_family_trial.py tests/acceptance/test_release_evidence_gate.py tests/acceptance/test_release_action_approval.py tests/acceptance/test_latency_deviation_approval.py -q --tb=short
```

Result: `89 passed, 1 warning in 22.76s`.

Nearby release-composition coverage:

```text
.venv/bin/python -m pytest tests/acceptance/test_report_gate.py -q --tb=short
```

Result: `39 passed, 1 warning in 1.18s`.

The sole pytest warning in those runs is the pre-existing LangChain pending-deprecation warning
from `langgraph.checkpoint.base`.

Static and source checks:

- Ruff check: passed for all three Python files.
- Ruff format check: `3 files already formatted`.
- `py_compile`: passed for all three Python files.
- `git diff --check`: passed.
- Strict script mypy with the brief's explicit `MYPYPATH`: five residual diagnostics, reduced
  from the recorded baseline of eight. All family-consent diagnostics are gone; the five
  remaining diagnostics are unchanged unrelated latency, family-review, and P1R0 typing:
  `release_ceremony_composition.py:693`, `:696`, `:1327`, `:1329`, and `:1330`.

## Files changed

- `scripts/release_ceremony_composition.py`
- `tests/acceptance/test_release_ceremony_family_actions.py`
- `tests/integration/storage/test_family_consent_release_runtime.py` (new)
- `.superpowers/sdd/family-consent-runtime-report.md` (new)

No Task 1 implementation/test files or historical migrations were edited. No dependency was
installed, no network or real database/secret/hardware was used, and no staging or commit was
performed.

## Review follow-up: deterministic verification time

The approved review's minor temporal-determinism finding is closed in the integration test
only. An autouse fixture now substitutes `_SystemUtcClock()` at the production composition
construction seam with a fixed aware time equal to the unchanged writer clock plus one minute.
The production composition, real `ConsentService`, real SQLCipher unit-of-work factory, loop
ownership, and all receipt reads remain intact. The expiry case explicitly proves
`created_at < created_at + 1 second < verification_time`; therefore the persisted re-signed
receipt is valid for the stage-start read and expired for the verification-time read without
depending on the host calendar. A separately owned real `ConsentService`/SQLCipher reader
explicitly reloads the receipt successfully at stage start and receives
`current_consent_required` at verification time before the production verifier independently
performs its own two real reads.

Review follow-up verification:

```text
.venv/bin/python -m pytest tests/integration/storage/test_family_consent_release_runtime.py -q --tb=short
```

Result: `13 passed, 1 warning in 6.19s`.

```text
.venv/bin/python -m pytest tests/integration/storage/test_family_consent_release_runtime.py tests/acceptance/test_release_ceremony_family_actions.py tests/acceptance/test_family_trial.py -q --tb=short
```

Result: `59 passed, 1 warning in 12.06s`.

Ruff check passed, Ruff format reported `1 file already formatted`, `py_compile` passed, and
`git diff --check` passed for the allowed follow-up files. The warning remains the tracked
LangChain pending-deprecation warning; no warning suppression or mypy-baseline change was made.
