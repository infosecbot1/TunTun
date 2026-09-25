# Task3 real identity-history witness — parallel authoring only

Own only NEW tests/integration/actions/test_owner_approval_identity_history.py
and NEW .superpowers/sdd/owner-approval-identity-history-test-note.md.
No production/existing test edit, import, pytest/collection or SQL. Scoped Ruff/
format permitted. The Task1 author owns shared dependencies and the sole SQL lane.

Read Task3 and the composition checklist in
owner-approval-action-event-implementation-brief.md, plus
owner-approval-enrollment-result-hook.md and the accepted
owner-approval-identity-provider-root-final.md. Read actual production
EnrollmentService/identity runtime/owner-memory/action composition and exact
existing test authorities needed, without inventing new APIs.

Author the required real private SQLCipher production-path witnesses:
- owner passkey, child profile, current FACE consent, exact prepared identity
  enrollment action through real coordinator; no fake authorization success;
- signed accepted-action event carries the actual repository-created enrollment
  row ID, whose auth_receipt_id is the original consumed grant;
- transaction-local failing event insert rolls back enrollment, grant consumption,
  receipt, proposal execution, requested audit and event, with failure-safe
  trigger/factory cleanup inside actual owned UoW, no disabled constraints;
- later separate legitimate same-subject enrollment and controlled retained-row
  association drift cannot replace the original signed exact ID. Assert actual
  selected ID and strict history rejection only when fixtures fully qualify the
  existing C2 verifier; do not substitute same-subject/grant equality or invent IDs.

Use existing real P256/passkey test ceremony and synthetic keys where appropriate.
No real Keychain/network/camera/robot/provider/model operation. The new provider
uses only request/cancel in-UoW enrollment operations, not biometrics capture.
Do not fake SQL-generated IDs or bypass subject/current-consent authority to make
fixtures easy. If an adopted requirement is inconsistent with real interfaces,
report the specific mismatch rather than editing outside scope.

Current runtime does not yet register the identity provider or history; future
Task2/3 composition will. Do not call low-level event put in the successful action
test or count artificial direct writes as writer proof. Any corruption must remain
isolated, schema-valid and rollback-checked.

Report exact paths/helpers, coverage, SHA256 and static outcomes. Distinguish
authored/static from runtime RED/GREEN. This is preparation for implementation;
whole Task3 remains unaccepted until actual execution and independent review.
