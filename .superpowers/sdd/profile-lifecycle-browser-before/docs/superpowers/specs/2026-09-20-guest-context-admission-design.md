# Provider-free guest context admission

## Root cause and scope

The actual guest consent path currently opens a synthetic voice turn solely to
create its durable guest session. Finishing that turn invokes the real coordinator
safety barrier before any Reachy bridge has been connected. The real PTT authority
correctly rejects the unbound turn. Offline full-head SQLCipher reproduction in
`.superpowers/sdd/ptt-guest-ceremony-reproduction.md` demonstrates that this also
latches the coordinator into safety_blocked. This repair is an internal lifecycle
separation under the user's authorization for small design changes.

## Selected design

Keep SessionManager, TurnCoordinator and ReachyLivePttSafetyAuthority unchanged.
Add explicit context-only open and abort operations to SqlGuestVoiceSessions.
They create/terminalize the same exact durable, anonymous guest session required
by SQL disclosure and consent; they do not create or finish a robot voice turn.
Return a frozen, validated GuestVoiceContextAdmission binding household, device
and context session, with no turn_id. InstalledGuestLiveAdmissionService uses
context open, actual disclosure/consent validation, then returns admission. On
failure it aborts the context and observes cleanup before surfacing sanitized
failure or cancellation. Remove its now-unneeded ceremony turn ID factory.

The first real voice `open` still calls the unchanged SessionManager/TurnCoordinator
and requires the normal bridge-bound finalization. Track whether this wrapper has
registered a real manager context; close/abort before first voice does not call
end_context_session on an unknown context. After a real voice has registered,
normal manager context-end handlers still run exactly once.

Do not fabricate a bridge or safety receipt, bypass stop_all, call recovery to
clear a real safety block, or replace the safety authority. Context-only admission
is not permission to call a provider; all consent, activation, readiness,
route/budget and per-turn gates remain.

## Resource ownership and failure semantics

A context-only open is single-use, scope-bound, and anonymous. Reject reopening,
foreign/existing rows, closed wrapper, and a busy manager. It must create a new row,
not adopt an existing guest session. The existing persistence helper marks
_durable_active before commit: exception/cancellation cleanup must use that flag
even when _opened_once is false, because the commit may have completed. Observe
owned cleanup to completion, preserve primary cancellation/error, and never
terminalize a row the wrapper did not create.

Abort writes cancelled, successful context close writes closed. Neither can skip
cleanup of an owned physical turn; reject if this wrapper's turn or exact context
is active. An unrelated manager turn must not strand this owned SQL context. Share
terminalization logic where practical. Manager context ownership must be tracked
as soon as manager.open succeeds, including later persistence failures.

Before context-open publication, retain the staged insert's opened_at and initial
last_activity_at along with existing scope/state and require that witness in an
ambiguous-commit abort. This prevents terminalizing a differently stamped row
created after rollback. The only located production session inserter is this
wrapper; context IDs are freshly generated. Current schema cannot distinguish an
arbitrary database writer recreating every field identically; no stronger claim,
new schema token, or general database-writer threat boundary is introduced here.

## Acceptance

- Real SQLCipher/head + real manager/coordinator/PTT authority can open context,
  run real SQL disclosure and guest consent, and end the pre-voice context without
  a bridge, Stop call, synthetic turn, safety block, or provider access.
- Decline, malformed/expired consent, timeout and caller cancellation abort that
  context, never produce admission, and leave no active session/owned task.
- Cancellation racing commit terminalizes the owned row; foreign rows are unchanged.
- One subsequent actual turn uses the same durable context and the unchanged
  bound-bridge safety barrier; its end handlers still run once.
- Actual voice finish without a bound bridge remains fail-closed.
- Exact household/device/context receipt bindings, purpose ordering and freshness remain.
- No public wire/schema/provider policy/dependency changes, no installed state changes.
- Existing .venv only; synthetic temporary SQLCipher/keys allowed.
- No network, listeners, hardware, Keychain, real DB/secrets/provider calls, installs,
  staging, commits or other git mutations. Preserve all existing dirty work.

## Alternatives

Moving physical bridge setup ahead of disclosure changes hardware admission order
and lifetime. Teaching Stop to accept arbitrary unbound turn IDs weakens safety.
Adding a general SessionManager context-registration API changes shared
concurrency state unnecessarily; the real consent service only needs the SQL
context. The selected scope avoids all three.

## Evidence boundary

Passing this slice proves provider-free guest context lifecycle, not complete
installed/provider/PTT rehearsal or actual home readiness. Full Phase 1 remains.
