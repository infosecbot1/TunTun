# Active-session snapshot design

Date: 2026-09-20. Read-only design investigation for accepted identity Task 4.
This report is limited to `CurrentReachySessionChannel` and its concrete WSS,
lifecycle, and integration-test callers. It does not redesign frame ingress,
liveness, camera grants, turn authority, or any public/wire contract.

## Conclusion

Add a process-internal immutable `CurrentReachySessionSnapshot` and two async
methods on the concrete channel:

```python
@dataclass(frozen=True, slots=True, eq=False)
class CurrentReachySessionSnapshot:
    device_id: UUID
    session: object

async def snapshot(self) -> CurrentReachySessionSnapshot: ...

async def revalidate(
    self,
    snapshot: CurrentReachySessionSnapshot,
) -> CurrentReachySessionSnapshot: ...
```

The channel should use the snapshot object itself as `_current` and validate by
**object identity** (`current is snapshot`) under `_lock`, together with the
existing ready/not-draining predicates. `snapshot()` and `revalidate()` should
raise the existing `RuntimeError("reachy_authenticated_session_unavailable")`
when no current authority exists; `revalidate()` should reject a non-exact
snapshot type with `TypeError("current Reachy session snapshot required")`.
Successful `revalidate()` returns the exact original object for convenient
post-await chaining.

This is an internal Core adapter API, not a contracts-package DTO, route,
serialized message, or Reachy wire change. The snapshot must not contain or
accept a caller-supplied generation. Its two visible facts are the
authenticated `device_id` and the exact published session object; its authority
comes only from identity with the channel-owned current object.

## Why the existing generation cannot be reused

The channel currently has two intentionally different concepts that must remain
different:

- `_generation` protects awaited signed exchanges. It advances when a
  publication generation opens, authority is withdrawn, or a session is
  cleared (`current_session.py:84-91`, `:100-107`, `:128-140`).
- Readiness can be withdrawn synchronously without changing `_generation`
  (`current_session.py:80-82`), and publishing the same device/session object
  restores readiness (`:117-122`). A snapshot consisting of session plus the
  existing integer would therefore become valid again after that republish.
- Shutdown drain also deliberately does not advance `_generation`
  (`current_session.py:93-98`). `exchange_signed()` captures that generation
  before its await and compares it afterward (`:171-196`), while explicitly
  permitting `reachy.stop_all.v1` during drain (`:176-180`, `:191-196`).
  Advancing the existing generation at drain would reject the final stop after
  its await and break the established safety property covered by
  `test_current_session_channel_allows_in_flight_stop_all_to_finish_after_drain`
  (`tests/integration/reachy/test_production_composition.py:782-806`).

Accordingly, snapshot invalidation must be identity-based and independent of
the exchange generation. Existing users of `require_ready()`,
`current_session()`, `wait_authenticated()`, and `exchange_signed()` retain
their current behavior and error strings (`current_session.py:76-78`,
`:142-169`, `:171-199`).

## Exact state transitions

The minimal implementation reuses the current frozen record at
`current_session.py:12-16`, renaming it to
`CurrentReachySessionSnapshot` and making it the internal `_current` value.
The transition rules are:

| Operation | Snapshot effect | Existing exchange-generation effect |
|---|---|---|
| Construction | No snapshot is current. | Starts at `0`; unchanged. |
| `open_publication_generation()` | Clear `_current`; every earlier snapshot is permanently stale. | Preserve the existing `+1`. |
| First `publish(device, session)` | Install a fresh snapshot object and become ready. | No change. |
| Duplicate publish while already ready | Keep the same snapshot object; this remains an idempotent publish. | No change. |
| `withdraw_readiness()` | Immediately reject capture/revalidation through the readiness flag, but retain the session needed by existing lifecycle behavior. | No change. |
| Same-object `publish()` after readiness withdrawal | Replace `_current` with a **fresh snapshot object** before restoring readiness. The pre-withdrawal snapshot can never revalidate, even though device, session, and exchange generation are unchanged. | No change. |
| `begin_shutdown_drain()` | Reject capture/revalidation through the draining/readiness flags. Publication is closed, so the retained object cannot become authoritative again. | No change, preserving final stop. |
| Matching `clear()` | Clear `_current`; the old snapshot is stale. | Preserve the existing `+1`. |
| `withdraw_authority()` | Clear `_current`; the old snapshot is stale. | Preserve the existing `+1`. |

`publish()` therefore needs one narrow amendment to its existing same-object
branch at `current_session.py:117-122`: if readiness was withdrawn, assign a
new `CurrentReachySessionSnapshot(device_id, session)` before clearing the
withdrawn flag. It must not replace the snapshot on an already-ready duplicate
publish. `revalidate()` must check exact type, `_current is snapshot`,
`not _readiness_withdrawn`, and `not _draining`, all while holding `_lock`.

The synchronous `withdraw_readiness()` can remain synchronous. All current
callers are event-loop lifecycle callbacks, its body contains no await, and all
channel lock critical sections contain no intervening await after acquisition.
Changing it to async would unnecessarily alter the lifecycle failure callback
at `bootstrap/lifecycle.py:885-892`.

## Concrete callers and lifecycle impact

The authenticated WSS path constructs `CoreReachySession` only after certificate
and challenge verification, then publishes it with the authenticated device ID
(`wss_server.py:915-965`). If post-publication endpoint/device revalidation
fails, the same exact object is cleared (`:966-983`); normal session completion
also clears it (`:985-1001`). Those calls already drive snapshot invalidation.
`SessionPublisher` needs no new method because only the concrete channel and
the future coordinator consume the internal snapshot API
(`wss_server.py:120-126`).

Production startup opens a publication generation, starts WSS, and waits for an
authenticated publication (`bootstrap/lifecycle.py:713-733`). Shutdown and
failed-start cleanup begin drain before physical safety/WSS closure, then
withdraw authority only after those operations succeed
(`bootstrap/lifecycle.py:972-987`, `:1009-1043`). Unexpected stop-loop failure
first calls synchronous readiness withdrawal and then schedules the same cleanup
(`:856-906`). These existing calls are exactly the required invalidation
drivers; `bootstrap/lifecycle.py` needs no production change for this snapshot
API, and its `_LifecycleCurrentSession` test double need not gain unused snapshot
methods (`tests/integration/reachy/test_production_composition.py:548-565`).

The production container already creates one shared channel and supplies that
same object to authenticated control, WSS, lifecycle, and readiness composition
(`bootstrap/container.py:2339-2347`, `:2438-2465`, `:2497-2513`). A future
active-face coordinator should receive this same concrete channel, call
`snapshot()` at admission, and call `revalidate(original)` after every
intervening await and immediately before accepting/publishing a result. A
retained snapshot is evidence to recheck, not a lease.

## Minimal tests

Keep the tests in
`tests/integration/reachy/test_production_composition.py`, adjacent to the
existing channel tests at lines 673-868. No public contract test is warranted.

1. Add
   `test_current_session_snapshot_withdrawal_is_irreversible_across_same_object_republish`:
   publish one object, capture and successfully revalidate snapshot A; call
   `withdraw_readiness()` and prove capture plus revalidation of A fail; publish
   the exact same device/session, capture snapshot B, prove `B is not A`, prove
   A remains rejected and B succeeds. Also duplicate-publish while already ready
   and prove B remains current, preserving idempotence.
2. Extend
   `test_current_session_channel_shutdown_drain_blocks_ordinary_exchange_and_publish`
   (`:710-752`) to capture a snapshot before drain and prove both new capture
   and revalidation of the old snapshot fail after drain, while the existing
   final `stop_all` assertion still succeeds.
3. Extend
   `test_current_session_channel_allows_in_flight_stop_all_to_finish_after_drain`
   (`:782-806`) with a pre-drain snapshot, prove it is stale after drain, and
   retain the assertion that the already-started final stop returns `b"safe"`.
   This is the regression guard against coupling snapshot invalidation to
   `_generation`.
4. Extend the exact/clear test (`:673-706`) to prove a captured snapshot fails
   after matching `clear()`. Extend the authority-withdrawal/replacement tests
   (`:809-868`) to prove the old snapshot fails and a newly published session's
   snapshot succeeds. These additions cover every clearing transition without
   creating a second test harness.
5. In the new same-object test, construct a structurally identical
   `CurrentReachySessionSnapshot` and prove `revalidate()` rejects it. This locks
   in object-identity authority and prevents a future refactor to dataclass
   equality or caller-supplied generations.

The existing lifecycle ordering tests at lines 945-1003 and 1243-1267 should
remain unchanged: they already prove stop-loop cancellation/physical safety/WSS
closure precede final authority withdrawal. The channel tests above exercise
the newly observable snapshot consequences directly.

## Alternative considered

An alternative is to leave `_CurrentAuthenticatedSession` unchanged, add a
private `_snapshot_token: object | None`, and embed that token in a separate
frozen snapshot. Withdrawal/drain would clear the token and ready publication
would mint another. This also separates snapshot authority from exchange
generation and preserves final stop.

It is not recommended because it introduces two pieces of mutable state
(`_current` and `_snapshot_token`) whose invariants can drift across seven
transition methods. Reusing the already-frozen current record as an
identity-capability requires only the same-object-republish replacement plus
the two locked methods. A numeric snapshot epoch is specifically inferior to
both approaches: it exposes a generation-shaped value that callers may start
supplying or comparing and invites accidental reuse of `_generation`.

## Unresolved requirement

No user choice is required for the bounded channel change. The separate
physical capture/presentation contract and trusted binary-ingress association
remain unresolved upstream (as recorded in
`.superpowers/sdd/active-face-handoff-source-map.md:123-155`), but they do not
change this API: trusted ingress should carry the channel-minted snapshot, and
the coordinator must revalidate that exact object. This report does not choose
new frame headers, purposes, routes, or wire fields.
