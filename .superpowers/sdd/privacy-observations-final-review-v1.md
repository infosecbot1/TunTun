# Privacy observations whole-increment review v1

2026-09-21. Reviewed the supplied before-relative ten-file producer increment,
formal specification and plan, four task reports, final task reviews
(Task1 v2, Task2 v1, Task3 v2, Task4 v2), and root-final-v1 evidence.
Packet SHA-256 independently verified:
`051e7ad19c71cc77cb16d1aae626ca9c4f86fce3b6912cd77ada1d82a6628daa`.
Reported HEAD remains `f779ee813929fdcf142d4adc681d2704c83f3a09`.
No HEAD-relative broad diff or unrelated dirty-baseline review was performed.

## Spec-compliance verdict

**Approved for this producer increment.** The combined implementation satisfies
the specified source ownership, captured provenance, bounded publication and
production integration requirements. This is not acceptance of the full Privacy
page, installed application, or Phase1.

- Exact owner identity is enforced at supervisor use and worker admission; the
  central reconciler accepts only capabilities recognized by its configured
  store. Equal-valued replacement authorities cannot acquire the original
  worker's telemetry provenance. Production obtains `authority.observations`
  once and injects that object into all three consumers
  (`services/privacy/supervisor.py:153`, `workers/privacy_post_response_worker.py:208`,
  `services/privacy/observations.py:234`, `bootstrap/container.py:2998`; source
  paths here and below are under `apps/core/src/tuntun_core/`).
- Constructor-time `initial_closed` is prospective, and authority hooks follow
  actual native transitions without generating another close or generation.
  Exact native token checks reject stale publications; immutable snapshot identity
  invalidates prepared reads after same-token updates
  (`services/privacy/authority_store.py:158`, `:219`, `:241`,
  `services/privacy/observations.py:151`, `:359`).
- The store retains three origin slots and nine canonical component positions.
  A live slot cannot be displaced by a different operation; token replacement
  clears all prior component and registration scope. Request handles remain with
  actual invocations rather than a growing store registry
  (`services/privacy/observations.py:162`, `:210`, `:291`).
- Supervisor registration precedes suspension; worker retry lookup precedes the
  repository await. Global retries retain their attempt's original handle and
  retire it only after final scope validation. Adopted coroutines publish through
  their original central request handle; SQL markers and harvested receipts do
  not create observation facts
  (`services/privacy/supervisor.py:147`, `:190`,
  `workers/privacy_post_response_worker.py:554`, `:943`, `:985`, `:1063`).
- Clock sampling and receipt matching precede nonblocking publication locks.
  UTC samples are retained without clamping, faults make health sticky for the
  current token, and repeated exhausted-token events preserve first authority
  evidence while advancing the chronology watermark. Reads never sample a clock
  (`services/privacy/observations.py:85`, `:118`, `:156`, `:324`, `:359`).
- Actual adapter await and strict receipt validation remain outside telemetry
  failure containment. Missing observations or handles do not suppress or retry
  adapter execution. No new route, public DTO, durable schema, dependency,
  authority, runtime field or response deadline appears in the increment
  (`services/privacy/component_reconciliation.py:273`, `:281`,
  `bootstrap/container.py:3002`).

## Quality verdict

**Approved.** No new Critical, Important, or Minor implementation finding was
identified in the combined increment. Previously identified same-token rollback,
worker owner admission and test teardown defects are corrected in the reviewed
packet. The changes maintain a clear separation between native policy, actual
component execution and best-effort observations.

## Strengths

- First accepted ACK retains its own invocation/ACK pair, even when another
  invocation supplied the pending record; later retries cannot erase that winner
  (`services/privacy/observations.py:337`). This works across activation and
  recovery operation families sharing the same token.
- Exact owner checks, origin-slot membership and handle self-identity are
  complementary: source identity prevents cross-authority publication, operation
  membership rejects retirement/replacement, and request identity preserves the
  captured invocation (`services/privacy/observations.py:81`, `:234`, `:318`).
- The real native, central matcher and production graph tests cover late adoption,
  cancellation, stale generation, failed durable marker, exhausted-token clock
  rollback and replacement-authority configurations. Assertions check execution
  outcomes as well as observation contents.
- Composition teardown uses exact production lifecycle ownership, checks the
  finish registry and worker drain, preserves independent failures, releases the
  process lease, and proves an unrelated sentinel remains untouched
  (`tests/integration/privacy/test_runtime_observation_composition.py:235`,
  `:288`, `:301`, `:308`).

## Severity-ranked findings

- Critical: none.
- Important: none.
- Minor: no new actionable code finding. Existing dependency/fixture warnings
  and the unused mypy configuration note remain disclosed in root-final-v1;
  they are not new producer defects and should not be hidden with blanket
  suppression.

## Evidence and review limits

Read all ten diffs and the complete appended specification/plan, recovering
truncated initial output through narrower reads. One named integration risk
required unchanged-code inspection: request comparisons/component indexing inside
publication must not invoke arbitrary user callbacks. The exact primitive-field
validation in `services/privacy/component_reconciliation.py:100` and strict
matcher at `:154` support the normal immutable request path. Clock tzinfo
normalization also occurs before lock acquisition. No unresolved risk required a
diagnostic execution; no test suite was rerun by this reviewer.

Root evidence reports a fresh 175-case connected run with zero failures, errors
or skips; ten scoped Ruff/format checks and six strict-mypy sources; retained
source-identical production and operational gates; 454 unchanged paths among the
456-path dirty baseline, with only assigned worker/container overlaps; and all
ten previously accepted validation hashes unchanged. These are root's execution
and preservation evidence, not independently rerun results from this review.

The global audit wrapper in the composition test supplies a synthetic global
receipt; actual queued-job audit delegates to the concrete SQL adapter. Therefore
the proof does not establish durable global audit. Component receipts and process
timestamps do not establish physical success or exact native-CAS/downstream time.
Lock contention can intentionally drop observations or retirement and leave the
source unavailable or a slot occupied until a later token; boundedness and policy
execution remain intact under the specified best-effort contract.

The authenticated household/core-bound rollback-only reader, synchronous post-auth
snapshot finalizer, seven-effect projection, truthful English/Hindi owner display,
installed acceptance and remaining Phase1 work are still required. No source,
test, Git, worktree, installation, network, live-system, credential or OS-process
discovery action was performed. Only this review report was written.
