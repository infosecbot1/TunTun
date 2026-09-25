# Child-trial consent migration review

2026-09-25. Independent source-only review of Task 1 in
`family-nonfamily-migration-plan.md`, the complete 221-line proposal, the two
original bodies in `family-child-trial-before.md`, applied helper/test bodies,
and the relevant consent and accepted-custody APIs. No Python, imports, tests,
native operations, Git, or network were run.

## Spec verdict: pass within the bounded migration

No concrete blocker found. The applied helper matches the complete proposal;
the two applied test bodies differ only by formatting. Required fixture and
negative parameter decorators are present. Unused full-container/accounting
imports were removed; the base SQLCipher builder and key helper remain for
unmigrated tests elsewhere in the file.

Every original positive predicate survives: actual first receipt readback,
non-expiring trial consent, a distinct replacement linked to the expected
previous receipt, replacement readback at its creation time, the sole current
pointer equal to that replacement, actual revocation with `granted=False` and
expiry equal to creation, subsequent `current_consent_required` denial, empty
current pointers, and exactly three durable trial receipts.

All four original negative mutations and reasons survive: expired receipt →
`current_consent_required`; corrupt HMAC → `consent_receipt_hmac_invalid`;
stale guardian generation and reassigned guardian →
`current_primary_guardian_consent_required`. The added changed-row count and
full SQL before/after equality strengthen the original read-denial assertions.
The existing eight-purpose control remains a single separate test, not eight
additional test cases.

## Quality and custody verdict: pass within scope

The helper reuses the accepted base's exact factory, existing services, keys,
clock, owner, and household. It reads actual current owner generation on the
owned original, seeds only an existing child and other adult through real
repositories, and checks committed outcome plus positive native release.
Its encrypted labels use the actual composed profile crypto.

Service operations run through `_canonical_await`; direct setup, mutation, and
readback use `owner_original`/`_canonical_sql`. Actual consent writes open the
already-composed shared custody scope. No engine, factory, worker lifetime,
replacement installation layout, late facade, or manual factory cleanup is
introduced. The accepted fixture retains cleanup ownership and observation of
each actual allocating task/original. This is one fixture-owned lifetime with
separate real originals per service operation, not a claim that the whole test
shares one transaction.

The unchanged direct `_runtime_auth` is an explicit synthetic non-family service
input. It is not genuine WebAuthn issuance, grant consumption, or family recovery
qualification. No successful family guard, qualification receipt, or default
authority is fabricated; raw existing-subject seeding does not call the guarded
family-creation writer. Current consent/guardian/HMAC policy is still exercised
by the real service.

ROOT separately reports the five expected missing-helper failures (`9e782b`) and
six selected passes including the existing eight-purpose control (`6bb056`).
Those are ROOT's runtime results, not independently executed here. This review
does not establish full-file native, schema/ninth-pointer, broad-suite, installed,
or home-play acceptance.
