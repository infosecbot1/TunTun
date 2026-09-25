# Metadata persona migration: independent source review

## Verdict

No blocking spec or quality findings in the complete `family-metadata-persona-migration-delta.md` proposal. It narrowly migrates the one existing `test_genuine_persona_replace_and_clear_preserve_current_version_label` case and preserves its real mutation, owner-reader authority, exact Unicode detail/list labels, and version 2/3 predicates.

This is source review only. No Python, import, collection, runtime, native, Git, or network command was run. ROOT's application, formatting, and bounded accepted-route verification remain separate; this review does not certify the whole metadata module.

## Fixture scope and discovery

The import aliases the existing non-autouse `metadata_runtime` fixture as `persona_metadata_runtime`, leaving the module's `runtime` fixture and `Runtime` class untouched. The source fixture uses `@pytest_asyncio.fixture` without an explicit fixture name. Read-only inspection of the installed pytest `FixtureManager.parsefactories` confirmed that absent `marker.name`, it registers the fixture under the importing module's attribute name. The alias is therefore a valid fixture dependency, not a direct call to a decorated function.

The added `lockout_case=["identity_base"]` indirect mark applies to this test only. Its dependency is reached through `persona_metadata_runtime`; no module-wide base parametrization or new parameter cross-product is introduced. Importing the fixture does not copy the source module's `pytestmark` onto the receiving module. The existing module-wide asyncio mark stays unchanged, and the explicit support plugin supplies the accepted fixture dependency.

The narrowly annotated F401 is justified because pytest consumes the imported alias. The proposal changes only the alias/helper imports, support plugin declaration, and this test. Its patch leaves the shared legacy fixture, legacy seeding helpers, all other tests, and neighboring genuine child-enrollment test unchanged. The latter remains an outstanding separate migration, not a newly authorized native selection.

## Predicate and API preservation

- `seed_existing_profile` is the already-applied consent helper, which seeds an adult row with exactly `Asha 花 é 🌻`, matching this module's `LABEL`. It deliberately does not use persona `_profile`, whose default omits `é`. The base has an owner, not an extra adult; the seeded adult remains the list predicate's subject.
- The complete current `persona.Runtime` fields are supplied explicitly: exact factory, actual profiles and consents, shared `InstallationOwnedMutationScope`, crypto, keys, clock, household, owner, and custody. Both service scope identity and exact factory binding are asserted.
- The real personalization grant seed and real replace/clear command helpers are reused. `_read_profile(support, subject)` receives the generated subject explicitly rather than silently using the persona module's default fixed ID. `_update_persona` opens the exact shared scope inside its tracked coroutine and commits the actual service call.
- The loop still supplies real traits first and `None` second, with `changed.version == 2` and then `== 3`. The expected traits shape is unchanged. No family-denial result substitutes for either success.
- The constructed reader is the actual `SqlOwnerMetadataReader`, with the same factory/household/keys/clock and `authority=rt.service`. Its constructor allocates no new engine or factory. Its `profile` and `profiles` implementations call their actual `_authorize` method on the read original and decrypt the stored label under the stored current profile version.
- Both original projection assertions survive after each mutation: detail label equals `LABEL`, and first `ProfileClass.ADULT` list label equals `LABEL`. The calls now run through `_canonical_await`; their authority remains the persisted owner session context, never the synthetic persona `mutation_auth`.

The accepted metadata fixture constructs the real `ProductionOwnerPasskeyAuthService`, binds the synthetic persisted owner session to the base's existing credential ID/version, and verifies it through `require_current_in_uow`. This preserves the original boundary of synthetic session data testing real reader validation. It does not claim genuine WebAuthn issuance, a qualified grant, or recovery qualification.

## Ownership and limits

All SQL seeds, receipt writes, profile reads, persona mutations, and reader calls remain inside the existing accepted factory's original/worker ownership mechanisms. Before/after `_assert_unqualified_base` checks require zero recovery runs and qualifications, the same current owner at generation one, and observed released originals. These are invariant checks, not authorization mocks.

The metadata fixture adds and removes only its SQL listener. `lockout_case` remains the sole native/factory/engine/path cleanup owner. There is no rebuilding after first original, new facade registration, new installation scope, fallback guard, manual close, second event loop, or new native lifetime.

The source review supports applying and verifying this single-case patch under ROOT's existing accepted-route constraints. It does not remove the separate builder/qualification obligations of other metadata tests or authorize running the whole legacy module.

## Final applied-source follow-up

Read the applied source after ROOT's Ruff-driven fixture binding adjustment. The current module imports `test_owner_consent_views as consent_support` and assigns `persona_metadata_runtime = consent_support.metadata_runtime` at module scope. This is sound: assignment exposes the same existing decorated fixture object under the same local discovery name, without invoking, wrapping, re-decorating, or duplicating it. The installed pytest discovery logic inspected above still uses that attribute name because the original fixture marker has no explicit name. The original alias-import F401 discussion is historical; the final source needs neither that import nor its suppression.

The applied test retains the reviewed single-test indirect mark, exact factory/scope assertions, complete persona support object, actual owner reader with `authority=rt.service`, both version 2/3 checks, both exact `LABEL` projection checks, and before/after unqualified-base checks. The shared legacy `runtime` and neighboring genuine child-enrollment test remain on their original paths. No additional source-review finding arose from this adjustment.

ROOT separately reported final one-case native PASS `681b9e` (2.31s), Ruff4 PASS `0f899c`, and format4 PASS `115f7f`. Those are ROOT's execution reports, not commands run or independently reproduced by this reviewer. This follow-up performed source reads and this Markdown edit only.
