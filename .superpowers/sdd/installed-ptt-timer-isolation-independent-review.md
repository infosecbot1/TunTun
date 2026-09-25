# Independent review: installed Guest/PTT timer isolation

Date: 2026-09-23

Verdict: **Spec compliant** for the reviewed source and test changes.

Quality: **Approved**. No actionable Critical, Important, or Minor findings identified.

## Scope and method

Read the adopted design in full, the task brief (including global constraints,
execution precedence and all production/test blocks), the stale-regression
amendment, the implementation report, and every line of the 2,072-line eight-file
before-relative review diff. The preserved dirty before-image, rather than HEAD,
is the review baseline. Root supplied final hash matching; I did not rerun it.

This was source-only review. I ran no tests, Python, statics, Git operations,
external operations, or child agents. The only written artifact is this review.
Implementation-report outcomes were treated as reported evidence, not proof.

## Strengths and compliance evidence

- `apps/core/src/tuntun_core/bootstrap/container.py:2502`: the ordinary public
  signature remains intact, its required player cannot be omitted or null, and
  every existing argument is forwarded to one shared implementation. The narrow
  Guest constructor at line 2562 accepts only the seven prescribed inputs and
  rejects duck types and subclasses of the required safety authority. The private
  implementation also guards the absent-player case. Timer pair construction at
  line 2724 and provider registration at line 2946 are conditional together.
- `apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py:426`:
  the existence query includes all scheduled and announcing rows in the actual
  database, without household, subject, due-time, label or count projection. It
  does not mutate rows or audits. Lines 443–460 check the actual shared factory,
  absent timer pair and held exact lease, then retain the exact original before
  entry. Lines 464–503 require rollback and affirmative native release before
  accepting absence or returning the closed conflict; ordinary storage errors
  are normalized and cancellation is preserved.
- `apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py:651`:
  installed composition uses the Guest constructor, retains the container before
  preflight, and invokes container startup only after successful preflight. The
  unavailable prompt sink/player is removed without another playback transport.
- `apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py:470`:
  incomplete native exit receives exactly one explicit recovery call on the same
  original in the invoking task. A prior error remains a failure even if recovery
  succeeds. The stop gate at line 690 runs before either container or access
  shutdown, reports the fixed cleanup-incomplete reason, preserves the original
  and resources, and never retries recovery or marks that lifetime stopped.
  Normal stop is possible only after native release evidence becomes true.
- `tests/integration/test_installed_guest_ptt_timer_isolation.py:55`: nine pending
  history/scope cases use the actual installed managed entrypoint and compare
  complete timer rows and timer audit snapshots before checking the error.
  Tests reject startup, provider composition and PTT boundary activity. The
  fault and construction cases use actual UoW/construction boundaries, not
  fabricated successful containers.
- `tests/integration/test_installed_guest_ptt_timer_isolation.py:310`: the six
  persistent-failure cases cover native close before unlock and source release
  after unlock, each with cleanup-only, read-primary and cancellation-primary
  outcomes. Fail-only downstream tripwires prevent an unsafe shutdown attempt
  from becoming a hanging test. Lines 531–581 assert exact retained identity,
  owner, bounded recovery count, no false completion and repeated-stop behavior;
  lines 585–632 restore the fault and recover the same original in its still
  running owner task before actual cleanup and task-leak assertions.
- `tests/integration/test_installed_guest_ptt_offline.py:837`: timer histories
  use real service transitions, including an actual announcing claim. The full
  existing SQL-backed rehearsal at line 1225 is retained for empty, announced,
  cancelled and missed histories. Profile observations check timer absence,
  registry denial, unavailable default offline stack, scheduler-probe absence,
  no timer task, and the same held lease. Outgoing reasoning requests assert
  no tools. Existing SQL consent/budget/receipt and PTT safety assertions remain.
- `tests/integration/identity/test_production_container_wiring.py:1430` and
  `:2031`: ordinary runtime/lifecycle identity and scheduler health are reinforced;
  the Guest signature, exact authority and omitted timer providers are checked.
  The null-player case supplements the existing wrong-player rejection. Existing
  ordinary timer, offline-stack and lifecycle assertions are preserved.
- `tests/integration/timers/test_timer_migration.py:22` and
  `tests/integration/reachy/test_production_composition.py:1702`: each amendment
  is precisely the authorized one-line fixture correction. Timer schema/index
  checks and shutdown ordering/lease assertions are preserved.

## Narrow supporting source inspection

Additional changed-file context was read only where the diff cut away a relevant
contract: optional-pair/readiness/default-offline behavior, lease acquisition and
construction failure cleanup in `container.py:2415`, `:2449`, `:2629`, `:3030`,
`:3442`, `:3530`, `:3571`; and existing real fixture delegation, SQL setup and
success assertions in `test_installed_guest_ptt_offline.py:267`, `:283`, `:294`,
`:304`, `:524`, `:1225`. These checks address the risk that the new profile or
tests accidentally relied on an unshown successful stub or default.

Unchanged source was inspected for these concrete risks:

- Native release evidence and owning-task recovery:
  `adapters/sqlcipher/async_unit_of_work.py:131`, `:160`, `:215`, `:271`, `:298`,
  `:323`, `:431`, `:454`. Terminal release becomes true only after all native
  ownership/source release stages; failed entry is also recoverable through
  native `aclose`. Cleanup notes contain fixed stage text, not raw SQL details.
- Shutdown deadlock and error preservation:
  `adapters/sqlcipher/async_unit_of_work.py:665` and
  `bootstrap/managed_live_cloud.py:157`, `:185`, `:205`, `:228`, `:292`.
  Factory shutdown waits for the transaction lock, while managed cleanup runs
  in a different observed task and copies cleanup notes to the primary error.
  This confirms why the new runtime gate must precede container shutdown.
- False scheduler health: `bootstrap/operational_views.py:431` already omits
  the scheduler probe when the timer lifecycle is absent.
- Accidental tool enablement: `services/poc/production_live_attempts.py:290`
  and `:315` retain `allowed_tools=()` for both wire request and draft.
- Stale fixture legitimacy: `migrations/versions/0023_search_status_lifecycle.py:6`
  names the checked-in revision; `adapters/sqlcipher/migrations.py:538` upgrades
  to head; `services/sessions/turn_coordinator.py:404` requires household identity
  when its operation tracker is installed.

All abbreviated source paths in this section are under
`apps/core/src/tuntun_core/`, except the explicitly named migration path under
`apps/core/` and test path under `tests/integration/`.

## Findings

Critical: none.

Important: none.

Minor: none.

## Cannot verify in this source-only review

- The reported behavioral RED, final 170/164-test suite outcomes, repeated
  cancellation results, Ruff/mypy results, final hashes and terminal-session
  handback need root's runtime evidence. The test source supports the intended
  assertions but is not an execution result. Reported inherited LangChain and
  pytest rewrite warnings were not independently reproduced.
- Persistent faults are deliberately injected native invariant failures. These
  tests do not establish their natural production frequency or guarantee
  eventual release of a permanently failing native resource. Process restart
  remains the adopted containment limit.
- This review does not establish installed/hardware behavior, household timer
  playback, coexistence with a household service, deployment readiness, or
  whole-Phase-1 acceptance.
