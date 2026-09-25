# Approval design correction — decision-centered delta

2026-09-21. Design only. Replaced the prior draft in place; no code/tests/schema
changes or tests. Narrow checks covered actual memory/enrollment identifiers and
retained authorization linkage, not another source inventory.

## Resolved product error

One logical approval request/version is the row. Retained history belongs to that
request. The previous every-retained action+memory+workflow union is withdrawn.
This follows anchor :479–487 and six-phase UI :243–252, not a new inbox policy.

- Memory approve/edit-approve/reject/expire ceremonies join their exact underlying
  proposal/version; no duplicate action rows for those decisions.
- Enrollment is represented by its initiating authorization request, not a second
  capturing/calibrating pending decision. Technical enrollment approval is not the
  original human authorization timestamp. Later cancellation is a distinct request
  to stop the workflow; workflow cancellation does not reject that original request.
- Prepared rows, grants, claims and receipts are supporting evidence only.
- Independent record deletion/export remains its own request, not collapsed by
  action prefix. All five kinds and permitted retained terminal history remain.
- Owner administrative visibility does not confer private-body approval authority;
  no child-only, pending-only or active-profile-only completion claim.

## Narrow primary-source facts used

All source paths below under apps/core/src/tuntun_core unless stated otherwise.

1. `api/memory_action_mapper.py:151–159`: resource_id and proposal_id_ref equal the
   underlying memory proposal; expected_version is captured proposal_version.
   `services/actions/proposals.py:139–169` retains scalar action scope, but expected
   memory version remains inside the authenticated draft. Dedup needs a verified
   body-free version link, not scalar resource equality alone.
2. `adapters/sqlcipher/local_memory.py:758–784`: exact proposal/version decision
   writes status/decided_at/deciding subject/decision_grant_id. Child immutable
   evidence also stores action_proposal_id (`child_memory_decisions.py:359,435`).
3. `adapters/sqlcipher/identity_repositories.py:1017–1057`: enrollment gets its own
   random ID; auth_receipt_id is exactly auth.grant_id. Resolve authenticated grant
   binding to the initiating action, never join by subject/time. The workflow is
   already authorized when created; capturing/calibrating adds no human decision.
4. `services/auth/persistence.py:27–47` stores prepared proposal/grant/claim/receipt
   IDs. `services/actions/claims.py:55–65` stores original proposal/grant/receipt
   linkage. `packages/contracts/src/tuntun_contracts/actions.py:826–836` ActionReceipt
   has proposal_id but no grant_id; local executor :936–943 stores receipt and marks
   proposal executed without putting the original grant ID in that receipt.
5. Earlier checked actual auth paths remain decisive: owner_passkeys :588–620
   commits issuance before execute; auth/local :2265–2270 marks unused grants
   consumed on revocation. Neither issuance nor consumed_at alone proves approval.

## Remaining public-contract mismatches — small exact list

**A. Genuine pre-deadline request invalidation.** Subject revocation ends pending
memory proposals by writing status='expired',decided_at with no grant
(`services/identity/subject_revocation.py:434–462`), independently of the stored
validity deadline. This is still a logical request after workflow rows are removed.
`api/owner_admin_dtos.py:111,218–238` has only pending/approved/rejected/expired.
Do not call this human rejection or elapsed deadline. Minimal state semantics or
contract amendment needs explicit adjudication; no new label is preapproved.
Retained closure after its deadline may lack cause evidence; do not guess.

**B. Missing required risk/impact facts.** Current exact closed literals at
`owner_admin_dtos.py:74–75,112` have no unknown. Existing policy-version evidence
and safe bound counts may supply a value; where absent, new called writer evidence
is normal internal producer work. Applying current risk to old unknown policy,
deriving disk bands from private content, or using none/low as unknown is not.
Only irrecoverably absent historical facts present a compatibility/admission
decision. The earlier blanket unavailable enum proposal is withdrawn.

**C. Irrecoverable original reviewed_at/linkage.** Prepared/external claims have
grant links; generic local receipt alone does not. A retained original authenticated
decision source can close this internally. If unavailable for an otherwise retained
approved request, DTO requires reviewed_at and receipt occurrence is not a proven
substitute (`owner_admin_dtos.py:232–238`). Future producer repair does not recover
old history. Do not silently drop such requests or claim complete successful history.

## What no longer requires a product change

Enrollment workflow cancellation no longer forces a new approval enum. Capturing,
calibration and technical completion stay in People & identity. Verified exact-link
dedup, compact purpose-separated tokens, keyset scans, safe summaries, recorded
policy lookup and called producer fields are delegated implementation details.
No new private-body, guardian, mutation or retention authority is requested.

## Minimal next action

Root adjudicates A and any actually unrepairable historical cases in B/C against
the unchanged public contract, then authorizes a bounded implementation plan.
Prefer real evidence/producer fixes over contract expansion when sufficient.
No automatic closed/closed_at/unavailable additions, subset success, guessed
timestamps, or unrelated workflow/history-browser scope. The corrected draft
contains the concrete identity/read/token boundaries and focused test inputs.
