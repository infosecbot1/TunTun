# Native session admission and deferred-wake fencing

## Purpose and authority

Apply the existing native privacy generation rule to actual session admission,
including waits on both admission locks and the deferred-wake queue. This is an
internal repair under the user's preapproval for small design changes. It grants
no new reopening, replay, cancellation, installation or release authority.

The existing linked worktree is authoritative. No Git writes, dependency changes,
live network/listeners/browser/SSH/VPN/Reachy/provider operations, real credentials,
installed database or commissioning are authorized. Use existing offline tools and
private synthetic SQLCipher/native-authority fixtures. Preserve prior dirty work.

## Evidence and alternatives

Current `SessionManager.open` and deferred promotion call `TurnCoordinator.start`
without native privacy checks. The coordinator publishes ACTIVE solely from its
Python lifecycle state. Thus native closure, or closure/reopening while an open
request waits, does not itself deny that admission. Prior native provider gateway
checks remain necessary but do not fence the session/queue boundary.

Chosen: capture the actual native permit before awaits, retain it through admission
and queueing, and revalidate at both publication boundaries. Alternative checking
only once before locks leaves a scheduling race. Recapturing when promoting a wake
would grant new authority to stale intent. A permanent registry-wide closure would
change the native reopening contract. Neither alternative is adopted.

This is a connected prerequisite of operation-lifetime integration, not a substitute
for it. The separate real AttemptRunner diagnostic (root77798, terminal exit 1)
observed `budget_scan`, then `reservation_started`, then `attempt_terminal` with an
actual detached runner. That remaining gap needs provider/PTT/search lifetime
tracking; session admission alone does not claim to repair it. Stream ownership
input additionally requires preserving suspended generator lifetime across yields.

## Exact native binding

`TurnCoordinator` adds optional keyword `privacy_authority: PrivacyAuthorityStore
| None = None` and a read-only property of that name. Validate the exact native
store type when present. `SessionManager` derives its authority from its exact
coordinator; there is no independently configurable second store.

`start(turn_id, *, privacy_permit: RoutePrivacyPermit | None = None)` validates
an exact permit from the exact configured authority inside its existing lock,
immediately before publishing ACTIVE. Missing, foreign, closed or stale permits
raise `PermissionError("route_invalidated:privacy")`. With no configured authority,
the established nonprivacy path remains available; an unexpected non-None permit
is denied rather than ignored. Permit validation performs no IO or await.

Production passes the same existing `privacy_authority` into its coordinator,
independently of any public read availability flag. This repair does not create a
native store in compositions that currently have none or enable privacy adapters.

## Fresh admission

After pure input checks, capture `capture_privacy_permit(coordinator.privacy_authority)`
before the first manager lock await. The exact captured permit is passed to the
configured coordinator. Preserve the legacy positional start call in nonprivacy
composition, including existing fake wrappers.

Immediately after successful awaited start, revalidate that original permit before
publishing manager admission or context maps. No await separates this validation
and publication. Native closure on another thread can still occur after that read;
the linearization point is the last native read, not an atomic Python/native CAS.
Provider-side native checks remain mandatory.

Add `privacy_blocked` to `SessionRejected.reason` with `retry_after_ms=None`.
Capture/start/publication privacy failures become this typed rejection. Existing
HTTP non-busy rejection already maps to unavailable/503; no response schema change.

## Deferred admission

Eligible wake queueing captures one permit before its lock await and validates it
again before publishing the deferred slot. Store `_deferred_privacy_permit` with
the existing deferred request and predecessor. Non-wake transitions still return
False without privacy capture; unchanged-authority duplicate wakes retain the
original coalescing behavior.

Promotion uses the original permit, never a refreshed one. Before-start invalidation
clears all three deferred fields and returns None, preserving successful completion
of the predecessor. Context-ending disposal clears the permit too. Under unchanged
authority, current promotion priority and first-wake coalescing remain unchanged.

After-start invalidation must not publish manager state. The coordinator retains
ownership until its actual cancellation succeeds; no manual IDLE/reset is allowed.

## Rejected-start cleanup ownership

A private rejected-start signal carries only the exact unpublished turn identifier
out of the manager lock. Fresh-open, explicit-promotion, and both finalization
callers handle it after lock exit. Reuse `_spawn_operation(turn_id, "cancel", ...)`
with a factory invoking `coordinator.cancel(turn_id, "privacy")` directly. Do not
call manager.cancel for an unpublished turn, since its active guard skips cleanup.
The normal path schedules retained cleanup and does not make denial wait for it.
Existing fallback Task construction and capacity semantics remain; if manager
retention cannot be established, await the existing coordinator cancellation outside
the manager lock so its shielded barrier owns cleanup before returning.

If caller cancellation interrupts that direct fallback before the coordinator has
published a barrier, defer it and retry while the exact turn remains ACTIVE. Once
the existing owner has published cancellation/failure/release, caller cancellation
can propagate. This retains no second task set and does not bypass manager capacity.

No cancellation or registry drain may execute under the manager lock, including
with an eager task factory. Cancelled request waiters cannot cancel retained cleanup.
Concurrent fresh opens cannot overtake the unpublished coordinator-owned turn.
Cleanup failure preserves the coordinator's existing SAFETY_BLOCKED/restart rules
and observed health error, never a fabricated safe release. Finalizing the original
turn clears its own bookkeeping before dealing with rejected promotion; an invalid
optional next wake must not change a successful predecessor result.

## Verification and completion boundary

- [x] Real native closed, stale, foreign and missing permit admission tests pass.
- [x] Both lock waits and the post-start/pre-publication gap are deterministically covered.
- [x] Deferred close/reopen never refreshes a queued permit; unchanged coalescing still works.
- [x] Rejected-start cleanup survives waiter cancellation, task-factory/capacity faults,
  and safety failure without publishing phantom context or deadlocking.
- [x] Real SQL voice-session denial leaves no durable active session; production
  wiring uses the same native store and denies actual manager opens after closure.
- [x] Covering tests, statics, independent task/final reviews and dirty-work
  preservation are verified before acceptance.

Completion means this admission repair is accepted SOURCE/OFFLINE only. Full
operation lifetime coverage, global privacy reconciliation, remaining owner reads,
installed/home operation, identity consent decisions and full Phase 1 remain open.
