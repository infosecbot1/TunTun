# Owner approval identity-history fixture — authored review

## Review boundary

Reviewed the complete requirements brief, author note, and before-relative new-file
packet for
`tests/integration/actions/test_owner_approval_identity_history.py` at frozen SHA-256
`c164639d06e2ba19d32e3195940ac397990a982561adf2d233756de9a140da98`.
I also traced only the named production risks through the actual enrollment repository
and service, generic mutation coordinator, SQLCipher unit of work, owner-memory/P256
fixtures, consent-receipt helper, and the adopted enrollment-result hook. I did not
import, collect, execute, or format the test, and did not run SQL. Task2's mutable
composition graph and the sole SQL lane were not touched.

This review evaluates authoring and static readiness only. It does not accept Task3,
prove that the currently mutable composition can collect the module, or replace the
required eventual behavioral RED/GREEN and covering SQL gates.

## Verdicts

- **Spec compliance: Approved for authored-test readiness, conditional on the
  required later runtime gates.** The three requested witnesses are present and use
  the real authority, execution, generated-ID, transaction, and history-selection
  boundaries. No requirement is silently replaced by a fabricated success path.
- **Task quality: Approved.** The fixture is cohesive, failure cleanup is explicit,
  and the assertions distinguish committed facts, transaction-local facts, and
  rollback restoration. I found no Critical, Important, or Minor source finding in
  the frozen authored test.

## Evidence for the verdict

### Real authority and generated result

- The mapper is confined to adapting the explicitly approved test intent and still
  requires the actual current owner session, scoped active child, and current FACE
  consent (`test_owner_approval_identity_history.py:56-129`). It issues real local
  provenance and constructs the typed identity draft; it does not return an
  authorization or enrollment result.
- The coordinator uses the production proposal repository, prepared-display cipher,
  owner session authority, `AtomicMutationScope`, and action coordinator
  (`:137-163`). Preparation is followed by the existing real P256/WebAuthn ceremony
  (`:166-172`). The test-only generic mapper seam therefore does not weaken the
  current authority or claim an installed HTTP intent.
- The repository observer delegates to the original
  `SqlEnrollmentRepository.create` before recording its exact typed return and the
  passed grant (`:206-217`). The actual repository generates the UUID, inserts that
  UUID with `auth.grant_id`, and returns the same `EnrollmentSession`; the observer
  neither supplies nor rewrites any of those values.
- The success witness first proves absence/unconsumed state, then ties the returned
  session ID to the committed enrollment row and authenticated signed decision, and
  ties the row and decision to the original consumed grant, exact action receipt,
  actor, action ID, and consumed time (`:220-255`). This is a real generated-ID and
  original-authority association witness, not subject/grant equivalence.

The intent commitment's UUID values are valid inputs: the actual canonical mapping
normalizer explicitly converts UUIDs to their canonical strings. A second legitimate
same-subject enrollment is also schema-realizable: enrollment creation has no
same-subject uniqueness rule; the relevant unique enrollment index is the distinct
synthetic-template binding, and production creates a fresh synthetic template per
request.

### Atomic failure and restoration

- `_rollback_state` captures enrollment rows, event bytes, proposal status/receipt
  link, grant consumption, action-receipt count, and the complete audit rows
  (`:258-275`). The fault witness records this state before execution, installs the
  transaction-local event-insert failure, and calls the actual action coordinator in
  the caller-owned UoW (`:278-301`).
- Before rollback, it proves that the real enrollment, executed proposal, consumed
  grant, receipt, and requested audit have occurred while the event remains absent
  (`:302-309`). Its unconditional rollback and exact post-exit equality restore all
  captured facts (`:310-313`). This exercises the required event-write-last failure
  point rather than an earlier mapper/authentication failure.
- The production SQLCipher UoW begins an actual `BEGIN IMMEDIATE`, so the trigger and
  writes share the real database transaction rather than only a SQLAlchemy logical
  transaction. The subsequent factory UoW proves the temporary trigger is not
  retained (`:314-326`); the inherited runtime owns factory closure. There is no FK
  disablement or cleanup that depends on success of the failing statement.

### Exact association and two-stage history selection

- The detached-association witness creates two independently prepared, verified,
  executed enrollments, requires distinct real signed IDs and grants, and positively
  verifies the unmodified graph before corruption (`:360-382`). Production permits
  those separate same-subject enrollment sessions.
- The schema-valid update changes only the first retained enrollment's grant to the
  second real grant (`:383-391`). The actual stage-1 authenticator/selector and
  stage-2 support loader are then used; both signed enrollment IDs must remain in the
  selection and the exact wrong association must be visible before strict verifier
  rejection (`:392-402`). Thus the test cannot pass by substituting another
  same-subject enrollment for the signed original.
- Both original event bytes and enrollment tuples are checked after rollback
  (`:403-411`). The query observer covers both selection stages, permits only reads,
  rejects `SELECT *` and the named private ciphertext/key material, and always
  removes its engine listener (`:329-357`). `observed_at` is sampled once outside
  both worker calls.

## Findings

No Critical, Important, or Minor findings.

## Cannot verify in this authored-only review

- The new module has intentionally not been imported, collected, or run. Its first
  execution must still distinguish fixture/API drift from the expected missing
  Task2/Task3 behavior, then record genuine behavioral RED and GREEN.
- The mutable production composition must eventually register the accepted identity
  provider and mandatory approval-history service/result propagation. This fixture
  neither proves nor claims that integration.
- Static evidence and the reported frozen hash were inspected, but command output was
  not independently rerun under the review restrictions.
- This fixture proves the enrollment-create accepted-action path and association
  integrity requested by its brief; it is not evidence for installed HTTP routing,
  biometric capture, cancellation history, or whole Task3 coverage.
