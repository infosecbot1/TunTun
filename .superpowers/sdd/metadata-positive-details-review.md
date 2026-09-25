# Positive metadata details: independent proposal review

## Verdict

Spec: **ACCEPT**. Quality: **ACCEPT**. No concrete code/API/oracle/custody blocker found in the two complete singleton replacements. They form a coherent three-definition/six-case positive-read batch with the separately accepted four-class replacement. One application-boundary precaution is recorded below because ROOT has now applied the class definition first.

This is source review, not applied-source or execution acceptance. Read the full proposal `e95644154a80756fffd0db0b407ef946799465ab5b134549fec1a7d7844167c1`, both complete original definitions, legacy runtime/profile/SQL-observer helpers, accepted fixture/helper/worker paths, actual metadata detail/list projection and real owner-authority queries, plus the combined ROOT plan. The preserved complete baseline is `/private/tmp/tuntun-positive-metadata.pLoLZG/original.py` (`5f7a7fe5`). Both original detail definitions match that baseline exactly at review. No Python/import/runtime/native/Git/source edits were performed; only this report was written.

## Detail, timestamps, and measured SQL

Independent text comparison confirms the entire original block from `rt.statements.clear()` through the final SQL assertion is retained inside the tracked exercise, changing only indentation and `rt.reader` to the locally constructed real `reader`. All eight assertion statements remain exact: Unicode label, both literal `auth._NOW` timestamps, unavailable consent health, owner ID/activity, forbidden write-statement prefixes, one metadata query, household-and-ID predicate, and excluded persona/consent projection text.

The old runtime changed the owner's version-1 encrypted label to `LABEL` before test execution. The proposal restores that same fixture input using the same label-column UPDATE and encryption arguments mapped to the accepted owner, without rewriting creation/update time, version, class, generation, session or qualification. Accepted fixture `NOW` and original `auth._NOW` both equal `2026-09-05 12:00 UTC`; no clock movement occurs. The original literal time oracle is not weakened.

The setup transaction commits and its canonical worker settles before the measured exercise begins. Inside the exercise, the actual observer list is cleared immediately before the real read and never cleared afterward. `_metadata_sql` is unchanged. Real authorization queries select administrative-session/credential authority rather than `encrypted_display_label`; the actual scoped metadata SELECT remains the single query counted by the original filter. Reader construction performs no SQL or registration. The real reader explicitly rolls back and exits its original before returning to the assertions. Thus setup writes are excluded by the same intentional measurement boundary as before, without hiding read-path SQL. This preserves the original oracle, not a newly claimed universal SQL-write detector.

## Exact decomposed Unicode and list order

The exact source literal `"Asha 花 e\u0301 🌻"` is preserved: `e` followed by combining acute accent, not default composed `é`. Both original equality predicates, detail-before-list order, `ProfileFilter(profile_class=ProfileClass.ADULT)`, and `page.profiles[0]` assertion remain unchanged apart from the local reader alias.

The existing accepted helper creates the one adult using matching profile defaults. Since that helper has no label argument, the explicit additional setup transaction changes only this adult's encrypted label at version 1 before either read. All adult row fields and fixed timestamps remain unchanged; no read observes the intermediate composed label. The original test does not assert a setup transaction/query count, so this explicit extra setup transaction does not erase an oracle. It neither uses a production family writer nor fabricates its authorization.

The accepted base has only the owner before the helper inserts the adult; the actual list projection applies the ADULT predicate and original ascending creation-time/ID order. The sole adult therefore remains the first item. The accepted owner's otherwise different fixture label is not a tested input in this singleton: detail targets the adult, list excludes the owner, and real owner-authority queries do not decrypt its label. No owner-label rewrite is needed for this case's original behavior.

## Custody, dependencies, and duplication

Existing imports, fixture alias, plugin, asyncio marker, and per-test indirect `identity_base` selection supply the required runtime; each local `_canonical_sql` import resolves an existing API. The accepted metadata fixture's real owner authority validates its explicitly synthetic persisted administrative session and credential link. No fake projection, mocked statement list, service-success override, passkey-issuance claim or recovery/family qualification is introduced.

Fixture session setup is settled before yield. In detail, the label worker settles before the measured reader worker. In Unicode, the unchanged profile helper's own worker settles, then the label worker settles, then one exercise performs both actual reads sequentially. No canonical worker is nested, no SQL Row/Result escapes the callbacks (they return None), and each real reader original retains its actual authorization/projection/rollback path. The accepted fixture remains the sole native resource owner and closer.

The repeated local reader construction and small label callback are acceptable duplication for this bounded batch: they make per-test input and measurement order visible while keeping existing shared helpers and all their consumers unchanged. No abstraction is required for correctness, and no broader shared-helper rewrite is proposed. Scope stays exactly the existing two singleton definitions plus the independently reviewed class definition.

## Application precaution and remaining gates

ROOT has now applied the class block first. In that current file, the first decorator on `test_every_stored_class` is the new `lockout_case` decorator, preceding the old `profile_class` decorator. The proposal's boundary prose names the original `profile_class` decorator because its input is baseline `5f7a7fe5`. **Do not slice the current detail replacement up to that old marker:** doing so would consume the class's newly added decorator. Replace the exact original definition or use the preserved-baseline three-replacement reconstruction / next-any-top-level-declaration boundary. This precaution was sent directly to ROOT; it is not a defect in either complete proposed function.

After all three substitutions, preserve the 25 other top-level declarations (23 functions and two classes), shared helpers/imports, frozen unreadable-detail/persona/child-schedule tests, and separating spans. ROOT still owns whole-file reconstruction, any formatter lineage, independent applied review, finite six-case runtime/terminal cleanup, and nonoverlapping final evidence. No runtime pass, whole-module result, production change, installed/home readiness, or full-goal completion is claimed here.
