# Final integrated review — exact child-memory consent revocation

## Scope and verdict

**Approved for the bounded consent-revocation increment.** No Critical or Important
issue found. This is a review of final-v1 against the captured 213-path dirty
baseline, not approval of the entire inherited worktree. Base and HEAD are both
`f779ee813929fdcf142d4adc681d2704c83f3a09`; no commits or Git writes were performed.

The full child-memory writer, guardian approval, record authority, recall/export,
home setup and live readiness remain incomplete and outside this approval. The
remaining checkpoint/progress/delivery/recovery handoff box in the plan is still
root follow-up work, not functionality established by this review.

## Strengths

- The real consent service obtains the current granted receipt under its existing
  transaction, checks expected currentness and actor, replaces that receipt, and
  passes that exact `current.id` through the required keyword-only revocation
  contract before audit/commit. It does not infer the replaced ID from the new
  revoked receipt or a later lookup (`apps/core/src/tuntun_core/services/identity/consent.py:275`,
  `:294`, `:342`, `:347`, `:595`).
- Production registration binds `CHILD_DURABLE_MEMORY` to the new handler in the
  existing identity composition, without an action-runtime dependency
  (`apps/core/src/tuntun_core/bootstrap/container.py:2253`, `:3609`, `:3618`, `:3790`).
  Existing biometric/cloud/search handlers only gain and ignore the required old
  receipt parameter; their behavior is otherwise unchanged by this increment.
- The cancellation selector binds pending memory to capture proposal ID/version,
  household, child, captured guardian and exact replaced receipt. Action selection
  additionally binds the memory resource ID, household, guardian subject and one
  of the three decision names; it cannot cancel unrelated work by guardian alone
  (`apps/core/src/tuntun_core/services/identity/revocation_handlers.py:46`).
- Input checks precede the single `run_sync` callback. Exact open preparations are
  expired only with matching proposal/admin-session/idempotency and no execution
  evidence; external-pending/executed and terminal rows remain protected. Prepared
  and action state changes precede memory cancellation, which records the actor,
  timestamp and null decision grant (`apps/core/src/tuntun_core/services/identity/revocation_handlers.py:34`,
  `:73`, `:85`, `:102`, `:124`). No nested transaction, optional-table fallback,
  migration, external work, retention change or encrypted-material update appears
  in the delta.
- The head-schema action/session constraints supply the origin/session/household/
  subject relationships relied on by the preparation update; pending actions
  cannot carry an execution receipt ID (`apps/core/migrations/versions/0015_owner_action_sessions.py:23`,
  `:36`, `:45`; `apps/core/migrations/versions/0004_authentication.py:233`). Existing
  TTL cleanup still accepts expired preparation/action states after the original
  deadline and owns key shredding
  (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py:793`,
  `:828`, `:838`, `:875`).
- Tests exercise actual staging and real consent revoke/currentness against
  production identity composition on private head-migrated SQLCipher for K2/N1
  (`tests/integration/memory/test_child_memory_proposal_authority.py:96`, `:101`,
  `:185`; `tests/integration/memory/test_child_memory_consent_revocation.py:741`).
  Isolation, prepared relationships, terminal states, ciphertext/DEK/expiry and
  capture preservation, audit-failure rollback, and later grant without
  reactivation are covered by the new module (`:443`, `:563`, `:855`, `:905`).
  Synthetic decision rows and credential-boundary AuthContext are correctly
  qualified; they do not establish real passkey authentication or memory approval.

## Issues

### Critical

None found in the bounded delta.

### Important

None found in the bounded delta.

### Minor

- **New test-helper typing debt.** The new SQL fixture helpers omit parameter and
  return annotations (`tests/integration/memory/test_child_memory_consent_revocation.py:28`,
  `:58`, `:81`, `:128`, `:294`, `:359`, `:638`, `:691`). This adds diagnostics of its
  own and reduces static checking of this substantial fixture module. Annotating
  new UUID/connection parameters and concrete row/return shapes is a useful
  follow-up. The reported 105 errors across six test/imported files must not all
  be described as inherited. This is nonblocking: production strict typing passes,
  real SQL behavior has coverage, and repairing all test typing is not required
  by this increment.

The inherited LangChain warning and unused `LocalAuthentication` mypy override
note are retained verification limitations, not newly introduced defects. Root
discloses them at
`.superpowers/sdd/child-memory-consent-revocation-root-verification.md:23` and `:33`;
the warning is also present in the baseline at `:11`.

## Independent checks and evidence limits

- Read the complete spec, plan, implementation report, task review, root
  verification report and 1,611-line final-v1 incremental diff. Used only focused
  outside reads for consent transaction context, the existing TTL contract,
  production-fixture wiring, schema relationships and revocation caller inventory.
  No blanket source crawl or repeated test suite was performed.
- Independently recomputed SHA-256 for all nine final-v1 manifest entries: all
  match. Comparison with task-1-v1 confirms that only the plan hash changed; all
  seven Python files and the spec remain identical to the task-reviewed and
  root-verified versions.
- Independently checked the 213 baseline hashes: 210 unchanged, with exactly the
  planned overlaps in `container.py`, `consent.py` and `test_consent.py`. Their
  review-before snapshots also match the baseline hashes. Current Git status has
  217 dirty paths and exactly the four expected newly dirty paths. HEAD is
  unchanged and the index is empty.
- Independently checked the accepted installed-loop final-v2 manifest (four
  entries) and memory-read-contract final-v3 manifest (19 entries): all match.
- Root reports 245 passing cases in the covering selection plus one distinct
  isolated offline guest regression, for **246 distinct selected passing cases**.
  Ruff check/format pass for seven Python files and strict mypy passes for four
  production files. These are root's observed runs, not reviewer reruns. The
  implementer's 201 and 20 passing selections overlap and are not added to 246.
- RED is historical recorded evidence of real missing cancellation in both child
  variants, followed by GREEN. No source reversal was performed to reproduce RED.
  No installation, credential/provider/robot/VPN operation or live-system check
  was performed. The isolated offline guest pass does not resolve the earlier
  slice's timeout cause or establish physical/installed readiness.

## Recommendations and assessment

Accept this bounded increment and complete the remaining plan/ledger/handoff
updates while retaining the test-typing follow-up and honest verification notes.
No code fix is required before that handoff.

**Ready to accept this increment: Yes.** Exact receipt propagation, transaction-local
cancellation, production wiring, execution/retention protections and baseline
preservation are supported by the reviewed code and frozen evidence. This does
not authorize a merge of the full inherited dirty worktree or imply completion
of the wider child-memory goal.
