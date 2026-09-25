# Task 1 — Closed operation observation report

Status: **DONE**

## Scope and result

- Modified only the assigned implementation and test source files:
  `apps/core/src/tuntun_core/services/privacy/operation_lifetime.py` and
  `tests/unit/privacy/test_closed_operation_observation.py`.
- Added the five specified signatures: `observe_closed`, drain
  `require_current`, drain `require_not_joining`, drain `wait`, and proof
  `require_current`.
- Handles use the existing private constructor key, exact tracker and authority
  identity, a copied frozen exact native observation, slots, sticky-health and
  affinity checks, and constant-sized state.
- The global drain shares the existing `_waiters` capacity and a private bounded
  wait helper with `TurnDrain`; pre-wait validation, base-Future self-join checks,
  absolute deadline, exceptional recheck, and waiter cleanup remain explicit.
- No admission, cancellation, permit, authority-store/native API, DTO, task-owner,
  polling, serialization, dependency, network, listener, credential, database,
  Git index, or commit operation was added or performed.
- The exact required covering command generated
  `.superpowers/sdd/closed-operation-observation-task-1-covering.xml`.

## TDD chronology

1. Baseline implementation hash before source editing:
   `8957aaafabd04269c0ec6422edb2b202c3dfb99071db4fc41763b68a7762df2d`.
2. First test contained no import of absent names and invoked the real native
   store/tracker. First exact invocation:
   `.venv/bin/pytest -q tests/unit/privacy/test_closed_operation_observation.py`
   exited 1 with `AttributeError: 'PrivacyOperationTracker' object has no
   attribute 'observe_closed'` at `tracker.observe_closed(observed)`;
   **1 failed, 1 inherited LangChain warning in 0.35s**.
3. Minimal implementation first GREEN: the same command exited 0;
   **1 passed, 1 inherited warning in 0.20s**.
4. Expanded causal tests first ran **21 passed, 2 failed**. One failure was a
   test expectation correction for unbound mode (`RuntimeError`); the other was
   a genuine same-epoch authority replacement issuer-identity gap. Retaining and
   rechecking the exact authority object closed that gap. The focused suite then
   passed **23 tests, 1 inherited warning**.
5. Root self-review identified duplicated waiter machinery. A GREEN refactor
   extracted `_wait_for_tracker_event` without changing the five signatures or
   per-turn/global semantics. All named gates below were rerun after the final
   formatter-only edit.

## Final verification (fresh after final source edit)

- Exact covering pytest command from the brief: exit 0;
  **195 passed, 1 inherited `LangChainPendingDeprecationWarning` in 2.91s**.
- `.venv/bin/ruff check ...operation_lifetime.py ...test_closed_operation_observation.py`:
  exit 0, `All checks passed!`.
- `.venv/bin/ruff format --check ...operation_lifetime.py ...test_closed_operation_observation.py`:
  exit 0, `2 files already formatted`.
- `.venv/bin/mypy --strict --follow-imports=silent ...operation_lifetime.py`:
  exit 0, `Success: no issues found in 1 source file`; informational existing
  pyproject unused-section note only.
- `git diff --check`: exit 0, no output.
- Frozen-baseline audit excluding the assigned implementation source:
  **425 checked, 0 mismatches**.
- Independent Task 2 refresh against the final source hash reported its required
  three-file SQL-drain gate **3 passed** and Ruff check/format clean.

## Frozen hashes

- Captured source-before:
  `8957aaafabd04269c0ec6422edb2b202c3dfb99071db4fc41763b68a7762df2d`
- Final implementation:
  `d3c51a0cccee85416a479aab6256eb7bfbaf7f021aec91a85abb1ac3a221de9d`
- Final unit test:
  `54a840742d85f1cfea84a8e47076bd922c08edc8f892e53f14c07e5532716d91`
- Final covering XML:
  `53113b24286e99ceab470134f573dc4a376487a83747003a51f6c9c7c2f7cefc`
- Immutable baseline manifest:
  `2e514aa8b87886e20034351bdd4ec15000882f820e0a58235dac08b2c004b309`

## Handle status and self-review

- Every asyncio task/future started by the new tests was completed, cancelled and
  joined, or explicitly resolved before test return; waiter maps were asserted
  empty in the causal timeout/cancellation/capacity cases.
- Every command invocation was terminal; no shell session ID or background
  process remains. No subagent was dispatched by Task 1.
- Self-review found no remaining contract gap: open/stale/foreign/malformed and
  unbound observations; body/suspended/retained/ticket/late-child obligations;
  mixed capacity, timeout and cancellation; retirement; sticky fault; ordinary
  close and threaded reopen/reclose; wrong epoch/raw word; same-epoch replacement;
  exhausted authority; foreign loop/thread; and bounded repeated scopes all have
  causal coverage.

## Independent review v1 fix chronology

- Review v1 identified that the original late-child assertions were scheduling-
  vacuous: parent completion, ticket processing, child attachment, and child
  completion occurred without yielding to an actual global drain observation.
- The test-only fix makes an expired-deadline `drain.wait` probe after parent
  completion while its ticket remains pending and again after ticket processing
  attaches the live child. Each call must raise `TimeoutError`; an empty registry
  would instead synchronously return a proof. These real API probes provide
  deterministic scheduling boundaries without arbitrary sleeps.
- The original global waiter is asserted pending after both probes. Its cleanup
  is in `finally`: unresolved Futures are cancelled, the waiter is cancelled if
  necessary, and `asyncio.gather(..., return_exceptions=True)` joins it on every
  exit path.
- The strengthened test was first-GREEN, not represented as a behavioral RED:
  focused command **23 passed, 1 inherited warning in 0.52s**.
- Post-fix full named Task 1 covering command: **195 passed, 1 inherited warning
  in 2.91s**. Ruff check reported `All checks passed!`; Ruff format reported
  `2 files already formatted`.
- Production source was not edited by this fix and retained hash
  `d3c51a0cccee85416a479aab6256eb7bfbaf7f021aec91a85abb1ac3a221de9d`.
