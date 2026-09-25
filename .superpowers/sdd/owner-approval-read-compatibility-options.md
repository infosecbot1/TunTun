# Approval historical compatibility — narrow recommendation

2026-09-21. Proposal for root adjudication only; no formal contract or source change authorized. Read corrected decision-centered draft, corrected-delta, historical-evidence-check and current `api/owner_admin_dtos.py:74–75,104–113,203–255`. No source inventory, tests or live operations repeated.

## Recommendation

Adopt a small **explicit display-contract amendment**, not selective omission of retained requests: represent genuinely absent risk/impact metadata; permit a genuinely unknown original review timestamp; and add one neutral terminal request state for proved closure that cannot honestly be classified into the existing four states. Keep one logical request/version, all five kinds, current visibility and retention. No workflow rows or additional decision authority.

This is the smallest coherent treatment of the demonstrated gaps, but it is not wire-compatible with today's exact literal validators. Root must explicitly approve its semantics and coordinated API/schema/client change before implementation. Delegated small display design can cover this; it does not inherently require a new disclosure/retention/authority policy.

## Alternatives

1. **Unchanged DTO, fail whole affected pages.** Honest fail-closed behavior, no wire change; however one authentic legacy request with absent metadata makes a page unavailable indefinitely. Future writer improvements do not repair that history. This cannot be advertised as a complete usable retained-history implementation. Never return a successful subset or filter a gap away merely to make a page render.
2. **Recommended: narrow metadata unknowns + neutral terminal closure.** Preserves every otherwise verifiable retained request and avoids invented dates/risk/decisions. Requires deliberate response/filter/client compatibility work, not new permissions.
3. **Only add `invalidated`.** Truthful for proved revocation-based invalidation, but insufficient for retained closure whose cause is ambiguous. Calling every such row invalidated asserts an unproved cause; adding both invalidated and a neutral closure state is more expressive, but larger than necessary for these demonstrated gaps.

## Exact minimal type and lifecycle implications

### Risk and impact

Extend only the approval **display** literals:

`ApprovalRisk = low | medium | high | critical | unavailable`

`ApprovalStorageImpact = none | low | moderate | high | unavailable`

`ApprovalCountImpact = none | single | few | many | unavailable`

`unavailable` means the specific fact is not retained/recoverable from an otherwise integrity-verified historical cohort. It does not mean low risk, zero effect, permission refusal, or corrupt evidence. Display “Not recorded”/“Historical estimate unavailable,” not a numerical default. Do not extend underlying policy risk/assurance enums or feed this value into authorization. Known risk filters exclude unknown risk; an explicit unavailable filter can select it. Unfiltered lists retain it.

No sensitivity-enum expansion is justified by these three demonstrated gaps. Safe structural count mappings may fill a value only where fixed-effect evidence actually supports the adopted definition; do not reinterpret historical storage impact as structure merely to avoid unknowns. Policy version text alone is not immutable policy identity (historical-evidence-check, “Original risk and impact”).

### Original review timestamp

Keep the already nullable `reviewed_at` field; relax `ApprovalSummaryView`'s decided-state requirement at DTO `:232–238` so an independently proved approved/rejected historical request may carry null when its original review time is genuinely absent. Render “Review time not recorded.” State supplies the distinction from pending's null; no extra timestamp-status field is necessary for these cases.

When present, retain all existing timestamp ordering/deadline checks. When absent, do not fill from receipt occurrence, workflow completion, retry grant consumption, revocation consumption or GET time. Absence of the original grant link must not itself be treated as proof of approval: use approved/rejected only when the decision is independently established by retained verifiable evidence. If decision classification is not established but request closure is, use the neutral terminal state below; if neither can be established, fail the page. A display timestamp exception is not an exception to evidence integrity or mutation-time validity checks.

### Closure

Recommend **one new `ApprovalState = ... | closed`**, defined precisely as: “This logical request/version is proved terminal and is not actionable; retained evidence does not justify labeling it approved, rejected or deadline-expired.” This is not an enrollment/workflow state and not a generic catch-all for load failures.

- For proved pre-deadline revocation invalidation, use closed with a safe closed summary “Request invalidated”; it does not imply human rejection or elapsed expiry.
- For proved terminal closure with ambiguous retained cause, use closed and “Request closed; decision unavailable.” Do not call it invalidated, cancelled, rejected or expired without that evidence.
- Prefer an existing specific state whenever its semantics are proved. A known approved request stays approved despite later execution/workflow failure; absent review time alone does not force closed.
- `reviewed_at` is null for closed because no human-decision classification is asserted. Keep any actual `expires_at` unchanged; it remains the original validity deadline, not closure time or retention deadline. Require normal `created_at < expires_at` when present. Do not add `closed_at`: the demonstrated gaps do not require it and old closure time may itself be ambiguous.
- Closed handles are display locators only; mutation admission remains exact current authorization, version and decision-state checking. `requires_step_up` cannot make a closed/unknown row actionable.

The existing lifecycle validator's catch-all `else` must become explicit decided-state handling if this amendment is adopted. `ApprovalView` inherits the same honest timestamp semantics; its existing updated-at checks still apply whenever reviewed-at is present. Exact enum consumers, generated schema and state/risk filters must agree; this is not an invisible backend-only change.

## What must still fail, and what requires larger approval

Unknown display metadata is allowed only for a verified legacy evidence shape that did not record the fact, not as a catch-all around bad HMACs, contradictory joins, foreign scope, unverifiable request identity/version, missing required provenance, or malformed timestamps. Those remain whole-page unavailable. Never turn lost verification evidence into harmless-looking unknowns. A neutral closed row still requires affirmative terminal evidence; uncertainty alone is not closure.

Internal integrity-only historical verification, exact-link dedup, called producer evidence for future requests, handles and deterministic mapping are delegated implementation choices. The compatibility amendment above changes presentation/response types, not who can see or decide a request. Major decisions would instead be: hiding genuine retained requests, extending retention, reconstructing purged history, exposing private bodies, admitting unverified records, or allowing owner action without existing adult/guardian authority. None is recommended.

Root's minimal next decision: approve or reject the three display-contract changes together, especially the deliberately neutral meaning of `closed`. If strict four-state compatibility is required, retain whole-page failure honestly; do not claim that invalidated alone or producer-only repairs solve all demonstrated historical gaps. No implementation plan is supplied here.
