# PTT cleanup ownership repair report

Date: 2026-09-20

## Status

Implemented the bounded cleanup ownership repair in
`apps/core/src/tuntun_core/adapters/reachy/production_ptt.py` and added the
offline managed integration matrix in
`tests/integration/test_managed_reachy_ptt_cleanup.py`.

`ReachyA05TalkRuntime` now owns one retained task for ordered live-provider
finalization, Reachy bridge close, and live PTT safety-binding exit. Caller
cancellation is recorded while the owner is shielded and joined. Result
precedence is the pre-cleanup operation error, then caller cancellation received
during cleanup, then cleanup failure. Secondary cleanup details use fixed notes
and do not include provider, bridge, or binding exception text.

If `asyncio.create_task` rejects the cleanup owner, the never-started coroutine
is closed and a fresh coroutine is placed in a direct `asyncio.Task` on the
running loop. That task is joined, while the original creation rejection remains
a sanitized `ReachyTalkError` so the operation cannot report success.

## RED evidence

Command, before editing production source:

```sh
PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/python -m pytest -q tests/integration/test_managed_reachy_ptt_cleanup.py
```

Result: exit 1, `1 failed, 1 warning in 0.53s`.

The event-gated managed reproduction cancelled the caller after the real
`OpenAITurnTransport` entered provider `close()`. The assertion that later
safety cleanup had not run failed because `bridge.final_safety_receipt` was
already populated while `client.closed` was still false. This is the expected
ownership failure: cancellation interrupted the provider stage and the real
OpenAI finalizer advanced through session cancellation without completing the
provider close.

## GREEN evidence

Focused RED-to-GREEN command after the source repair:

```sh
PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/python -m pytest -q tests/integration/test_managed_reachy_ptt_cleanup.py
```

Result: exit 0, `1 passed, 1 warning in 0.30s`.

Expanded integration and existing runtime regression command during development:

```sh
PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/python -m pytest -q tests/integration/test_managed_reachy_ptt_cleanup.py tests/unit/poc/test_reachy_a05_talk_runtime.py
```

Result: exit 0, `20 passed, 1 warning in 3.61s`.

Final required scoped regression command:

```sh
PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/python -m pytest -q tests/integration/test_managed_reachy_ptt_cleanup.py tests/unit/poc/test_reachy_a05_talk_runtime.py tests/unit/poc/test_openai_poc_voice.py tests/unit/poc/test_managed_live_cloud_runtime.py tests/unit/reachy/test_live_ptt_safety_authority.py
```

Fresh final result: exit 0, `79 passed, 1 warning in 3.48s`.

The one warning in each pytest run is the existing LangChain pending-deprecation
warning for `allowed_objects` from the installed `langgraph` package.

Scoped lint and format commands:

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/reachy/production_ptt.py tests/integration/test_managed_reachy_ptt_cleanup.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/reachy/production_ptt.py tests/integration/test_managed_reachy_ptt_cleanup.py
```

Results: exit 0, `All checks passed!`; exit 0, `2 files already formatted`.

Strict production type check:

```sh
PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/reachy/production_ptt.py
```

Result: exit 0, `Success: no issues found in 1 source file`. Mypy also emitted
the non-diagnostic note that configured sections for `LocalAuthentication`,
`Quartz`, and `Security` were unused for this scoped invocation.

## Coverage and self-review

The integration module uses the real managed wrapper,
`ReachyA05TalkRuntime`, `OpenAITurnTransport`, `_OpenAITurnFinalizer`, and
`ReachyLivePttSafetyAuthority`. Only SSH connect/bridge, the completed
supervisor, provider client, session/context repositories, and outer production
runtime are in-memory boundaries. The repository state is the private synthetic
ACTIVE fixture.

Event-gated cases cover:

- caller cancellation while provider close is pending, including repeated
  cancellation;
- repeated cancellation during the later bridge-close and safety-release
  stages, including proof that authority release has not happened early;
- provider-internal close failure and provider-internal `CancelledError`;
- an existing operation failure combined with provider cleanup failure or
  cancellation, preserving the original exception and sanitized notes;
- bridge and safety-release failures while all remaining stages still run;
- cleanup task-factory rejection, fresh direct-task ownership, joined cleanup,
  and fail-closed result;
- single provider close, terminal session state, complete bridge safety receipt,
  binding release, context close, container stop, and no remaining live cleanup
  task.

The source change stays at the turn resource owner and introduces no retry,
deadline, readiness, Stop-receipt, provider, schema, or hardware policy.

## Limitations

This is deterministic offline lifetime and ordering evidence. It makes no claim
about physical Reachy Stop, spoken Stop, real OpenAI socket behavior, installed
admission/rehearsal, full hardware readiness, or Phase 1 readiness. No network,
listener, real database, secret, Keychain, provider, hardware, install, staging,
commit, or other git mutation was used.

## Independent-review repairs

The two Important findings in `ptt-cleanup-task-1-review.md` were reproduced and
repaired on 2026-09-20.

The result combiner now adds exactly one adapter-owned fixed note,
`additional Reachy turn cleanup failure`, to an earlier primary. It does not
copy cleanup exception type names or any cleanup `__notes__`. Focused coverage
uses both provider-internal `CancelledError` and an arbitrary `BaseException`
with a synthetic note, preserves the original operation exception object, and
proves the marker is absent from both the primary notes and formatted traceback.

Cleanup-owner creation now sanitizes ordinary `Exception` rejection to
`ReachyTalkError`, but retains exact non-`Exception` control-flow objects. The
fresh direct task still owns and completes cleanup before the retained
`CancelledError`, `KeyboardInterrupt`, or `SystemExit` is returned for
propagation. The direct-task construction rejection branch likewise does not
replace a retained control-flow rejection with an ordinary application error.

The initial managed cancellation regression was also refactored to use the
shared `_start_case` and `_drain_case` fixture helpers.

Focused RED command before the repair:

```sh
PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/python -m pytest -q tests/integration/test_managed_reachy_ptt_cleanup.py -k 'never_copies_provider_owned_exception_notes or control_rejection_preserves_exact_identity'
```

Result: exit 1, `5 failed, 11 deselected, 1 warning in 0.76s`. The two note
cases exposed the synthetic marker and provider exception class in primary
notes; the three creation-rejection cases each returned `ReachyTalkError`
instead of the injected control-flow object.

Focused GREEN command after the repair:

```sh
PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/python -m pytest -q tests/integration/test_managed_reachy_ptt_cleanup.py -k 'never_copies_provider_owned_exception_notes or control_rejection_preserves_exact_identity'
```

Result: exit 0, `5 passed, 11 deselected, 1 warning in 0.60s`.

Complete integration-module verification:

```sh
PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/python -m pytest -q tests/integration/test_managed_reachy_ptt_cleanup.py
```

Result: exit 0, `16 passed, 1 warning in 2.63s`.

Fresh covering-suite verification:

```sh
PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/python -m pytest -q tests/integration/test_managed_reachy_ptt_cleanup.py tests/unit/poc/test_reachy_a05_talk_runtime.py tests/unit/poc/test_openai_poc_voice.py tests/unit/poc/test_managed_live_cloud_runtime.py tests/unit/reachy/test_live_ptt_safety_authority.py
```

Result: exit 0, `84 passed, 1 warning in 3.80s`. The warning remains the same
pre-existing LangChain pending-deprecation warning.

Fresh static verification:

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/reachy/production_ptt.py tests/integration/test_managed_reachy_ptt_cleanup.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/reachy/production_ptt.py tests/integration/test_managed_reachy_ptt_cleanup.py
PYTHONPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/reachy/production_ptt.py
```

Results: exit 0, `All checks passed!`; exit 0,
`2 files already formatted`; exit 0,
`Success: no issues found in 1 source file`. Mypy repeated the non-diagnostic
unused-config-section note recorded above.
