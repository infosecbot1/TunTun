# Independent cancellation-controller model review

Verdict: **SPEC ACCEPT; QUALITY ACCEPT for the stated controller-only model scope. No blocking findings.** ROOT may proceed to its separately authorized execution gate. This is a source-only review; no model result or native result is claimed.

Read the complete model proposal and compared it with accepted revision 2 and the actual `_tracked_worker`, `_settle_worker`, `_cleanup_note` and `_canonical_await` contracts. The model parses revision 2's replacement fence, selects `exercise`, and reuses its actual AST statements from `task = None` through both final byte assertions. The reducer, catches, precedence, done guards and final re-raise are not reimplemented. The enclosing function and boundary objects are modeled explicitly. The reviewed design hash is unchanged from exact-replacement acceptance.

The sixteen cases expand the twelve design rows as described: separate entered timeout/cancellation and four existing-primary gather-interruption variants. Genuine checkpoint suspension plus `throw` reaches the actual controller's entered, settlement and gather error handling. The happy path reaches the actual cancellation assertion and ordered target/unrelated assertions. Normal return fails the actual `pytest.raises`; its generated failure is verified by type/message and exact diagnostic/result identity. Non-cancellation operation failures, combined operation/release failures, and gather interruption verify the previously identified error-precedence regressions by object identity.

The modeled settlement matches the existing helper's relevant visible branches: release, cancellation if pending, completion checkpoint, non-cancel exception retrieval before release proof, unregister only after proof, and error retention/primary annotation on failure. Unresolved timeout/interruption preserves registration and forbids task await or gather. Assertions check one settlement, at most one gather, release before settlement, settlement before joins, done-only joins, modeled registration, cleanup-error rooting and all locally observed supplied error identities in diagnostics. This is sufficient to assess the extracted controller's decisions against these modeled boundary outcomes; it does not validate the helper implementation itself.

The guarded-gather cases actually suspend before injected cancellation, so they are stronger than simply having a fake gather return an error value. Existing-primary identity must survive; a first gather interruption must become the exact primary. Operation-plus-release must surface the actual operation object while retaining the release failure. Controller-plus-operation-plus-release must preserve controller identity, retain the observed operation diagnostic and keep the modeled cleanup error/registration. Failure paths must skip both byte assertions.

Coverage limits are stated accurately. The outer-timeout case merely discards the inner result while checking diagnostic rooting and separately surfaces a model outer error; it does not execute `_canonical_await`, test overlapping parent/child cancellation or prove real scheduling. The fake worker does not validate asyncio cancellation delivery/counters. Factory/release/rows are identities and modeled values; no actual custody, owner original, native insertion/drain, SQL rollback, resource reclamation or authority is exercised. The final sixteen/twelve coverage statement must be understood as covering those abstract controller scenarios, not twelve real integration behaviors.

Non-blocking precision note: secondary-note assertions require a note attached to the selected primary, not a distinct matching note for every secondary object. Exact supplied exception identity is independently checked in diagnostics/errors, so this does not invalidate the stated primary-selection and retention proof. Do not describe a passing run as comprehensive validation of per-error note wording or mapping.

Reviewed SHA-256 pins:

| Artifact | SHA-256 |
| --- | --- |
| Model proposal | `bc1b65ee6ff6d1d8b2c76653cf06f9e5f2fb73461badc84b2a087047a62a58e3` |
| Accepted revision-2 design | `67ae20b60497096fef67dde345bf03e62a830aed7770edfb5da6e3025dbde947` |
| `tests/owner_lockout_support.py` | `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc` |
| `tests/fixtures/owner_lockout_custody.py` | `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97` |

Only shell reads/hashes and this Markdown file were used. No Python/import/static/model/test/native/Git execution or source edit occurred. ROOT still owns execution, exact applied-source comparison and the two real-native kind cases.
