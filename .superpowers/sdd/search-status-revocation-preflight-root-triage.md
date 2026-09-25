# Revocation preflight refinement — root triage, not design adoption

2026-09-23. Root read all427 lines of refinement report3909ee/2af5fd,
SHA256004f1a6eb7269c86ca911e157de5380609f2671bcd50f7604e0196128e92d329.
Root independently reread actual auth consume/consumed validation and coordinator
source b49283 plus controlling bridge section6/8. The earlier lifecycle report
was reread completely da55c5/2a5813. No implementation/runtime release follows.

## Corroborated missing seam

Actual IdentityMutationCoordinator._run opens mutation scope before consuming
the real current grant. Consent replacement occurs before the entered search
revocation handler. A source-backed nonconsuming read can authorize an observed
scope, but mutation-time revalidation cannot undo an earlier in-memory close.
Existing consumed-context validation is a different state and cannot stand in
for an unconsumed grant check. Do not split auth consumption into an earlier
committed transaction, accept copied AuthContext fixtures as authority, or
perform drain while holding a new writer original.

## Decision remains open

The accepted bridge contract requires irreversible outer close before mutation
entry. The proposed preflight report identifies a real authority-drift window
between read exit and close. Root does NOT adopt snapshot-time authorization
as permission to cancel after authority changed. It also does not silently
revise close-before-entry to an inside-original irreversible close.

A reversible issuance barrier may preserve current authorization, but its actual
interaction with synchronous permit issuance, already-bound originals, failed
producer cleanup and admission must be specified and reviewed. Rejecting a
producer with an exception may itself invoke irreversible failed-close, so
calling a flag reversible is not proof. No new global authority registry/lock,
policy weakening, target cap, partial transaction, or reduced supported target
set is authorized. If resolving this requires a major policy/design change,
obtain the user's decision after presenting a concrete workable design.

The genuine privacy receipt-revocation issuer and precommitted standalone
consent compatibility are separately unresolved. The report's optional
preparation parameter and grant-taking entry are proposals, not accepted
compatibility bypasses. Existing consent assurance, guardian, HMAC and time
semantics remain unchanged; adding checks is not silently approved either.

This concern does not stop independent A verification or genuine firstpass/
validation/receipt work. Ordinary live cleanup may be designed against its
already-established actual cleanup owner, but cannot certify consent/privacy/
subject/profile/restart integration or leave those paths permanently bypassed.
Full I2 and Phase1 acceptance remain open. Preserve report as concrete evidence
for the next lifecycle design step, not as a completed security review.
