# Independent owner-approval views applied-source review

Verdict: **SPEC — PASS. QUALITY — PASS.** No applied-source blocker or finding remains. The sole exact-review finding is closed: `_accepted_producer` no longer returns an `engine` member, and none of its unchanged consumers requires one.

Reviewed current `tests/integration/storage/test_owner_approval_views.py` (`0fb4bcca2ba15471a5d87743f4c3a2fe8f9af7dd31865e4c51289169ee661a5e`) against the frozen original (`c0d3c46003e942cb8423efe95e2afd1db2104918c351ad3b60b64a35c54c71d7`), applied diff (`0fae28e5f9d64a48b86c82ff4e89bb890d055f695564e8b43479706863b24430`), corrected exact proposal (`96c6e92ec19294defc915cb1ca473ddb6ea526fb0bf4c8aba3bae39ca92b4de4`), root plan and saved static evidence (`ef229764d1b8e26ac4d4e0801beb6fc3d6737047aabc9ca15742386cf55fafd5`).

## SPEC

- The applied delta is confined to additive imports/plugin registration, the four proposed accepted helpers, and the two selected singleton definitions. Existing legacy helpers remain for out-of-scope callers; the saved whole-module comparison confirms every other function/class definition is unchanged.
- The four helper implementations match the corrected exact proposal. The harness uses the fixture's sole factory, clock, keys, custody and bound installation authority; all accounting, identity, owner-lockout and action registrations occur before the authentic consent original closes registration. The later lifecycle/privacy/owner builders remain construction-only with respect to repository registration.
- Installation semantics remain exact: the fixture supplies the eligible, unreconciled services-only state; real `ConsentService.grant` uses the bound positive installation lease and exact original. No enrolled fence, extra authority row, parallel factory, direct consent insert or new cleanup path was added.
- The initial memory route retains the original route, assistant output, commitments, signed receipt and public stager. Only the accepted custody receipt helper replaces the legacy raw FK-off connection, preserving receipt commit and terminal connection release before public staging.
- `_accepted_stage_action` retains local source issuance, provenance attach, action staging and commit on one `owner_original`, with rollback/re-raise and terminal committed/released assertions. Identity-create still uses the accepted committed attach followed by its separate public stage.
- Both complete selected bodies preserve their original oracles after only the declared helper substitutions: all five-kind, ordering, handle, count, signed risk/sensitivity/storage, step-up, filter, cursor and cross-session checks remain; identity-create retains its exact fields, current consent, 365-day value, two-row result and enroll/cancel summaries.
- The prior authority-surface finding is resolved exactly. The accepted producer returns factory/identity/runtime plus the scalar context fields, but no raw engine. The harness's database-shaped owned-engine view remains limited to unchanged owner-memory consumers.

## QUALITY

- Import merging is formatter-only and introduces no observed circular import: views imports owner-memory/passkeys/evidence support, while those modules do not create a reverse module-scope dependency on views.
- The saved verifier recorded the expected structural RED (`f7c1b0`) against the frozen original, then GREEN (`13afab`) after application: exact normalized whole bodies, exact initial preference construction/public stage, unchanged unrelated definitions, sole-factory composition, Ruff check, and Ruff format all passed.
- Independent source comparison found the applied helpers and both complete replacements byte-equivalent to the corrected proposal apart from Markdown fences/module placement. The applied diff contains only expected formatter wrapping inside the selected bodies beyond the proposed semantic substitutions.
- ROOT's saved focused gate (`approval-views-native6.json`, `cbcb773949dfedfeaf1554bf4c27d5e184a296a1dc894828ecd34e5d6a6f00d7`) records the two migrated views, accepted passkey singleton and three composition controls: `6 passed, 2 warnings in 5.34s`, terminal chunk `c4fd77`, exit 0. This supports the applied review but is not a whole-module or combined-suite claim; the separately running combined gate is intentionally not claimed here.

Review activity was limited to shell/JavaScript source and evidence reads plus this Markdown write. No Python/import, static, native/test, network, installed-tool, Git, or application-source action was performed.

## Final bounded execution closure

Verdict: **PASS for the stated 174-case regression boundary and 103-path source pin.** No evidence discrepancy was found.

- `approval-views-regression174.json` hashes to `b09cf74d95bef6126a7e7a66c6ff9909c6d9d9f1e68ec78ad10606439430985a`. Its eight unique selectors are the whole event module, whole revocation module, two exact views tests, one exact passkey-revocation test, and three exact composition controls. Terminal chunk `fc9edf` for session `89685` records exit 0 and `174 passed, 2 warnings in 91.29s`.
- The count is exact rather than additive across repeated controls: event 149 + revocation 19 + views 2 + passkey 1 + controls 3 = 174. Prior full-152 is event 149 + the same controls 3. Prior full-171 is event 149 + revocation 19 + the same controls 3. Focused-six is views 2 + passkey 1 + the same controls 3. Thus full-171 union focused-six, deduplicating the three controls, is exactly the final 174 selector/case boundary.
- The two warnings are the same bounded environment warnings preserved in the focused and prior gates: LangChain's pending serializer-default deprecation and pytest's already-imported lockout-plugin assertion-rewrite warning. The terminal result contains no failure or cleanup error.
- `approval-views-final103.json` hashes to `473ebcd0b84704c55f7399d77678267e4a8b82bdd262eb56d5e671f95972d33e`. It contains equal 103-path before/after keysets, one declared delta and 102 unchanged paths. The sole delta is views `c0d3c46003e942cb8423efe95e2afd1db2104918c351ad3b60b64a35c54c71d7` to `0fb4bcca2ba15471a5d87743f4c3a2fe8f9af7dd31865e4c51289169ee661a5e`.
- Independent shell rehashing of every one of the 103 `after` paths found `103` matches and `0` mismatches. The important retained pins are event `47a2d37cc92a06a3a536d53b9846c594343bb0161d6efab06c0c5113f661d810`, revocation `da338bc547bed233bfc98508988b6540e3a821dc1e2975c6694869afe9a55423`, passkeys `394cd9708eb5231de5764d5fbbc66e9126dc2949548a1e502ef676db77c10c70`, and owner-memory helpers `9e01c23028f2983c57786ed9d627ec76c4f3091cb83f4059e45666eabd891a7b`.
- The final 103-path set extends `approval-passkey-revocation-final101.json` (`f5bef09046408b41ab3b5c0321748d5a203b3bb317197f0c7bb18d1d71b14665`) by exactly the views and owner-memory paths; all 101 common `after` hashes match. This is the applicable prior-101 comparison because it already contains the accepted passkey `394cd970` pin.

This closes only the declared event/revocation/two-views/passkey/control regression batch. It does not claim the full views module, full passkey module, physical/home readiness, or any selector outside the saved command.
