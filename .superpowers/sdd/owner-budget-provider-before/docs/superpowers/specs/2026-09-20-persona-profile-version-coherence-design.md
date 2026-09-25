# Persona profile-version coherence design

Date: 2026-09-20

## Scope and authorization

The active goal remains finishing Phase1, not this prerequisite alone. The
accepted async repair is preserved. Owner-read integration exposed a reproduced
active-profile failure; the user's permission for small design changes covers
restoring the existing encrypted-field invariant. No new public API, encryption
format, authority policy, retention policy or real-system operation is proposed.

## Evidence and alternatives

A real migrated SQLCipher probe through ProfileService.update_persona_traits_in_uow
(clear) committed version1→2 while leaving encrypted_display_label unchanged.
ProfileCrypto opens it only at version1 and rejects current version2. Replace
seals only the new traits at version2 and has the same label failure. See
.superpowers/sdd/owner-metadata-contract-check.md.

Chosen approach: decrypt the current label after all existing authorization,
scope, state/version and replacement-consent validation; reseal it for the new
version, then CAS-write both encrypted fields with the version/timestamp change
in one SQL statement and transaction. Required internal repository argument
prevents a future caller from accidentally omitting the resealed label.

Rejected alternatives: trying historical versions on read weakens the exact AAD
binding and conceals inconsistent rows; dropping version binding changes the
security contract; adding independent field-version columns requires an
unnecessary migration and broader compatibility work.

## Contract

Persona replace/clear on a current active profile preserves the exact Unicode
label and maintains decryptable selected traits at the new version (or NULL for
clear). Old-version opening of the new label fails. Authority, parameter binding,
current replacement consent, expected-version CAS, audit and rollback behavior
remain enforced. Clearing remains available after personalization consent
revocation to the otherwise authorized subject/guardian.

The same transaction must write encrypted_display_label, encrypted_persona_traits,
version and updated_at. A crypto, stale-version or audit failure cannot leave
one field advanced. No plaintext label is persisted or logged. An already
inconsistent envelope fails closed; no old-version guessing or recovery is added.

Revocation/deletion/tombstone field treatment and owner visibility remain separate:
this change preserves their behavior and does not claim those reads are complete.
Owner-read Group1 is still incomplete; it must not be declared done using only
newly created version1 profiles.

## Verification and constraints

Use real ProfileCrypto and temporary migrated SQLCipher for replace, clear,
repeat transitions, Unicode-label preservation, wrong-version rejection,
malformed/swapped envelope failure, stale command and rollback proof. Existing
fake repository must mirror the new atomic signature, not pretend production
decryption succeeds. Run persona/identity/profile-lifecycle regressions and
scoped strict typing, lint/format/compile; review exact pre-task diffs.

Existing .venv only; no installs/network/new venv. No production data, keys,
Keychain, providers, hardware, listener, deployment or release. No staging,
commits, reset, clean, reclone, push or merge. Preserve all prior dirty work.
