# Approval historical display — root adjudication

2026-09-21. Adopted under the user's explicit delegated small-design authority.
Design decision only: no approval source/schema/migration implementation is yet
authorized. Overview implementation remains the active source increment.

## Evidence and alternatives considered

Root fully read the corrected decision-centered draft/delta, historical evidence
check5377f7 and compatibility options844e56. Root inspected actual display types
and lifecycle validator4da244/d90361, persisted proposal fieldsa75ff9, and receipt
audit085444: policy version is retained without original risk/impact, and ordinary
receipt audit commits the receipt rather than the original grant/acceptance time.
The exact retained-memory/prepared/claim/enrollment evidence cohorts and real
pre-deadline revocation closure are documented in those reports.

Keeping the existing DTO would permanently fail pages containing otherwise
verifiable legacy requests with irrecoverable display facts. Silently omitting
those requests would not satisfy the accepted complete retained-request view.
Adding only invalidated cannot describe genuinely ambiguous retained closure.
Adopt the smallest explicit display compatibility treatment below instead.

## Adopted semantics

1. Add `unavailable` to ApprovalRisk, ApprovalStorageImpact, ApprovalCountImpact
   and ApprovalSensitivityBand display literals. It means the specific fact was not
   recorded/recoverable in a positively identified, otherwise verified historical
   evidence shape. Render a neutral "Not recorded" explanation. Never substitute
   low/none or feed this value into policy risk/assurance/authorization. Known-risk
   filters exclude it; explicit unavailable filtering may select it; unfiltered
   pages retain it. The sensitivity addition is source-backed: the required
   ApprovalSensitivityBand has no absent value, while PersistedActionProposal
   retains no universal sensitivity fact (root inspected a75ff9/4da244/d90361).
   Memory scalar sensitivity may supply a documented mapping; generic action
   history cannot borrow policy risk or an invented low/restricted default.
   Underlying domain sensitivity and authorization enums remain unchanged.
2. Retain nullable reviewed_at and permit null for independently proved approved
   or rejected history when the original review time is genuinely absent. Show
   "Review time not recorded". When present preserve all existing ordering and
   original-deadline checks. Missing original grant linkage itself proves no
   decision; completion/receipt/retry/revocation/GET time is never a substitute.
3. Add one display state `closed`: the exact logical request/version is positively
   proved terminal and non-actionable, but evidence does not justify approved,
   rejected or deadline-expired. This is not an enrollment/workflow state or an
   error catch-all. Use safe "Request invalidated" only for proved invalidation;
   otherwise "Request closed; decision unavailable". reviewed_at is null. Preserve
   the actual expires_at as validity deadline, not closure/retention time. No
   closed_at field is added. Prefer a proved specific state when available; an
   approved request stays approved despite later workflow/execution failure.

All literals, exact client decoders, generated schemas, list filters, lifecycle
validators and EN/HI display copy must change together in the future bounded plan.
Current Overview/client files remain untouched by this decision. No new request
kind or duplicate workflow row is introduced; one logical request/version remains.

## Integrity, authority and scope remain unchanged

The absence exceptions apply only to documented verified legacy evidence cohorts,
never missing identity/version/provenance, bad commitments, contradictory joins,
foreign scope, malformed timestamps or failed integrity checks. Those still fail
the whole page; do not return partial success. Neutral closure requires affirmative
terminal evidence. If neither a decision nor closure is provable, fail unavailable.

These fields are descriptive, not execution authority. Existing current adult,
guardian, consent, immutable-version, passkey and state admission stays intact.
Closed/history handles cannot become actionable through requires_step_up. No new
private-body decryption/disclosure, retained-history extension, recovery of purged
rows, or authority for an owner to decide another person's private request.

Future called producer changes should record missing minimal exact evidence for
new requests; do not backfill old facts from today's policy or guessed timestamps.
When a descriptive display classification has no supported definition/source for
a new action cohort, record that specific absence explicitly rather than inventing
a value. This absence never covers missing mandatory identity/version/integrity.
Historical integrity-only verification may verify retained facts without granting
present authority. Every new producer needs an actual writer/reader and connected
test; uncalled helpers are not delivery.

## Self-review and next boundary

This selects display compatibility, not a new approval or disclosure policy, so no
major-design approval is needed under the user's instruction. A proposed change
to visibility, retention, private bodies, unverified-row admission or mutation
authority would exceed this decision and must be raised separately.

Next: reconcile the existing corrected draft with these exact choices, retain
evidence-cohort limits, then root reads/self-reviews before authorizing a formal
implementation plan. No source authorization, endpoint completion, or new owner
read acceptance follows from this adjudication alone.
