# Metadata authorization/pagination — two bounded boundary findings

Source-only findings against frozen metadata **eb0dd82349d06e5e0b2c5d39b94f66829600e78c175fcc6d2b242e113e897da0**, the exact four original bodies, accepted `metadata_runtime`, original and accepted owner seeds, current reader snapshot ordering and canonical worker helpers. The author separately owns the complete proposal; this is not a duplicate proposal or full review. No Python/import/runtime/native/Git/source changes occurred.

## 1. Preserve the actual owner/lookahead relation

The old passkey seed supplies owner UUID `00000000-0000-4000-8000-000000009402`; accepted identity-base supplies `00000000-0000-4000-8000-000000009202`. Both are an active **owner** at authority generation/version 1, created/updated at **2026-09-05 12:00 UTC**. The accepted support module imports `NOW` from installation lifecycle → clean bootstrap preflight, not the unrelated September 20 constant in the recovery module from which it imports the owner IDs. The shared accepted metadata fixture adds a session/credential-authority row, not another subject.

`select_profiles` orders by **created_at ASC, id ASC**, fetching `limit + 1`. Consequently, after the exact inactive seed `UUID(int=(1 << 128) - 1)`, both old and accepted setups have precisely the same relevant two-row relation: valid owner first, inactive maximum-UUID row second. The unfiltered `ProfileFilter(limit=1)` must therefore fail because the **lookahead row** is inactive, before decoding even the valid returned owner. Keep that unfiltered request, the maximum UUID, equal creation time and separate detail/active-false calls. Filtering the page to adults, removing the owner, changing its class/time or making the inactive subject the sole selected row would make an easier but different assertion.

The accepted owner's encrypted label initially represents `Synthetic recovery owner`, whereas the legacy runtime replaced it with `LABEL`. Both are valid encrypted labels, so that difference does not turn the inactive-row test into a malformed-owner test: the required decoder count remains zero before any label decode. Do not corrupt/change the label to force the denial. Where the initial cursor test performs a successful unfiltered read, preserve the original **valid `LABEL` input** using the already accepted label-only canonical update before that read. Retain exactly the owner plus one active adult, genuine first-page decode and non-null next cursor. Do not change owner ID or authority rows to mimic the legacy seed.

For the keyset test, the explicit `ProfileClass.ADULT` filter excludes the accepted owner just as it excluded the legacy owner. Retain exact seeded IDs `UUID(int=i + 1)`, common `auth._NOW` creation time, counts 3/101, and both active-filter values. Every page must still be followed by the original first-adult **updated_at/label** mutation; its creation key is unchanged, so traversal remains stable. The equal `found == subjects == calls` oracle proves returned order and no lookahead decode, not merely the correct count.

**Finding:** no owner/time/class mismatch blocks this migration. The concrete requirement is preserving these row relations and valid-label inputs, not recreating or transferring the owner. Communicated to author and ROOT.

## 2. Separate large setup from the pagination worker without nesting

The actual helpers have distinct ownership behavior:

- `_canonical_await(factory, coroutine)` creates one registered task, waits with the existing ten-second bound, then settles that exact worker and proves its originals released before removing the worker registration.
- `_canonical_sql(factory, callback, commit=True)` does **not** create another task. It owns one same-factory `owner_original`, runs the callback, commits, exits and proves outcome/physical release.
- Existing `consent_support._profile` and `_write` **do** call `_canonical_await` themselves and must not be called from inside another tracked exercise. They also do not preserve this batch's custom UUID/inactive/revoked profile inputs.
- The author's current `_accepted_profile` in proposal `61a0d8c…` calls only `_canonical_sql`, preserving the original INSERT/defaults/times and one committed transaction per profile. Its current use inside one exercise is therefore **not a nested-worker bug**.

There is nevertheless a bounded setup-duration risk: the current keyset exercise includes all 101 sequential original allocations/commits plus pagination under one ten-second worker deadline. This is not an observed timeout and does not justify predicting failure or increasing the deadline.

The supported decomposition is to call `_canonical_await(rt.factory, _accepted_profile(...))` **sequentially from the outer pytest test** for each of the 3 or 101 seeds, then invoke one separate pagination exercise. This keeps the existing helper unchanged, preserves every original per-profile transaction/commit and insertion order, and completes/settles each seed worker before the next. It neither batches SQL into a new transaction nor adds an engine/factory/lifetime. UUIDs returned by the async helper are plain fixture data; each SQL callback still returns `None`, and no native original/Row/cursor crosses the boundary.

The later pagination exercise then contains only three pages for `limit=1,count=3`, or two pages for `limit=100,count=101`, plus the final empty guest query. For each page: await the real reader to return after its own rollback/exit; append the returned IDs; await `_canonical_sql` for the exact update and commit; only then inspect `next_cursor` and possibly break. Preserve the mutation **after the final page too**, as the original does. All decoder observation and `found/subjects/calls` assertions remain in that exercise. Do not hold an original open across the reader or start a helper-owned worker from inside it.

ROOT's existing overall native supervisor/resource limits and per-worker deadlines remain unchanged; this decomposition is source-supported setup isolation, not a runtime-pass promise. Any actual timeout/cleanup uncertainty still requires retention and diagnosis. The accepted fixture remains the sole physical finalizer throughout.

**Recommendation:** preserve the owner's existing class/ID/times and exact page relationships; retain the initial cursor's label-only setup. Prefer sequential outer seed workers plus one read/update pagination worker for the 3/101 seed branch. There is no need for a new fixture phase, altered SQL transaction semantics, extended timeout or fabricated authority.
