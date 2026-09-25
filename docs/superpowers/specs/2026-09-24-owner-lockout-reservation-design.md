# Internal owner-lockout reservation producer

This continues the adopted recovery design and user-preapproved small internal
changes. It does not authorize public/installed exposure or reopen settled policy.
The last goal turn was progress: the same-writer factor recorder was implemented
and its strengthened final oracle, 29 native checks and 139 units were verified.

## Selected design

Create one real WebAuthn registration challenge, a reserved run and the frozen
prior-authority snapshot under one existing closed-enrollment lease and one
original SQL writer. Generate options with the existing actual WebAuthn verifier;
this is local formatting, not a native authenticator operation. Freeze prior
authority before inserting the challenge; repeat the snapshot check in the
insertion primitive. No cleanup follows snapshot capture. Credential/session/
factor issuance and attestation verification do not occur in this producer.

A separate post-commit bundle write would permit partial recovery state; using
ordinary session-bound registration would require the credential the owner has
lost. Neither meets the already-adopted total-lockout flow. The atomic internal
producer is selected without a new approval pause under the user's delegation.

## Inputs, replay and failure

The trusted internal caller provides an exact expected scope, nonzero request
UUID and canonical public P-256 JWK. The actual closed-enrollment authority
reauthenticates scope in the bound original. Current recovery epoch is read
fail-closed; this path never initializes or advances it. Configuration fixes RP,
origin and binding key. New IDs and challenge bytes come from server randomness.

Lookup uses installation epoch and request UUID without filtering by proof key;
changed key/scope/RP/origin denies. Exact reserved replay returns the original
authenticated options and deadline without writes or randomness. Progressed or
terminal state never restarts registration; no new options are returned.
The unfinished-owner uniqueness constraint remains in force. No schema change.

Commit once after a fresh final clock/deadline check. Always retain the exact
original through positive terminal release. Preserve commit/cancellation primary
errors, with no automatic readback or retry. Explicit retry retains the exact
request and authenticates any actual committed bundle before returning it.

## Verification and remaining scope

Use the accepted synthetic installation custody, stopping before fixture run
seeding. Verify genuine options, exact three-table additions, unchanged other
state, pre-challenge snapshot, replay, invalid input/scope/epoch, rollback at each
insert boundary, and uncertain-commit closure. Native runs remain bounded to
180 seconds with a 512 MiB prelaunch guard and at most two runtime groups.

Actual candidate attestation, candidate-specific recovery-key proof, login/first
DPoP qualification, both family writers and public/installed composition remain
subsequent required work. No completion claim for the whole recovery ceremony or
Phase1. No Git writes, installation, network, installed credentials/databases,
native authentication, VPN, robot operations, or manual cleanup.

Spec review: no new policy choice, schema or exposure; public scope is explicitly
excluded, not redefined as delivered. Existing isolated worktree verified; no
new checkout or install. ROOT alone edits Python and runs checks; parallel agents
prepare/review source-only Markdown. No visual design decision is involved.
