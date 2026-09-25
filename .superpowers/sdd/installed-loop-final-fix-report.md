# Installed loop final-review fix report

Status: DONE for the two reproduced findings; ready for root's regenerated final-v2
artifact and independent review. No commits or staging.

## Scope and design

Read the full binding design, implementation plan, both task reports and root
verification. Used systematic-debugging, test-driven-development and
verification-before-completion. Changed only:

- `apps/core/src/tuntun_core/deploy/service_application.py`
- `apps/core/src/tuntun_core/deploy/runtime_control.py`
- `tests/unit/deploy/test_service_application.py`
- `tests/integration/deploy/test_installed_service_loop.py`
- This report.

The application API, readiness-only factory/routes/status format, dependencies and
Edge/WSS ownership stay fixed. Tests use in-process asyncio/threads, fake sockets and
the existing blocked external-boundary fixture. No installs, live listeners, service,
browser or application subprocess tests, installed data, Keychain, providers, hardware,
SSH or VPN operations were performed.

### 1. Successful completion and response emission after lifespan failure

`_request_done` now checks current failure and actual lifespan liveness before resolving
an otherwise successful caller future. That check and future settlement share the same
lock as failure publication. Request exceptions preserve their existing precedence.
Ordinary admission closure does not by itself retroactively fail a healthy completed
request; transport emission is separately guarded.

The listener serializes the HTTP response, then checks current owner health immediately
before `sendall`. Failure during a request or during response serialization therefore
produces the existing generic HTTP 500, with no application exception text. The health
check is the emission authorization point. Blocking socket I/O remains outside the owner
lock so runtime stop can close admission and shut down accepted connections. A new
blocked-send test exercises actual supervisor teardown and proves it finishes without
waiting for a lock held across socket I/O.

An existing unit test intentionally killed lifespan within an admitted request and had
expected that call to succeed. Its expectation now matches the corrected completion
contract: the admitted call raises the generic request-rejection error, as do later calls.

### 2. Native bootstrap pending before identity publication

The owner no longer treats absent `Thread.ident` as proof of no native acquisition.
A shared internal helper first snapshots `threading.enumerate()`, then checks the
thread's persistent identity. The ordering matters: identity is read after the registry
snapshot so a bootstrap/termination crossing the snapshot cannot disappear from both
observations. Pending registration retains ownership even before identity publication.
The actual worker alone finalizes its loop and settles completion; the start-error path
requests stop and waits outside the admission lock, preserving the original exception
and existing bounded cleanup diagnostics.

The same reproduced issue existed in the listener's terminal check and join path.
Its target now signals entry. A registered/published thread is awaited through target
entry before joining, outside transport ownership locks. `closed` cannot report true
for a pending bootstrap merely because `is_alive()` is still false. No timeout is
treated as successful closure, and a never-acquired thread retains direct cleanup.

This is explicitly a retained CPython 3.12 implementation dependency, reviewed with root.
Production code uses public `enumerate`/`ident`, but the guarantee relies on the pinned
implementation's registry ordering, not the general portable Thread API alone. An
ambiguous interruption before native acquisition returns can leave a registered launch
without a runnable worker; such an owner remains retained and waits rather than guessing
that cleanup is complete. Changing Python implementation/version requires rechecking this
contract. No new thread-launch architecture or public API was introduced.

Verified local standard-library source with:

```sh
.venv/bin/python -c 'import inspect, sys, threading; print(sys.version); print(threading.__file__); print(inspect.getsource(threading.Thread.start)); print(inspect.getsource(threading.Thread._bootstrap_inner)); print(inspect.getsource(threading.enumerate))'
```

Exit 0. Runtime `3.12.14 (main, Aug 25 2026, 13:50:33) [Clang 22.1.3 ]`, source:
`/Users/smishra9/.local/share/uv/python/cpython-3.12.14-macos-aarch64-none/lib/python3.12/threading.py`.
`start` adds the thread to `_limbo` under `_active_limbo_lock` before
`_start_new_thread`, removes it on ordinary native acquisition failure, then waits for
bootstrap. `_bootstrap_inner` publishes identity and the started event before moving
from limbo to active. `enumerate` snapshots both registries under the same lock.

## RED evidence before production edits

All commands ran from
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

```sh
.venv/bin/pytest -q tests/unit/deploy/test_service_application.py::test_interrupted_thread_start_before_identity_retains_native_thread tests/unit/deploy/test_service_application.py::test_admitted_request_cannot_complete_successfully_after_lifespan_failure tests/integration/deploy/test_installed_service_loop.py::test_lifespan_failure_prevents_admitted_http_success
```

Exit 1, `4 failed, 3 warnings in 0.42s`:

- Owner reported `closed == True` while the native thread was paused before `_set_ident`.
- Admitted owner call returned success: `Failed: DID NOT RAISE <class 'RuntimeError'>`.
- Both fake-connection HTTP cases returned `HTTP/1.1 200 OK` instead of HTTP 500: failure
  during the request and failure between request completion and emission.
- The owner case also exposed premature-loop-close unawaited `_serve`/`_finalize` warnings.
  Its first test-cleanup join ran before bootstrap's started event; the regression cleanup
  was strengthened to await an explicit native-target-return event before joining.

Then root requested auditing the same bootstrap interval in the listener. Added that
regression and an actual native-acquisition-failure control before production changes:

```sh
.venv/bin/pytest -q tests/unit/deploy/test_service_application.py::test_interrupted_thread_start_before_identity_retains_native_thread tests/unit/deploy/test_service_application.py::test_native_thread_acquisition_failure_closes_unowned_loop tests/integration/deploy/test_installed_service_loop.py::test_listener_interrupted_start_before_identity_retains_native_thread
```

Exit 1, `2 failed, 1 passed, 3 warnings in 0.54s`. Both pending native threads falsely
reported `closed == True`; genuine native acquisition failure was already terminal and
remains covered. Fault-injection gates are released in `finally`. No scheduling sleeps
are used by the new bootstrap regressions.

## Focused GREEN and verification iteration

After implementing both fixes:

```sh
.venv/bin/pytest -q tests/unit/deploy/test_service_application.py::test_interrupted_thread_start_before_identity_retains_native_thread tests/unit/deploy/test_service_application.py::test_native_thread_acquisition_failure_closes_unowned_loop tests/unit/deploy/test_service_application.py::test_admitted_request_cannot_complete_successfully_after_lifespan_failure tests/integration/deploy/test_installed_service_loop.py::test_lifespan_failure_prevents_admitted_http_success tests/integration/deploy/test_installed_service_loop.py::test_listener_interrupted_start_before_identity_retains_native_thread
```

Exit 0: `6 passed, 1 warning in 0.20s`.

During development an initial combined patch was rejected due to an import-context
mismatch. A subsequent intermediate collection attempt occurred before the helper was
present and exited 4 with the missing-helper ImportError. Applying the matching source
patch resolved it before the GREEN run above; it was not a behavioral RED result.

The first broad run was `2 failed, 86 passed, 2 warnings in 1.03s`: one test had the stale
success expectation described above; another showed that admission closure had been
unnecessarily conflated with failure at request completion. Kept the completion gate on
actual failure/lifespan termination and preserved ordinary admitted completion. Initial
Ruff found four constant-`getattr` test-hook accesses; explicit typed test casts fixed
those. Strict mypy passed. Added the blocked-send teardown regression and formatted the
four files before the final full run.

## Final fresh verification

```sh
.venv/bin/pytest -q tests/unit/deploy/test_service_application.py tests/integration/deploy/test_installed_service_loop.py tests/integration/deploy/test_deploy_review_06c461a_regressions.py::test_bootstrap_container_exports_installed_phase1_application_factory tests/integration/deploy/test_deploy_review_06c461a_regressions.py::test_installed_phase1_runtime_uses_repository_factory tests/integration/test_operational_runtime_composition.py::test_production_container_composes_operational_views_without_widening_health_ready
```

Exit 0:

```text
........................................................................ [ 80%]
.................                                                        [100%]
89 passed, 2 warnings in 1.25s
```

52 owner cases + 34 integration cases + 3 approved existing regressions. The two warnings
are the pre-existing LangChain pending-deprecation and pytest provider_routes rewrite
warnings. No thread-exception or unawaited-coroutine warnings remain. No skips/deselections.

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/deploy/service_application.py apps/core/src/tuntun_core/deploy/runtime_control.py tests/unit/deploy/test_service_application.py tests/integration/deploy/test_installed_service_loop.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/deploy/service_application.py apps/core/src/tuntun_core/deploy/runtime_control.py tests/unit/deploy/test_service_application.py tests/integration/deploy/test_installed_service_loop.py
git diff --check -- apps/core/src/tuntun_core/deploy/service_application.py apps/core/src/tuntun_core/deploy/runtime_control.py tests/unit/deploy/test_service_application.py tests/integration/deploy/test_installed_service_loop.py
```

All exit 0: `All checks passed!`, `4 files already formatted`, whitespace check silent.

```sh
MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --strict --follow-imports=silent apps/core/src/tuntun_core/deploy/service_application.py apps/core/src/tuntun_core/deploy/runtime_control.py tests/unit/deploy/test_service_application.py tests/integration/deploy/test_installed_service_loop.py
```

Exit 0:

```text
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
Success: no issues found in 4 source files
```

## Remaining review boundaries

The emission check authorizes a write at one definite health observation; bytes already
authorized or being sent cannot be retroactively withdrawn if failure occurs afterward.
It deliberately does not hold the application lock across blocking I/O. The thread
registry dependency and conservative wait for ambiguous acquisition are documented above.
Root owns the final artifact regeneration and review. This repair does not claim full
project completion, installed owner transport, Edge/WSS integration or home validation.
