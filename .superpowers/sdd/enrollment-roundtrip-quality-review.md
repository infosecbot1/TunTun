# Enrollment roundtrip proposal — independent quality review

## Verdict

**Spec: accept. Code quality: accept the corrected proposal; no additional concrete blocker found.** This is a source-only review of proposal SHA-256 `f5670c5c164aa1233896503262e254cf4e03c4460d0e540114e095694b9f8c68`, against the original target source `b54a1696412bb38653291f74a5693e878d88843d34cce736ee106fa21f90beb5` and `enrollment-qualified-setup-design.md` (`6143be4ed6f0f03548dc9c10ecce77379e3d0eac6cacf78365058d63e268c2f7`).

Read the complete corrected proposal/design, original seed and full original selected roundtrip, current qualification helper/fixture view, enrollment request/transition/completion and current consent APIs, current owner repository and current qualification reader, original/task custody and worker-boundary implementations. No Python/import/runtime/native/Git/network command or Python edit was performed. ROOT began changing the Python file during this review; this verdict concerns the pinned original→corrected proposal, **not** an independently verified final applied whole-file reconstruction or runtime result.

## Corrected extraction dependency

The initial proposal had a real missing lexical dependency: `_insert_child_face_consent_rows` referenced `consent_id` without accepting it. ROOT caught it before application. The reviewed corrected signature includes `consent_id: UUID`, and **both** actual call sites—legacy wrapper and accepted seed closure—forward their existing `consent_id=consent_id`. The row body still uses the original `_receipt_ids_blob((consent_id,))`; no ID substitution or authorization fallback was introduced. This correction resolves that concrete defect. The initial incorrect bytes are not approved.

Other extracted dependencies are explicit:

- Receipt preparer receives keys, household/owner/child/receipt IDs and `now`; only the existing imported signer, receipt/enum types, `timedelta`, signing-fields helper and unchanged policy/disclosure constants remain module globals.
- Row helper receives connection, household/owner/child/receipt IDs, receipt and `now`; its remaining globals are the existing `_receipt_ids_blob`, `utc_storage` and builtins.
- Accepted `seed` closes over all six forwarded data values and receives its actual SQL transaction argument. It implicitly returns None. The original `_insert_staged_template` closure already receives/captures its IDs/time/expiry through the unchanged enclosing signature.
- The final read closure captures the completed session/template identifiers and returns only their two materialized scalar query results. No unresolved lexical variable, SQLAlchemy Row/result/connection, iterator, coroutine or domain model escapes those SQL callbacks.

## Exact legacy-body preservation

Independent read-only text comparison using the original snapshot and corrected fenced code found:

| Extracted region | Result |
| --- | --- |
| Original deadline + signer + signed fields + `ConsentReceipt` construction | Exact equality, 1,190 characters, before added `return consent` |
| Original child and receipt INSERTs | Exact equality after removing precisely one indentation level, 1,645 characters |
| Legacy `with engine.begin()` plus first three household/owner/current-pointer writes | Exact equality, 1,399 characters |

The original legacy helper name/signature and returned four-tuple remain unchanged. Four UUID generations remain in household→owner→child→receipt order; signing/deadline construction still occurs before the single original engine transaction, and the five writes remain in their original order in that same transaction. The extraction adds a function call, not a second transaction or key/clock source.

This matters for the unchanged external `test_enrolled_face_templates._enrolled_child` caller, as well as the remaining local legacy tests. The proposal intentionally changes this helper implementation, so it must not be described as byte-identical. Its original behavior is preserved at the reviewed source boundary. No unsafe legacy fixture execution is required to establish this comparison.

## Complete roundtrip preservation

All **eight** original explicit assertions occur unchanged in the proposed replacement:

1. Non-null synthetic template ID.
2. Capturing state.
3. Calibrating state.
4. Approved state.
5. Child reenrollment reminder at the same clock plus 180 days.
6. Hard expiry at that clock plus 365 days.
7. Durable enrollment state equals approved.
8. Durable template expiry equals the original UTC-storage expression.

The original request parameters/helper assertion, exact action-binding commitment, unstaged random proposal/turn/idempotency/session IDs and explicit synthetic direct-service AuthContext remain. Request creation precedes the same capture→calibrate→staged-template INSERT→complete sequence, with the same IDs/receipt, unchanged staged-template helper and original explicit mutation commit. Both durable queries and WHERE IDs are identical; only their ownership changes from raw engine connection to canonical owned read/rollback.

The reviewed design's deliberate differences are honest and necessary: reuse the genuinely qualified owner/household, seed only the child/receipt, sample relative deadlines/auth time after qualification, and replace local factory close with the existing fixture's sole closer. No old positive oracle becomes a qualification-denial test.

## Current APIs and custody

The actual `reservation_inputs` yield exposes `factory/services/clock/binding_root/binding_key_id`; it does not expose keys/identity/custody, and the proposal does not assume them. The existing deterministic `task1_test_identity_keys()` supplies the same test material; explicit action-root/key-ID equality plus the genuine current-consent HMAC read checks interoperability without claiming bundle object identity.

`qualified_family(case, monkeypatch)` is called once outside the later canonical exercise. It uses actual replacement/login/DPoP qualification and returns the documented ready fields, validates revision 5/offline provenance, and verifies the shared real family guard and installation mutation scope. Its existing multiple tracked workers are not nested in another canonical wrapper.

The new setup read checks real owner/household/profile/authority/current-owner generation against the qualified scope and original literal generation 1, then verifies actual current qualification. Child/receipt setup commits through the same factory. The subsequent real consent/current-qualification reads use same-owner rollback originals. Repository model construction happens outside synchronous worker results; the proposal never returns a receipt/model from its own SQL callback.

The original direct `EnrollmentService.request` still opens its own actual installation mutation scope, checks unstaged ownership, binding/freshness, owner/profile/current consent, and the real family guard; it rechecks consent/freshness/privacy after the guard awaits before insertion. No arbitrary original or nested mutation scope surrounds that call. The later transition scope is sequential and uses the same existing mutation scope. Both scopes retain the actual installation lease/original through their real terminal paths.

The callback and helper ordering therefore fit the existing tracked exercise and sole fixture finalizer. No new engine/factory/closer/native lease or cleanup permission is introduced.

## Scope and remaining verification

The proposal changes only one original test, its documented imports/plugin and one shared helper extraction plus three new helpers. It is structurally bounded to preserve the other 14 original definitions; ROOT must still compare the final applied whole file and exact unchanged spans against its saved baseline. Current-source import checks found no direct eager back-reference to the enrollment module in the inspected support/passkey/action-producer chain; module-alias support import and runtime family-helper import avoid the known eager helper-attribute cycle. This is source evidence, not a successful import assertion.

No fresh step-up grant issuance/consumption, coordinator enrollment, authorized child creation, encrypted live capture, reopened-factory behavior, other enrollment cases, whole-suite success or full-goal completion is established here. The original AuthContext and child/template metadata remain explicitly synthetic test inputs; only the real existing recovery qualification supplies the new family prerequisite.

ROOT's static/preflight, final whole-file preservation, selected genuine roundtrip runtime and normal teardown remain required. Runtime timing/current qualification after child insertion cannot be proved by this source review. No timeout expansion, fake guard or production change is recommended.

