# Owner Privacy projection/read next input — root source analysis

Read-only design preparation during producer Tasks2–4. No reader/UI source edits
authorized by this note, no new public fields or auth capability selected. Producer
Task1 accepted; consumers/composition still in implementation. Fullgoal remains.

## Current source facts rechecked

- PrivacyView has state,local_authority_closed,edge_acknowledged,canonical missing
  acknowledgements,seven effects and updated_at. It does NOT require a durable job
  recovery state. No worker/accounting-success observation is needed merely to fill
  this DTO. See api/operational_dtos.py PrivacyView and validators.
- Active needs closed authority, Reachy ACK and zero missing ACKs. Degraded needs
  closed authority and at least one canonical missing ACK. Inactive contains no
  effect/missing entries and no blocking acknowledgement flags. Telemetry-unavailable
  is not evidence for failed_local_authority; use existing unavailable read outcome.
- Each effect requires real authority_observed_at and an exact chronological
  positive-state evidence subset. Physical verification and deadline are optional;
  the producer supplies neither. Neither may be invented from ACKs/response target.
- Task1's accepted immutable source retains actual initial_closed/activation_close/
  verified_owner_reopen origin, current native identity and bounded component facts.
  updated_at can therefore be the retained observed_at, never GET-time now().
- The owner route currently uses generic require_exact_owner_read_model. It awaits
  final revalidate_owner_request_context after reader returns, with no subsequent
  native/snapshot check. Offline status already has a synchronous single-use
  finalizer after that await, and strict nested revalidation. Privacy needs its own
  equivalent, not a direct model return or cached success.

## Projection candidates to settle explicitly in the next specification

1. Preferred: deterministic pure projection from the exact current source only.
   Preserve seven diagnostics without installing later-phase capabilities. P1
   aggregates the nine existing component facts; six absent capabilities are
   unverified with explicit not-installed/independent-continuation text and no
   downstream/physical time. Their common authority timestamp describes the actual
   process-wide denial event, not a fabricated phase-specific stop event.
2. Persisted-job reconstruction remains unsuitable: no immediate ACK chronology,
   household/process lineage or constructor observation can be recovered from rows.
3. Public schema expansion with explicit absent/origin fields would be a larger
   contract change; the existing safe reason/message strings can disclose absence
   and initial closure without adding capabilities or changing wire fields.

Candidate P1 aggregation must preserve paired evidence: all nine valid ACK records
are required for acknowledged. If every request/ACK stamp is known, maximum request
and maximum ACK times describe completion of whole-batch issuance/acceptance and
remain chronological because every accepted pair is ordered. Partial registration
or incomplete request coverage must not claim that the entire stop was requested.
Specify exact authority_revoked/stop_requested/unverified mapping and reason/message
codes before code; do not silently treat absence of an ACK as physical failure.
Known constructor closure must be labelled startup closure, not owner activation.
No state can be physically_verified from these process observations alone.

## Additional final-authorization boundary to resolve

The existing auth login helper _single_current_owner selects the sole eligible
current owner across households. require_current_in_uow and the route's
revalidate_owner_request_context instead revalidate the presented principal.
The latter calls require_current_loopback_principal and has no installed-single-
household check. This is concrete source behavior, not a discovered auth bypass.

Therefore the proposed new privacy reader's sole-installed-household check cannot
simply run during preparation and be assumed current after the route's final auth
await. The final design/tests must cover another eligible household appearing
during that await, in addition to native reopen/reclose and same-token source
updates. One candidate is an additional reader-owned final rollback-only authority
revalidation after the standard route auth, then a synchronous snapshot finalizer.
It must use the actual current-owner service and same core SQL factory; do not add
an alternative authentication authority or run SQL from the synchronous finalizer.
Verify equivalence/cleanup/error mapping against actual service methods before
choosing this approach. Avoid claiming atomic DB visibility beyond the real
transaction/scheduling guarantee.

Root subsequently checked owner_passkeys.py:345–381: the production route-facing
require_current_loopback_principal itself delegates to require_current_in_uow in
its own transaction. That inner method checks both the exact current admin
principal and current WebAuthn session authority. Reusing it for the last
reader-owned rollback-only transaction preserves that authentication check; a
separate invented credential validator is unnecessary. The normal route helper
still commits its own authentication transaction, so future "GET makes no changes"
tests must scope the no-write assertion to reader transactions/data, not falsely
promise absence of the existing one-time DPoP nonce/authentication writes.

## Next work remains

Finish/review the current producer increment first. Then write a cohesive formal
reader/projection/composition/UI spec and plan using these checked facts and the
existing owner-privacy-reader-design-options.md. The exact message registry,
source/core/factory binding and final auth sequencing are still design work, not
finished implementation. All accepted validation fields/order/bounds remain intact.
