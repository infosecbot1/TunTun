# Installed application loop — Task 2 report

Status: implemented and focused checks passing; ready for independent task review and root's final combined verification. No commits, staging, dependencies, installs, real listeners, service subprocesses, provider calls, hardware, SSH, VPN, Keychain, or installed-data operations performed.

## Owned paths and behavior

- Modified `apps/core/src/tuntun_core/deploy/runtime_control.py`.
- Added `tests/integration/deploy/test_installed_service_loop.py` (28 cases).
- Added this report. Task 1 owner source/tests were not edited.

The real supervisor stores and starts `OwnedServiceApplication` before acquiring either listener. It stores each listener before start, checks owner health before each listener and status publication, rejects duplicate runtime starts without disturbing the live service, and routes HTTP factories/state through the shared owner loop. The readiness-only factory, status DTO, public health/protocol/probe payloads, and Edge WSS path remain unchanged.

Listener constructors no longer acquire sockets. Acquisition records ownership immediately and closes sockets on bind/listen/timeout/start failures. `request_stop()` closes admission to accepted sockets under a shared lock, shuts down and closes listening/accepted sockets without joining, and leaves unsuccessful cleanup owned. Runtime teardown orders owner admission closure, all listener stop requests, owner drain/shutdown, and listener joins with no timeout. References are released only for terminal owners. Cleanup attempts all acquired resources and adds secondary errors to the primary failure. A listener-start failure only requests transport stop locally, because a thread may already be running when start reports failure; its supervisor joins after application drain.

`run_forever()` supervises owner health. Signal installation and restoration are cleanup-protected, including partial installation/restoration failures. A listener target delayed until after socket release exits cleanly. Exceptional transport fallback sends are recorded by the listener thread and reported during cleanup instead of escaping unhandled.

## Offline test boundaries

All new integration cases use private `tmp_path` ReleaseLayout, injected fake socket factories/connections, fake storage and Reachy probes, and in-process threads/asyncio loops. The autouse fixture additionally blocks Keychain construction, SQLCipher engine creation, Reachy composition, LAN discovery, default runtime socket factory, DNS, create_connection, and real socket bind/connect/listen. Asyncio's intrinsic socketpair remains available. Only the three explicitly approved existing nodes were run; the apparently fake legacy runtime test that reaches Keychain was not run.

## TDD RED evidence before runtime source edits

Command (cwd is the isolated `live-cloud-production-composition` worktree throughout):

```text
.venv/bin/pytest -q tests/integration/deploy/test_installed_service_loop.py
```

Exact failure excerpts and terminal summary from the initial two-test run:

```text
FF                                                                       [100%]
___________________ test_supervisor_runs_once_only_lifespan ____________________
>           assert events == ["startup"]
E           AssertionError: assert [] == ['startup']
E             Right contains one more item: 'startup'
tests/integration/deploy/test_installed_service_loop.py:127: AssertionError
__________________ test_both_listeners_share_one_request_loop __________________
>           assert len(set(loops)) == 1
E           assert 2 == 1
E            +  where 2 = len({<_UnixSelectorEventLoop running=False closed=True debug=False>, <_UnixSelectorEventLoop running=False closed=True debug=False>})
tests/integration/deploy/test_installed_service_loop.py:147: AssertionError
FAILED tests/integration/deploy/test_installed_service_loop.py::test_supervisor_runs_once_only_lifespan
FAILED tests/integration/deploy/test_installed_service_loop.py::test_both_listeners_share_one_request_loop
2 failed, 1 warning in 0.39s
```

Both loop objects were retained by the test, so the distinct-loop result does not rely on reuse of numeric object IDs. A second run before source edits added failure-acquisition, duplicate-start and signal-setup cases and ended `10 failed, 1 warning in 0.44s`. After initial implementation the same command ended `10 passed, 1 warning in 0.38s`. Further coverage then reached `21 passed, 1 warning in 0.24s`.

## Incremental race/failure RED evidence

Root identified the late-started target/socket-release race. The initial deterministic reproduction called the stopped target directly and failed before the fix:

```text
.venv/bin/pytest -q tests/integration/deploy/test_installed_service_loop.py::test_stopped_listener_target_can_begin_after_socket_release
>       listener._serve()
apps/core/src/tuntun_core/deploy/runtime_control.py:730:
>       assert listening is not None
E       AssertionError
1 failed, 1 warning in 0.36s
```

The final regression was strengthened to defer the actual listener thread target with threading events until after `request_stop` has released the socket, then join and inspect captured exceptions.

The exceptional fallback-send regression failed before the listener thread boundary was fixed:

```text
.venv/bin/pytest -q tests/integration/deploy/test_installed_service_loop.py::test_transport_failure_does_not_escape_listener_thread
>       assert not unhandled
E       AssertionError: assert not [_thread._ExceptHookArgs(exc_type=<class 'RuntimeError'>, exc_value=RuntimeError('synthetic send failure'), ...)]
1 failed, 1 warning in 0.39s
```

Self-review found local listener rollback joining before app drain when Thread.start reports an error after the actual thread begins. The event/order regression failed before moving local rollback to nonjoining `request_stop()`:

```text
.venv/bin/pytest -q tests/integration/deploy/test_installed_service_loop.py::test_partial_thread_start_defers_join_until_application_stops
>       assert joined_while_healthy == [False]
E       assert [True, False] == [False]
E         At index 0 diff: True != False
E         Left contains one more item: False
1 failed, 1 warning in 0.53s
```

## Final GREEN evidence

Exact command:

```text
.venv/bin/pytest -q tests/integration/deploy/test_installed_service_loop.py tests/integration/deploy/test_deploy_review_06c461a_regressions.py::test_bootstrap_container_exports_installed_phase1_application_factory tests/integration/deploy/test_deploy_review_06c461a_regressions.py::test_installed_phase1_runtime_uses_repository_factory tests/integration/test_operational_runtime_composition.py::test_production_container_composes_operational_views_without_widening_health_ready
```

Output:

```text
...............................                                          [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

.venv/lib/python3.12/site-packages/_pytest/config/__init__.py:833
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/_pytest/config/__init__.py:833: PytestAssertRewriteWarning: Module already imported so cannot be rewritten; tests.fixtures.provider_routes
    self.import_plugin(import_spec)

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
31 passed, 2 warnings in 1.70s
```

Both warnings match the root's pre-existing safe regression baseline. Earlier new-suite-only runs showed only the LangChain pending warning.

```text
.venv/bin/ruff check apps/core/src/tuntun_core/deploy/runtime_control.py tests/integration/deploy/test_installed_service_loop.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/deploy/runtime_control.py tests/integration/deploy/test_installed_service_loop.py
2 files already formatted

.venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/deploy/runtime_control.py tests/integration/deploy/test_installed_service_loop.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
Success: no issues found in 2 source files

git diff --check -- apps/core/src/tuntun_core/deploy/runtime_control.py tests/integration/deploy/test_installed_service_loop.py
(exit 0; no output)
```

Mypy used repository `strict = true`. Initial lint/type checks found only test-side broad-exception/export/default-dict typing issues, all corrected before these final checks.

## Review hashes

```text
e71510e14909a53df88fd393042403fb483a828d31ff73b57bb05a1433727456  apps/core/src/tuntun_core/deploy/runtime_control.py
8089a6b24ea1e0a6e2fd3b5ff51133ac228fffdc30f48785ffd85662b6583dea  tests/integration/deploy/test_installed_service_loop.py
```

## Limits / concerns for review

- The full owner/new integration combination and independent reviews remain with root. This report does not claim whole-project validation.
- Runtime start is explicitly single-use, including after a failed start; a fresh runtime is required for another attempt. Stop is repeat-safe and serializes concurrent callers.
- Cooperative application cleanup intentionally may block. Listener thread joins have no fabricated timeout success.
- Static status DTO/file semantics remain unchanged; owner health is enforced at application admission and observed by the run loop. A TCP accept can precede propagation of app failure, but known-unhealthy HTTP dispatch is rejected.
- The custom serial buffered HTTP transport is still readiness/control-only. This prerequisite is not installed owner transport, real Edge WSS integration, or home-hardware validation.

## Reviewer-finding follow-up: nested failure preservation

The bounded review repair preserves the exact original exception while retaining nested
cleanup diagnostics. A shared diagnostic attachment helper snapshots a secondary
exception's notes before adding its identity and nested notes to the primary. Runtime
startup, listener startup, and cleanup aggregation use that helper. Listener serving now
records only the first transport failure and attaches a later connection-close failure as
secondary diagnostic context instead of overwriting the first failure.

Two deterministic regressions were added with the existing fake socket/application
boundaries. No real listeners or other external boundaries were used.

RED command before source edits:

```text
.venv/bin/pytest -q tests/integration/deploy/test_installed_service_loop.py::test_startup_failure_retains_all_nested_cleanup_diagnostics tests/integration/deploy/test_installed_service_loop.py::test_transport_failure_precedes_connection_close_failure
```

Expected failure excerpts and summary:

```text
assert "second listener close failure" in diagnostics
E assert 'second listener close failure' in "service cleanup failed: OSError('first listener close failure')"

with pytest.raises(RuntimeError, match="primary transport failure") as caught:
    runtime.stop()
E OSError: secondary connection close failure

2 failed, 1 warning in 0.38s
```

Focused GREEN rerun:

```text
..                                                                       [100%]
2 passed, 1 warning in 0.16s
```

Final combined verification command and result:

```text
.venv/bin/pytest -q tests/integration/deploy/test_installed_service_loop.py tests/integration/deploy/test_deploy_review_06c461a_regressions.py::test_bootstrap_container_exports_installed_phase1_application_factory tests/integration/deploy/test_deploy_review_06c461a_regressions.py::test_installed_phase1_runtime_uses_repository_factory tests/integration/test_operational_runtime_composition.py::test_production_container_composes_operational_views_without_widening_health_ready
.................................                                        [100%]
33 passed, 2 warnings in 0.95s
```

The two warnings are the same pre-existing LangChain pending-deprecation and pytest
already-imported assertion-rewrite warnings recorded above.

Final static verification:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/deploy/runtime_control.py tests/integration/deploy/test_installed_service_loop.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/deploy/runtime_control.py tests/integration/deploy/test_installed_service_loop.py
2 files already formatted

.venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/deploy/runtime_control.py tests/integration/deploy/test_installed_service_loop.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
Success: no issues found in 2 source files

git diff --check -- apps/core/src/tuntun_core/deploy/runtime_control.py tests/integration/deploy/test_installed_service_loop.py
(exit 0; no output)
```

The first strict mypy pass found one test-only `no-any-return` inference at the new fake
socket factory. An explicit `socket.socket` cast corrected the annotation; the fresh full
verification above is the final result.

Updated review hashes (superseding the earlier hashes in this report):

```text
5ff7c4645682f284c613b68b39f78e132a6aaf39a5a6548959096d18e45faa93  apps/core/src/tuntun_core/deploy/runtime_control.py
bd32948f73c647e1621e0f41982b9d81c87064bf3a851bac17b4a95c9d986404  tests/integration/deploy/test_installed_service_loop.py
```

Remaining concerns are unchanged: root still owns the combined final gate and review;
whole-project, installed owner transport, real Edge WSS, and home-hardware validation are
outside this bounded repair.
