# Guest disclosure ceremony: executed SQLCipher reproduction

Date: 2026-09-20. This audit changed only this report and the adjacent diagnostic script. It used the existing `.venv`, temporary SQLCipher storage, a synthetic household/device, `FakeClock`, and a fake budget reconciler. It did not use network, listeners, an installed database, Keychain, provider credentials, hardware, installs, or Git mutations. No production or test changes were made by this audit.

## Result

The ceremony mismatch in `ptt-offline-integration-gap.md` is reproduced with the real `SqlGuestVoiceSessions`, `SessionManager`, `TurnCoordinator`, and `ReachyLivePttSafetyAuthority`. An unbound ceremony opens successfully, but its normal finish fails three physical safety attempts. Durable storage terminalizes; in-memory physical ownership remains blocked.

Exact command, run from this worktree:

```sh
.venv/bin/python .superpowers/sdd/ptt_guest_ceremony_reproduction.py
```

Exit status: **0**, meaning every diagnostic assertion confirmed the defect and resource observations. This does **not** mean admission succeeded. The script explicitly expects the failing finish.

Captured output:

```json
{"cipher_version": "4.12.0 community", "migration_heads": ["0016_private_beta_child_trial_consent"], "qualified": true, "stage": "database"}
{"error": "context_session_unavailable", "stage": "context_without_turn"}
{"coordinator_state": "active", "sql_state": "active", "stage": "opened"}
{"error": "live_voice_session_persistence_required", "error_type": "PermissionError", "stage": "finish"}
{"budget_reconciliations": 1, "close_context_result": false, "context_end_notifications": 0, "coordinator_state": "safety_blocked", "inflight_manager_operations": 0, "manager_retains_ceremony": true, "next_turn_rejected": "safety_blocked", "pending_tasks": [], "safety_attempt_failures": ["reachy:error:ReachyLivePttSafetyError:1", "reachy:error:ReachyLivePttSafetyError:2", "reachy:error:ReachyLivePttSafetyError:3"], "sql_closed_at": "2026-09-20T12:00:01.000000Z", "sql_state": "cancelled", "stage": "after_cleanup"}
{"stage": "uow_closed", "worker_shutdown_complete": true}
{"registry_empty": true, "stage": "storage_released"}
{"stage": "diagnostic_complete", "temporary_directory_removed": true}
```

The diagnostic asserts `QualifiedSQLCipherConnection`, a nonempty SQLCipher version, and exact equality between the database's Alembic revision and the repository's current heads after `command.upgrade(config, "head")`. It does not import the globally named SQLite identity fixture. The temporary database is created under a private directory and disposed; its SQLCipher registry entry is gone before the temporary directory is removed.

| Resource/owner | Observed after finish failure |
| --- | --- |
| Durable guest session | `cancelled`; `closed_at` and activity timestamp written |
| SQL wrapper | Terminal; `close_context()` returns `False`; later `cancel()` is a no-op |
| Turn coordinator | `safety_blocked`; retains ceremony turn ID |
| Session manager | Retains ceremony admission; rejects a fresh context/turn with `safety_blocked` |
| Context-ended notification | Never invoked |
| Budget fake | One completed reconciliation; no provider attempts registered |
| Owned async operations | Zero inflight manager operations and no pending tasks |
| UOW worker/database connections | Explicitly shut down; SQLCipher registry empty |

## Root cause and current APIs

`InstalledGuestLiveAdmissionService.admit` (`apps/core/src/tuntun_core/bootstrap/installed_live_cloud.py:485`, `:517`) makes a ceremony turn with `sessions.open` and `sessions.finish`. `SqlGuestVoiceSessions.open` (`bootstrap/live_voice.py:91`) starts manager/coordinator ownership before inserting the durable guest row. `TurnCoordinator.finish` (`services/sessions/turn_coordinator.py:353`) always starts the full cancellation/safety barrier, even with no provider attempts or tracked tasks. Its safety retries call `reachy.stop_all(ceremony_turn_id)`.

`ReachyLivePttSafetyAuthority.stop_all` (`adapters/reachy/production_ptt.py:142`) requires an exact bound bridge for every non-null turn. This ceremony has no bridge. The rejection is correct for that physical-turn API. The actual runtime binds the bridge later in `_run_turn` (`production_ptt.py:401`), after admission.

The coordinator retains failed safety ownership by design. `SqlGuestVoiceSessions._fail_closed_after_turn` then attempts cancellation, which also fails because the coordinator is already blocked. `_terminalize_after_manager` still cancels the durable row and marks the wrapper terminal; it cannot end the manager context while `manager.active` is retained. The resulting `PermissionError("live_voice_session_persistence_required")` conceals the physical cause at the outer boundary; the content-free coordinator health record preserves all three `ReachyLivePttSafetyError` failures.

No existing public manager API opens a context without a physical turn:

- `SessionManager.open` (`services/sessions/manager.py:139`) always calls `TurnCoordinator.start`, then records the context as known.
- `active_context_lease` (`manager.py:107`) requires the exact active turn and `coordinator.accepts_results`; it cannot be used for provider-free disclosure.
- `end_context_session` (`manager.py:294`) ends only a known context and waits for its turn/leases to become idle. The diagnostic confirms a never-opened context raises `context_session_unavailable`.

The local disclosure/consent services do not require that manager context:

- `SqlLocalGuestDisclosurePresentationWriter._persist` (`adapters/sqlcipher/local_guest_disclosure.py:168`) checks the durable session's exact household/device, active state, null speaker, null close timestamp, and non-revoked Reachy device.
- `GuestCloudConsentBootstrapService.accept_session_cloud` (`services/identity/guest_cloud_consent.py:107`) delegates to the guest consent service and presentation/response ports.
- `GuestSessionConsentService.issue_challenge` and `accept_challenge` (`services/identity/consent.py:610`, `:667`) use the UOW's SQL sessions and disclosure/consent repositories.
- `SqlSessionIdentityRepository.require_active` (`adapters/sqlcipher/identity_repositories.py:1683`) checks the durable session ID/household, null close timestamp, and activity-derived expiry. It has no manager or coordinator dependency.

## Smallest source-owned change

Use a durable context-only lifecycle in **`bootstrap/live_voice.py`**, and consume it in **`bootstrap/installed_live_cloud.py`**. Keep the manager, coordinator, and PTT safety authority unchanged.

1. Add an explicit context-opening operation to `SqlGuestVoiceSessions`, such as `open_context(household_id, *, context_session_id)`. It validates the existing fixed scope and device, creates its exact guest SQL row, and owns that row without generating a turn ID or calling `manager.open`. Return a context-scoped result/acknowledgement; do not fabricate `SessionAdmission`, whose meaning is an admitted physical turn.
2. Have installed local admission call that operation before disclosure/consent. On acceptance, keep the durable context active and return its existing admission evidence and session owner. Do not call `finish` for a local ceremony. Update the internal session protocol/validation and failure-cleanup helper at this same source boundary.
3. Add or adapt context abort/close so admission failure, decline, timeout, cancellation, and composition failure before first voice can terminalize the owned SQL row without calling turn cancellation. Distinguish normal `closed` from aborted `cancelled` if preserving current row semantics. Context termination must still refuse to bypass any active physical turn.
4. Track explicitly whether this wrapper has registered its context with the manager through a real voice `open`. Before any real turn, durable close skips `manager.end_context_session`, because that manager context does not exist. After real voice admission, preserve the existing manager context end/handler path. Set that registration ownership as soon as `manager.open` succeeds, before later SQL work can fail.
5. Preserve the existing physical `open`/`finish`/`cancel` behavior. The first real voice turn reuses/touches the previously created SQL row but still enters `SessionManager.open` and receives the unchanged PTT bridge-backed safety barrier. It does not inherit a waived safety check from the disclosure context.

An explicit manager-level context registry would also be possible, but adds new shared state, exclusion/lease semantics, and end-handler behavior without a consumer in this local SQL ceremony. The SQL session owner is the smaller sufficient boundary. This recommendation is specific to provider-free local disclosure; it does not reclassify actual Reachy playback/presentation as nonphysical.

### Commit-race and failure ownership requirements

The context-only opener must preserve the existing race guard in `_open_or_touch_durable` (`bootstrap/live_voice.py:267`): after a successful insert statement, `_durable_active` is set **before** awaiting `uow.commit`, because cancellation may race with a successful commit. `_opened_once` is not sufficient to decide whether rollback cleanup is required; it is still false during that window.

On failure or cancellation, observe owned cleanup to completion and preserve the caller's cancellation. Attempt a terminal SQL write whenever this wrapper might own the inserted row, even if opening never returned. A foreign/preexisting row that failed exact binding checks must never be claimed or closed. Do not route this path through `_cleanup_failed_open(turn_id)`: that helper unconditionally calls `manager.cancel`, recreating the ownership error. A context-only cleanup helper should invoke manager context end only when real manager registration was acquired.

For successful context-only admission followed by failure of the *first real voice open*, preserve both owners: the preexisting owned SQL context still needs terminalization, and a successfully registered physical turn still needs the normal manager cancellation barrier. A `manager.open` rejection before acquiring a physical turn must not cause an invented turn cancellation.

## Validation scope and follow-up

This run proves the minimal open/finish failure and its resource state. It does not run the full installed admission service, real disclosure/consent signing, a provider request, or a physical PTT turn, and does not claim a production fix.

The bounded follow-up should verify: context-only opening leaves the coordinator idle; acceptance retains the durable context; pre-voice decline/cancellation closes the durable row with no physical safety calls or unknown-context end; cancellation at the SQL commit boundary cannot strand an active row; and subsequent real voice admission still requires normal bridge-backed cleanup and emits the context-end handler when finally closed. The eventual full migrated SQLCipher installed rehearsal must retain real admission, consent, coordinator, and safety authority rather than replacing their results.
