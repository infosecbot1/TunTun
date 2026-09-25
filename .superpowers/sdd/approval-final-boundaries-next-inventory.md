# Approval final-boundaries — bounded next inventory

Source-only inventory. No proposal/application, Python/import/static/native/Git,
network or installed-state action was performed.

## Count and result

`test_owner_approval_final_boundaries.py` contains **8 definitions / 10 original
cases**: six singleton definitions plus two two-value matrices (`scope_kind` and
`damage`). Every definition still enters `_owner_memory_runtime`; the import and
`migrated_database` fixture are live, not dead aliases.

The accepted `_accepted_owner_memory_harness` is composition-compatible for
preparation, WebAuthn verification, action history and custody. It is **not by
itself a qualification substitute** for successful identity enrollment. Current
`EnrollmentService._request_in_active_uow` requires genuine current owner-lockout
family qualification after profile/consent validation, and the real identity
action provider calls that same method. Therefore no positive coordinator/direct
enrollment case may be mechanically migrated onto the accepted views harness.

The smallest plausible next slice is the existing **one definition / two cases**
`test_public_enrollment_request_rejects_real_consumed_context_for_staged_action`.
It requires no successful enrollment and can reuse the accepted harness after the
awaited local FACE-consent adapter below. The separate reachability addendum proves
both repaired branches deny at their original staged-action ownership boundary,
before family qualification. An independently accepted exact proposal is still
required; this inventory does not authorize implementation.

## Original case/oracle inventory

| Definition | Cases | Irreducible original oracle / prerequisite |
| --- | ---: | --- |
| `test_direct_enrollment_cannot_leave_a_real_staged_approval_pending` | 1 | Preserve the two legitimate outcomes. If alternate public request rejects, exact rollback state stays unchanged and the real prepared coordinator must still execute with authentic decision/receipt. If it succeeds, authentic enrollment decision and executed action row must exist. Final decision grant/action IDs always match. Positive coordinator path requires genuine family qualification. |
| `test_direct_cancellation_cannot_bypass_a_real_staged_approval` | 1 | First real coordinator enrollment succeeds and yields a non-null enrollment ID; direct cancel then rejects without changing rollback state; coordinator cancel executes, records exact receipt/grant, no enrollment result, and durable state `cancelled`. Requires genuine family qualification and a canonical FACE-consent seed. |
| `test_public_enrollment_request_rejects_real_consumed_context_for_staged_action` | 2 (`active`, `owned`) | `active`: consume in the currently active original, public request reuses that same UoW and rejects, then rollback. `owned`: consume and commit first, public request using that consumed context owns a new UoW and rejects. Exact before/after `_rollback_state` equality in both. No successful enrollment is required, but denial reachability must not be replaced by qualification absence. |
| `test_direct_enrollment_fails_closed_when_modern_action_table_is_missing` | 1 | Prepare real staged action, snapshot rollback state, durably rename `action_proposals`, public request rejects, restore the table in `finally`, then exact state equality. Needs proof the missing-table boundary is reached, plus sticky restoration/cleanup treatment; broad `PermissionError` cannot excuse an earlier qualification denial. |
| `test_public_enrollment_preserves_real_sql_unstaged_row_absence` | 1 | Genuine current FACE consent; exact action proposal ID absent before and after; direct public enrollment succeeds with returned child/requested session. This is explicitly blocked on genuine family qualification. |
| `test_real_prepared_replay_rejects_missing_or_bad_original_decision` | 2 (`missing`, `bad`) | Initial real coordinator execution and exact replay succeed without byte change; delete decision and optionally insert bad MAC; damaged rollback state is durable; later replay raises `ValueError` or `PermissionError` and preserves damaged state. Initial positive enrollment requires genuine family qualification. |
| `test_real_prepared_replay_rejects_validly_signed_wrong_original_grant` | 1 | Initial real execution; replace decision with genuinely signed wrong grant, preserving one delete/insert; replay rejects and exact damaged state remains. Requires qualified initial enrollment. |
| `test_real_prepared_replay_preserves_authenticated_marker_zero_legacy` | 1 | Before execution delete request evidence and set format marker zero, each exactly one; real execution succeeds; request evidence/events remain absent; exact replay equals receipt and full rollback state stays byte-equivalent. Requires qualified initial enrollment and retains the authenticated legacy-none semantic. |

## Existing-harness reuse and ownership risks

- A future exact slice may explicitly import the already reviewed
  `_accepted_owner_memory_harness`, with the same acyclic/plugin/custody reasoning
  as the action-history singleton. Do not copy or alter its lifecycle.
- Replace each `engine.connect()` read with a distinct
  `lockout_support._canonical_sql` rollback original. `_rollback_state`, `_events`
  and `_decision` already return/consume closed tuples/scalars when called inside
  the callback; no SQLAlchemy row/connection may escape.
- Existing `scope.open()` and coordinator/public calls own their real originals.
  Run them sequentially inside one canonical parent, never inside another opened
  original.
- `_receipt` is already async and writes its exact signed FACE receipt through
  `_canonical_await(factory, _canonical_sql(factory, ..., commit=True))`.
  Identity-history `_face_consent` is a stale synchronous wrapper: it returns the
  coroutine and supplies `engine` instead of the required `factory`. Even the
  negative consumed-context slice must use a test-local awaited `_receipt` adapter
  populated with the accepted harness's exact factory, household, owner, keys and
  clock, then pass the resulting receipt as
  `_coordinator(h, consent=consent)`. Do not change the shared helper or construct
  a trusted consent object.
- The missing-table case is a separate DDL/cleanup design: two committed owned
  setup/restoration connections around an awaited public call, exact restoration
  in `finally`, sticky secondary errors and final custody observation. Do not hold
  a sync connection across an await or let a damaged schema reach fixture shutdown.
- The three replay definitions deliberately persist corrupt authenticated history.
  Preserve exact delete/insert counts, signer use, commit boundaries, replay
  exception classes and post-denial bytes. A narrower constructed decision or
  rollback-only corruption is not equivalent.
- The accepted views harness supplies exact factory/authority and public owner
  graph, but no owner-lockout family qualification. `qualified_family` is not a
  drop-in: it has its own phase/setup and does not expose this complete owner-memory
  harness. Combining them would be a separately reviewed fixture/composition
  capability, not a test-body rename.

## Smallest next design

Prepare, but do not yet apply, an exact two-case proposal for
`test_public_enrollment_request_rejects_real_consumed_context_for_staged_action`:

1. Reuse the accepted harness; await unchanged `_receipt` through a test-local
   `SimpleNamespace(factory, household, owner, keys, clock)` adapter and pass its
   real result to existing `_coordinator(h, consent=consent)`. Keep `_prepare` and
   `_request_command` unchanged.
2. Convert only the three rollback-state observations to separately closed
   canonical SQL reads.
3. Preserve real `mutation_scope.open`, consume/rollback versus consume/commit,
   and the public `enrollments.request` call.
4. Retain the source-proved reachability witness in the focused native cases:
   delegate the real ownership boundary, require the exact staged-action error and
   fail if family qualification is called.
5. Finish with `require_owner_observation`; fixture finalization separately owns
   factory/engine shutdown.

If that reachability cannot be proved without qualification, stop. The next work
is a genuine qualified-owner composition design, not a weakened denial test.

## Pins

```text
ce339df4b941dc7610790cf1f96da4e9e67d9f65a5d21f2bb858fcc28527d1e9  tests/integration/actions/test_owner_approval_final_boundaries.py
5656b5d0eaa1f5671aa4e3cbd99be77e514859485df15405dfb858e5c99f8924  tests/integration/actions/test_owner_approval_identity_history.py
b286d4431a8d1639c5ca0c1cb8ba8d2bf6fa381e14d9805d76e49fd80c286d1a  tests/integration/storage/test_owner_approval_views.py
fba3da7c94aabbf59c5cb8b2fdf468e67f9513585333c270af20b9206519b4d2  tests/integration/storage/test_owner_consent_views.py
a057d5b60779c93ff4b377ff8da8b593cd7821eadf179b5be2ac6f7d3653cc60  tests/integration/identity/test_enrollment_sql.py
1b61e847fb5224ea465281bdf7842b6f79ed14cae5e9051d8b38d2aa38926104  apps/core/src/tuntun_core/services/identity/enrollment.py
930e95a024345fe6ae6ed9e631ce78e853aa1944e6c8f877e66d4d481d50be51  apps/core/src/tuntun_core/services/actions/providers/identity.py
45577301289682653239a2ffb2aa8c3c938420ad6f66bc2c39546488309b4a14  tests/fixtures/owner_lockout_family.py
```

This is Phase 1 offline test-custody inventory only. It makes no HTTP, installed,
home, biometric-capture, provider or physical-readiness claim.
