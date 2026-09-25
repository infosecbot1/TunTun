# Historical approval-support snapshot migration design

Status: **source-only design/inventory; not implementation or runtime acceptance.** Reviewed snapshot source SHA-256 `e590568ebc3b1728655e0bde7af8fc6cb9ac68cd8d5e71cc4092774edc54433d`, producer `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`, accepted support `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`, and custody `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`.

## Recommended coherent batch

Migrate the following six historical-support definitions together as one **10-case** batch:

| Definition | Cases | Original purpose |
| --- | ---: | --- |
| `test_original_external_claim_and_later_receipt_are_both_reached` | 1 | Signed decision first reaches grant/claim; later execution reaches receipt without duplicating claim. |
| `test_reached_contradiction_is_selected_before_final_denial` | 3 | `grant_household`, `grant_subject`, `claim_proposal` contradictions remain selected, then fail final verification. |
| `test_absent_independently_retained_claim_and_grant_are_not_reconstructed` | 1 | Signed IDs remain selected while absent support rows are not invented. |
| `test_prepared_references_expand_union_instead_of_filtering_bad_association` | 1 | Prepared references expand support union, and a contradictory association fails final verification. |
| `test_enrollment_result_and_all_original_grant_matches_are_retained` | 3 | `detached_grant`, `duplicate_grant_match`, `wrong_subject` enrollment contradictions remain visible before denial. |
| `test_cancel_targets_exact_enrollment_not_same_subject_inventory` | 1 | Cancellation selects only its exact enrollment target, not same-subject inventory. |

The two original matrix orders must remain exact. Total cardinality is `1 + 3 + 1 + 1 + 3 + 1 = 10`; adding one indirect `guest_identity_services_only_inputs` value to each definition changes ownership selection only.

This is a meaningful batch because every case exercises the same boundary: authenticate real signed request/decision history first, derive bounded support IDs from it, load schema-valid historical support rows, and verify relationship consistency without claiming those support rows came from live authentication or provider execution.

## Required accepted-local adaptations

Reuse the already applied `_accepted_action_memory_production`, `_accepted_snapshot_stage_action`, `_accepted_snapshot_read`, `lockout_support._canonical_await`, `lockout_support._canonical_sql`, and `require_owner_observation` unchanged. Add only the following test-local ownership adaptations:

1. Import and use existing `_accepted_action_sealed` for an owned, rolled-back request-evidence read with completed release proof. Keep legacy `_sealed` for deferred legacy consumers.
2. Add an accepted external-action helper that copies `_external` exactly but uses `_accepted_action_attach` and `_accepted_action_sealed`. It must retain the genuine `DiagnosticActionDraft`: `action_name="reachy.gesture_test"`, `resource_type="reachy"`, fresh resource ID, inherited proposal/commitment/expiry/idempotency values, and `registered_asset_id="fixture-wave-v1"`. Do not substitute the generic timer draft or claim provider dispatch.
3. Add an accepted enrollment-action helper that first commits the original `_consent` row through `_canonical_sql`, then copies `_enroll_action` exactly using `_accepted_action_attach` and `_accepted_action_sealed`. It must retain the genuine pending `IdentityActionDraft` for `identity.enroll`, face modality, expected profile version 1, exact stored consent ID and 90-day reenrollment value. This stages a signed request; it does not execute enrollment or prove authenticated consent.
4. Add one accepted foreign-owner seed helper for the two tests that need FK-valid foreign identities. Generate household, subject, device and session UUIDs in the original order; execute the same five inserts—household, device, session, owner subject generation 7, current owner authority generation 7—through one `_canonical_sql(..., commit=True)` on the existing factory. Use one captured accepted runtime clock value consistently instead of the legacy fixture's fixed Sep-4 clock. These rows are dependency-only and are not approval candidates or an authority claim.

Do not call legacy `_external`, `_enroll_action`, `_seed_owner_authority(engine)` or direct `runtime.engine` from migrated definitions. The accepted production namespace intentionally has no engine. Do not alter the accepted production helper, fixture phase, custody code, production APIs or shared storage helpers.

## Historical truth boundary

The real historical truth in this batch is the public-staged request plus the cryptographically signed request and decision evidence:

- Public staging uses the real local source receipt and action provenance path.
- `_accepted_action_sealed` loads the persisted signed request evidence.
- `_open` authenticates that request using the deterministic real test signing material.
- `_decision` constructs `ApprovalDecisionEvidence` bound to the exact request commitment and signs it with the real `_signer`; its payload, key ID and MAC are stored unchanged.
- `_accepted_snapshot_read` authenticates source request/decision evidence before support selection and again during final verification.

The following helpers remain deliberately **storage-only support fixtures**, as their current source documents or implies:

- `_grant`: schema-valid challenge/grant with `binding_json=b"synthetic-support-only"`, key ID `fixture-key-v1`, `binding_hmac=b"g" * 32`, confirmed assurance and generation 7.
- `_claim`: schema-valid claim with `claim_hmac=b"c" * 32` and exact pending/succeeded timestamps and links.
- `_receipt`: schema-valid receipt with `receipt_hmac=b"r" * 32`, `reason_code="synthetic.support"` and exact request metadata.
- `_consent`: schema-valid face consent with `receipt_hmac=b"s" * 32`.
- `_prepared`: exact opaque fixture bytes (`b"i" * 32`, display bytes, `b"n" * 24`, `b"w" * 48`) and original action/grant/claim links.
- `_enrollment`: schema-valid requested enrollment with exact subject, consent and auth-receipt links.

Preserve these byte/scalar values and helper bodies. Never relabel them as real authenticated grants, provider claims/receipts, consumed consent, executed enrollment or production output. Their purpose is to let the selector reach and cross-check support relationships derived from genuine signed historical evidence.

## Exact per-definition preservation

### External claim then receipt — 1 case

- Stage the original external diagnostic action through the accepted external helper.
- First committed storage callback: `_grant`, `_claim`, `_decision` in that order; return only `(grant, claim)` UUIDs.
- First verified read retains all four assertions: exact grant vector, claim vector, support table names `{"grant", "claim"}`, and approved decision.
- Second committed callback: create `_receipt`; capture `now = utc_storage(request.created_at)`; update claim to succeeded with receipt/sent/finished values; then update action to executed with that receipt. Preserve this statement order and exact parameter values.
- Second verified read retains the exact receipt set, exactly one claim row, and approved decision. No provider is called.

### Reached contradiction — 3 cases

- Preserve matrix order `grant_household`, `grant_subject`, `claim_proposal`.
- Stage first and other external requests in that order.
- Seed one FK-valid foreign household/actor/session for every matrix case, as the original does, even though `claim_proposal` does not consume the foreign IDs.
- Setup callback remains `_grant`, `_claim`, `_decision`; positive verified read remains before corruption.
- Mutation callback retains the exact branch: update claim proposal to the other request, or dynamically update only grant `household_id`/`subject_id` to the corresponding seeded foreign value.
- Final read uses `verify=False`; retain both support-presence assertions before `verify_approval_history(snapshot, keys=_keys())` raises `ValueError`. Mutation/commit must remain outside the denial scope.

### Absent claim and grant — 1 case

- Stage one external request; commit `_grant`, `_claim`, `_decision`; complete a positive verified read.
- Delete claim first, then grant, in one successful committed callback. Preserve order so FK enforcement remains enabled.
- Final verified read retains signed selection `((grant,), (claim,))`, exact empty supports, and approved decision. This proves absence is not reconstruction; it does not claim missing support invalidates otherwise signed history.

### Prepared union — 1 case

- Stage request then other external request.
- Setup callback retains `_grant`, `_claim`, `_decision`, `_prepared` order and returns exact UUIDs; positive verified read remains before mutation.
- Mutation callback creates `other_grant`, then `other_claim` bound to the other request, then updates the original prepared row's `claim_id,grant_id` in that column/parameter order.
- Final read uses `verify=False`; preserve exact two-grant set, two-claim set and prepared-row presence before final `ValueError`. Do not filter the contradictory prepared row out.

### Enrollment support contradictions — 3 cases

- Preserve matrix order `detached_grant`, `duplicate_grant_match`, `wrong_subject`.
- Stage the original pending identity-enroll request through the accepted enrollment helper.
- Seed a foreign household/actor/session for every case, preserving original dependency behavior.
- Setup callback retains `_grant`, `_enrollment`, `_receipt`, `_decision` order. The signed decision must keep the exact enrollment and receipt IDs.
- Initial verified read retains exact `selection[7:] == ((result,), (grant,))` and exact enrollment support set.
- Mutation callback retains original branch behavior: create a different grant before rewiring `auth_receipt_id`; create an extra enrollment with the original grant; or rewire subject to the FK-valid foreign actor.
- Final `verify=False` read retains original result presence, conditional extra presence, conditional foreign-household observation, then final `ValueError`. No real enrollment or consent authorization is claimed.

### Exact cancellation target — 1 case

- Use `_accepted_snapshot_stage_action(runtime, "identity_enrollment")`; preserve the existing `_action` behavior that produces pending `identity.enrollment.cancel`, not `identity.enroll`.
- Load/open its signed request through `_accepted_action_sealed`/`_open`.
- One committed callback retains exact order: `_consent`, original grant, cancellation grant, target enrollment with `identifier=request.resource_id`, unrelated enrollment, receipt, signed decision using the cancellation grant and receipt.
- Final verified read retains all five assertions: exact target enrollment vector with empty create-grant vector, exact singleton target rows, unrelated exclusion, target's original grant, and approved decision.
- This proves historical target selection only; it does not execute cancellation authority.

## Transaction and ownership model

Every case must have one tracked canonical exercise. All public staging, sealed reads, setup/mutation callbacks and snapshot reads use the same registered factory on that current worker. Each storage setup or mutation is a separate `_canonical_sql(..., commit=True)` matching the original successful `engine.begin()` boundary; do not combine transactions that were originally separate. Callbacks return only UUIDs, tuples of UUIDs or `None`, never Row, Result, connection, UoW, runtime or ORM objects.

Preserve every original coherent positive read before mutation. For denial cases, perform and commit mutation before entering the `pytest.raises(ValueError)` around only the final verifier. `_accepted_snapshot_read` retains its own unconditional rollback and release assertions. After the exercise settles, call `require_owner_observation(case.custody)`.

No nested canonical worker, direct engine connection, second factory, manual close, registry reopening, task/cancellation path, provider call or new cleanup authority is required.

## Explicit exclusions

This batch needs **no expected failed write**, `IntegrityError`, SQL event observer, foreign-key disable/restore interval, orphan row, owner synchronous connection or modeled cleanup harness. All storage writes are intended to commit successfully with foreign keys enabled:

- Foreign grant household/subject and wrong enrollment subject point to fully seeded rows.
- Claim-proposal corruption points to another staged request.
- Prepared rewiring points to newly inserted grant/claim rows.
- Detached enrollment grant is inserted before rewiring.
- Claim is deleted before grant in the absence case.

Keep the outer-version failed-write case, SQL-observer case, FK/orphan cases, capacity/page cases and ROOT's separate household-isolation/version work outside this design. Expanding into those would require different ownership or failure controls and would weaken the batch's single historical-support purpose.

## Acceptance plan and claim limits

Before application, require an exact proposal review covering all six original bodies, both matrices, 25 assert statements, three explicit final-verifier `ValueError` scopes, 11 original read calls, all 11 definition-local `engine.begin()` regions plus `_enroll_action`'s separate consent transaction, helper-call order and every literal SQL/byte value. After application, require whole-file reconstruction or normalized-AST proof that only the accepted-local imports/helpers and six definitions changed, with all neighbors unchanged.

Runtime selection should name exactly these six definitions plus the already accepted containing selectors only if ROOT intentionally wants a cumulative run; report expanded case counts without double-counting prior evidence. Successful source review or native selection must not be described as provider dispatch, real grant/claim/receipt authentication, consumed consent, executed enrollment/cancellation, clean full-suite status, HTTP readiness or installed/home operation.

This document was produced from source/Markdown reads, JavaScript inventory and SHA-256 checks only. No Python command, import, static checker, native/runtime test, Git command or source edit was performed.
