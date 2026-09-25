# Guest-context admission plan risk check

## Scope

Read-only design-risk review of:

- `.superpowers/sdd/ptt-guest-context-task-1-brief.md`
- `docs/superpowers/specs/2026-09-20-guest-context-admission-design.md`
- `apps/core/src/tuntun_core/bootstrap/live_voice.py`
- `apps/core/src/tuntun_core/bootstrap/installed_live_cloud.py`
- unchanged `apps/core/src/tuntun_core/services/sessions/manager.py`

This is a plan check, not final code acceptance. It is limited to durable-context versus physical-turn ownership, cleanup, and consent authority.

## Material findings

### 1. `_durable_active` is necessary for commit-cancellation cleanup, but is not by itself exact row ownership

The brief simultaneously requires pre-commit publication of `_durable_active` and forbids terminalizing a foreign row (`ptt-guest-context-task-1-brief.md:16-18,68-76`; design `:38-44`). The persistence helper stages the insert, sets `_durable_active = True`, and only then awaits commit (`live_voice.py:309-315`). The terminal write later matches only context ID, household, device, active state, anonymous speaker, and null close time (`live_voice.py:329-344`).

That is safe for a row that committed, and it correctly refuses a row already visible before insert. It is not an exact ownership proof after an unsuccessful/ambiguous commit: the UOW can roll back and release its `BEGIN IMMEDIATE` writer lock before the wrapper starts the cleanup transaction. A queued writer can then create or replace the same scoped active row in the rollback-to-cleanup gap, and the broad terminal UPDATE can cancel that foreign row.

Bounded correction: distinguish unpublished staged ownership from published durable ownership. Retain an insert witness/fingerprint and require it in the pre-publication abort update (including the exact inserted `opened_at` and initial `last_activity_at`, in addition to the existing scope/state fields), or otherwise obtain an unambiguous commit disposition before running the terminal update. Do not use the looser steady-state close path for an ambiguous failed commit. Add a race-shaped regression that installs a replacement row between failed-open UOW release and cleanup and proves it is unchanged. No manager/schema redesign is needed for the basic bound.

Also keep this cleanup on a private helper while the wrapper lock is held. Calling public `abort_context()` from the `open_context()` exception path would recursively acquire the same `asyncio.Lock` and deadlock; the plan's phrase "owned context-only abort" should be read as private terminalization, not a call through the public method.

### 2. "Reject an active physical turn" must mean this context's/this wrapper's turn, not every manager turn

The selected design intentionally does not register context-only admission with `SessionManager` (design `:15-29,68-74`). Therefore the singleton manager remains available to another context between context open and a decline/cancellation. The brief says abort/close reject an active physical turn (`ptt-guest-context-task-1-brief.md:73-77`) but does not define ownership. A global `manager.active is not None` check, as in the evolving draft (`live_voice.py:211-228`), lets an unrelated context's turn prevent SQL cleanup of this pre-voice context. That leaves the owned session row active after declined/cancelled admission, contrary to design acceptance `:56-58`.

Bounded correction: reject abort/close when this wrapper has an active physical turn, or when the manager's active admission is bound to this exact context. Permit SQL terminalization while an unrelated manager context is active. Before this wrapper's first real turn, continue to skip `manager.end_context_session`; after successful `manager.open`, use `_manager_context_opened` for the normal exact-context end/handler path. A two-wrapper or unrelated-manager-active cleanup regression would pin down this distinction.

## Checked and consistent

- The proposed `_manager_context_opened` flag is the right boundary. `SessionManager.open` registers the context in `_known_context_sessions` and its household maps (`manager.py:177-188`), while `end_context_session` rejects unknown contexts (`manager.py:294-311`). Setting the flag immediately after successful manager open, before admission/persistence validation, preserves cleanup after later failure.
- The physical turn remains under unchanged `SessionManager`/`TurnCoordinator` and bridge-bound finish authority. Context admission adds no turn ID and does not manufacture a safety receipt.
- Real guest consent remains authoritative. `GuestCloudConsentBootstrapService` still issues and accepts all three purpose-ordered challenges through `GuestSessionConsentService`, which locks the durable active session; the installed service's exact result checks remain in place. Provider routing later independently requires the active session and exact current signed guest receipt, so the context admission object is not provider permission.
- Pre-turn close/abort should terminalize only SQL state and must not notify manager handlers. After a real turn, the manager-owned context end is what preserves exactly-once handler notification.

## Disposition

The architecture is viable, but the two ownership qualifications above should be made explicit before treating the plan as satisfying its own foreign-row and failed-admission cleanup guarantees.
