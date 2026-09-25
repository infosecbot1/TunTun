# Enrollment child setup on genuine qualified recovery custody

## Proposed smallest boundary

Use the **existing `lockout_case[reservation_inputs]`** and the existing `tests.fixtures.owner_lockout_family.qualified_family(case, monkeypatch)` once per case. After that helper completes its actual recovery/replacement/login/DPoP qualification, seed only the original synthetic child and real signed FACE receipt under the **already qualified owner and household**. Keep the original direct `EnrollmentService.request(command, _owner_passkey_auth(...))` call and label its AuthContext as synthetic, exactly as before. The current real family guard must succeed from the genuine recovery records, not from that synthetic context.

This is the smallest source-supported setup preserving the original SQL-enrollment tests' direct-service auth boundary and child transition/approval oracles. It does **not** convert those tests into genuine step-up grant-consumption/coordinator tests. The existing phase-5 enrollment acceptance test already owns that separate oracle.

No production/fixture/factory/native-owner change is proposed. No reopened-factory case is included. This document is design only: no Python edits/imports/runtime/native/Git/network execution and no positive execution claim.

## Exact existing genuine prerequisite

`tests/fixtures/owner_lockout_family.py::qualified_family` currently performs:

1. `_prepared_login(case, monkeypatch)` from `test_owner_lockout_dpop.py`, which invokes `_actual_replacement` from `test_owner_lockout_candidate_connected.py`, a real reservation/candidate/factor/replacement path. `_actual_replacement` requires initially empty lockout run/retirement tables, observes real WebAuthn registration verification, advances the same fixture clock, and checks the real transaction outcomes. It is not repeatable on the already-qualified case.
2. An ordinary replacement-credential login with genuine assertion verification and sign count 1, using a new session proof key distinct from the recovery proof key; `_read_login_evidence` validates the resulting stored login evidence.
3. `case.make_owner_login(qualify=True)` and `_prove(...)`, which constructs a real canonical ECDSA DPoP request and delegates the actual DPoP verifier, qualification service, audit append and lease exit. It checks nonce/replay changes, actual committed revision-5 `replacement_login_verified` state, authentic qualification/login evidence and released original/lease.
4. A real `OwnerRequestContext` derived from the observed verified principal, plus checks that profile and enrollment services share the genuine `OwnerLockoutFamilyQualificationGuard` and the exact `InstallationOwnedMutationScope` bound to `case.factory`.

The returned `ready` supplies `case`, actual owner auth service, `context` and `qualified`. These are existing helper outputs, not proposed placeholders. Call this helper **outside** the later single enrollment exercise: it already owns several separate tracked canonical workers. Do not nest a new `_canonical_await` around it or claim that the complete case, including this existing prerequisite, uses only one worker. After qualification, one tracked enrollment exercise can contain the shared child setup and all original request/transitions/readbacks.

## Explicit identity remapping

| Original input | Qualified setup |
| --- | --- |
| Random newly inserted household ID | `ready.context.principal.household_id`, checked against `UUID(ready.qualified.run.scope.household_id)` |
| Random newly inserted owner ID | `ready.context.principal.subject_id`, checked against `UUID(ready.qualified.run.scope.owner_subject_id)` |
| New household/owner/current-owner-pointer INSERTs | **Omit** these three inserts; use the existing genuine scoped fixture rows without updating their label, version, generation or timestamps |
| Child ID and receipt ID | Keep independently fresh `uuid4()` values; insert a new child only |
| Owner/guardian generation 1 | Read the actual current owner generation through `uow.profiles.require_current_owner_guardian_generation`; require it equals the qualified principal/run owner generation **and the original literal 1**. Do not silently generalize the test to another generation |
| Child guardian ID | Exact qualified owner ID, both in child row and consent fields |
| Child profile/version/authority | Original `k2`, profile version 1, authority generation 1, active, unrevoked, reminder None |
| Child/receipt creation clock | Sample `case.clock.now()` **after** genuine qualification; preserve child timestamps and receipt expiry `now + 30 days` |

Original random household/owner values are not asserted literally by any of the 10 same-factory definitions. Remapping them preserves the tested relational relationship while satisfying current qualification's exact owner-scope binding. Creating a second random owner/household and expecting the first owner's qualification to authorize it is invalid. Rewriting the qualification scope or current owner pointer to follow random test IDs is likewise invalid.

In a canonical owned read, require the current owner profile is active/unrevoked, class owner, household/id match the principal, and profile version/authority generation match the actual qualified scope. Check generation 1 explicitly. Do not mutate the owner or add a guardian-authority row. This read can return a closed tuple of primitive fields if it crosses a SQL callback; repository model results stay within the async exercise.

## Keys, consent and shared seeding

Important current interface detail: `reservation_inputs` does **not** expose `case.keys`, `case.identity` or `case.custody`; it exposes `case.services`, `factory`, `clock`, `scope`, `scope_authority`, `binding_root` and `binding_key_id` among its genuine recovery/action fields. Use `owner_custody_for(case.factory)` for custody, not guessed fields. No fixture-field addition is required for the minimal design.

The original module's existing `task1_test_identity_keys()` is also the exact deterministic key constructor used by `lockout_case`. Its implementation derives the same receipt root/key ID and action-parameter root/key ID every call. Retain that original key constructor in the test setup and assert its action root/key ID equal `case.binding_root`/`case.binding_key_id`. This reproduces the fixture's actual **test key material**, not a new authorization service or qualification. Do not claim object identity of two returned key bundles. Actual `case.services.consents.require_current_in_uow` verification after seed provides the meaningful receipt-key interoperability check.

Preserve the original `HmacReceiptSigner(keys.receipt.root_key, key_id=keys.receipt.key_id)` and every original signed field: `subject_consent_receipt` domain, remapped household/owner, fresh child, FACE purpose, actor=guardian=qualified owner, guardian generation 1, granted true, policy `phase1-identity-test-v1`, disclosure `phase1-biometric-disclosure-v1`, post-qualification creation time and 30-day expiry. Preserve the original `ConsentReceipt` object, child label bytes/padding, no persona traits, `_receipt_ids_blob((consent_id,))`, and all remaining child/receipt INSERT columns and values.

Avoid copying the long original seed. A narrow shared synchronous child-and-receipt row function can be extracted from `_seed_child_face_consent` and called by its unchanged-signature legacy wrapper after the original household/owner/pointer rows, and by an accepted canonical wrapper after validating the existing owner. Share signed-receipt preparation as well if needed; the legacy helper must retain original random-ID generation and original engine transaction semantics. This explicitly permits only a reviewed helper extraction, not a silent claim that the original helper stays byte-identical. Its external child-reader consumer must remain behaviorally unchanged and unselected.

Commit the accepted child/receipt setup through `_canonical_sql(..., commit=True)` and authenticate that exact receipt through `case.services.consents.require_current_in_uow` in an owned rollback original. Keep any `ConsentReceipt` construction/result in the async exercise or outside a `run_sync` callback; SQL callbacks return None or closed builtins only. Do not return a receipt/model from the worker. No profile-family write is asserted for these explicitly synthetic fixture rows.

## Retained request and evidence boundary

Use the existing `_enrollment_request(keys, household_id, owner_id, child_id, consent.id)` unchanged. It retains the original FACE/version-1/receipt/180-day parameter map, real canonical private commitment, `identity.enroll`/identity binding and `_POLICY_VERSION`. Keep its random unstaged proposal/turn/idempotency/session IDs. None is substituted with a staged proposal.

Immediately before each request, use the original `_owner_passkey_auth(owner_id, command.action_binding, case.clock.now())`. This helper's random grant ID and passkey assurance are **explicit synthetic direct-service test inputs**. They are not evidence of an issued or consumed authentication grant, and must not be described as genuine WebAuthn issuance. The actual direct enrollment service continues to validate binding/freshness/parameters, current owner/profile/consent and the **real** recovery qualification before creating the enrollment and requested audit. The service itself opens and commits its existing installation-owned mutation scope; do not pre-open an arbitrary original or nest a mutation scope around it.

Do not reuse `fresh_passkey_grant` unmodified for this direct call: that helper stages an actual action and prepared mutation, so `require_direct_entry_in_uow` will correctly deny `staged_action_requires_action_coordinator`. The existing genuine phase-5 enrollment test instead runs `case.actions.coordinator.execute`, consumes a real grant, invokes the provider and checks durable action acceptance. Replacing the original direct call with that path is a larger provenance/oracle change, unnecessary for this minimal design. Its `observe_family_writer` also requires actual grant consumption and cannot be reused unmodified to claim such an event for synthetic direct-service input.

If an observer is desired for setup verification, it must delegate the real family-guard method and assert its result equals `ready.qualified.receipt` on the service's actual active original/lease. It must not manufacture a qualification or assert a nonexistent consume event. Successful actual `EnrollmentService.request` already necessarily traverses the unmodified guard. Do not add a mock allow-path merely to make it observable.

## Timing, repeated requests and selected scope

- Qualification advances the same fixture clock (including the actual replacement path's one-second advance). Seed the 30-day consent, build auth consumed timestamps and original `now + 180/365 days` assertions only after that prefix. Keep original one-minute/one-second expired-template offsets relative to this same clock; no backdating, sleep or replacement clock.
- The original final same-factory test issues two requests. Qualify **once**, retain the same child/current consent, generate two original commands and fresh synthetic auth timestamps, then run both real requests. Do not call `_actual_replacement` or `qualified_family` a second time: its empty-run premise no longer holds. No owner/profile-generation changes between requests are needed.
- Preserve the 10 definitions / 11 cases and each original commit/rollback boundary from `post-adult-enrollment-source-inventory.md`. The factory-reopen singleton remains wholly excluded from this design, not weakened or replaced.

## Source-supported status and concrete remaining gates

No current signature or authority contradiction was found for **genuine qualification + remapped synthetic child/receipt + original direct-service auth input**. All required collaborators already exist under `reservation_inputs`, and no new native owner/lifetime is needed. This is source feasibility, not a demonstrated successful request.

Before implementation, ROOT should explicitly accept the household/owner remapping and helper extraction, independently review their exact patch, then start with the original full roundtrip singleton. Retain any actual failure; verify the real request reaches qualification/creation and all original child expiry/reminder/durable-state assertions. The existing qualified helper already uses several canonical operations, so timing must be verified rather than assuming a single global ten-second exercise is adequate for its complete prefix. No timeout expansion or native lifecycle change is proposed.

Remaining risks to check in that patch/run: unchanged legacy helper semantics and external imports; no model/Row return across synchronous workers; actual owner generation remains 1 and qualification remains current after child insertion; stale auth timestamps are not captured before qualification; no staged action binding is accidentally reused. The source-read path supports each intended precondition but does not replace runtime evidence.

This bounded design does not establish genuine step-up enrollment auth, child-profile creation authorization, live biometrics, reopened persistence, whole-suite or full delivery completion.
