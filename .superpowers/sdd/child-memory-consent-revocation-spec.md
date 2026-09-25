# Exact child-memory consent revocation

## Bounded outcome

When the real ConsentService replaces a current granted CHILD_DURABLE_MEMORY
receipt with a revoked receipt, the same SQLCipher transaction cancels the pending
claims and prepared guardian decisions captured under that exact old receipt.
This is a prerequisite of the unfinished action-backed child writer, not a claim
that guardian approval, record authority, recall/export or home setup is complete.
Small implementation choices are authorized; no new disclosure/retention policy.

## Contract and transaction

- Add required keyword-only `replaced_receipt_id: UUID` to the revocation handler
  protocol/cascade and all concrete handlers. ConsentService passes `current.id`,
  never the newly generated revoked receipt ID or a later latest lookup.
- Existing biometric/cloud/search behavior remains unchanged; these handlers
  accept and ignore the old ID. Update every direct caller and typed test double.
- Add ChildMemoryConsentRevocationHandler and register it in the actual production
  identity builder for CHILD_DURABLE_MEMORY. It has no dependency on the later
  action runtime. Require the correct purpose, revoked receipt and exact old ID;
  invalid input fails before mutations. Current head0019 is required, not an
  optional-table success fallback.
- One existing in-UoW run_sync callback executes all SQL and returns None. No new
  UoW, nested commit, SQL result/cursor escaping, external work or migration.
- Select pending memory_proposals joined to memory_proposal_child_authorities by
  exact proposal ID/version, with both household and child IDs equal to the
  receipt and child_consent_receipt_id equal to replaced_receipt_id. Match the
  captured guardian to the revoked receipt guardian as well.
- Cancel associated pending action_proposals only for resource_type=memory,
  action_name in memory.approve/memory.edit_approve/memory.reject, resource_id equal
  to the selected memory proposal, and the same household/captured guardian.
  The action subject is the guardian, NOT the child. Never broadly cancel by
  guardian alone. Action status becomes expired.
- For those exact pending actions, expire only open prepared_mutations with exact
  proposal/admin-session/idempotency relationships and no execution/claim/receipt
  fields. Preserve external_pending/executed rows. Update prepared/action state
  before memory state so the pending-memory selector remains exact throughout.
  Keep original expiry and ciphertext/DEKs unchanged: existing TTL cleanup still
  owns shredding. Do not create a new early-retention/deletion policy.
- Set selected memory status=expired, decided_at=now, decided_by_subject_id=the
  revoking actor, decision_grant_id=NULL. This is cancellation, not approval.
- Preserve immutable capture rows, all records, other children/households/receipts,
  unrelated adult/purpose/actions, and terminal memory/action/prepared states.
- Consent receipt replacement, cancellation and audits commit or roll back as one
  transaction. A later new consent grant does not reactivate canceled proposals.

## Evidence required

TDD RED must demonstrate the real missing cancellation, not merely an import error.
Use private current-head SQLCipher, the actual production identity composition,
real ConsentService revoke/currentness and real staged child authority for at least
one positive path (both K2/N1 through the existing parametrized fixture). Credential
boundary fixture AuthContext is permitted for consent setup/revoke only, not proof
of WebAuthn or successful memory approval. Synthetic prepared/action rows may test
the future decision joins, explicitly labeled; do not invent successful approval.

Cover exact old versus new receipt, multiple decisions, other child sharing the
guardian, adult/unrelated/wrong-household/wrong-guardian/wrong-action/wrong-receipt
rows, terminal statuses, prepared state/relationship protection, untouched bodies
and commitments, rollback after cancellation/audit failure, and new grant with no
reactivation. Verify existing consent/search/biometric behavior and prepared TTL
cleanup still holds. Run focused regression/statics once code is frozen. Retain
inherited diagnostics honestly. No real credentials/provider/robot/VPN operation.
