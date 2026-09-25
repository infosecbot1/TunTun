# Approval-list draft: product adjudication

2026-09-21. Bounded read-only review of two questions; no implementation or tests.
The prior draft is a proposal, not authority for its own product interpretation.
Paths below are repository-relative; citations identify exact source locations.

## Verdict 1 — The proposed union is not a faithful default implementation

**Do not adopt the draft's “every retained record/workflow” union as an internal
mapping choice.** It materially changes the unit of the Approvals Center.

- Anchor `docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md:479–480`
  distinguishes approvals (memory proposals, enrollment requests, sensitive
  changes, budget decisions) from People & identity's enrollment/calibration
  status. Line 487 explicitly assigns enrollment inspection/cancellation/status
  to the identity console. This does not say every enrollment state is a separate
  pending approval.
- UI `docs/superpowers/specs/2026-08-27-tuntun-six-phase-ui-ux-design.md:243–252`
  defines each approval by requester, requested action/resource, safe parameters,
  reason/risk/assurance/policy, expiry and consequences of approve/edit/reject.
  It describes decision requests and their immutable authorization, not a union
  of persistence objects. Lines 237–238 describe the separate enrollment ceremony.
- Anchor :355–357 makes prepared record, grant, mutation, receipt and audit a
  single exact authorization transaction. Distinct storage IDs are not evidence
  of distinct human decisions.
- Draft `.superpowers/sdd/owner-approval-read-design-draft.md:30–56` intentionally
  lists both an underlying memory proposal and its approval/rejection action,
  and both an enrollment authorization and the resulting workflow. Labels and
  namespace separation prevent ID collisions, not duplicate decision concepts.
  Its lifecycle matrix (:115–132) even makes calibrating workflow “pending” and
  technical workflow completion “approved”. That changes these terms' meaning.

The correction is **not** “pending owner-actionable rows only.” The existing DTO
supports approved/rejected/expired history (`api/owner_admin_dtos.py:111,218–238`).
And the accepted visibility matrix permits owner administrative metadata while
denying approval of another adult's private claim or a non-guardian child's claim
(UI :269–273; anchor :390–391). Such entries must not masquerade as owner-authorized
actions, but lack of body authority alone is not grounds to erase permitted
administrative visibility. The spec does not mandate every retained storage row.

**Product-faithful unit:** one logical approval request/version, with its supported
retained decision history. Prepared challenges, grants and execution records are
evidence/continuations. Join/deduplicate using verified exact bindings, never
subject/time heuristics. An enrollment request may belong in Approvals; an already
authorized capturing/calibrating workflow belongs in its owning identity view
unless a genuinely separate decision is required. Do not invent that decision.

## Verdict 2 — New labels cross the frozen contract boundary

`closed`, `closed_at`, and risk/impact `unavailable` are not merely translations.
`api/owner_admin_dtos.py:74–75,111–113` fixes the impact/risk/state literals;
:203–216 fixes summary fields; :218–238 fixes lifecycle timestamp meanings;
:137–142 also uses the same enums in filters. The draft changes all of those.

These are potentially breaking additions for exact-schema/closed-enum consumers,
requiring coordinated server/schema/generated-client/decoder/filter/UI changes
and explicit compatibility acceptance. They do not create new mutation authority,
but “no new authority” does not make them an unchanged-contract implementation.
Risk `unavailable` also relaxes the product's required risk-tier evidence
(UI :248), not just presentation. Unknown must never be silently called low/none;
that does not automatically authorize extending the public enum either.

Some need for `closed` in the draft is caused by its overbroad workflow union.
Remove that assumption first. For genuine approval cancellation/invalidation,
the four-state contract may still be insufficient; demonstrate that mismatch on
the corrected logical request model before selecting a minimal contract amendment.
Never turn cancellation into rejection/elapsed expiry merely to avoid an amendment.

## Alternatives and minimal coherent next decision

1. **Recommended:** retain the decision-centered product. Revise the draft's
   identity/deduplication and lifecycle matrix first, covering all five kinds and
   the existing terminal filters. Use authoritative decision evidence; retain
   the draft's no-body-disclosure/no-GET-write protections. Codecs, pagination,
   exact joins and safe summary mappings remain delegated implementation work.
2. **Different product:** an all-retained workflow/history browser, explicitly
   approved as such, with separate state vocabulary and navigation. Do not ship
   it under the claim that the existing Approvals Center is complete.
3. If corrected genuine requests still require unrepresentable cancellation or
   unknown facts, present only those proven mismatches for explicit frozen-contract
   adjudication: either supply the missing real producer evidence or approve a
   narrowly scoped contract/compatibility change. No successful placeholder list.

**Next action:** root adopts/rejects the decision-centered unit from the cited
product text, then replaces the draft's three-source-union premise before any
schema expansion or implementation. The prior draft's claim that a deduplicated
decision inbox is a *different* contract (:318 onward) is not supported by these
accepted sources and should not be used to shift the burden of approval.
No new disclosure, retention, cancellation or mutation policy is selected here.
