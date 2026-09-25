# Task 4 authenticated-session snapshot prerequisite report

## Outcome

Implemented the channel-owned immutable current-session observation required by
`.superpowers/sdd/current-session-snapshot-brief.md`. This is only a process-local Core
authority prerequisite. It does not activate a camera, model, face recognition, provider,
hardware, or a public/wire API.

No staging, commit, install, deployment, external network, real database, Keychain, model
asset, camera, or hardware operation was performed. The branch HEAD remained
`f779ee813929fdcf142d4adc681d2704c83f3a09`, and `git diff --cached --name-only` remained
empty.

## Files changed

- `apps/core/src/tuntun_core/adapters/reachy/current_session.py`
  - Replaced the private current-session wrapper with the public-internal frozen, slotted,
    identity-only `CurrentReachySessionSnapshot` (`eq=False`).
  - Added `snapshot()` and exact-type/identity `revalidate()`.
  - Rotated the snapshot identity only when the same session republishes after synchronous
    readiness withdrawal.
  - Exported the snapshot type through `__all__`.
- `tests/integration/reachy/test_production_composition.py`
  - Added real-channel snapshot authority tests adjacent to the existing channel cases.
  - Extended the existing drain/final-stop and withdrawal/replacement cases without changing
    their signed-exchange assertions.
- `.superpowers/sdd/current-session-snapshot-report.md`
  - This report.

No plan checkbox or checkpoint/review artifact was edited.

## TDD evidence

### RED

Command:

```sh
.venv/bin/python -m pytest tests/integration/reachy/test_production_composition.py -k 'current_session or current_authenticated_session' -q --tb=short
```

This was run after test edits and before any production edit. Exact output:

```text
.FFFFF.FFF                                                               [100%]
=================================== FAILURES ===================================
_ test_current_session_snapshot_withdrawal_is_irreversible_across_same_object_republish _
tests/integration/reachy/test_production_composition.py:720: in test_current_session_snapshot_withdrawal_is_irreversible_across_same_object_republish
    before = await channel.snapshot()
                   ^^^^^^^^^^^^^^^^
E   AttributeError: 'CurrentReachySessionChannel' object has no attribute 'snapshot'
____ test_current_session_snapshot_requires_exact_channel_owned_observation ____
tests/integration/reachy/test_production_composition.py:741: in test_current_session_snapshot_requires_exact_channel_owned_observation
    from tuntun_core.adapters.reachy.current_session import (
E   ImportError: cannot import name 'CurrentReachySessionSnapshot' from 'tuntun_core.adapters.reachy.current_session' (/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/reachy/current_session.py)
____ test_current_session_snapshot_survives_rejected_publication_and_clear _____
tests/integration/reachy/test_production_composition.py:785: in test_current_session_snapshot_survives_rejected_publication_and_clear
    snapshot = await channel.snapshot()
                     ^^^^^^^^^^^^^^^^
E   AttributeError: 'CurrentReachySessionChannel' object has no attribute 'snapshot'
____ test_current_session_snapshot_is_replaced_across_authority_transitions ____
tests/integration/reachy/test_production_composition.py:812: in test_current_session_snapshot_is_replaced_across_authority_transitions
    published = await channel.snapshot()
                      ^^^^^^^^^^^^^^^^
E   AttributeError: 'CurrentReachySessionChannel' object has no attribute 'snapshot'
_ test_current_session_channel_shutdown_drain_blocks_ordinary_exchange_and_publish _
tests/integration/reachy/test_production_composition.py:855: in test_current_session_channel_shutdown_drain_blocks_ordinary_exchange_and_publish
    snapshot = await channel.snapshot()
                     ^^^^^^^^^^^^^^^^
E   AttributeError: 'CurrentReachySessionChannel' object has no attribute 'snapshot'
_ test_current_session_channel_allows_in_flight_stop_all_to_finish_after_drain _
tests/integration/reachy/test_production_composition.py:933: in test_current_session_channel_allows_in_flight_stop_all_to_finish_after_drain
    snapshot = await channel.snapshot()
                     ^^^^^^^^^^^^^^^^
E   AttributeError: 'CurrentReachySessionChannel' object has no attribute 'snapshot'
__ test_current_session_invalidates_in_flight_stop_after_authority_withdrawal __
tests/integration/reachy/test_production_composition.py:966: in test_current_session_invalidates_in_flight_stop_after_authority_withdrawal
    snapshot = await channel.snapshot()
                     ^^^^^^^^^^^^^^^^
E   AttributeError: 'CurrentReachySessionChannel' object has no attribute 'snapshot'
__ test_current_session_invalidates_in_flight_stop_after_session_replacement ___
tests/integration/reachy/test_production_composition.py:1000: in test_current_session_invalidates_in_flight_stop_after_session_replacement
    snapshot = await channel.snapshot()
                     ^^^^^^^^^^^^^^^^
E   AttributeError: 'CurrentReachySessionChannel' object has no attribute 'snapshot'
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

.venv/lib/python3.12/site-packages/_pytest/config/__init__.py:833
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/_pytest/config/__init__.py:833: PytestAssertRewriteWarning: Module already imported so cannot be rewritten; tests.fixtures.provider_routes
    self.import_plugin(import_spec)

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ============================
FAILED tests/integration/reachy/test_production_composition.py::test_current_session_snapshot_withdrawal_is_irreversible_across_same_object_republish
FAILED tests/integration/reachy/test_production_composition.py::test_current_session_snapshot_requires_exact_channel_owned_observation
FAILED tests/integration/reachy/test_production_composition.py::test_current_session_snapshot_survives_rejected_publication_and_clear
FAILED tests/integration/reachy/test_production_composition.py::test_current_session_snapshot_is_replaced_across_authority_transitions
FAILED tests/integration/reachy/test_production_composition.py::test_current_session_channel_shutdown_drain_blocks_ordinary_exchange_and_publish
FAILED tests/integration/reachy/test_production_composition.py::test_current_session_channel_allows_in_flight_stop_all_to_finish_after_drain
FAILED tests/integration/reachy/test_production_composition.py::test_current_session_invalidates_in_flight_stop_after_authority_withdrawal
FAILED tests/integration/reachy/test_production_composition.py::test_current_session_invalidates_in_flight_stop_after_session_replacement
8 failed, 2 passed, 20 deselected, 2 warnings in 0.40s
```

The failures were the expected missing type/API failures, not fixture or setup failures.

### GREEN

Same focused command after the minimal production edit. Exact output:

```text
..........                                                               [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

.venv/lib/python3.12/site-packages/_pytest/config/__init__.py:833
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/_pytest/config/__init__.py:833: PytestAssertRewriteWarning: Module already imported so cannot be rewritten; tests.fixtures.provider_routes
    self.import_plugin(import_spec)

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
10 passed, 20 deselected, 2 warnings in 0.18s
```

## Requirement coverage

- Snapshot shape: frozen, slotted, `eq=False`, exact `device_id` and session identity.
- Capture unavailable before publication, after matching clear, after authority withdrawal, and
  during drain.
- Field mutation raises `FrozenInstanceError`.
- Revalidation rejects a non-exact type with the exact required `TypeError` text.
- Structurally identical fabricated snapshots and snapshots from another channel are rejected.
- Wrong-device/wrong-session publication and clear failures do not invalidate the valid snapshot.
- Matching clear invalidates the prior snapshot; republishing the same object produces a new one.
- Publication-generation reopen with the same object produces a new snapshot and invalidates the
  previous one.
- Authority withdrawal/reopen and different-session replacement invalidate old snapshots.
- Synchronous readiness withdrawal permanently stales the previous observation across same-object
  republication; a no-op republish while already ready preserves the current snapshot identity.
- Drain blocks snapshot capture/revalidation while both the already-supported immediate final stop
  and in-flight final stop remain successful.
- Existing in-flight exchange rejection after authority withdrawal/session replacement remains
  asserted.
- No production hooks or wall-clock sleeps were added.

## Full verification

### Focused behavior

```text
10 passed, 20 deselected, 2 warnings in 0.18s
```

### Production-composition, WSS lifecycle, foundation contract, and guest disclosure contract

Command:

```sh
.venv/bin/python -m pytest tests/integration/reachy/test_production_composition.py tests/integration/reachy/test_wss_lifecycle.py tests/contract/reachy/test_foundation_reachy_port.py tests/contract/reachy/test_guest_disclosure_transport.py -q --tb=short
```

The first sandboxed run produced `184 passed, 3 failed, 3 warnings`; all three failures were
`PermissionError: [Errno 1]` from the sandbox blocking the existing tests' ephemeral
`127.0.0.1:0` WebSocket bind. The exact failing cases were:

- `test_websockets_dependency_pin_for_live_wss`
- `test_reachy_client_run_retries_live_websockets_invalid_message_eof_without_tls_signal[missing_client_certificate]`
- `test_reachy_client_run_retries_live_websockets_invalid_message_eof_without_tls_signal[wrong_client_ca]`

The identical command was rerun with permission only for the existing localhost bind. It did not
contact an external network or real system. Final output:

```text
........................................................................ [ 38%]
........................................................................ [ 77%]
...........................................                              [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

.venv/lib/python3.12/site-packages/_pytest/config/__init__.py:833
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/_pytest/config/__init__.py:833: PytestAssertRewriteWarning: Module already imported so cannot be rewritten; tests.fixtures.provider_routes
    self.import_plugin(import_spec)

apps/edge/src/tuntun_edge/audio/converter.py:4
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/edge/src/tuntun_edge/audio/converter.py:4: DeprecationWarning: 'audioop' is deprecated and slated for removal in Python 3.13
    import audioop

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
187 passed, 3 warnings in 4.20s
```

Warnings were not suppressed:

- Existing `LangChainPendingDeprecationWarning` for `allowed_objects`.
- Existing pytest `PytestAssertRewriteWarning` for `tests.fixtures.provider_routes`.
- Existing Python `audioop` deprecation warning from the edge audio converter.

### Static and source checks

```text
$ .venv/bin/python -m ruff check apps/core/src/tuntun_core/adapters/reachy/current_session.py tests/integration/reachy/test_production_composition.py
All checks passed!

$ .venv/bin/python -m ruff format --check apps/core/src/tuntun_core/adapters/reachy/current_session.py tests/integration/reachy/test_production_composition.py
2 files already formatted

$ .venv/bin/python -m mypy --strict apps/core/src/tuntun_core/adapters/reachy/current_session.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 1 source file

$ .venv/bin/python -m compileall -q apps/core/src/tuntun_core/adapters/reachy/current_session.py tests/integration/reachy/test_production_composition.py
[exit 0, no output]

$ git diff --check
[exit 0, no output]
```

The mypy configuration note is reported unchanged and was not suppressed.

## Exact hashes

SHA-256:

```text
36ef7c6752fc833c0f639b0e3724ff77996967171e3c8a70b65fbafe304b6b28  /private/tmp/tuntun-session-snapshot-before.YfqEha/current_session.py
c32f659a63067209f465055aae9b7d19f5d9c6d34aeb3226f7a247cd72087711  apps/core/src/tuntun_core/adapters/reachy/current_session.py
cfc6aedee0afc2f97869613ee2ac2fbaec4e61a5efb154c5eca7653f73651a82  /private/tmp/tuntun-session-snapshot-before.YfqEha/test_production_composition.py
153a7138ebc2369167668dd22c44ced5e03ec69919dadddc25929be41c2177f7  tests/integration/reachy/test_production_composition.py
```

The pre-task copies were read only and were not overwritten.

## Self-review

- The snapshot is the channel's actual current object; revalidation uses `is`, never structural
  equality, device-only matching, a caller generation, or lease semantics.
- `eq=False` and frozen/slots semantics make accidental structural equivalence or mutation unable
  to confer authority.
- All capture and revalidation checks occur under the channel lock. Exact-type validation happens
  before lock acquisition and returns the required type error independent of channel state.
- Same-object republication rotates identity only after readiness was synchronously withdrawn.
  Normal idempotent publication retains the current observation, as required.
- Clear, publication generation, authority withdrawal, replacement, and drain reuse the existing
  state transitions. `_generation`, signed exchange validation, shutdown, and final-stop behavior
  were not changed.
- The task-only diff against both pre-task copies contains only the specified production API and
  adjacent channel tests. Existing unrelated dirty changes, including the three prior edits later
  in the production-composition test file, remain preserved.

No implementation concern was found. Independent spec/quality review and root verification remain
owned by the main agent, as required by the brief.
