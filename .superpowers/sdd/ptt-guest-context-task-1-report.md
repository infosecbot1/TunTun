# Task 1: provider-free guest context lifecycle repair

Status: DONE_WITH_CONCERNS (current-schema ownership witness limitation below).
No commits, staging, installs, network, listeners, real database/Keychain/provider/hardware access.

## Implemented scope

- Added exact nonzero-UUID `GuestVoiceContextAdmission`, SQL-only `open_context`, and `abort_context` to `SqlGuestVoiceSessions`.
- Installed admission now opens a durable context, checks exact household/device/context admission bindings, runs unchanged real consent validation, and aborts that context on failures. It never calls turn open/finish/cancel for local consent. Removed the obsolete ceremony turn UUID factory.
- `_manager_context_opened` is set immediately after successful real manager admission. Contexts closed before first voice never request an unknown manager context end; after real voice, the existing context handler path runs exactly once.
- SQL insertion ownership is recorded before commit. Failed or cancelled context open runs joined/shielded terminalization while its lock remains held and preserves the original exception. Its pre-publication write uses the staged `opened_at`/initial `last_activity_at` timestamp witness as well as exact scope/state/anonymous binding.
- Context close/abort reject an active physical turn belonging to the wrapper/exact context; unrelated manager activity cannot strand its SQL context. A rejected second real voice open preserves the first active voice owner. Failure of the first real voice persistence operation still cancels through the real manager/coordinator/bound safety path and terminalizes the existing SQL context.
- The shared terminalization helper now propagates cancellation/control-flow exceptions for close/abort callers. After independent review, the observer captures every owned-task BaseException as a result and applies propagation policy in its observing caller; see the review fix below.
- SessionManager, TurnCoordinator, ReachyLivePttSafetyAuthority, schema, public wire contracts, installed state, provider policies, and dependencies were not edited.

## Test construction and coverage

New integration module owns a private temporary SQLCipher fixture. It calls production `create_sqlcipher_engine`, upgrades Alembic to `head`, asserts the qualified connection, nonempty cipher version, and exact migration heads. Synthetic household/device and fixture-only keys are the only database material. Each async runtime closes its UOW factory; engine fixture disposes all connections and asserts the SQLCipher registry is released.

Full installed admission uses real SqlGuestVoiceSessions, SessionManager, TurnCoordinator, ReachyLivePttSafetyAuthority, SqlLocalGuestDisclosurePresentationWriter, LocalGuestDisclosureCollector, GuestSessionConsentService, GuestCloudConsentBootstrapService, real HMAC signing/audit services, and real SQL repositories. Only human presentation/response input and in-memory budget are substituted. Assertions cover three exact durable purpose consent receipts, no physical turn/budget/safety block during admission, decline, scope mismatch, existing same-scope row preservation, idempotent pre-voice close, active-wrapper reentry rejection, and active/busy ownership boundaries.

Cancellation test wraps the real AsyncUnitOfWork.commit: first commit completes then stalls before returning to open; caller cancellation starts owned abort; the second real commit stalls in cleanup; another caller cancellation must not detach cleanup; release allows the original cancellation to propagate with durable cancelled state. Every gated task drains in finally.

Additional real-SQL tests cover rollback followed by differently stamped replacement insertion; ordinary actual first voice with synthetic external bridge-bound receipt; unbound actual finish still failing into SAFETY_BLOCKED; owned turn rejection for close/abort; unrelated active physical context both before and after earlier real voice registration; rejected second voice preserving its first physical owner; internal close/abort commit cancellation; and first actual voice commit failure cleaning both SQL and physical owners.

Unit tests update session fakes to context-only admission and make all turn methods raise if called. Coverage retains timeout, revoked evidence, cleanup failures, cancellation and process-control propagation, and adds malformed exact context bindings, invalid abort results, missing structural ports, repeated cancellation during awaited abort, and exact UUID validation.

## Exact RED evidence

All commands ran in `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition` using its existing `.venv`.

1. Before production edits:

   `.venv/bin/pytest -q tests/integration/test_installed_guest_context_lifecycle.py`

   Exit 1: **1 failed, 1 warning in 0.82s**. `test_real_installed_consent_keeps_context_without_physical_turn` failed at actual `InstalledGuestLiveAdmissionService.admit()` with `PermissionError: installed_guest_cloud_admission_unavailable`; the existing implementation tried the unbound physical ceremony finish. The diagnostic report/script independently records the actual coordinator safety failures underlying that sanitized boundary.

2. After initial context-only implementation, before witness/unrelated-owner corrections:

   `.venv/bin/pytest -q tests/integration/test_installed_guest_context_lifecycle.py`

   Exit 1: **3 failed, 10 passed, 1 warning in 4.55s**. Replacement-row test observed `cancelled` instead of `active`; unrelated-active close/abort both raised `live_voice_turn_active` instead of terminalizing their owned SQL context.

3. Before active-second-turn/internal-cancellation corrections:

   `.venv/bin/pytest -q tests/integration/test_installed_guest_context_lifecycle.py -k 'rejected_second_voice or internal_commit_cancellation'`

   Exit 1: **3 failed, 13 deselected, 1 warning in 0.90s**. Rejected second voice incorrectly cancelled its first turn's SQL row; internal close and abort commit cancellation both failed to propagate CancelledError.

## Exact GREEN evidence

Initial unchanged full installed consent regression after implementation:

`.venv/bin/pytest -q tests/integration/test_installed_guest_context_lifecycle.py`

Exit 0: **1 passed, 1 warning in 0.79s**.

Intermediate legacy/unit validation:

`.venv/bin/pytest -q tests/unit/poc/test_installed_live_cloud_admission.py tests/integration/test_live_voice_sql_sessions.py`

Exit 0: **58 passed, 1 warning in 1.91s**.

Expanded cancellation/ownership and unit coverage:

`.venv/bin/pytest -q tests/integration/test_installed_guest_context_lifecycle.py tests/integration/test_live_voice_sql_sessions.py tests/unit/poc/test_installed_live_cloud_admission.py`

Exit 0: **93 passed, 1 warning in 6.65s**.

Pre-review integrated focused matrix (including additional first-voice failure and previous-voice/unrelated-manager cases):

```sh
.venv/bin/pytest -q tests/integration/test_installed_guest_context_lifecycle.py tests/integration/test_live_voice_sql_sessions.py tests/unit/poc/test_installed_live_cloud_admission.py tests/unit/poc/test_installed_live_cloud_production.py tests/unit/poc/test_installed_live_cloud_context.py tests/unit/poc/test_installed_live_cloud_composer_state.py tests/integration/test_session_exclusivity.py tests/integration/test_turn_cancellation.py tests/integration/test_turn_lifecycle.py tests/unit/reachy/test_stop_loop.py tests/unit/reachy/test_live_ptt_safety_authority.py
```

Exit 0: **261 passed, 1 warning in 8.48s**.

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/bootstrap/live_voice.py apps/core/src/tuntun_core/bootstrap/installed_live_cloud.py tests/unit/poc/test_installed_live_cloud_admission.py tests/integration/test_installed_guest_context_lifecycle.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/bootstrap/live_voice.py apps/core/src/tuntun_core/bootstrap/installed_live_cloud.py tests/unit/poc/test_installed_live_cloud_admission.py tests/integration/test_installed_guest_context_lifecycle.py
env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/mypy --strict --follow-imports=silent apps/core/src/tuntun_core/bootstrap/live_voice.py apps/core/src/tuntun_core/bootstrap/installed_live_cloud.py
git diff --check -- apps/core/src/tuntun_core/bootstrap/live_voice.py apps/core/src/tuntun_core/bootstrap/installed_live_cloud.py tests/unit/poc/test_installed_live_cloud_admission.py tests/integration/test_installed_guest_context_lifecycle.py
```

All exit 0: Ruff all checks passed; 4 files already formatted; mypy success, no issues in 2 source files; scoped diff whitespace check clean. Initial lint runs caught long SQL literals; those were split and final lint rerun passed.

## Warnings and bounded concerns

- Every pytest run emitted the inherited `LangChainPendingDeprecationWarning` from langgraph's `JsonPlusSerializer`: future `allowed_objects` default changes. No new runtime warnings.
- Mypy emitted only inherited `pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']`.
- Current schema has no separate insertion ownership token. The pre-publication timestamp witness protects differently stamped replacements. It cannot distinguish an arbitrary external writer recreating the exact same ID, scope, anonymous state, opened timestamp, and initial activity timestamp. Root explicitly accepted this bounded current-schema witness after checking the production writers and prohibited schema redesign in this task.
- This is an offline rehearsal of provider-free local consent and physical safety ownership. It does not claim real provider, network, installed database, or Reachy hardware validation.

## Independent review fix: owned-task outcome capture

The independent reviewer confirmed two observer defects: raising SystemExit/KeyboardInterrupt inside its separately scheduled owned task can stop the event loop before its parent observes cleanup, and the positive `caller.cancelling()` count may describe an already handled cancellation, wrongly replacing an owned operation's original CancelledError with the shield proxy's empty cancellation.

Fixed both within the existing helper: a nested `capture_outcome` coroutine catches BaseException and returns `(result, owned_error)` from the owned task. The observer joins that task under shielding, remembers only freshly delivered caller cancellation, and then applies propagation policy in the caller. Cleanup originating process-control exceptions therefore cannot escape the event loop from the owned task, and old caller cancellation counts are irrelevant. No manager/coordinator/safety methods changed.

Added three regression cases in the existing new SQLCipher module. Both process-control cases use a separate `asyncio.run` loop to contain a possible regression; they call real `open_context` and real SQL commits, inject the original commit error followed by SystemExit or KeyboardInterrupt from the cleanup commit, and assert original primary identity, explicit cleanup-failure note, two completed commits, cancelled durable row, idle coordinator, no pending owned task, and closed UOW. The third case catches a previous caller cancellation without clearing its count, then asserts exact identity of an internal close commit cancellation.

Exact RED:

`.venv/bin/pytest -q tests/integration/test_installed_guest_context_lifecycle.py -k 'process_control or handled_caller_cancellation'`

Exit 1: **3 failed, 20 deselected, 1 warning in 0.86s**. Both process-control errors escaped the observing caller/loop, and the cancellation identity was replaced by `CancelledError()`.

Exact GREEN, same command after the fix:

Exit 0: **3 passed, 20 deselected, 1 warning in 0.97s**. Final rerun after formatting/static fixes: **3 passed, 20 deselected, 1 warning in 0.77s**.

`.venv/bin/pytest -q tests/integration/test_installed_guest_context_lifecycle.py`

Exit 0: **23 passed, 1 warning in 6.21s**. As root requested, no broad matrix was rerun by this implementer after the review fix; root owns that integration verification.

The exact Ruff check, format check, scoped diff check, and strict mypy commands above were rerun after the fix and all exited 0. Mypy initially flagged reusing the name `error` outside an except block; renamed the returned error `owned_error`. Ruff initially requested `contextlib.suppress` in the handled-cancellation fixture; updated it. Final results: all Ruff checks passed, 4 files already formatted, scoped diff check clean, no mypy issues in 2 source files, only the inherited unused platform-config note.

Files frozen after this update. No outstanding observer review findings; the bounded schema witness limitation remains documented above.

## Final source hashes after review fix

```
7d0c30123d7f3e105a2f66cf383a1a6f17ac7749661841e35ab0a1416e0c44e7  apps/core/src/tuntun_core/bootstrap/live_voice.py
0ffd0caeb1e100a8d96f557e15087da0b4c86bbda2f8fc2cffa8c5c579a2cf24  apps/core/src/tuntun_core/bootstrap/installed_live_cloud.py
2fec21c84022be14e4a1008904bd0bd06befa02a2ab8388060127a30c8998fd2  tests/unit/poc/test_installed_live_cloud_admission.py
2a380446f1dadfb69a3efa7887f51ef6b634a35b9fc620b44ff46bf86ffdb760  tests/integration/test_installed_guest_context_lifecycle.py
```
