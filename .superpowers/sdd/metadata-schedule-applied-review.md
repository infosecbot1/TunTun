# Metadata schedule singleton: independent applied-source review

**Spec/quality verdict: accept the applied source. No actionable application defect found.** This is a bounded applied-source review, not final regression acceptance.

Read the complete root plan/global constraints, root verification record, full applied diff, previously reviewed proposal and both complete baseline/current files.

## Exact reconstruction

- Baseline `/private/tmp/tuntun-metadata-schedule.hYhJZk/original.py`: `392eafb2b9b4c96588e8b5de117e27c51b3d6a26be4098f57fd82a84822e497e`, 39,470 characters.
- Proposal: `607a2560bb28707893de9d89bcd2ae70f69851501738a1620a82e5f2d9cd9909`, unchanged from the independent design/code review.
- Applied metadata module: `2565d865887c0f5172c24f3940ae635cf64b973630f59b2cbfcc8613edc73f8c`, 45,112 characters.

Independently reconstructed the entire file from the original, replacing only the target singleton with the proposal block plus exactly these two recorded style changes:

1. Collapse the `qualification_session_before = await _canonical_sql(...)` call onto one line.
2. Repartition the adjacent SQL literals for the scoped admin-session UPDATE. Concatenated SQL remains exactly `UPDATE admin_sessions SET authenticated_at=?,idle_expires_at=?,absolute_expires_at=? WHERE id=?`; arguments and order are unchanged.

The reconstructed full text equals the current entire file exactly. Prefix before the target (character 25,150) and suffix beginning at the following `test_wrong_household_and_exact_input_fail_before_source` are exact. The target's baseline end is 30,880; its applied end is 36,522. No unrelated import, plugin, helper, legacy runtime, preceding persona test or following test changed.

Count clarification: there are 26 top-level function definitions plus two classes (`Clock`, `Runtime`) in both files. Thus the unchanged 27 neighboring definitions comprise **25 functions plus two classes**, alongside the one changed test. Their names/order and all source outside the target are preserved. This agrees with ROOT's broader definition count without labeling the two classes as functions.

## Applied behavior and custody

Exact reconstruction carries forward the complete accepted source review in `metadata-child-schedule-design-review.md`. All eight original predicates remain: distinct reminder times, first historical snapshot equality, current subject reminder equal to the second approval, both snapshots unchanged after both hard deadlines, real first-template expiry, unchanged approved/closed state, suppressed first schedule fields, and unchanged second snapshot. The original policy/disclosure/HMAC field order and thirty-day relative consent lifetime, encrypted Unicode child label, exact codec/key/plaintext/model versions, template linkage, two one-minute advances and final hard-expiry-plus-one-second time are retained.

The applied test uses real qualification exactly once before the unchanged accepted profile helper and later single exercise. The profile helper's own canonical worker is outside the exercise. Real enrollment requests/approvals use the existing services and mutation scope; synthetic direct-service AuthContext provenance remains explicit. Receipt append and final template expiry retain actual commits on owned originals. No earlier denial or fabricated successful view replaces an original oracle.

The synthetic reader session is explicitly distinct from the genuine qualification session. Its actual replacement credential is resolved by qualification digest and checked for exact ID/version/owner/household/generations/RP/origin before linking. The existing real authority validates the persisted session. Only the synthetic session's ID-scoped timestamp UPDATE occurs after the year advance, with one affected row asserted. The genuine qualification session's timestamp/revocation tuple is read before and after and remains an exact equality assertion. The style adjustment does not broaden that UPDATE.

The same factory/clock/keys and actual reader authority remain in use. Explicit SQL callbacks return None, integer/scalar or a tuple materialized before return. The metadata reader constructor performs no late facade registration. No new engine/factory/native owner, local closer, raw engine access, shared fixture edit or qualification rewrite was introduced. Sole cleanup ownership remains with the accepted fixture.

## Evidence boundary

ROOT's verification record reports focused terminal `85435d`: exit 0, one pass in 16.10 seconds, before the two documented style-only adjustments. That is reported focused evidence, not an independently rerun result or final-source regression completion. At review request time, final main 106 was running (`2910`), with remaining enrollment regression partitions 5/3/2 still planned. This review makes no final 106/116-pass or full-goal claim.

The independent reconstruction used read-only shell reads/hashes and JavaScript text comparison, not Python or AST execution. No Python/import/test/static/native runtime or Git/source edit was performed by this reviewer. Only this Markdown artifact was written.
