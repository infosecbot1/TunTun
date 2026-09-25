# Enrollment roundtrip — independent applied-source review

## Verdict and pins

**Spec and code-quality verdict: accept; no concrete applied-source blocker found.** This closes only the selected test migration's source review, not runtime or full-goal verification.

Independently re-read the saved complete original, complete actual module and corrected proposal. Extracted the original fenced source with read-only shell and verified its SHA-256; reconstructed the entire expected file in tool-side JavaScript using only the documented imports/plugin, complete helper replacement and complete selected-test replacement. No Python/parser/import/runtime/native/Git/network operation or Python edit was performed.

| Evidence | Verified value |
| --- | --- |
| Saved original fenced source | `b54a1696412bb38653291f74a5693e878d88843d34cce736ee106fa21f90beb5` |
| Corrected proposal | `f5670c5c164aa1233896503262e254cf4e03c4460d0e540114e095694b9f8c68` |
| Applied final source | `88471b45b94d38ace58c882754cb206a5e8fef8b28841ce22d226015acd57fbf` |
| Full original→expected→actual comparison | 34,805 original characters → 39,055 reconstructed characters; **expected === actual**, including whitespace and EOF |
| Definition counts | Original 16; applied 19 |

The full reconstruction includes the standard two-blank-line separators at the inserted definition boundaries. No semantic formatter change or undocumented file mutation is needed to obtain the actual final bytes.

## Unchanged original definitions

Independently compared all 14 remaining original definition bodies, preserving internal whitespace (only their trailing separator whitespace excluded from this per-definition comparison). **Every comparison is identical.** The stronger whole-file reconstruction above covers exact separators, decorators and non-definition text as well. The entire original tail beginning with the next test's asyncio/state-parametrization decorators is also byte-identical through EOF.

Preserved helpers:

- `_action_binding`
- `_owner_passkey_auth`
- `_enrollment_request`
- `_insert_staged_template`

Preserved tests:

- `test_sql_enrollment_repository_approve_requires_calibrating_state`
- `test_sql_enrollment_rejects_non_staged_expired_template`
- `test_sql_enrollment_expected_template_id_survives_reopened_factory_and_transitions`
- `test_sql_null_expected_template_id_cannot_begin_capture`
- `test_sql_null_expected_template_id_cannot_mark_calibrating`
- `test_sql_same_session_substituted_template_uuid_cannot_approve`
- `test_sql_enrollment_repository_approve_rejects_same_session_wrong_template_uuid`
- `test_sql_enrollment_repository_approval_missing_template_is_atomic`
- `test_sql_legacy_null_expected_template_id_fails_closed`
- `test_sql_template_from_prior_session_cannot_approve_reopened_enrollment`

The reopened-factory test remains excluded and unchanged; no passing runtime claim is made for these legacy consumers.

## Applied extraction and lexical dependencies

The applied four-helper block exactly matches the corrected proposal. Independent comparisons against the original confirm:

- Receipt deadline/signer/signed fields/`ConsentReceipt` body: exact equality before the added return.
- Child/receipt INSERT body: exact equality after removing precisely one indentation level.
- Legacy engine transaction and first three household/owner/current-pointer writes: exact equality.
- Legacy four UUID generations remain in original household→owner→child→receipt order, signing remains before `engine.begin()`, all five writes still occur in that same transaction, and the original signature/returned four-tuple remain.
- `consent_id` is explicitly in the row helper signature and is forwarded by both actual legacy/accepted call sites. Its pointer value remains the original literal `_receipt_ids_blob((consent_id,))`. The earlier proposal's free-variable error is absent from the applied source.

All other extracted variables are parameters/local values or existing imported/global helpers/constants. The accepted seed closure captures its supplied IDs/receipt/time and returns None. The final read closure returns the two fully materialized scalar results as a builtin tuple. No SQLAlchemy result/Row, iterator, coroutine, connection or receipt/model is returned from either new SQL callback.

Thus the shared legacy seed's implementation is deliberately refactored, **not byte-identical**, while its reviewed semantics and external interface are preserved. The external enrolled-child reader helper is not silently migrated or granted a new owner.

## Selected roundtrip and custody

The actual replacement retains all eight original explicit assertions unchanged: non-null expected template, capturing/calibrating/approved states, 180-day reminder, 365-day hard expiry, durable approved state and exact durable UTC template-expiry value. The existing parameter-map assertion stays in the unchanged request helper.

Actual call/transaction order is preserved: original direct request → capture → calibrate → unchanged staged-template helper → complete → explicit commit → same two durable queries. IDs, FACE modality, receipt association and relative deadlines retain their original relationships. Owner/household remapping to the qualified fixture principal and post-qualification timestamps are the reviewed intentional setup changes, not denial replacements.

The real qualification helper runs once before the later tracked exercise; its own canonical workers are not nested in another wrapper. The exercise uses the exact existing factory/services/clock, obtains custody through its actual lookup, checks same-factory authentication/mutation dependencies, validates real owner/profile/generation and current qualification, commits only child/receipt setup, then verifies real current consent and qualification again.

The direct service retains its real installation-owned scope and real family guard. The later transition scope is separate/sequential and uses the same existing installation mutation scope. No new engine/factory/local closer, manually constructed lease, fake qualification, scope bypass or cleanup routine appears. The original accepted fixture remains the sole native owner/closer.

The explicitly synthetic direct-service AuthContext, child row and staged template metadata remain synthetic. Genuine recovery qualification is supplied by the existing actual replacement/login/DPoP path. This test does not claim fresh grant consumption, action-coordinator entry, authorized child creation, live/encrypted capture or reopened persistence.

## Evidence boundary

Read saved `enrollment-roundtrip-setup-red.json`: terminal chunk `629314`, exit 1, reports the intended missing `_seed_qualified_child_face_consent` NameError inside the tracked exercise after the qualification prefix. This is a test-first missing-helper/setup RED, **not** a production behavioral/security finding. Its existing warnings are retained in the artifact.

At this assignment's runtime boundary ROOT reported the selected GREEN still running. This review neither waits for it nor claims it passed. ROOT's terminal selected-run/cleanup evidence, static checks and final regression/pin record remain separate. No production or shared-fixture change is part of the reviewed source delta; full delivery remains active.

