# Cancelled guest context cleanup acknowledgment

Status: complete and frozen for independent review. Root reviewed the narrow
cancel-only design before source edits.

## Cause and repair

`SqlGuestVoiceSessions.cancel` correctly committed cancellation of its owned row,
completed real session-manager termination and cleared active ownership. Its
terminal flag then made the later managed `close_context` return False, violating
the managed cleanup requirement for an exact True acknowledgment.

One private boolean now records successful owned cancellation only. It starts
False, is assigned only after durable terminalization and manager context ending
have returned without a primary or cleanup error, and additionally requires prior
opened/durable ownership and no remaining active owned context turn. Terminal
`close_context` consumes it once. Subsequent calls return False without another
commit or manager-end call. Abort, failed open/finish, normal close and managed
cleanup's strict True gate are unchanged. The terminal flag alone never proves
cleanup succeeded.

## Verification evidence

New regression: `tests/integration/test_guest_cancelled_context_cleanup.py`.
It reuses the actual migrated SQLCipher engine/UOW and SessionManager lifecycle
fixtures. A real SshPttBridge and real edge ReachyPttSession exchange framed safety
messages through the existing offline byte-pipe boundary. No successful safety
receipt or whole turn is fabricated. Managed `_cleanup` is called directly with
the actual session object; the isolated production boundary records stop calls.

RED before source edit: 1 failed, 9 passed. The positive test failed at the exact
managed cleanup assertion with `managed live cloud context cleanup incomplete`,
after independently confirming cancelled SQL state, completed safety receipt,
idle coordinator, no active manager turn and the context-ended notification.

Initial GREEN after the minimal source change: 10 passed. Three additional
control/caller-cancellation cases subsequently passed along with adjacent tests.

Command:

```text
.venv/bin/python -m pytest tests/integration/test_guest_cancelled_context_cleanup.py tests/integration/test_live_voice_sql_sessions.py tests/integration/test_installed_guest_context_lifecycle.py tests/integration/test_managed_reachy_ptt_cleanup.py tests/unit/poc/test_managed_live_cloud_runtime.py -q
```

Result: 87 passed, one pre-existing LangChain pending-deprecation warning.
Regression coverage includes one-time acknowledgment with no additional commit or
manager end, commit failure, manager-end handler failure, internal cancellation,
SystemExit, KeyboardInterrupt, repeated caller cancellation during real safety
cleanup, unfinished/unbound safety, foreign device binding, missing row,
already-terminal row, stale turn, never-opened context and unchanged abort behavior.

Statics:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/bootstrap/live_voice.py tests/integration/test_guest_cancelled_context_cleanup.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/bootstrap/live_voice.py tests/integration/test_guest_cancelled_context_cleanup.py
.venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/bootstrap/live_voice.py tests/integration/test_guest_cancelled_context_cleanup.py
```

All pass. Mypy reports no issues in two source files, with its existing unused
LocalAuthentication configuration note.

## Preserved ownership and hashes

Only the authorized live_voice source, new regression and this report were edited.
The source was compared directly against the required pre-edit copy; the diff
contains only acknowledgment state, assignment and consumption. All prior source
changes remain byte-for-byte intact outside those additions and the split guard.

SHA256:

- Beforecopy and original live_voice source:
  `7d0c30123d7f3e105a2f66cf383a1a6f17ac7749661841e35ab0a1416e0c44e7`
- Final `apps/core/src/tuntun_core/bootstrap/live_voice.py`:
  `773fb56de59c2ee8bb8b947913c5dda3b802c7b0e0363a1d9fbfba76da96c580`
- Final `tests/integration/test_guest_cancelled_context_cleanup.py`:
  `ac938ecc838968cdd538a96ee83e0bc0f91e4d635bce4cead33869f790a2bb14`

No installation, network, listener, external process, actual user storage/key,
Keychain, provider, hardware or Git mutation was used. This isolated regression
does not establish live-provider or hardware readiness.
