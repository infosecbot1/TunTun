# Task 5: connected factory and callers

Status: implementation and scoped verification complete; frozen for independent
task review and root-owned integrated acceptance. No whole-project acceptance,
original-914-case audit, or final-review claim is made here.

## Ownership and implementation

Changed production source:

- `apps/core/src/tuntun_core/adapters/openai/poc_voice.py`
- `apps/core/src/tuntun_core/adapters/reachy/production_ptt.py`
- `apps/core/src/tuntun_core/services/poc/live_voice_turn.py`
- `apps/core/src/tuntun_core/bootstrap/live_voice.py` (root-authorized expansion)

Changed tests:

- `tests/unit/poc/test_openai_poc_voice.py`
- `tests/integration/test_live_voice_sql_sessions.py` (root-authorized expansion)
- `tests/integration/test_installed_guest_ptt_offline.py`

The actual factory requires the tracker's exact active binding after validated
session admission and creates `PttExecutionPhase` before client allocation.
Transport wrapping failure faults `SOURCE_CLOSE_UNPROVEN`. Factory failure closes
the execution/body before cancelling the session. The real pipeline guard receives
the exact phase attachment capability. Explicit `operations=None` keeps legacy
behavior; `ReachyLiveVoiceTurn.execution` defaults to None for legacy factories.

Both actual callers begin execution immediately after accepting the exact return,
before clock checks, input/supervisor construction, and simulated bridge spawn.
Both pass execution to the real supervisor, close it in the same owner Task, and
then attempt the existing finalizer/bridge/safety cleanup even when phase close
raises. Only a returned COMPLETED outcome is normalized on a pre-disposal seal.
The production's separate cleanup Task remains outside execution retention.

The tracked OpenAI finalizer requires a closed phase; it no longer closes the
transport. It selects finish only for COMPLETED, proven close, no seal, no error,
and no cancellation. Session finalization retry never re-closes the transport.
The legacy no-phase finalizer still owns transport close.

Installed verification exposed the genuine `SqlGuestVoiceSessions` interface:
it wraps the manager and originally lacked `register_ptt_cleanup`. Root explicitly
expanded this task to its source and SQL tests. The new synchronous forwarding
requires an owned active durable context/turn and delegates exact opaque binding
validation to the real manager/coordinator. Foreign, unopened, terminal, and
duplicate registration cases are covered.

## RED evidence

Used the test-driven-development skill; tests preceded production changes.

1. `.venv/bin/python -m pytest -q tests/unit/poc/test_openai_poc_voice.py
   -k 'tracked_factory or composes_exact'`: 5 failed, 2 passed. Missing execution
   field, absent body ownership during client construction in both native and
   authority-None cases, and missing wrapping coverage fault were observed.
2. Strengthened factory failure tests to assert active body ownership during client
   construction, then ran `-k tracked_factory_failure`: all 3 failed because
   allocation could still self-join. This covered client, wrapper, and pipeline
   construction stages before the source edit.
3. Added actual production/simulated caller tests and ran `-k actual_callers`:
   all 10 failed before caller wiring, including missing begin and missing close.
   Synthetic bridge protocol omissions were then corrected in the fixture;
   no production workaround was introduced.
4. First six-path scoped run (before SQL wrapper expansion): 96 passed, 2 failed.
   Both original installed tests failed on actual SqlGuestVoiceSessions lacking
   registration, with `CLEANUP_REQUEST_FAILED` recorded.
5. Focused real SQL registration-scope test: 1 failed before wrapper change with
   missing `register_ptt_cleanup`.

The initial lost-owner test observed the fault too early relative to its callback;
it now waits on an Event set by the actual coverage-failure callback. No delayed
tick is treated as disposal proof. Synthetic waiter Tasks are explicitly joined.

## GREEN and coverage

Intermediate gates: factory 7 passed; actual callers 10 passed; expanded caller
edge subset 16 passed; SQL plus installed 26 passed; first combined scoped gate
125 passed. Added finalizer retry and exact installed supervisor capability checks,
then ran the final scoped gate:

```text
.venv/bin/python -m pytest -q
  tests/unit/poc/test_openai_poc_voice.py
  tests/unit/poc/test_reachy_a05_talk_runtime.py
  tests/unit/poc/test_live_voice_turn.py
  tests/integration/test_managed_reachy_ptt_cleanup.py
  tests/integration/test_installed_guest_ptt_offline.py
  tests/integration/test_live_voice_sql_sessions.py
  --tb=short
  --junitxml=/private/tmp/ptt-operation-lifetime-task-5-gate-20260921-b.xml

126 passed, 1 warning in 13.97s
```

The warning is the existing third-party LangChainPendingDeprecationWarning.
Earlier unique JUnit: `/private/tmp/ptt-operation-lifetime-task-5-gate-20260921-a.xml`.

New checks use the actual tracker, manager/coordinator, OpenAI factory, phase and
transport in both native and authority-None configurations. A gated actual client
close blocks real session release until its Event is released. Separate finalizer
Tasks prove session joins are permitted after phase closure. Lost returned owner,
factory construction/wrapping/composition failure, caller clock/constructor/spawn
failure, raised phase close followed by all remaining cleanup, completed/seal race,
noncompleted outcome preservation, and repeated cancellation during close in both
callers and factory failure are covered. The first close cancellation object is
preserved exactly and session finalization retries do not reclose transport.

The installed fixture now observes both actual guard capability identities and
closed execution reports before loop shutdown. Original guest COMPLETED, delayed
timeout receipt and physical-proof assertions were not weakened. Existing fixture
checks still require all owned Tasks, provider clients/transports, input/process,
SQL workers, and process lease cleanup before asyncio.run teardown.

## Static verification

- Ruff check passed for all 10 scoped Python source/test paths (the seven changed
  paths above plus unchanged runtime, live-pipeline and managed-cleanup suites).
- Ruff format check: all 10 already formatted.
- `.venv/bin/mypy --strict` on the four changed source files: success, no issues.
  Existing unused macOS override-section note remains visible.
- Full `git diff --check`: passed.

## Frozen SHA-256

```text
3d80abcabc614253f8529b87ef144aeca9f67d0748edec98e4061d841846fc22  apps/core/src/tuntun_core/adapters/openai/poc_voice.py
47ebf5dbbc3c6c55a94c827bc89423e4c03c25a38b1459049c55b845ecdb50f4  apps/core/src/tuntun_core/adapters/reachy/production_ptt.py
4e7a1bf2b45bbd02704f060350bf739ff59e7171254dedbb8b7647b2d6ef6e8e  apps/core/src/tuntun_core/services/poc/live_voice_turn.py
7c1bd1ca6f88a2bcc0c6da87151b2e2466d6b7f6694fead56d0ed7a0e3849426  apps/core/src/tuntun_core/bootstrap/live_voice.py
770d3ee4040590e4348f70ff76d0094fe485ed73b1c92de573183c7aba4c16e1  tests/unit/poc/test_openai_poc_voice.py
1080b96c7a97c0b20ae9b6ba39591368e9436aac31aa227ed5b50cd9ccc4edb9  tests/integration/test_live_voice_sql_sessions.py
2fc5fde109805e7c34105555ee7de747b8c63f4aa11dd79f31732d15f248b453  tests/integration/test_installed_guest_ptt_offline.py
```

No Git writes, installs, dependencies, network, live provider/device/robot,
credentials/Keychain, real installed DB, or recording actions were performed.
Only existing private offline fixtures were used. Root retains ownership of the
full receipt/operation gate, original 914 test IDs, baseline-path audit, ledgers,
independent reviews, and final acceptance. Full Phase 1, search/global/privacy/home
work remains outside this scoped increment.

## Review v1 fixes and v2 freeze

Read the complete Task 5 review v1 and revised brief before this change. Both
Important findings are addressed; independent re-review remains root-owned.
Only `poc_voice.py`, `production_ptt.py`, and `test_openai_poc_voice.py` changed
after the v1 freeze. The other four source/test hashes remain unchanged.

The shared private `_close_live_voice_execution` in `production_ptt.py` is directly
awaited in each caller's existing owner Task and folds its outcome and failure.
It does not create a Task, change authority, or attach the session finalizer.
None-phase behavior, COMPLETED-only seal normalization, and exact first exception
identity remain covered by the actual caller tests. This implements the revised
plan rather than waiving the plan-mandated duplication finding.

All cleanup annotations in the two caller/factory modules now use the shared
private `_add_cleanup_note`: it invokes the base exception method and suppresses
annotation failures. Neither an overridden `add_note` nor an annotation-storage
failure may replace the primary failure or stop subsequent cleanup. This covers
the execution fold, tracked and legacy factory failure before `_cancel_open`,
OpenAI session-finalizer aggregation, and later finalizer/bridge/safety aggregation.
Only fixed content-free note strings are added.

Review-fix RED/GREEN evidence:

- Added actual caller regressions for both production and simulated entry points,
  each with a real close report error or an exception raised after actual phase
  close. The original operation and close errors override `add_note` to raise;
  subsequent bridge/safety cleanup also fails. Added real factory regressions for
  report, raised phase-close, and explicit legacy transport-close failures.
  `-k note_hook_failure`: **7 failed before source fixes**, at the dangerous note
  dispatch sites; **7 passed after fixes**. The RED production fixture initially
  showed async-generator finalization during pytest teardown, confirming the
  skipped explicit safety release; it was replaced with an explicit synthetic
  context-manager object so failure cleanup does not depend on loop teardown.
- Root identified exception truthiness in cancellation selection during the
  follow-up inspection. Added actual loop-task-factory rejection using falsey and
  raising-`__bool__` CancelledError subclasses in both callers. Before repair,
  `-k never_truth_tests_close_cancellation`: **4 failed**, with two bool calls per
  falsey case (shared helper and actual OpenAI finalizer) and cleanup skipped by
  raising hooks. Both sites now select cancellation with an explicit None check.
  The tests assert no bool hook calls, exact original cancellation identity,
  unstarted wrapper closure, one actual client close and full remaining cleanup.
- Combined focused `-k 'never_truth_tests_close_cancellation or note_hook_failure'`:
  **11 passed, 56 deselected**.

Fresh complete six-suite command is exactly the earlier scoped command, with
the unique JUnit path replaced by:

```text
/private/tmp/ptt-operation-lifetime-task-5-review-fix-gate-20260921-b.xml
137 passed, 1 warning in 20.48s
```

The pre-truthiness-fix intermediate gate also passed its then-current 133 cases;
its separate record is
`/private/tmp/ptt-operation-lifetime-task-5-review-fix-gate-20260921-a.xml`.

Final checks: Ruff check passes on all 10 scoped Python paths; Ruff format reports
all 10 already formatted; strict mypy passes all four changed source files;
full `git diff --check` passes. The existing LangChainPendingDeprecationWarning and
unused macOS mypy override-section note remain disclosed, not suppressed or
described as warning-free. A first mypy pass caught a nullable local inference in
the new fold; its explicit BaseException-or-None annotation was added before the
passing final checks.

Latest frozen SHA-256 (supersedes the historical v1 table above):

```text
6496e500cbb24bcc7ca8ccb9416e1bb0eaf2f14a0005d7aa456bc1a88cf6b92e  apps/core/src/tuntun_core/adapters/openai/poc_voice.py
0914f8b58a49f1cbca8cea2afe0e0ebb53ff00a34671ca7058f70b78847c7c28  apps/core/src/tuntun_core/adapters/reachy/production_ptt.py
4e7a1bf2b45bbd02704f060350bf739ff59e7171254dedbb8b7647b2d6ef6e8e  apps/core/src/tuntun_core/services/poc/live_voice_turn.py
7c1bd1ca6f88a2bcc0c6da87151b2e2466d6b7f6694fead56d0ed7a0e3849426  apps/core/src/tuntun_core/bootstrap/live_voice.py
598a35f17442414a66d63ffc23eb7c2d9cc06f6bba1f26b6884f920be194a48d  tests/unit/poc/test_openai_poc_voice.py
1080b96c7a97c0b20ae9b6ba39591368e9436aac31aa227ed5b50cd9ccc4edb9  tests/integration/test_live_voice_sql_sessions.py
2fc5fde109805e7c34105555ee7de747b8c63f4aa11dd79f31732d15f248b453  tests/integration/test_installed_guest_ptt_offline.py
```

No phase, supervisor or shared operation-helper file was edited for these fixes.
The full integrated gate, cross-task causal proofs and independent final review
remain outside this scoped verification.
