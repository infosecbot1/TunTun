# Guest signed/expiry migration — independent source review

2026-09-25. Reviewer: `family_custody_review`. **No concrete blocker found in the five test replacements, conditional on ROOT's separate acceptance/application of `guest_identity_base`.** Read the full 515-line proposal, all five original bodies, unchanged setup/signing/restoration helpers, actual envelope signer/verifier, sequence store, guest services and closed-data worker boundary. Read-only shell and this Markdown edit only; no Python/import/runtime/native/Git execution.

Reviewed proposal SHA-256: `232fd1d57fc229adbe29ad375bc4082ef1600f9450f9bb097af34d9ba0630984`. Original test-module SHA-256: `075834d5b76b145d3dfeff3119cabf84b3835c14dee86e8888dbbf9149dd12d0`. Separately proposed fixture delta SHA-256: `98dbb5b8334f8e9cd87b0f0ee7e5e01b3fe58bcf54b29122cd82d6f386ca0cb2`.

## All five original oracles retained

1. **Signed positive:** generated Ed25519 private key, unchanged event helper and actual signing/verification, real `PersistentSequenceStore(...).accept`, real presented challenge, complete exact persisted event dictionary including commitment value from the verified envelope, presentation/purpose assertions and literal global `subject_count == 0` all remain.
2. **Forged envelope:** actual signed envelope is still changed only to the base64 encoding of 64 zero bytes. Actual `verify_envelope` must raise `invalid envelope signature`; the same real absent-presentation challenge request must deny `guest_disclosure_presentation_mismatch`; global event count remains zero. No successful presentation is preseeded and no forged event is submitted to persistence.
3. **Wrong device:** both original devices remain in the same household; the active session belongs to the first. The second device's genuinely signed/verified event is actually accepted by the sequence store before the unchanged presentation-mismatch denial. The migration does not substitute missing persistence or invalid signature for the wrong-session-device predicate.
4. **Within-session expiry:** real challenge issuance precedes unchanged HMAC restoration at `now + 29 minutes`, committed under the exact fixture receipt key bundle. Real `yes` acceptance remains at `now`; signer key ID, receipt/challenge linkage, accepted/consumed timestamp and persisted `(challenge_id, 1)` assertions remain exact.
5. **Overlong expiry:** the same genuine restoration uses `now + 31 minutes`. Real `yes` acceptance at `now` still denies `active_guest_disclosure_challenge_required`; matching key ID, open challenge and zero receipts remain exact. The real repository's session lifetime is 30 minutes, and the service checks the restored HMAC before the session-expiry bound. No invalid-HMAC or artificially advanced-clock substitute is introduced.

Every original SQL selection/predicate, signature/receipt key, explicit time, setup order and assertion line survives. Each definition still represents one case with one test-local indirect value. No added matrix or changed shared helper is present.

## Real signing and evidence boundaries

The unchanged `_verify_reachy_guest_disclosure` calls actual `sign_envelope` and `verify_envelope` with the generated key and existing payload-HMAC material. Those functions validate the payload commitment and event/key/time scope and perform actual Ed25519 signing/verification. `PersistentSequenceStore` stores the verified event through the supplied factory, advances the actual device sequence and inserts the actual event receipt before commit; it does not create an engine/factory or return a forged success.

The restored-expiry helper uses actual `HmacReceiptSigner.sign_fields` and commits the original expiry/HMAC update. Actual guest services produce/read their own challenge/receipt state afterward. No signer, validator, sequence store, repository, audit writer or consent service is patched.

The generated keys and seeded device/session context remain isolated test inputs, not proof of real device enrollment, installed Reachy identity or physical attendance. The expiry cases retain their original synthetic presentation rows. The five originals do not contain the bootstrap raw-response/privacy scan, so this review does not invent such coverage here; those predicates belong to the separate bootstrap proposal. Payload commitment and selected persisted fields remain exactly as originally inspected.

## Custody and closed-data materialization

Each replacement checks the exact observed factory and shared identity/services, then runs one `_canonical_await(factory, exercise())`. Setup/restoration SQL uses `_canonical_sql(..., commit=True)`; readback SQL uses its rollback default. Its existing `owner_original` retains actual release/outcome checks. All real service/sequence-store originals run under the same tracked worker and factory. There is no raw engine access, late facade registration, new native owner, local close, reopen or cleanup replacement.

Readback conversion happens **inside** each synchronous callback, before `run_sync` inspects the result: the signed positive returns a plain dictionary and integer; forged returns an integer; within-session returns two plain tuples; overlong returns a string and integer. Wrong-device returns no test-authored readback. No SQLAlchemy `Row`/`RowMapping`, cursor, generator or connection crosses the boundary. The expiry restoration returns only the signer key ID string. These shapes satisfy the existing exact built-in recursive result rules without changing/bypassing the inspector.

The one tracked exercise is not a single encompassing transaction. Each existing real service retains its own commit or rollback; canonical setup/restoration remains separate. Fixture finalization remains the sole closer.

## Fixture prerequisite and scope

The supplied `guest_identity_base` proposal exposes exactly the fields the replacements consume and no household/owner. It skips the synthetic owner seed only for this explicit view, preserves the actual accounting/full identity composition and bound authority, and returns before canonical credential/reconciliation. The tests therefore retain their original household inserts and literal empty-subject predicate instead of deleting an owner, filtering the count or weakening it to one. This source review of consumers is not independent native acceptance of the fixture.

Existing `identity_base`, the prior two migrated tests, all shared helpers and external consumers remain outside these five replacements. The builder/helper must remain for the 15 external dependencies even after both in-module five-case proposals are applied. No whole-module, external-consumer, installed-home or full-goal claim follows.

Applied-ten source comparison is pending ROOT's notification. This review records proposal/source compatibility only and makes no test-pass or cleanup-success claim.
