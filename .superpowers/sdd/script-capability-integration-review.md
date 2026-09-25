# Script capability integration — independent source review

2026-09-25. Reviewer: `family_activation_builder`. **No blocking source or proposal finding.** The applied script changes implement the approved narrow dependency extraction; they do not change native resource ownership, database/configuration policy, authorization checks, or receipt-verification algorithms. This is a source/spec/quality verdict, not native integration acceptance.

## Reviewed scope

Read both complete proposals (`release-capability-composition-delta.md`, `security-capability-tests-delta.md`), both applied unit modules, current scripts, relevant real factory/facade/authentication/evidence/consent constructors, and the two legacy hook adaptations. Compared both scripts directly against ROOT's complete `release_ceremony_composition-before.txt` and `security_gate-before.txt` snapshots with read-only `diff -u`. No Python, imports, tests, native operations, Git operations, or non-Markdown edits were performed by this reviewer.

## Production comparison

- Release differences are exactly capability imports, two `_ReleaseRuntime` field annotations, the local helper import, and dependency construction. An additional trailing blank-line removal has no semantic effect. `_PartialReleaseRuntime`, `_ReleaseRuntime.aclose`, composition registration/close/aclose/Runner behavior, engine acquisition and configuration checks, partial ownership registration/removal, error retention, and all release writers/verifiers are unchanged.
- Security differences are exactly helper imports/construction and the real proposal/authentication objects passed into the existing verifier, plus the same harmless trailing blank-line removal. Path/symlink checks, actual secret/key loading, engine/factory reference assignment, known/unexpected exception handling, close ordering, current candidate binding, action policy version, real parameter verifier, real receipt validator, and the entire persisted verification algorithm are unchanged.
- Both scripts retain their existing full key-bundle load. They construct the real local authentication service with receipt-root secret material and action-parameter binding material. The evidence helper checks that authentication belongs to the exact supplied factory before registering facades. The claim authority receives the exact real proposal/authentication objects returned to the caller. Base facade registration remains followed by proposals, signed receipts, and signed execution claims, before any original allocation.
- Release uses the real `ConsentReadService` with the same factory and `HmacReceiptSigner(keys.receipt.root_key, key_id=keys.receipt.key_id)` mapping used by full identity composition. It has no mutation or close surface. The existing family verifier still performs its two authenticated current reads, exact receipt equality/type/guardian/generation/purpose/policy/time checks, and existing denials; no older-receipt fallback is introduced.
- The retained `action_memory` field name now contains `ActionEvidenceRuntime`. All release uses require only its actual proposals, source, provenance, and parameter-commitment collaborators. No consumer in this script needs a removed memory provider or mutation coordinator.
- General action-memory composition still requires exact `InstallationOwnedMutationScope`, then checks factory identity before calling the same evidence helper. No default authority, qualification grant, owner-lockout bypass, alternative installation mapping, or new native owner was introduced. Existing release local-auth behavior is unchanged and must not be relabeled genuine WebAuthn issuance.

## Test/API quality

The three release cases and four security cases are coherent non-native constructor tests. Their allocation-boundary replacements are explicit recording objects; the actual base builder still validates the clock and installs its two real facade batches. Real key loading, authentication, evidence composition, HMAC objects, and script ownership methods remain in the exercised path. The facade-name expectations match current source.

Release covers both existing engine-selection branches without allocating an engine, exact shared factory/authentication/clock dependencies, real consent HMAC verification with a distinct wrong key ID, absent mutation capabilities, and partial-runtime retention during a real helper's receipt-facade registration failure. Its finalizers are the existing composition finalizers over recording resources. The security test binds real receipt/claim facades only to an inert token; current repository constructors store that token without executing a transaction. It verifies actual repository/claim-authority/authenticator identity and tests preserved known-error versus unexpected-error translation and cleanup order.

No test invokes a receipt verifier to manufacture success, supplies an allow-authentication stub, fabricates a principal/grant, or claims family qualification. Connection/original tripwires prevent these tests from becoming storage integration tests. Security's close-failure/retry is explicitly a non-native bookkeeping counter: it does not establish safe retry or completion of a failed native close. These constructor tests do not replace release-writer execution, persisted suppression success, cancellation, or native lifecycle coverage.

## Legacy hook adaptations

The partial-runtime fault-stage names now target narrow authentication and evidence construction after the same factory acquisition; key-load failure remains unchanged. Existing matrix dimensions, ownership/cleanup/error predicates, and helper lifetime remain obligations. The cancellation observer now patches `ConsentReadService.require_current_in_uow`, saves the real method before patching, and delegates it on the same original after the existing hold. This matches the actual standalone reader used by release; changing only the former subclass target would miss the new runtime.

Neither hook adaptation migrates the legacy fixture's native ownership. These two modules remain **unverified native after adaptation**, and this review does not authorize collecting/executing their existing legacy native fixtures or transferring ownership to the accepted fixture.

## Evidence audit and remaining boundary

ROOT reported expected release RED `ddb1ed` (three full-composition tripwire failures) and the focused 12-case constructor/component GREEN run in session `32522`; terminal GREEN/static results were not yet supplied when this review was written. This reviewer makes no independent runtime-pass claim. Record ROOT's terminal evidence separately.

The overbroad child-trial run `1bd398` / session `81454`, terminal `813ae1` (76 passed), is **excluded from approved acceptance evidence**, as documented in `script-capability-selection-incident.md`. It selected legacy native lifetimes outside the accepted boundary; a green result does not authorize that selection or future legacy runs. The corrective exact accepted-node run (reported session `88250`) must retain its own terminal evidence and cannot retroactively validate the excluded run.

Remaining scope is unchanged: accepted component custody can establish real evidence/consent behavior within its existing owner, while these new tests establish script constructor wiring and simulated cleanup sequencing. Script-owned native release/suppression integration remains a separate unverified obligation until an allowed lifetime path is explicitly available. No broader project-blocked conclusion follows from that boundary.
