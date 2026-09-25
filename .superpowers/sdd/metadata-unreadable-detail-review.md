# Unreadable metadata detail — independent proposal review

## Verdict

**Spec and code-quality review: accept. No actionable source blocker found.** The complete proposal preserves the existing one definition / five cases and the intended real metadata-denial paths, with no new native lifetime or nested canonical workers. This is source acceptance only, not an applied-source or runtime verdict.

Reviewed the complete proposal `9ed8cbe18df96862b9ec6ef4842b730475de0a91a2f291d379ca86f41a041cf5`, original target definition and surrounding module setup, actual accepted fixture/profile helper, canonical worker/original cleanup and real reader/snapshot/crypto/authority dependencies. Fresh hashes match every proposal pin, including target `2565d865887c0f5172c24f3940ae635cf64b973630f59b2cbfcc8613edc73f8c`. No Python/import/runtime/native/Git or source edits were performed; only this Markdown review was written.

## Spec preservation

- The original parameter values and order are exact: `label`, `version`, `control`, `time`, `missing`. The added indirect phase is local to this definition and remains `identity_base`; the existing fixture alias depends on that fixture, just as the already accepted persona test does. No module-wide case expansion is introduced.
- A source-text comparison confirms the complete four mutation branches are identical after removing only their changed indentation: the `b"x" * 28` payload, version update to 2, real encryption of `"bad\nlabel"` at version 1, and impossible `2026-02-31T12:00:00.000000Z` timestamp, including SQL predicates and parameter order. All four target the newly seeded adult, not the authenticated owner.
- The original sole behavioral oracle, `pytest.raises(PermissionError, match="owner_metadata_unavailable")`, is retained exactly. No prior authority denial or earlier setup failure substitutes for it. The reader-presence assertion is the original legacy runtime setup assertion, not a replacement behavioral assertion.
- The missing case still seeds a valid adult, creates one separate random requested UUID, does not insert/delete that UUID or change the adult, and tests the real scoped lookup. Moving this pure UUID selection immediately after the empty committed setup transaction changes no tested state or error condition. The proposal explicitly accounts for that small control-flow difference; it avoids returning or mutating cross-worker state.
- `consent_support._profile(rt)` matches the original default adult seed: exact encrypted Unicode label and household/subject/version binding; adult/no guardian/generation 0; active/authority/version 1; no traits/reminder/revocation; empty consent IDs. The original `_NOW` and accepted `identity_base` FakeClock start are the same 2026-09-05 UTC instant, with no clock advance on this branch, the fixture session setup, helper or proposed exercise.

## Actual reader paths

The proposal constructs the actual `SqlOwnerMetadataReader` with the accepted exact factory, keys, clock and real `ProductionOwnerPasskeyAuthService`. The constructor performs no facade registration or SQL, so constructing it after the accepted fixture's earlier originals is valid. `metadata_runtime` has already committed its explicitly synthetic persisted session linked to the actual active base credential and validated it through the real authority. This remains reader/service fixture evidence, not WebAuthn issuance, family qualification or an action grant.

The target corruption cannot alter that owner principal because the helper creates a distinct adult subject. Actual `profile()` validates current owner authority before selecting the target:

| Case | Preserved actual denial path |
| --- | --- |
| `label` | The 28-byte value passes snapshot envelope-length bounds, then fails the actual profile envelope magic/decryption path; `_summary` maps the failure to the original metadata error. |
| `version` | Stored version 2 remains a valid snapshot integer but no longer authenticates the original version-1 ciphertext's associated data; the actual crypto failure is mapped by `_summary`. |
| `control` | Valid encryption decrypts to the newline-containing string, which fails the actual `DisplayLabel` control-character constraint; `_summary` maps the validation failure. |
| `time` | Actual `parse_utc_storage` rejects February 31 during snapshot conversion; `profile()` maps the `ValueError`. |
| `missing` | Actual household-scoped `select_profile` finds no row and raises its missing-profile `ValueError`, mapped by `profile()`. |

The relevant current paths are `owner_metadata_views.py:58–179`, `owner_metadata_snapshots.py:67–155`, `profile_crypto.py:74–195`, `profile_consent_dtos.py:28–65,136–175`, and actual owner-session validation in `owner_passkeys.py:595` / `owner_auth_repositories.py:1601`. No method is monkeypatched, no DTO is fabricated and no decryption or SQL check is bypassed.

## Quality, ownership and scope

The reused fixture's session `_canonical_await` finishes before yielding. The reused `_profile` helper then completes and settles its own canonical setup worker **before** the proposed `exercise()` starts. The replacement contains exactly one `_canonical_await`, around that later exercise; `_canonical_sql` does not create another worker, and its real owned original commits and completes terminal release before the independent reader original opens. There is no nested `_canonical_await` or overlapping setup/read original.

The mutation callback returns only `None` in all five cases; SQL results, live rows and mutable state do not escape it. The real reader retains its existing rollback/error cleanup under the fixture-observed factory, and the outer canonical worker verifies release. Existing metadata observer setup/teardown remains unchanged. The fixture remains the sole factory/engine/path closer; the proposed replacement contains no engine/factory creation, `aclose`, raw engine transaction or new authority scope.

All identifiers used by the block are either its parameters/local bindings, function-local `_canonical_sql`, or already present module dependencies. Fixture registration and imports need no additional patch. The exact replacement boundary is unambiguous and leaves the neighboring tests/legacy runtime unchanged. There is no shared-helper or production delta and no direct full-builder-count reduction implied by this migration.

ROOT should retain the proposal's bounded five-case selection and compare the applied whole-file reconstruction before accepting execution evidence. This review does not assert formatting, collection, runtime success, broader module acceptance or full-goal completion.
