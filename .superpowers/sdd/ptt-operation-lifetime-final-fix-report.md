# PTT operation lifetime — final review fix wave

Status: both Important findings addressed; five source/test paths frozen for root
review. The latest combined scoped gate passes. One earlier installed safety-release
failure remains causally unexplained and is explicitly **not** resolved by that
passing rerun. Root owns that investigation, the complete original-914-ID gate,
405-path preservation audit, refreshed packet/manifest, and independent rereview.
This report does not claim connected acceptance or whole-project completion.

## Scope and method

Read the complete final review v1, connected design, Task 2/5 briefs and their
latest reports. Used systematic debugging, TDD, and verification-before-completion.
Root authorized the optional shared `operation_tasks.py` extension after being
notified; root also authorized parallel work on the disjoint transport/test pair.
The wave coordinator implemented deadline/helper changes and inspected the
transport changes before independently running the combined gate.

Only these existing source/test paths were edited:

- `apps/core/src/tuntun_core/services/poc/deadlines.py`
- `apps/core/src/tuntun_core/services/poc/operation_tasks.py`
- `apps/core/src/tuntun_core/adapters/openai/poc_voice.py`
- `tests/unit/poc/test_session_deadlines.py`
- `tests/unit/poc/test_openai_poc_voice.py`

The tests add 36 cases; no prior test assertion or test ID was intentionally
changed. The full original-914-case comparison remains root-owned.

## Important 1: nested cleanup disposition

The shared gated primitive accepts an optional synchronous `on_unstarted` hook.
The existing reserved disposal ticket covers that hook as well as the immediate
wrapper. Creation failure performs disposition synchronously; prestart cancellation
performs it before discharging the ticket. A once-only latch prevents the gated
finally and completion callback from repeating disposition. Hook failure faults
SOURCE_CLOSE_UNPROVEN without replacing the original creation/cancellation error.
Existing no-hook untracked calls retain their raw creation behavior; explicit
hook paths also support untracked operation. No factory retry or bypass was added.

Discard supplies actual original-operation disposition: close only a native
coroutine still in CORO_CREATED, verify frame closure, leave an already-started
borrowed coroutine untouched, and fault if disposal cannot be proved. Failure to
start normal owned cleanup also closes its nested unstarted original and faults
because the cancellation/observation protocol never ran. Earlier primary errors
and caller cancellation retain precedence.

Decisive RED, before source edits:

```text
.venv/bin/pytest -q tests/unit/poc/test_session_deadlines.py -k 'cleanup_start_failure_disposes_original_resource or discard_rejection_does_not_close_started' --tb=short
5 failed, 191 deselected, 1 warning in 0.70s
```

The actual loop factory rejected/cancelled the real cleanup Task. Both discard
cases left the original frame live. Normal cleanup rejection replaced the primary
scalar error; its prestart cancellation left the original frame live. A started
borrowed coroutine was untouched but unproved without a coverage fault. Tests
cleaned the original resources in their own finally blocks after observing RED.

The same command after the fix: **5 passed, 191 deselected**, inherited warning.
Further default/custom/eager and tracked/untracked cases cover once-only nested
disposition, actual retained callback ordering, hook failure, first cancellation,
single factory invocation/name, and no execution of the original resource body:

```text
.venv/bin/pytest -q tests/unit/poc/test_session_deadlines.py -k 'nested_prestart or nested_disposal or discard_factory_rejection or cleanup_start_failure or discard_rejection_does_not' --tb=short
20 passed, 191 deselected, 1 warning in 1.04s

.venv/bin/pytest -q tests/unit/poc/test_session_deadlines.py tests/unit/poc/test_voice_turn.py tests/unit/privacy/test_operation_lifetime.py tests/unit/poc/test_live_voice_turn.py --tb=short --junitxml=/private/tmp/ptt-operation-lifetime-final-fix-deadlines-20260921.xml
468 passed, 1 warning in 6.39s
```

## Important 2: substantive client-close Future

The real factory passes exact phase attachments at transport construction, before
any close. Tracked transport close caches and retains the original client-close
Future and uses the existing base-descriptor observer rather than its overridable
await protocol. Borrower cancellation does not cancel the original; a subsequent
phase close observes the same Future under the existing lock without calling
client.close again. `_closed` follows trusted terminal success only. Explicit
legacy `None` keeps the existing direct-await behavior.

The child captured this decisive RED before its production edit:

```text
.venv/bin/python -m pytest -q tests/unit/poc/test_openai_poc_voice.py -k 'factory_transport or explicit_legacy_none' --tb=short
16 failed
```

Twelve real factory → transport → phase → SessionManager cases exercise native
and authority-None, ordinary and early-returning Futures, and success/late-error/
cancellation. Before the fix, originals were unretained or transport was falsely
closed. Two cancelled-borrower cases cancelled the original Future. The attachment
rejection fixture never reached retention; explicit None was not accepted by the
constructor. After implementation the same focused command reports **16 passed**.

The child ran the six suites below (153 passed, 1 warning in 15.79s, terminal exit 0):

```text
.venv/bin/python -m pytest -q tests/unit/poc/test_openai_poc_voice.py tests/unit/poc/test_reachy_a05_talk_runtime.py tests/unit/poc/test_live_voice_turn.py tests/integration/test_managed_reachy_ptt_cleanup.py tests/integration/test_installed_guest_ptt_offline.py tests/integration/test_live_voice_sql_sessions.py --tb=short --junitxml=/private/tmp/ptt-operation-lifetime-transport-final-fix-20260921-a.xml
```

## Combined verification and unresolved observation

Wave coordinator independently ran this complete scoped command:

```text
.venv/bin/python -m pytest -q tests/unit/poc/test_session_deadlines.py tests/unit/poc/test_openai_poc_voice.py tests/unit/privacy/test_operation_lifetime.py tests/unit/poc/test_voice_turn.py tests/unit/poc/test_live_voice_turn.py tests/unit/poc/test_session_supervisor.py tests/unit/poc/test_reachy_a05_talk_runtime.py tests/integration/test_ptt_execution_lifetime.py tests/integration/test_installed_guest_ptt_offline.py tests/integration/test_managed_reachy_ptt_cleanup.py tests/integration/test_live_voice_sql_sessions.py --tb=short --junitxml=/private/tmp/ptt-operation-lifetime-final-fix-combined-20260921.xml
1 failed, 782 passed, 1 warning in 28.90s; terminal exit 1
```

Failure: `test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities`.
The private diagnostic recorded Edge safety_receipt at 3.812171 seconds and Core
safety_ack at 3.820725, but no Edge outcome. All three safety-release attempts
reported ReachyLivePttSafetyError; operation_fault was None and operation_count
was zero. The resulting managed exception was ReachyTalkError with additional
safety-release/managed-cleanup notes. Those fields localize the observed boundary
but **do not establish its cause or that it is inherited**.

Without any intervening source, test, timeout, protocol, or policy change:

```text
.venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_offline.py --tb=short --junitxml=/private/tmp/ptt-operation-lifetime-final-fix-installed-isolated-20260921.xml
5 passed, 1 warning in 5.61s; terminal exit 0
```

The exact full combined command above was rerun with only its JUnit filename
changed to `/private/tmp/ptt-operation-lifetime-final-fix-combined-20260921-b.xml`:
**783 passed, 1 warning in 26.44s; terminal exit 0**. All three XMLs remain available.
Root explicitly retains the unresolved installed causal investigation; there were
no further broad repeats or unrelated changes.

## Static verification

Fresh combined statics completed with terminal exit 0:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/services/poc/deadlines.py apps/core/src/tuntun_core/services/poc/operation_tasks.py apps/core/src/tuntun_core/adapters/openai/poc_voice.py tests/unit/poc/test_session_deadlines.py tests/unit/poc/test_openai_poc_voice.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/services/poc/deadlines.py apps/core/src/tuntun_core/services/poc/operation_tasks.py apps/core/src/tuntun_core/adapters/openai/poc_voice.py tests/unit/poc/test_session_deadlines.py tests/unit/poc/test_openai_poc_voice.py
5 files already formatted

.venv/bin/mypy --strict apps/core/src/tuntun_core/services/poc/deadlines.py apps/core/src/tuntun_core/services/poc/operation_tasks.py apps/core/src/tuntun_core/adapters/openai/poc_voice.py
Success: no issues found in 3 source files

git diff --check
[no output; success]
```

An initial Ruff pass found two long lines in the added deadline tests; formatting
fixed these before the passing checks. The inherited LangChainPendingDeprecationWarning
and unused macOS mypy override note remain disclosed.

## Frozen SHA-256

```text
6ae6e567798d1f3dc39df6fe636acba51a9ff8f146b8be23d647e12e68f22be3  apps/core/src/tuntun_core/services/poc/deadlines.py
3a95288342b523d32c87ea19686903124d7e6387ab2ba17dea24e512b9515663  apps/core/src/tuntun_core/services/poc/operation_tasks.py
56a6cc063a4849b6d45b6704b5fe91afac91ab38e5e4bd5132d9461f39a87094  apps/core/src/tuntun_core/adapters/openai/poc_voice.py
a510d0e39c09fa21338e9a7b87e2d0e84bcf725856e1c9ee2b0bc74c9b082481  tests/unit/poc/test_session_deadlines.py
32bb7b7f96f88fc05a001cbf2f75db25bc6976a489c530ee54ac4c1ded41d061  tests/unit/poc/test_openai_poc_voice.py
```

No Git writes, installs, network/live-provider/device/credentials/hardware actions
were performed. Existing private synthetic/offline fixtures only. No timeout,
safety proof, protocol, authority, or acceptance requirement was relaxed.

## Bounded rereview fix: initial scalar precedence

Read the complete `ptt-operation-lifetime-final-fix-review-v1.md`. Its sole
remaining Important finding is addressed in `deadlines.py` and
`test_session_deadlines.py` only. The initial clock-error branch now passes its
primary exception to `_discard`; if actual discard Task creation fails, the
existing earlier caller-cancellation check runs first, followed by the earlier
scalar-error precedence check. Original unstarted disposal still runs in the
same factory-failure path before the selected error escapes. This does not retry
the factory, change non-scalar error policy, or change successful disposal.

Added six real-factory cases: ordinary/scalar/CancelledError rejection, each with
and without actual caller cancellation. They assert original scalar identity
when no caller cancellation intervenes, actual caller-cancellation precedence,
one factory invocation, original frame closure, no coverage fault, and qualified
drain after sealing and body closure. All prior tests and assertions are retained.
The complete wave now adds 42 cases (the historical first-wave count above was 36).

Decisive RED before this bounded production edit:

```text
.venv/bin/python -m pytest -q tests/unit/poc/test_session_deadlines.py -k initial_scalar_clock_error_precedes_discard_factory_rejection --tb=short
3 failed, 3 passed, 211 deselected, 1 warning in 1.01s; exit 1
```

All three failures observed the secondary factory exception escape instead of
the exact initial scalar; the actual-caller-cancellation controls already passed.
Focused GREEN after the edit includes the existing ordinary-disposal and exact
original cancellation regressions:

```text
.venv/bin/python -m pytest -q tests/unit/poc/test_session_deadlines.py -k 'initial_scalar_clock_error_precedes_discard_factory_rejection or initial_clock_scalar_fatal_precedes_operation_disposal or guard_discard_factory_rejection_preserves_original_cancellation' --tb=short
9 passed, 208 deselected, 1 warning in 0.28s; exit 0

.venv/bin/python -m pytest -q tests/unit/poc/test_session_deadlines.py tests/unit/poc/test_voice_turn.py tests/unit/privacy/test_operation_lifetime.py tests/unit/poc/test_live_voice_turn.py --tb=short --junitxml=/private/tmp/ptt-operation-lifetime-final-fix-scalar-precedence-20260921.xml
474 passed, 1 warning in 7.55s; exit 0

.venv/bin/ruff check apps/core/src/tuntun_core/services/poc/deadlines.py tests/unit/poc/test_session_deadlines.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/services/poc/deadlines.py tests/unit/poc/test_session_deadlines.py
2 files already formatted

.venv/bin/mypy --strict apps/core/src/tuntun_core/services/poc/deadlines.py
Success: no issues found in 1 source file

git diff --check
[no output; exit 0]
```

The one inherited LangChain warning and existing unused macOS mypy override note
remain present. No installed suite was rerun; no helper, transport, bridge,
timeout, protocol or safety source was edited. The separate installed race and
the root full gate remain root-owned, as does acceptance after rereview.

Latest frozen hashes, superseding only these two earlier entries:

```text
eee912a80b9f02e57946d27901ec5cbd6f6235fa7b6ee1b427b206de830d4cdf  apps/core/src/tuntun_core/services/poc/deadlines.py
189b7f35bcb5010e7433e3a58001255926a6efa79f44efbcc811c07fd196a4d7  tests/unit/poc/test_session_deadlines.py
```
