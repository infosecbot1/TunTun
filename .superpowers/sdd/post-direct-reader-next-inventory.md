# Next bounded async migration after direct passkey readers

## Recommendation

Migrate exactly **one original definition / five cases**:

`tests/integration/storage/test_owner_metadata_views.py::test_unreadable_detail_is_unavailable`

Original parameter values, in order: `label`, `version`, `control`, `time`, `missing`. This is a small independent negative-reader slice with an already available accepted fixture and exact matching profile seed. It needs no production/shared-fixture change, new fixture, policy decision, family qualification, HTTP/search/reopen capability, native owner or local closer.

This removes one test's dependency on the legacy native `runtime`, **not** a full-builder expression or a whole shared fixture. Other legacy runtime consumers remain untouched; do not delete `runtime`, `_profile`, imports or observers on the strength of this singleton.

## Source inspected and pins

Read the complete original target, its `_profile`/runtime setup, the complete existing `metadata_runtime` and `_profile` in consent support, existing accepted persona use of that fixture alias, actual reader authorization/profile path and snapshot decoding.

- Target module: `2565d865887c0f5172c24f3940ae635cf64b973630f59b2cbfcc8613edc73f8c` (target currently around lines 260–289).
- Existing consent support: `fba3da7c94aabbf59c5cb8b2fdf468e67f9513585333c270af20b9206519b4d2`.
- Actual owner metadata reader: `d5b51576b3aad44e3e1873ba0b63eb3d15d6299463564ee185e6f0d0ac9af300`.
- Existing lockout support: `36a20b9eafd9ed23ba1d3be7624cd6ed7e742bf94ee843c08ed39c405cbb9d6f`.

Counts are source-derived, not collection/pass evidence. This inventory does not alter or depend on direct-passkey helper application.

## Exact original obligations

The original seeds one ordinary active adult profile, then commits one of these corruptions before the real reader call. It expects `PermissionError` with the original match `owner_metadata_unavailable` in all five cases; no alternative authorization denial may replace that oracle.

| Case | Preserve this exact fixture mutation/input |
| --- | --- |
| `label` | `UPDATE subjects SET encrypted_display_label=? WHERE id=?`, `(b"x" * 28, str(subject))` |
| `version` | `UPDATE subjects SET version=2 WHERE id=?`, original subject ID; do not re-encrypt the version-1 label |
| `control` | Same label-column update, with real `rt.crypto.seal_display_label(rt.household, subject, 1, "bad\nlabel")`; do not replace it with malformed ciphertext |
| `time` | `UPDATE subjects SET created_at='2026-02-31T12:00:00.000000Z' WHERE id=?`, original subject ID |
| `missing` | Retain the valid seeded adult, but request a separate new `uuid4()`; no deletion or mutation of that adult |

Every case calls actual `SqlOwnerMetadataReader.profile(rt.context, requested_subject)`. The target never calls list/pagination, writes production profile state, consumes a grant or claims real profile creation. No new positive/control matrix is required to migrate it.

## Minimal concrete migration outline

1. Keep the original five-value `mutation` decorator. Add only a test-local indirect `lockout_case=["identity_base"]` marker and replace the `runtime` parameter with the existing `persona_metadata_runtime` fixture parameter. The module already aliases `persona_metadata_runtime = consent_support.metadata_runtime`, imports `consent_support` and `_canonical_await`, and registers the support plugin. Reuse that fixture object; do not modify it or create another native runtime.
2. Set `rt = persona_metadata_runtime`; obtain `subject = await consent_support._profile(rt)` **before** the later exercise. This existing helper owns its own tracked setup worker, so it must not be nested inside a canonical exercise. Its exact adult fields match the old seed: version-1 encrypted `Asha 花 é 🌻`, no guardian, guardian generation 0, absent traits/reminder/revocation, empty receipt IDs, active/authority/version 1. The accepted clock begins at the original `auth._NOW`; no advance is needed. The owner identity remap comes from the existing real accepted session fixture, not a fake authority.
3. Construct the actual `SqlOwnerMetadataReader` locally with `household_id=rt.household`, `async_uow_factory=rt.factory`, `clock=rt.clock`, `keys=rt.keys`, `authority=rt.service`. This is the existing accepted persona composition pattern: constructor is metadata-only and does not register a facade or allocate an original. Do not use the legacy `rt.reader` field, which the accepted fixture does not expose.
4. Run one `_canonical_await(rt.factory, exercise())` for the mutation and rejected read. Inside it, put the exact original mutation branch in a synchronous callback and invoke existing `_canonical_sql(rt.factory, callback, commit=True)`. The callback returns None only. For `missing`, preserve the separate random requested ID without transferring a UUID through `run_sync` or deleting the original profile; a no-op callback/committed owned setup boundary is sufficient. Keep the real reader invocation outside that committed mutation original but inside the exercise, with the original exception type/match.
5. Leave every neighboring definition/helper/import unchanged except any strictly necessary function-local `_canonical_sql` import. The fixture alone closes the factory and removes its own SQL observer. Any temporary test-local variables are ordinary data, not an engine wrapper or owner transfer.

The actual reader authorizes through the persisted owner service before selecting the target. Target adult corruption therefore does not alter the owner authority that must succeed first. Actual selection/snapshot errors become `owner_metadata_unavailable`; malformed/decryption/version/control-label errors are translated to that same original error by `_summary`. The missing-row path remains the real scoped select. No current signature mismatch was found.

## Boundaries and genuine risks

No source blocker found for this bounded slice. The two concrete implementation traps are (a) attempting to use accepted fixture `rt.reader` when it is absent, and (b) nesting the accepted `_profile` helper's canonical worker. The outline avoids both. No family guard patch, permission fallback, fake passkey result or owner generation change is needed.

The other small metadata tests are not automatically included. The detail/no-writes singleton expects the original owner's exact Unicode label; `identity_base` initially has a different valid owner label, so that later migration would need an explicitly scoped pre-measurement seed adjustment. The keyset/lookahead tests have ordering and callback-count constraints; they should not be swept into this small negative-detail migration. Native migration/downgrade tests and action-session seed helpers using raw DBAPI handles were inspected as alternatives but are not recommended over this already accepted helper match.

Next concrete task: author only this complete decorated replacement, independently compare all five input branches/error oracle and closed-data boundaries, then let ROOT apply and run the exact existing selector under the established supervisor. Preserve any real failure at its actual stage. No implementation or runtime acceptance is claimed here; no Python/import/static/native/Git/source operation was performed by this inventory author. Only this Markdown file was written.
