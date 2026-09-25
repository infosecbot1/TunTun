# Stored metadata classes: independent proposal review

## Verdict

Spec: **ACCEPT**. Quality: **ACCEPT**. No concrete blocker found in the complete proposed replacement of `test_every_stored_class` (one definition / four cases). This is source acceptance only, not an applied-source, static-check, or runtime result. No Python/import/runtime/native/Git/source edits were performed; only this Markdown report was written.

Reviewed the entire proposal `eb0339684e90970178b4edc44c8259230f50908c45102512fdfa00ce4d5d7ab4` against current metadata source `5f7a7fe59e1c857132a8e1148ab5b07ec0186d99d880e09bd4f023b016b8c9d3`. Fresh hashes confirm the proposal's consent-helper and owner-lockout-support pins (`fba3da7c`, `36a20b9e`), the actual metadata reader (`d5b51576`), and accepted custody (`8a268925`). No unseen patch is approved.

## Original behavior and seed inputs

The four original parameter values and order, `owner`, `adult`, `k2`, `n1`, are unchanged. The exact original assertion remains `assert result.profile_class.value == profile_class`. The owner branch reads the actual current owner's row; each non-owner branch inserts and reads exactly one corresponding profile. The proposal does not add an owner row or substitute a fabricated DTO or authorization denial for successful real projection.

The explicit label adjustment is necessary for faithful fixture-data preservation: the old runtime seals `LABEL` (`Asha 花 é 🌻`) into its owner's version-1 label, whereas the accepted owner starts with `Synthetic recovery owner`. The proposal retains the exact SQL `UPDATE subjects SET encrypted_display_label=? WHERE id=?` and the same sealing arguments, mapped to the accepted household/owner. It changes no class, version, generation, current-owner pointer, session, or qualification field. It executes for all four cases, just as the legacy runtime's owner-label setup did.

The unchanged `consent_support._profile` matches the old helper's relevant default row fields: new UUID in the same household; adult guardian None/generation 0; K2/N1 guardian the accepted owner/generation 1; the same version-1 Unicode label; no persona/reminder/revocation; empty receipt IDs; active and authority/version 1. The actual `SqlProfileRepository.insert` persists those fields and checks one inserted row. The accepted `FakeClock(NOW)` begins at the same `2026-09-05 12:00 UTC` as the original `auth._NOW`; these paths do not advance it. The original test had no SQL-observer/no-write assertion, so observing accepted setup SQL does not weaken or falsify another predicate.

## Real reader, imports, and custody

The existing module already supplies the `persona_metadata_runtime` alias, owner-lockout plugin, asyncio marker, `Any`, `importlib`, `LABEL`, and `_canonical_await`. The added indirect `identity_base` parameter supplies the alias's `lockout_case` dependency; it does not depend on the source module's pytest marks propagating with an imported fixture. The sole local `_canonical_sql` import resolves an existing API.

The accepted fixture binds the actual service, factory, keys, owner, and clock. Its real owner-passkey service validates an explicitly synthetic persisted administrative session and credential link before yielding. `SqlOwnerMetadataReader` construction checks/stores those dependencies without allocating an original or registering facades. Its read opens the actual factory original, validates current authority, selects the household-scoped row, validates and decrypts its label, constructs the real `ProfileView`, and explicitly rolls back.

Worker order is coherent and non-nested: fixture session seed settles before yield; the owner-label canonical SQL worker commits and settles; the non-owner repository helper, when needed, starts and settles its own canonical worker; then the reader's canonical worker runs and settles before the assertion. The label callback returns None, not a live SQL result. `_canonical_sql` checks transaction outcome, exit completion, and terminal release; `_canonical_await` retains/cancels/settles failures through the existing tracked-worker contract. The returned reader DTO crosses the async task boundary, not a raw SQL-worker row boundary.

No raw engine access, second factory/native owner, local close, reopen, transfer, new family scope, fixture edit, or fake qualification is introduced. The fixture retains sole native shutdown/disposal/path-cleanup ownership; the metadata view removes only its own SQL observer. Repository seed profiles and persisted reader-session inputs remain explicitly synthetic, not a proof of consented family creation, WebAuthn issuance, genuine grants, or owner recovery qualification.

## Bounded handoff

Apply only the complete decorated target definition; preserve all imports, helpers, shared fixtures, and neighboring unreadable-detail/child-schedule definitions byte-for-byte. ROOT still needs actual whole-file reconstruction, any recorded formatter successor, and its authorized four-case execution with terminal fixture cleanup. The legacy runtime should not be executed to manufacture RED. This removes one legacy-runtime consumer, not a full-builder expression, and does not establish broader metadata-module or whole-goal readiness.
