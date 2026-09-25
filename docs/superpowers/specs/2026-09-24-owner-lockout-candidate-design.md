# Internal owner-lockout candidate staging design — 2026-09-24

## Intent and adopted authority
Finish the genuine candidate producer immediately after the verified reservation component.
The full project goal remains unchanged. Small internal design changes are preapproved;
this does not resolve or expose the separate installed owner HTTP/Edge composition.

## Architecture and alternatives
Use the actual closed-enrollment lease across two independently bound originals:
authenticate the stored reservation/challenge and signed actual DTO in a rollback-only
preflight, positively release it, run real WebAuthn verification outside SQL, then
reauthenticate unchanged scope/epoch/run/challenge and stage candidate/revision2 by
old-MAC CAS in the final original. A single writer spanning attestation verification
would unnecessarily retain native database custody during crypto; a browser-supplied
candidate or finish-proof relabel would not establish the required evidence.

The candidate-proof module is distinct from finish-proof verification and reuses only
the exact RecoveryRequestProof carrier. It uses the reviewed domain/schema/fields in
owner-lockout-candidate-proof-delta.md, binding the canonical actual
PasskeyRegistrationApi, existing opaque reservation commitment and actual recovery
public key. The DTO is exactly validated before any allocation. This intent signature
does not verify WebAuthn or establish owner/session/factor authority.

Build candidate values only from the genuine WebAuthn verifier output (including UV),
the authenticated reservation and canonical challenge. Preserve proposal/turn/session/
idempotency IDs; change only prepare action to replace and the parameter commitment.
Candidate verified_at equals final writer observation and expires_at remains exactly
the original reservation expiry. No new deadline, challenge, credential, factor,
session, epoch, retirement or audit authority is written.

Repository independently authenticates the observed and proposed full phases, exact
current scope/epoch, canonical challenge/candidate collisions and frozen prior set
excluding only the one actual run-owned challenge. It CASes reserved/1 to
candidate_verified/2 with the old HMAC and authenticates SQL readback. Service fresh
proof/time checks follow all awaited writer work before commit.

Exact candidate_verified (or still-pending factors_consumed) replay compares the
private canonical attestation request commitment and immutable authenticated scope,
returns existing state after a rollback-only preflight, and cannot regenerate
options/candidate/timestamps or consume another factor. Other terminal states deny
candidate submission; they do not restart it. Changed DTO/proof key/run denies.

## Failure and time ownership
Retain entry, reader, verified and final-writer observations. Fresh checks must not
predate any retained observation/run update or exceed original candidate/reservation
deadline. Recheck signed intent at preflight and final boundary. Cancellation and
errors preserve primary identity and exact lease/original positive terminal release.
An actual committed-but-lost reply propagates; explicit authenticated retry may read
the stored candidate, never an automatic new writer/observer.

## Verification and limits
ROOT-only Python/runtime; agents source-review independently. Test real signatures,
real reservation + real synthetic WebAuthn attestation, actual SQL persisted candidate,
exact replay, invalid WebAuthn and rollback/clock/collision/CAS/cancellation boundaries.
Use accepted synthetic SQLCipher custody, existing venv,180s process-group bound,
512MiB prelaunch guard,max2 runtime groups,unique /private/tmp scratch and no caches.
No Git writes/install/network/installed DB/credentials/nativeauth/listeners/VPN/robot/
manualcleanup. Broader login/DPoP/family/public/installed/homeplay work stays incomplete.

Self-review: no new persistence format, generic proof framework, policy reopen,
client-trusted digest/verified output, attestation inside SQL or authority issuance.

