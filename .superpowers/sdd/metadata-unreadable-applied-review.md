# Unreadable metadata detail — independent applied-source review

## Verdict

**Accept the applied source. No actionable application defect found.** The current entire file is exactly the preserved baseline plus the one independently reviewed replacement, with no formatter successor or neighboring edit at this checkpoint. This is a bounded spec/quality and preservation review, not final regression acceptance.

Read the complete original/current source, complete reviewed proposal and applied diff, plus current helper/fixture/reader dependency pins. No Python/import/static/test/native/Git/source edit was performed by this reviewer; only this Markdown artifact was written.

## Exact full-file reconstruction

- Baseline `/private/tmp/tuntun-direct-passkey.qeTH2J/metadata-original.py`: **45,112 characters**, SHA-256 `2565d865887c0f5172c24f3940ae635cf64b973630f59b2cbfcc8613edc73f8c`.
- Reviewed proposal: `9ed8cbe18df96862b9ec6ef4842b730475de0a91a2f291d379ca86f41a041cf5`.
- Applied `tests/integration/storage/test_owner_metadata_views.py`: **46,294 characters**, SHA-256 `5f7a7fe59e1c857132a8e1148ab5b07ec0186d99d880e09bd4f023b016b8c9d3`.
- Applied diff: `70b0be0efc217acd987b06cf91a8af1a1c7b019ccb6ddca127d6c7f69d0bdcd7`.

Two independent pure-text reconstructions both equal the entire current file, including whitespace and EOF:

1. Replace the original complete decorated unreadable-detail definition with the proposal's exact Python block, preserving its original separating blank lines.
2. Apply the saved unified diff's single hunk to the baseline, verifying every context/deleted line against the original before applying additions.

Prefix before character 9,239 is exact. The original following-decorator boundary is character 10,519 and the applied boundary is 11,701; the complete suffix from that boundary is exact. There are still 28 top-level definitions in identical name/order: 26 functions and two classes. Thus **27 neighboring definitions are unchanged** (25 functions plus two classes), along with module imports/constants/plugin/fixture alias and all intervening text. The previously accepted child-schedule singleton, persona test, legacy runtime/helpers and following revoked/lookahead definition are untouched. The applied target block equals the reviewed proposal exactly; no source-only approximation or formatter adjustment is being accepted by inference.

## Original behavior retained

The five original values and order remain exactly `label`, `version`, `control`, `time`, `missing`. Source-text comparison confirms all four complete mutation branches match the original after removing only indentation differences, including exact SQL predicates, parameter order, `b"x" * 28`, stored version 2, valid encryption of `"bad\nlabel"` at version 1, and the impossible February 31 timestamp. The original `pytest.raises(PermissionError, match="owner_metadata_unavailable")` is exact and still encloses the sole tested real reader call.

The missing case retains the valid seeded adult and requests one separate UUID after an empty committed setup transaction; no deletion or ownership substitution was introduced. This is the previously reviewed pure-ID selection movement, not a new applied control-flow difference. The added reader-presence assertion carries forward the old runtime's setup check rather than weakening or replacing the denial oracle.

The existing fixture supplies a valid, explicitly synthetic persisted reader session through the real owner authority. The accepted profile helper still creates a distinct adult before the exercise; none of the corruptions target the authenticated owner. Therefore the actual target-reader paths remain: malformed envelope denial, version-associated-data failure, decrypted control-character validation failure, invalid stored-date parsing, and missing household-scoped row. The real reader and actual crypto/snapshot/error mapping remain in use, with no fake success or substituted authorization denial.

## Custody and dependency check

The fixture's session worker is settled before fixture yield; the reused `_profile` helper's own canonical worker completes before the target's one later canonical exercise. The actual target invokes `_canonical_sql(..., commit=True)` within that exercise, not another `_canonical_await`; its mutation original completes before the separate reader original opens. The callback returns `None`, and the missing UUID is generated on the exercise task rather than passed out of `run_sync`. No nested canonical worker, raw engine access, new engine/factory/native owner, local closer, facade registration, family writer or qualification was introduced.

Fresh helper/support/custody/reader/snapshot hashes still match the proposal pins: the accepted consent-view helper, `tests/owner_lockout_support.py`, `tests/fixtures/owner_lockout_custody.py`, production metadata reader and production metadata snapshots are unchanged. All identifiers/fixtures referenced by the actual block are supplied by existing module bindings or the one function-local import. The source acceptance from `metadata-unreadable-detail-review.md` therefore applies to the exact applied code, not merely to a similar replacement.

## Runtime boundary

Read ROOT's saved `metadata-unreadable-focused.json`: terminal **`b39666`**, exit 0, **five passed**, two known warnings, **4.66 seconds**. This is ROOT's focused execution evidence, not a reviewer rerun or final combined regression result. No static/format completion or 127-case regression claim is made here; those remaining evidence gates belong to ROOT's later verification record. Broader metadata-module acceptance and full delivery remain incomplete.
