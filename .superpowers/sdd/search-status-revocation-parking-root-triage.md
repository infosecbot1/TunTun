# Revocation parking feasibility — major direction awaiting user

2026-09-23. Root FULL read314-line source-only report2034d3/5c7ef1,
hashd334ce4c057aea393bfe3db08328962a4cd7e7480df18220f154a4f4125105ca.
Independently checked actual failed->_request irreversible close, _pending's
post-bind-only observation, missing subject in SessionAdmission, identity scope's
post-entry capture, and real BEGIN IMMEDIATE ec5bba. Earlier auth-preflight
root triage stays controlling; snapshot-based close is not adopted.

Concrete finding: current sync issuers cannot reversibly park by throwing;
existing drain misses entry-in-progress; exact target is not known at admission.
The proposed solution needs async producer checkpoints, pre-entry reservations,
same-bridge lifecycle batch, authentic scope capture and existing provider-
settlement continuation ownership. Those are real missing primitives.

The candidate direction changes the approved ordering: reversibly pause/drain
before mutation entry, then validate current authority while retaining the actual
writer original, synchronously close only the authenticated target, and perform
atomic grant/consent/removal. Never join body/cleanup inside that original.
Temporary bridge-wide search delay is the conservative available scope before
subject selection; it does not permit cancelling unrelated bodies. Unknown or
incomplete originals may retain pending recovery instead of guaranteed unpause.
This is a MAJOR internal protocol/availability change, not delegated minor work.

Root requested explicit user design-direction approval asynchronously:
"Major design approval: when consent is revoked, may TunTun temporarily pause
new searches, finish already-started database writes, then re-check revocation
authority before cancelling the affected search and updating consent atomically?
This avoids cancellation based on stale permission, but can delay unrelated
searches; an uncertain transaction would keep searches paused until recovery.
I recommend this approach. The current answer-flow repair can continue independently."
Options: approve this design direction / discuss trade-offs first.

No answer has been received at this record. NO design adoption or implementation
release. Direction approval, if received, still requires the complete concrete
interface/coverage design and independent review before implementation; it does
not waive authentic privacy/recovery issuers, precommitted callers, revocation
policy, multi-page atomicity, every actual producer checkpoint or runtime proof.

Current B2+C writer proceeds under unchanged approved contract; no parking hooks
or changed close order may be slipped into that wave. Full D/Phase1 remains open.
All standing Git/external/install/credential/robot/VPN/cleanup holds remain.
