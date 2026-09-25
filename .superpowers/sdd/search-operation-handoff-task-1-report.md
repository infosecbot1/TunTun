# Search operation handoff Task 1 report

2026-09-21. Implementation and assigned verification complete; source/test files
frozen for independent Spec/Quality review. Connected acceptance, the remaining
Phase1 work, global worker/transport privacy, and home readiness are not claimed.

## Scope and public contract

Owned changes only:

- `apps/core/src/tuntun_core/services/search/workflow.py`
- `apps/core/src/tuntun_core/services/search/operation_handoff.py` (new)
- `tests/integration/search/test_controlled_search_workflow_composition.py`
- `tests/integration/search/test_search_operation_handoff.py` (new)
- This report and the assigned covering JUnit artifact.

The required constructor keywords are `operations: PrivacyOperationTracker` and
`resolve_admission: Callable[[UUID], SessionAdmission]`. The tracker must have the
exact type and the resolver must be callable. Existing decide/answer/close_turn
signatures remain unchanged. Both direct composition test constructors now
explicitly admit a tracker and supply a resolver returning an existing exact
SessionAdmission. The pending-plan composition test closes its lease after all
preexisting assertions. No existing commitment/minimization/privacy/authority or
citation assertion was removed.

The private helper owns one current exact TurnBinding record. It enters before
authority preparation, suspends the real lease at exact plan publication,
resumes only an identical pending plan under current admission, and finishes a
successful body before return while keeping citations inspectable. Terminal
records clear plan/lease/signal/cleanup references. A new admitted binding may
replace a terminal latch, but never unfinished work. A close fence raises the
private `_SearchOperationClosed(RuntimeError)` with `search_operation_closed`;
this avoids misclassifying lifecycle closure as an authority denial in actual
engine composition. Earlier producer errors and cancellations retain identity.

Unfinished-lease close and producer failure share one gated cleanup owner.
Producer failure suspends and signals quiescence before joining cleanup. Cleanup
does the preliminary route scan only while producing, joins the real producer
signal, resumes without admission recheck, and performs final route/citation
effects. Narrow and manager-wide scope requests are retained in bounded bits.
The owner captures BaseException as a benign result and waiters observe trusted
base-Future terminal state while preserving first cancellation across repeats.
Factory rejection/prestart cancellation fails coverage and permits one published
same-caller fallback only after producer quiescence; no factory retry occurs.
Terminal/retired close remains a directly awaited two-attempt lifecycle sequence,
using safe base add_note and invocation-local arguments across replacement.

No enclosing caller/engine Task is retained or joined as a search child. No new
admission, permit refresh, cancellation owner, reconciler, global wait_all, public
DTO/checkpoint data, production untracked mode, or PTT import was introduced.
Accepted PTT files were read for the existing terminal-join idiom and not edited.
No Git writes, network, installation, listener, hardware, provider, credentials,
or production database operations were performed.

## TDD and focused iterations

1. Constructor test RED, command:
   `.venv/bin/pytest -q tests/integration/search/test_search_operation_handoff.py`
   exited 1: `5 failed, 1 warning in 0.40s`. The old constructor rejected the new
   dependency keywords; required/mistyped dependency assertions therefore failed
   on the missing contract, not an ownership implementation.
2. Required constructor dependency validation/storage plus both fixture adapters:
   new test and composition test command exited 0:
   `13 passed, 1 warning in 0.43s`.
3. Behavioral ownership RED against that dependency-only implementation exited 1:
   `9 failed, 5 passed, 1 warning in 0.74s`. Actual façade prepare/policy/authorize
   gates failed with `DID NOT RAISE RuntimeError(operation_pending)` from the real
   sealed tracker. Invalid admission proceeded; an equal copied plan executed;
   external close returned while the independent producer gate remained held.
4. Initial helper implementation reached `18 passed, 4 failed`: the four failures
   were a test inspection typo (`events` versus fixture `_events`) after admission
   rejection correctly occurred. Corrected the test field; focused suite exited
   0: `22 passed, 1 warning in 0.41s`.
5. Factory fallback RED was a real implementation failure: rejecting custom and
   eager factories, and prestart-cancelled owners, all performed an early route
   scan before producer quiescence. Three assertions expected no route calls and
   observed one. Corrected fallback to join the producer signal before driving
   effects. The same run also had an unrelated replacement-fixture fixed-ID
   assertion and custom Task teardown errors (pytest called the deliberately
   hostile overridden `done` after test completion). Corrected the dynamic intent
   adapter and restored trusted Task overrides in test finally. Result:
   `30 passed, 1 warning in 0.36s`.
6. Added actual TwoPassSearchOrchestrator receipt/citation gates and broader
   admission, authority, replay, coalescing and terminal cleanup witnesses. The
   original composition authorizer creates a 20-second consumption claim while
   its route has a 30-second expiry; the real orchestrator rejected that mismatch
   before the test gate. Two focused invocations were interrupted during the
   unentered test gate, and their finalizers joined all owned Tasks; both terminal
   processes exited 1. The new test uses a forwarding authorizer with the exact
   planned route expiry and a bounded entry wait. The focused actual-two-pass
   command then exited 0: `2 passed, 41 deselected, 1 warning in 0.33s`.

Honest RED distinction: scalar/internal/repeated cancellation, default/custom/eager
successful startup, owner/fallback self-join, and hostile add_note guards were
already present in the initial helper iteration and passed when their detailed
tests were added. They do not have separate initial per-edge RED evidence. The
constructor/body and rejected/prestart fallback stages above do have observed
RED-to-GREEN evidence. Root explicitly directed no mutation controls solely to
manufacture additional RED results.

## Final covering and statics

After import cleanup and formatting, the assigned covering command ran once:

```text
.venv/bin/pytest -q tests/integration/search/test_search_operation_handoff.py tests/integration/search/test_controlled_search_workflow_composition.py tests/unit/search tests/integration/search/test_two_pass_search.py tests/unit/privacy/test_operation_lifetime.py --junitxml=.superpowers/sdd/search-operation-handoff-task-1-covering.xml
........................................................................ [ 40%]
........................................................................ [ 80%]
....................................                                     [100%]
180 passed, 1 warning in 2.18s
exit_code=0
```

The single warning in this and earlier runs is the existing dependency warning:
`LangChainPendingDeprecationWarning: The default value of allowed_objects will
change in a future version. Pass an explicit value (e.g., allowed_objects='messages'
or allowed_objects='core') to suppress this warning.` Its source is
`.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17`.

```text
.venv/bin/ruff check apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/services/search/operation_handoff.py tests/integration/search/test_search_operation_handoff.py tests/integration/search/test_controlled_search_workflow_composition.py
All checks passed!
exit_code=0

.venv/bin/ruff format --check apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/services/search/operation_handoff.py tests/integration/search/test_search_operation_handoff.py tests/integration/search/test_controlled_search_workflow_composition.py
4 files already formatted
exit_code=0

.venv/bin/mypy --strict --follow-imports=silent apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/services/search/operation_handoff.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 2 source files
exit_code=0

git diff --check
(no output)
exit_code=0
```

Formatting preparation first ran `ruff check --fix`, which fixed three import /
unused-import findings and exited 1 with eleven E501 findings; `ruff format`
then reformatted three files and left one unchanged. The final check commands
above all passed after that formatting. No source changes followed the final
covering/statics.

There are 43 new handoff tests and the 8 existing composition cases. Witnesses
include exact resolver/admission/authority/route checks, pending-plan real drain,
copied/stale/concurrent/replayed plan rejection, prepare/policy/authorize/actual
two-pass gates, actual late citation dismissal, failure signal before method exit
with an unrelated caller continuation, external close coalescing, manager-wide
scope added during citation await, first repeated cancellation, failed startup,
scalar/internal cleanup error, self-join rejection, direct close aggregation,
all terminal duplicate decisions, and eight genuine binding retire/admit turnovers
on the same façade while an old direct close overlaps the first replacement.

## Frozen SHA256

```text
805083a59856bc32f66a6cd3365541b6e53b43a483d1af40b2a0d0e51c72ee8f  apps/core/src/tuntun_core/services/search/workflow.py
e6907c696612d41dc72df0ee2b5b4b28f0f37fc9bb47998af89f260e9af9f0d3  apps/core/src/tuntun_core/services/search/operation_handoff.py
ea06d4f98218938476f59ae28944ed5d960e3ae7c3e3c0cddd5756084608f0e8  tests/integration/search/test_search_operation_handoff.py
9abf2a06b78de5a672bed0f5e0e4f2e9f63ab4c7412019028de05a20e1d45768  tests/integration/search/test_controlled_search_workflow_composition.py
ff2f14191a12c63b9de5a8733be78660a3149c75d0d9c275b6dc3c6cf015106c  .superpowers/sdd/search-operation-handoff-task-1-covering.xml
```

All tool commands are terminal. Previously yielded process sessions `18294` and
`86963` were explicitly observed terminal with exit_code 1 after the interrupted
fixture-debug iterations. No live owned test process, test gate, cleanup owner,
worker, or shell command remains. No commit was made. Root owns the immutable
417-path preservation comparison, connected suite, and independent reviews.
