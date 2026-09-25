# Next small complete slice after revocation five

Recommend the **two adult reader definitions / two singleton cases** in `tests/integration/storage/test_enrolled_face_templates.py`. This advances the previously ranked adult-reader frontier without reopening any of the current five revocation tests. No Python edits, imports or runtime were performed for this proposal.

## Exact definitions and obligations

1. `test_approved_adult_template_survives_enrollment_ceremony_expiry` (currently line 882): original real codec `RecordCipher(b"a" * 32, root_key_id="adult-test-v1")`; one original synthetic adult/approved enrollment/template with real signed current FACE consent; set enrollment expiry to `clock.now() - timedelta(seconds=1)`; actual reader returns exactly one template and `template_expires_at is None`. This is the smallest first selector.
2. `test_reader_allows_64_and_denies_instead_of_truncating_at_65` (line 830): original real codec `RecordCipher(b"m" * 32, root_key_id="many-test-v1")`; seed 64 original adult/template chains; actual snapshot has length 64; commit one more chain in the same household; actual reader raises `EnrolledFaceTemplatesDenied` matching `enrolled_face_templates_limit_exceeded`. Do not replace the 65th row with a fake repository result or truncate the original batch.

No parameters are removed and no new matrix is needed. Both direct full-builder expressions can be removed by this migration; two other expressions in the module must remain (shared child fixture and the constructor-registration test). This is a two-expression reduction, not removal of the module from the caller inventory.

## Accepted fixture match and exact order

Use per-test indirect `lockout_case[guest_identity_base]`, the existing support plugin and module-qualified canonical helpers. The branch already provides genuine full identity composition, the exact keys/clock/services/factory, no seeded household/subject and zero allocated originals. It remains inside the same issued-install custody and common teardown.

Within one tracked `_canonical_await` exercise per case, build the real reader **before any original or SQL operation**, using `async_uow_factory=case.factory`, `consents=case.services.consents`, and `clock=case.clock`. The builder checks the actual concrete factory and required profile/receipt facades, then registers `enrolled_face_templates`. Current source confirms registration is still open in this branch. `identity_base` is unsuitable because its canonical credential/reconciliation has already allocated originals. Do not change the fixture, allocate another factory or wrap the factory in a proxy to evade the concrete-type check.

Then commit the original synthetic rows through owned canonical SQL, execute the real reader methods and keep all assertions inside that exercise. Reader-owned originals remain real and are covered by the existing observation/release machinery; do not replace its factory. The production repository already returns `tuple(tuple(row) for row in rows)` from its worker, so no SQLAlchemy row crosses that boundary. Seed/update callbacks should return `None`. The exercise should return `None`, keeping snapshot domain objects inside it. Fixture teardown alone closes the factory.

## Minimal seed adaptation

The existing `_seed_adult_enrolled_templates` (line 207) receives `MigratedDatabase` and opens `database.engine.begin()`. Do not call that raw-engine path from the accepted tests. Provide a narrow canonical seed helper whose worker body preserves its existing signer, FACE receipt fields, one-day consent expiry, exact household/subject/enrollment/template columns and values, real codec call, `approved` state, five-minute original ceremony expiry and absent template expiry. Use the supplied transaction's `exec_driver_sql` and `commit=True`; no engine-shaped stand-in or nested owner is needed.

Keep the legacy helper unchanged: it also serves `test_revalidation_denies_changed_entire_authorized_set` (line 643 callsite), which is not in this slice. Original household creation occurs only in the initial seed; the 65th insertion uses `create_household=False`. The expiry test's original `UPDATE enrollment_sessions SET expires_at=?` is semantically safe in the empty guest base with only its single seeded enrollment; preserve its exact timestamp and real update rather than advancing the clock or altering template expiry.

These inserted approved rows and their `auth_receipt_id=uuid4()` are the original explicit synthetic reader inputs, **not** genuine enrollment issuance, consumed authentication, family qualification or live biometric capture. The adult consent is authenticated by the actual shared receipt signer and checked by the actual consent service. No owner/guardian is required for adult self-consent; do not add one.

## Source-supported feasibility and exclusions

No source blocker found for these two definitions. The real reader authenticates current consent and profile consistency; its SQL includes approved enrollment state/identity/linkage and template eligibility, but does not filter out adult templates merely because the enrollment ceremony expired. Its query retains `LIMIT 65` and the real repository rejects lengths above 64, supporting the exact original limit oracle.

Leave the child-enrollment consumers unchanged: their helper invokes the family enrollment writer and requires separately designed genuine qualification. Leave `test_builder_is_no_io_same_factory_and_denies_missing_duplicate_or_late_registration` unchanged: it deliberately constructs a separate missing-facade factory, tests duplicate/late registration and a clock that must not be invoked; these two read scenarios cannot replace that constructor obligation. No helper retirement, production change or broader ownership decision is authorized by this recommendation.

Suggested bounded next task: prepare the narrow canonical seed helper plus these two complete decorated replacements, independently review exact original fields/assertions and registration ordering, then ROOT alone applies and verifies the two existing selectors under accepted custody. This is a proposal, not acceptance or broader delivery completion.

Source pins: target module `168ae1b2ab9a62f7c01a4dd09af53180b995f09977ad9f21be294f179d54333a`; accepted support `ce255d68bbab394bfef1325172627efd0d00bdab41c75bc9d2e5705632676c10`. Inspected real bootstrap reader, SQL repository and reader service in addition to the complete original seed helper and both definitions.
