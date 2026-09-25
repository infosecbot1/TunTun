# Adult reader migration — independent proposal review

**Historical verdict, superseded for helper design:** the initial spec review accepted the two original reader predicates and current API/custody compatibility, but its quality review missed the maintainability cost of copying the full seed body. ROOT's preflight correctly identified that duplication. The original “no actionable source finding” quality verdict and byte-identical legacy-wrapper requirement are withdrawn for that design. Current acceptance is recorded in `adult-reader-shared-seed-review.md` for the single shared row body and two ownership-specific wrappers; the two test replacements remain unchanged.

The remaining text records the original source review and its semantic checks, not approval to apply the duplicated helper. No Python edits/imports, tests, native execution, Git or network operations were performed by this reviewer.

Reviewed the complete `revocation-next-adult-reader-proposal.md`, original seed helper and both complete tests; actual reader builder, repository, reader authorization, inherited consent-read methods, face codec/record encryption, accepted guest branch and canonical/original release helpers. The prior owned-search signature problem was not assumed away: current signatures and call paths were checked directly here.

## Exact seed and cryptographic preservation

Read-only text comparison found the entire original helper body from `if create_household` through the last insertion **byte-identical: 4,905 characters** in the proposed worker callback. The actual signer construction and one-day consent deadline also remain unchanged. Consequently all five INSERT shapes and values, all UUID creation/linkage, original household label/timezone, adult profile class/guardian values, authority/version 1, receipt-pointer blob, subject timestamps, policy/disclosure values, approved enrollment state, random synthetic auth receipt, 180-day reenrollment value, five-minute ceremony deadline, closed time and absent template expiry are preserved.

The real `HmacReceiptSigner` uses the accepted runtime's receipt root/key ID; it signs the same `subject_consent_receipt` fields, with FACE purpose, subject as actor, no guardian or guardian generation, granted true and matching times. Current `ConsentService` passes that same runtime signer into `ConsentReadService`; `require_current_in_uow` checks live subject, latest granted/nonfuture/nonexpired receipt, genuine HMAC and adult self-consent fields. The reader separately requires the receipt ID in the profile's current pointer and matching template/enrollment receipt IDs. There is no substituted consent answer or fallback to older consent.

Original template plaintext `bytearray(b"small-synthetic-template")` and actual household/template UUIDs go to the real codec. It derives the same biometric-template row context, performs actual record encryption and retains ciphertext, concatenated nonce envelope, wrapped DEK and root ID. The dedicated roots remain `b"m" * 32` / `many-test-v1` and `b"a" * 32` / `adult-test-v1`. The proposal correctly makes no decryption-round-trip claim.

## Original case predicates

- Limit case: initial committed 64 chains and one household, real snapshot with `len(snapshot.templates) == 64`, then one committed additional chain in that same household without recreating it, then actual `EnrolledFaceTemplatesDenied` matching `enrolled_face_templates_limit_exceeded`. Current SQL retains `LIMIT 65`, and the repository rejects more than 64 before projection rather than silently truncating. No mock or row-count substitute is introduced.
- Expiry case: initial committed single adult chain, separate committed original `UPDATE enrollment_sessions SET expires_at=?` with exact `clock.now() - timedelta(seconds=1)`, followed by real snapshot and both original assertions: length 1 and `template_expires_at is None`. Current repository selection and projection validation require approved/link-consistent/closed enrollment but do not treat its ceremony expiry as the adult template expiry. The unqualified UPDATE is contained because this guest branch seeds no enrollment and this case inserts precisely one. The clock and template expiry are not changed.

There are exactly two original singleton definitions. The additional custody/registration identity assertions supplement, rather than replace, their original oracles. Original synthetic approved enrollment/auth-receipt rows remain explicit reader inputs, not real enrollment issuance, qualified family authority, freshly consumed grants or live capture.

## Current composition and worker boundaries

`guest_identity_base` skips only owner seeding, composes real identity services with the existing observed factory and required bound authority, then yields with zero originals and registration open. Both proposed cases assert that state and call the actual `build_enrolled_face_template_reader` before any seed/read original. The builder's present signature accepts exactly `async_uow_factory`, `consents` and `clock`, requires the concrete factory and real profile/receipt facades, then registers the reader facade without opening an original or sampling time. There is no missing keyword, proxy factory or late-registration path.

Each case has exactly one module-qualified `_canonical_await` exercise. The new helper invokes `_canonical_sql`, not another tracked exercise. Its SQL callback implicitly returns `None`; the expiry callback also returns `None`. Actual repository `_select_rows` materializes `tuple(tuple(row) for row in rows)` inside its worker. Snapshot domain objects stay inside the exercise, which returns `None`. No SQLAlchemy Row, cursor, lazy result or domain snapshot escapes a synchronous callback.

`_canonical_sql` uses `owner_original`, commits and checks real exit/release outcomes. Actual reader snapshots use the same factory and their production context-manager cleanup, with successful reads explicitly rolling back and the limit exception following the real exit path. The canonical worker settlement checks all originals allocated by that worker are released. No test closes the factory, reopens a database, manufactures an exit result or replaces the production reader's factory. Runtime timing and exceptional cleanup success still require ROOT's actual selected execution.

## Change boundary

The module alias and support plugin declaration are sufficient; all other symbols already exist. The two local indirect markers do not select the accepted fixture for unrelated tests. The original shared seed helper is intentionally retained unchanged for the child revalidation consumer, along with its existing imports and other callers. The constructor-registration test and child-enrollment/family paths are neither migrated nor claimed covered.

No fixture/production change or new native owner is needed for this proposal. ROOT should retain any real failure, preserve the full baseline and run the two original selectors as specified. Two removed direct builder expressions will not mean this module or the full delivery goal is complete.

Reviewed pins: proposal `f4c491e09b46f8d30332f03b1ce789d4d5f002dd3fccbb2948231119966a74d7`; original target `168ae1b2ab9a62f7c01a4dd09af53180b995f09977ad9f21be294f179d54333a`; accepted support `ce255d68bbab394bfef1325172627efd0d00bdab41c75bc9d2e5705632676c10`.
