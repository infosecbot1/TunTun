# PTT operation lifetime — final fix review v1

## Verdicts

**Spec: issues found. Quality: needs one bounded fix.**

The original resource-leak and original transport-Future findings are addressed
on the reviewed paths. One required first-error precedence case remains in the
discard-owner creation-failure boundary. No Critical finding was identified.
Important2's actual transport fix has no remaining actionable finding in this
review. The updated optional-hook and transport-boundary design text was read;
neither authorized addition is itself a defect.

This is a review of the five-file fix, not acceptance of the whole connected
increment, installed teardown race, complete Phase 1, global privacy coverage, or
home/live readiness. Root owns the separate installed cleanup investigation, new
full gate, original-914 case audit, and immutable405 preservation audit. The
reported 783-pass rerun does not causally resolve the earlier installed failure.

## Important — initial scalar error is still replaced by discard creation failure

**Location:** `apps/core/src/tuntun_core/services/poc/deadlines.py:1119–1122`,
called by the initial-clock exception path at `:1272–1278`.

If `clock.now()` raises a scalar `BaseException`, `_run_owned` captures it as
`admission_error` and enters `_discard`. When the actual loop factory rejects
creation of `deadline-discard-cleanup`, the new creation handler preserves only
`first_cancellation`; it propagates the later factory exception. Control therefore
never reaches the existing `if _is_scalar_fatal(admission_error)` branch. The
original coroutine is now correctly closed, but the original scalar error is
replaced by the secondary cleanup-factory error.

Independent diagnostic on these exact frozen sources printed:

```text
primary_preserved False secondary_escaped True resource_closed True factory_calls 1
```

This precedence gap predates this five-file delta; it is not represented as a new
regression. It remains within the explicitly required disposition for Important1:
preserve the earlier primary error while repairing cleanup-owner creation failure.
The updated Task2 plan also explicitly says not to replace earlier primary errors
with cleanup-factory failures. The existing regression
`test_initial_clock_scalar_fatal_precedes_operation_disposal` at
`tests/unit/poc/test_session_deadlines.py:1703` establishes this precedence for
ordinary disposal outcomes, but does not reject creation of the discard owner.

**Required change:** preserve the initial scalar error across discard-task
creation failure, while still disposing the unstarted original, preserving an
actual earlier caller cancellation according to the existing policy, and invoking
the real factory only once. Add a real-factory regression checking exception
identity, original frame closure, factory count, and resulting drain state.

Exact read-only reproduction, run from the review workdir:

```sh
.venv/bin/python - <<'PY'
import asyncio
from uuid import uuid4
from tuntun_core.services.poc.deadlines import DeadlineGuard
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker

class First(BaseException):
    pass

first = First('clock-primary')
second = RuntimeError('discard-factory-secondary')

class Clock:
    def now(self):
        raise first
    async def sleep_until(self, deadline):
        pass

async def resource(candidate):
    await asyncio.Event().wait()

async def main():
    tracker = PrivacyOperationTracker(None)
    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
    lease = tracker.enter(binding)
    guard = DeadlineGuard(Clock(), operation_attachments=lease.attachments)
    original = resource(bytearray(b'synthetic'))
    loop = asyncio.get_running_loop()
    previous = loop.get_task_factory()
    calls = 0
    def reject(loop, coroutine, **kwargs):
        nonlocal calls
        calls += 1
        raise second
    loop.set_task_factory(reject)
    try:
        try:
            await guard.run(original, deadline=10)
        except BaseException as caught:
            print('primary_preserved', caught is first,
                  'secondary_escaped', caught is second,
                  'resource_closed', original.cr_frame is None,
                  'factory_calls', calls)
    finally:
        loop.set_task_factory(previous)
        original.close()
        lease.finish_body()

asyncio.run(main())
PY
```

## Confirmed fix behavior

- `operation_tasks.py:55–69` latches disposition once before closing the locally
  owned wrapper and invoking its synchronous nested-disposal hook. Creation
  rejection disposes synchronously; actual prestart cancellation remains covered
  by the already-reserved ticket through `finish_disposal` at `:94–112`.
  Hook failures latch unproved closure without replacing the creation or task
  cancellation error. No-hook untracked calls retain the original raw path.
- `deadlines.py:454–463` closes only a native original still `CORO_CREATED` in the
  new fallback. It checks frame closure; a started borrowed input remains open and
  faults coverage. Both real discard and normal-cleanup creation sites pass their
  respective hooks. Normal cleanup that never ran its observation protocol faults
  even when its original unstarted input can be disposed. The reported main
  cleanup-primary and cancellation regressions pass.
- `poc_voice.py:403–407` constructs the real transport with the exact phase
  attachments. `:125–147` caches and retains the original client-close Future,
  observes it through the existing base-descriptor observer, preserves the same
  Future over borrower cancellation, and marks closed only after trusted terminal
  success returning `None`. Retrying under the existing lock does not call
  `client.close` again. Explicit legacy `None` retains direct-await behavior.
- The new actual factory/phase/session cases assert no early reconciliation or
  session release, exact retained Future and capability identity, no borrowed
  cancellation, single client-close invocation, and fail-closed late
  error/cancellation. Retention-registration failure preserves observation and
  leaves the session blocked. Tests exercise native and authority-None tracking.
- An independent transport-only subreview found no remaining actionable gap.
  Its additional private diagnostics covered concurrent close waiters with one
  cancellation, an unhashable Future overriding observation hooks, and invalid
  terminal `False`; no production or test file was edited by that reviewer.

## Independent checks

Workdir:
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

Read final-review-v1, final-fix-report, current complete design/plan, current
production implementation and focused tests, original final-v1 manifest/packet,
and immutable review-before inputs needed to reconstruct pre-fix sources. Used
verification-before-completion for claims in this report.

1. Independently verified all five current SHA-256 values twice: directly with
   `shasum -a 256` and against the newly supplied fix manifest:

   ```sh
   jq -r '.[] | "\(.sha256)  \(.path)"' .superpowers/sdd/ptt-operation-lifetime-final-fix-v1-hashes.json | shasum -a 256 -c
   ```

   All five reported `OK`; exit 0.

2. Reconstructed the three pre-fix production modules in memory by applying each
   original final-v1 packet section to its corresponding immutable review-before
   text. Asserted each reconstructed SHA-256 against the original final-v1
   manifest before any execution. Installed an in-memory import finder for just
   those three modules, then called `pytest.main` with this exact argument list:

   ```text
   -q tests/unit/poc/test_session_deadlines.py tests/unit/poc/test_openai_poc_voice.py -k 'cleanup_start_failure_disposes_original_resource or discard_rejection_does_not_close_started or factory_transport or explicit_legacy_none' --tb=no -p no:cacheprovider
   ```

   **RED: 21 failed, 273 deselected, one inherited warning; exit 1.** This includes
   the five substantive deadline regressions and sixteen transport regressions.
   Production/test files were never replaced or patched for this check. The
   pre-fix sources were exact manifest matches, not hand-written approximations.

3. Ran the same substantive selector against current sources:

   ```sh
   .venv/bin/python -m pytest -q tests/unit/poc/test_session_deadlines.py tests/unit/poc/test_openai_poc_voice.py -k 'cleanup_start_failure_disposes_original_resource or discard_rejection_does_not_close_started or factory_transport or explicit_legacy_none' --tb=short -p no:cacheprovider
   ```

   **GREEN: 21 passed, 273 deselected, one inherited warning; exit 0.**

4. Independently ran all 36 added cases, including default/custom/eager factories,
   tracked/untracked explicit hooks, once-only callback disposition and hook faults:

   ```sh
   .venv/bin/python -m pytest -q tests/unit/poc/test_session_deadlines.py tests/unit/poc/test_openai_poc_voice.py -k 'nested_prestart or nested_disposal or discard_factory_rejection or cleanup_start_failure or discard_rejection_does_not or factory_transport or explicit_legacy_none' --tb=short
   ```

   **36 passed, 258 deselected, one inherited warning; exit 0.**

5. Compared ASTs of every existing top-level function/class in both reconstructed
   pre-fix test files against current files: **zero changed or removed existing
   definitions**. Five deadline and four transport test definitions were added;
   parametrization accounts for the 36 cases. This is not the root full-914-ID
   preservation audit.

6. Fresh five-path `ruff check` and `ruff format --check` both exit 0:
   `All checks passed!` / `5 files already formatted`. Strict mypy and the wider
   gates remain the fix report's evidence; this reviewer did not rerun them or
   claim their reported results as an independently executed full gate.

The single warning is the inherited LangChain pending-deprecation warning.
No broad tests, installed fixture reruns, network/provider/device/browser/SSH,
credentials/Keychain/installed database, installs, or Git writes occurred here.
Only this review report was authored; existing dirty work and baselines were
preserved. Pytest used existing private synthetic fixtures and the existing venv.

## Reviewed hashes

```text
6ae6e567798d1f3dc39df6fe636acba51a9ff8f146b8be23d647e12e68f22be3  apps/core/src/tuntun_core/services/poc/deadlines.py
3a95288342b523d32c87ea19686903124d7e6387ab2ba17dea24e512b9515663  apps/core/src/tuntun_core/services/poc/operation_tasks.py
56a6cc063a4849b6d45b6704b5fe91afac91ab38e5e4bd5132d9461f39a87094  apps/core/src/tuntun_core/adapters/openai/poc_voice.py
a510d0e39c09fa21338e9a7b87e2d0e84bcf725856e1c9ee2b0bc74c9b082481  tests/unit/poc/test_session_deadlines.py
32bb7b7f96f88fc05a001cbf2f75db25bc6976a489c530ee54ac4c1ded41d061  tests/unit/poc/test_openai_poc_voice.py
e30f3d54d489d9a25bbbb0c5db5261e82262fe4d49d4c9cf957cc1d96f928b3f  docs/superpowers/specs/2026-09-21-ptt-operation-lifetime-design.md
a3e414c29e83cc3874451df6482002e5461955f7a705d543ac7924a0c2795f58  docs/superpowers/plans/2026-09-21-ptt-operation-lifetime.md
a6838d8c8d1a61daf832ce6df58f4142f78d23bd4b98c0cd03387c4ccdedb63d  .superpowers/sdd/ptt-operation-lifetime-final-fix-v1-diff.md
c6fcc451ce34d4acf898a8a7d84602e08babb84b6db20acdcd750ded03ec37c5  .superpowers/sdd/ptt-operation-lifetime-final-fix-v1-hashes.json
```

Exact independently reconstructed pre-fix production hashes:

```text
fca23d0f31a5e6e2418bb422034d49ad261076b5ca9c3c77736753a64084d1b6  apps/core/src/tuntun_core/services/poc/deadlines.py
30aff024309473e5fa6f30bd3f99811bf1f7d22ebf93f70c3c8e6ce29006e4a3  apps/core/src/tuntun_core/services/poc/operation_tasks.py
6496e500cbb24bcc7ca8ccb9416e1bb0eaf2f14a0005d7aa456bc1a88cf6b92e  apps/core/src/tuntun_core/adapters/openai/poc_voice.py
```
