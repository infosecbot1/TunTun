# Root review of next operation-lifetime input

2026-09-21. Main read all125lines of privacy-operation-lifetime-plan-input.md,
plus actual native authority/permit, AttemptRunner run/preparation/terminal joins,
SessionManager fresh/deferred admission, TurnCoordinator ownership and container
construction. No next production edits, spec/plan or baseline yet.

Current prerequisite is fully accepted: registered-task drain-before-budget,
root337pass and finalreview; allsource/test hashes verified. Next work must connect
actual production lifetimes, not only define an unused tracker.

## Confirmed next integration requirements

- AttemptRunner must be visible before its first preauthorization/reserve await,
  not after reservation returns. Hold visibility through retries, stream close,
  terminal accounting and any actually retained futures.
- PTT's private provider task and deadline quarantine need real lifetime linkage.
  Do not register the outer finalizer with coordinator: it awaits session.cancel
  itself. Trigger existing supervisor cleanup through its owner, then join real
  handles; do not create another cleanup owner or treat callback return as drain.
- Search decide reserves before answer and returns a plan: visibility must span
  that handoff, cancelled-before-plan cases and normal successful answer cleanup.
- Session admission check must reach the coordinator lock/ACTIVE publication,
  not merely manager check-before-await. Deferred work must keep the original
  native permit, never gain a fresh generation automatically.
- Exact shared native authority/epoch/raw word, actual UoW/guard and eventual
  global all-open sweep are required; public privacy remains unavailable until
  all actual producers and consumers are connected and independently verified.

## Root scope decisions / design refinements before implementation

The report is design input, not an approved final API. Do not mechanically copy
its permanent global registry seal: that could disable native verified reopening
and is unnecessary to prove an old drain invalid. Preserve the native authority
as admission authority; an old closed observation must fail after reopen/reclose,
while genuinely new work may be admitted only through a current legitimate open
permit. Establish actual recovery/reopen owner semantics before enabling it. Main
source search found only definitions of observe_closed_for_verified_owner and
reopen_after_verified_owner in production, not a completed composed caller; this
is a remaining integration fact, not authorization for a new bypass/reset.

No new detached-Qwen cancellation owner is authorized or necessary for the passive
tracking prerequisite. Observe its actual caller-owned lifetime; a stuck operation
keeps cleanup pending. Prompt cancellation can be delegated only where an existing
owner is identified. Do not claim prompt global completion from passive tracking.

Rejecting stale deferred native permits is ordinary privacy-fence enforcement,
not authority to replay them after reopening. Final design must specify disposal
without breaking session cancellation/finalization or holding locks across joins.
If implementing it would require a genuinely new user-visible queue/reopen policy,
resolve that specific policy before changing it; no question has been sent yet.

Bound registry entries and turn-fence retention; a permanent set of every turn UUID
would grow without limit. Never evict a live operation to achieve capacity. Use
actual lifecycle ownership to retire state or fail closed at explicit limits.

`PrivacyFinishRegistry` was inspected: it owns post-close activation barriers,
not pre-reserve operation lifetimes. Reusing a receipt UUID or its terminal flag
would not close this gap. Keep worker job leasing with the existing repository.

These notes do not approve global production enablement, new cancellation
authority, a registry-only reset, policy changes, or live commissioning. User's
preapproved small internal repairs remain available; no current impasse exists.
