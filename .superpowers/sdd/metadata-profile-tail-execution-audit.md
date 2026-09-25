# Metadata profile tail — independent execution evidence audit

**ACCEPT for the bounded recorded run.** Source/artifact inspection supports 40 distinct selected cases passing, not 44, and not the remaining enrollment matrix or whole suite. No Python/import/test/native/static runtime was executed by this reviewer.

## Actual terminal evidence and selection

- `metadata-profile-tail-final-launch.json` records launch `d79355`, session **15620**, unique scratch `.../tuntun-metadata-tail.5GONfy/final`. `final-terminal.json` retains intermediate poll `10cac5` and actual terminal **0791f7, exit 0, 40 passed, 2 warnings in 46.90s**. The pass claim rests on that exit-bearing terminal, not the earlier dots/poll or launch handle.
- Focus launch `f4215a`, session **6017**, separate `.../focus` scratch terminates at **145dfc, exit 0, 4 passed, 2 warnings in 5.12s**. These four cases are a subset of the final selection and are not added again. Both recorded handles have terminal outcomes.
- Independently parsed final command arguments exactly equal `final-nodes.json` in order: **17 unique full `file::test` selectors**, with the two newly migrated selectors as the final suffix. The focused command contains precisely those two selectors. No whole-module selection, hidden broad selector or duplicate is present.
- Reading the actual decorators gives case counts, in manifest order: `1,4,1,1,5,1,1,1,4,1,1,2,4,8,1,1,3`, totaling **40**. Of these, **38 are database-backed accepted-custody cases**; `test_reader_feature_exists` and `test_direct_passkey_read_rejects_authority_before_credential_projection` are the two non-native controls. The previous auth36 is included; historical capture66/reader127 are not fresh reruns or additive evidence.
- Both commands preserve ROOT's existing 180-second child supervisor, 512-MiB disk precheck, existing `.venv`, no bytecode/cache, separate scratch, and child process-group termination/reap on supervisory failure. The terminals show the known LangChain pending-deprecation and support-module assertion-rewrite warnings, not a clean zero-warning run. No cleanup success is inferred for an unrecorded/failed run.

## Source pins and preservation context

Parsed `metadata-profile-tail-final-pins.json` and predecessor `metadata-auth-pagination-final-pins.json`: both contain the same **44 paths**, with no additions/removals and **43 unchanged hashes**. The only changed path is `tests/integration/storage/test_owner_metadata_views.py`, from `2020b0d12625354ea63fccf26e5290a191f6ed66ec1126e10db75cce196c68ab` to **`d5abcf60bf0ee06c8a5ede8efef91b2d31fa5d98c9a2bbd5fd2420215929daf7`**. Shared fixtures/helpers, production and reader dependency pins are unchanged.

An independent fresh shell SHA-256 read of all 44 paths matched every final manifest entry before ROOT began the successor enrollment application; ROOT was notified that the pin check was complete. This is the frozen tail-run source snapshot, **not** a claim that the metadata file must remain at that hash after the separately authorized next slice. Recorded ROOT pin check `201e10` independently agrees.

`final-statics.json` retains actual exit-zero outcomes: Ruff **ae93fb**, formatter check **acd82f**, and source-preservation AST check **16624c**. The latter reports all **54 neighboring top-level nodes/imports/helpers unchanged**, complete original six-input/exception/whole-empty-SQL body retained after reader aliasing, and complete lookahead seed/corruption/decoder/read/denial restored after documented ownership transforms. These are ROOT's execution records, not tools rerun by the reviewer. Applied implementation review is a separate artifact; this audit does not replace it or broaden the two-definition scope.

## Inventory and claim boundaries

The full-builder inventory JSON is exactly equal to the auth-pagination predecessor: **38 textual expressions in 21 files, accepted fixture 1, outstanding 37 in 20 files**. Migrating consumers of an existing shared fixture does not itself remove its builder expression.

The legacy-source inventory arithmetic is consistent: **10 definitions / 53 source-expanded cases → 8 / 49**, removing only the wrong-input singleton and three lookahead-corruption cases. This is a source inventory, not a passing-test count. The proposed first enrollment36 and remaining13 are not accepted by these 40 results.

No inflated count or completed-home/full-Phase-1 claim was found in the bounded ROOT verification report. The actual current-owner reader and existing accepted custody were exercised, but this does not establish native WebAuthn issuance, new family qualification, installed/home readiness, full search, Gate B, robot/VPN acceptance or whole-suite completion. No source modification, new factory/native owner, lifetime transfer or cleanup is authorized by this audit.
