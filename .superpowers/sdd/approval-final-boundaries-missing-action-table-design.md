# Final-boundaries missing action table — bounded design note

Source-only investigation of the singleton
`test_direct_enrollment_fails_closed_when_modern_action_table_is_missing` at
target `a58bd6b1098af8b7a27c8260a88e987d4360d9eff24133816d6bb1d184976547`.
This is not an implementation proposal and authorizes no source or runtime work.

## Reachability verdict

The intended rejection is directly reachable without owner-family
qualification. After authentic consent, preparation and WebAuthn grant issuance:

1. `EnrollmentMutationCoordinator.request` opens its real mutation UoW.
2. Its first awaited operation is
   `EnrollmentService.require_direct_entry_in_uow` (`enrollment.py:474–479`).
   Grant consumption has not occurred.
3. The real `SqlEnrollmentActionOwnershipBoundary` first queries
   `sqlite_master` for `action_proposals` (`action_repositories.py:66–71`).
4. While the table is renamed it raises exactly
   `PermissionError("action_ownership_store_unavailable")`. It never performs
   the proposal-row lookup, grant consumption, `EnrollmentService.request`, or
   family qualification.
5. Exceptional UoW exit rolls back and releases. Once the table name is restored,
   the original full `_rollback_state` must equal its pre-damage value.

A later exact proposal should retain the accepted two-case witness pattern:
instance-patch the concrete ownership collaborator with an observer that delegates
the real method, proves the exact canonical owner task/UoW custody record and
binding proposal ID, and patch family qualification to raise if reached. Assert
the exact exception args, not broad `PermissionError`.

## Minimal phase shape

Reuse existing primitives only:

1. Canonically compose `_accepted_owner_memory_harness(case)` and prove custody.
2. Await unchanged `_receipt` on the same exact
   `SimpleNamespace(factory, household, owner, keys, clock)` FACE adapter used by
   the accepted two-case migration; prove custody again.
3. In one canonical exercise, pass that concrete receipt to
   `_coordinator(h, consent=consent)`, retain unchanged `_prepare` and command,
   and take the pre-damage `_rollback_state` using a closed rollback-only
   `_canonical_sql` original.
4. Mark the damage attempt locally, then rename `action_proposals` to
   `damaged_action_proposals` in its own committed `_canonical_sql` original. The
   synchronous callback first requires original-present/damaged-absent, performs
   the rename, then requires original-absent/damaged-present before commit. No
   connection or UoW spans the awaited public request. Run the request only after
   that helper returns with its committed/released proof.
5. Invoke the real public mutation request in its own real UoW, capture its outcome
   without classifying it as expected yet.
6. After any damage attempt—including cancellation or failure reported after a
   commit boundary—make exactly one call to the state-aware restoration helper.
   Its unchanged `_canonical_sql` → `owner_original` entry first runs
   `require_owner_observation` before factory allocation. Only if that admission
   gate succeeds may a new restoration original allocate or execute SQL. If
   admitted and the exact state is damaged-present/original-absent, rename it
   back. If it is already original-present/damaged-absent, perform no DDL. Reject
   both-present, neither-present or any other ambiguous state. Verify
   original-present/damaged-absent before commit. Only after helper return proves
   commit and terminal release may setup/request outcomes be classified.
7. Read the complete `_rollback_state` through another closed rollback-only
   canonical original, require byte/value equality, then perform final custody and
   inactive-owner observation.

SQLite DDL remains transactional inside the owned original. If the initial rename
callback or commit reports failure, the public request must not run, but the
state-aware restoration must still be called because cancellation can be observed
only after an underlying terminal worker has finished. Admission failure is `R`:
the helper allocates nothing and executes no SQL. Sticky custody errors and
unreleased originals must not be cleared, bypassed or closed from another task.
The accepted helper's commit/outcome/release checks are the authority; raw
`engine.begin/connect` must not remain.

## Restoration/error precedence

Treat setup/rename outcome `S`, request outcome `O` and restoration outcome `R`
separately:

- restoration always runs after the damage attempt, even when `S` or `O` is
  cancellation or any other `BaseException`; `O` runs only when `S` is absent;
- if `S` exists, preserve it by identity after successful restoration. If `R`
  also exists, keep unexpected `S` primary and attach only an opaque restoration
  secondary note;
- if restoration succeeds, re-raise any unexpected `O` by identity; accept only
  `type(O) is PermissionError` with exact args
  `("action_ownership_store_unavailable",)`;
- if the request unexpectedly returns and restoration succeeds, fail explicitly;
- if `O` is the exact expected sentinel but `R` fails, `R` must be primary. Do not
  allow a surrounding `pytest.raises(PermissionError)` to hide schema damage;
- if both unexpected `O` and `R` exist, preserve unexpected `O` by identity and
  attach only an opaque restoration-secondary note to it;
- every `R`, including pre-allocation admission failure, is also recorded as the
  identical custody diagnostic/error (identity-deduplicated), so fixture shutdown
  cannot report a clean accepted result when restoration is unverified.

One call through the existing admission gate, and at most one real state-aware
restoration original, is the safe bounded primitive. Its already-restored branch
is recovery from an interrupted/failed setup, not a fake success. Do not invent a
retry, raw emergency connection, foreign-task close or successful cleanup mock.
A failed or blocked restoration makes the fixture unsafe to accept and the
test/finalizer fail; it does **not** by itself prove the schema is damaged because
rename may have rolled back or restoration may have committed before an
exit/release failure. It cannot support a state-equality or readiness claim. This
is a minor test-local cleanup reducer, not a shared lifecycle API.

## Scope and prerequisites

This remains a one-definition/one-case migration with no helper, production,
authority, timeout or family-composition change. A later exact proposal needs an
independent model/static obligation covering: successful/failed/cancelled `S` and
both exact schema states at restoration; expected `O`; no `O`; unexpected `O`;
`R` alone; exact expected `O + R`; unexpected `O + R`; and cancellation `O + R`,
including identity-preserving precedence and the custody restoration-unverified
mark.
Only then should ROOT apply and run a focused native case plus the already accepted
bounded regression set.

## Source pins

```text
a58bd6b1098af8b7a27c8260a88e987d4360d9eff24133816d6bb1d184976547  tests/integration/actions/test_owner_approval_final_boundaries.py
1b61e847fb5224ea465281bdf7842b6f79ed14cae5e9051d8b38d2aa38926104  apps/core/src/tuntun_core/services/identity/enrollment.py
e4bdf2231736d36be9f5a4372d19add93cf14d97caad121624ec651a8ee373a5  apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py
b286d4431a8d1639c5ca0c1cb8ba8d2bf6fa381e14d9805d76e49fd80c286d1a  tests/integration/storage/test_owner_approval_views.py
fba3da7c94aabbf59c5cb8b2fdf468e67f9513585333c270af20b9206519b4d2  tests/integration/storage/test_owner_consent_views.py
329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97  tests/fixtures/owner_lockout_custody.py
17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc  tests/owner_lockout_support.py
```
