# Task3 worker observation provenance report

Implemented only the owned worker source and new unit module. No commits, Git
writes, installs, network/live actions, or Task1/Task2/Task4 edits. Read the selected
design, Task3 brief, integration/test inputs, frozen Task1 root v2 acceptance,
and TDD/verification skills. Baseline worker SHA256 matched the recorded baseline:
`399f2b636382add9b1115a81d547f91ba928846d01b80d749573414a1725ced7`.

## Implementation and self-review

- Optional `observation_store=None`, `_observation_store`, and protocol/factory
  `observation_operation=None`; absent handle preserves the exact legacy call.
- `_run_effects_once` looks up existing activation provenance before the unchanged
  `pending_components(claim, self._clock.now())` await. Its captured local is used
  only by fresh component calls; no registration from persisted row identity.
- Global attempts append an optional captured handle. Only the existing new-attempt
  branch registers from actual receipt source/receipt ID, turn=None, and exact
  validated authority observation. Retries retain the identical attempt/handle.
- Registration retirement occurs after the existing complete result matching and
  final native scope validation, after attempt removal and before unchanged success
  counters. Partial, timeout, cancelled, and stale-scope attempts are not retired.
- Adoption, harvested receipts, SQL markers, all12operation construction, task
  ownership/cancellation, timeouts, durable completion and counters retain existing
  behavior. The worker never publishes request or acknowledgement observations.

The16new cases use real native authority/store, real central reconciler/matcher,
real receipt factory and actual row/claim dataclasses. Small repository and scope
boundary doubles isolate invocation boundaries; they do not prove SQL behavior.
Connected global-runtime regression remains real. The mixed graph in the adopted
marker negative test intentionally disables only central telemetry to prove worker
harvesting/marking cannot manufacture evidence; it is not production composition.

Coverage includes current registered/unregistered retry, exact same-token late
registration during pending-components await, native generation drift during that
await, invocation-before-ACK, ACK surviving failed durable marker, adopted-marker
nonpublication, already-persisted completion, global immediate/partial/retry,
capacity denial without execution changes, separate startup/periodic slots,
late noncancelled Reachy across repeated timeout/adoption, stale completion,
final native scope rejection, and cancelled global caller followed by actual late
central completion and same-attempt retry. Gated tests release known gates and
boundedly drain explicit test/worker-owned task references; no task/process scans.

## Behavioral RED

Waited until Task2's real central constructor/reconcile keywords landed. To isolate
missing worker behavior from a missing constructor keyword, the RED-only fixture
constructed the baseline worker without the new keyword and assigned its intended
`_observation_store` configuration field. No fake producer or fabricated receipt
publication was used. The final fixture uses the actual constructor keyword.

Command: `.venv/bin/pytest tests/unit/privacy/test_worker_observations.py -q`

Session23407, initial chunkc1a891, progress e83e36, terminal863f05 exit1:
`6 failed, 5 passed, 1 warning in 1.26s`.
Current retry and failed-marker tests reached real adapter/marker flow but had no
component observations (IndexError accessing absent winning record). Global
partial/late tests had0records instead of9; source-slot test lacked the new attempt
field. Negative historical/race/adopted/persisted paths already passed. Production
worker source was edited only after this behavioral RED.

## GREEN and final gates

Initial focused command after source patch:
`.venv/bin/pytest tests/unit/privacy/test_worker_observations.py -q`
Session88270, initiala54811, terminal6f89d1 exit0:
`11 passed, 1 warning in 0.78s`.

Expanded16case module and final required regression command:
`.venv/bin/pytest tests/unit/privacy/test_worker_observations.py tests/unit/privacy/test_post_response_worker_supervisor.py tests/integration/privacy/test_global_reconciliation_runtime.py -q`
Session22851, initial2892ba, progressb1e4dd/4c8c57/82b941,
terminala5143a exit0: `95 passed, 1 warning in 50.31s`.
No deselections, retries, altered existing tests, or timeout overrides.

`.venv/bin/ruff check apps/core/src/tuntun_core/workers/privacy_post_response_worker.py tests/unit/privacy/test_worker_observations.py`
and `.venv/bin/ruff format --check apps/core/src/tuntun_core/workers/privacy_post_response_worker.py tests/unit/privacy/test_worker_observations.py`
chunkb860ed exit0: `All checks passed!` and `2 files already formatted`.

`.venv/bin/mypy --strict apps/core/src/tuntun_core/workers/privacy_post_response_worker.py`
Session44801, initial78dd68, terminal097e5c exit0:
`Success: no issues found in 1 source file`.
Unit fixture helpers intentionally use local dynamic doubles and are outside this
production strict-mypy command; no production typing suppression was added.

Inherited diagnostics: LangChainPendingDeprecationWarning for allowed_objects;
mypy unused LocalAuthentication/Quartz/Security overrides. No new warnings.
All four terminal sessions are finished; no known running owned test task remains.
Intermediate format commands succeeded; one attempted patch context failed before
any changes, then was reapplied against formatted context. Inspection chunks are
not long-running terminal sessions.

## Final source/test hashes and remaining scope

- worker: `20f5dbee7d778e325a814d90cd990dfb541f32468801d0d03f803775cbd09ab0`
- new tests: `892e59b0e0cda2b73b94592533f218dd1c60ab5b07e09241c522b182f36b0015`

Hashes read in chunkfff2ea after final code edits. No source/test edits followed.
Independent Spec/Quality review and root's connected final composition gate remain
required. This producer increment does not deliver reader/UI/installed acceptance
or prove physical device privacy success.

## Review I1 repair — v2

Read the complete review-v1 and receiving-code-review skill, then inspected the
store's exact identity guard and supervisor precedent. I1 is valid: equal native
observation values do not prove authority object ownership. The constructor now
calls `require_authority` inside a contained diagnostic boundary and sets its
private store to None if validation fails. This pins optional telemetry to the
configured authority without changing any signature, component call, scheduling,
receipt matching, cancellation or accounting behavior. No Task1/2 source edits.

Added two real replacement-authority cases: same epoch, generation and raw word,
but distinct native authority instance, while central reconciler still uses the
original store. Registered activation retry completes its adapter/marker/job;
global recovery completes all9component+3effect calls and increments both success
counters. Both preserve the original store snapshot with no component publication.

RED before production repair:
`.venv/bin/pytest tests/unit/privacy/test_worker_observations.py::test_replacement_authority_cannot_publish_into_original_store -q`
Session79410, initialdaef5d, progress9858e0, terminal2dc636 exit1:
`2 failed, 1 warning in 3.29s`. Both failures were the final no-records assertion,
after the successful execution/accounting assertions; original store incorrectly
contained actual central ACK evidence.

Focused GREEN, same command:
Session53383, initial69cc38, progressffcfce, terminal1ab0ca exit0:
`2 passed, 1 warning in 1.95s`.

Intermediate static session64078 (initial9b54bc, terminal5eb4c5) identified a mypy
argument-type error because the legacy authority field is structurally typed as
object. The constructor uses the existing worker convention `cast(Any, ...)` at
that exact authority-check boundary; this does not affect the runtime identity
check or suppress a diagnostic globally. That combined shell command ended exit0
from Ruff, but mypy itself failed; it is not claimed as a passing typing gate.

Final strict command:
`.venv/bin/mypy --strict apps/core/src/tuntun_core/workers/privacy_post_response_worker.py`
Session73795, initialc53e38, terminal8b39d2 exit0:
`Success: no issues found in 1 source file`.
Final scoped Ruff and format-check commands are unchanged from v1;
chunkf328b0 exit0: `All checks passed!`, `2 files already formatted`.

Frozen v2 hashes (chunkf328b0):
- worker: `10aa1ee66dd86a332a8c350330a26b16aafa8536db431eb28b31bdb0511014f5`
- tests: `12f8589b3da962cc160276d2415b7224d2a0331019f7ad7889ccaf1cc9174fc5`

The inherited Minor warning/config notes remain tracked as in v1; no unrelated
cleanup or blanket suppression. Unit helpers remain outside strict production
typing. Independent v2 review is still required.

Final covering regression on these v2 bytes:
`.venv/bin/pytest tests/unit/privacy/test_worker_observations.py tests/unit/privacy/test_post_response_worker_supervisor.py tests/integration/privacy/test_global_reconciliation_runtime.py -q`
Session31934, initialcdb560, progress8ed9ce/c5b75e, terminalb4458b exit0:
`97 passed, 1 warning in 41.83s`. No exclusions, retries, or timeout overrides.
All v2 sessions79410/53383/64078/73795/31934 are terminal. No source/test edits
followed the final v2 hash/static/regression checks. Files frozen for v2 review.
