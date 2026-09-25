# Task3C2 verifier implementation brief — bounded independent review

**Approved**, with the source-specific matrix details below retained in implementation/tests. No blocking interface or provenance contradiction found. This approves a pure verifier plan, not delivered writers, SQL selection, enrollment provider or complete endpoint evidence.

Read the entire prepared brief, updated next-boundaries note and enrollment-result-hook report, including its typed carrier proposal. No imports, execution, tests, SQL, source edits or Git operations. Named current source checks cover the enrollment return/scope, executor local hook, prepared ordering and actual invalidation SQL; no broad inventory repeated.

## Provenance and type boundary

The five-file scope can implement the described pure grammar, authenticated selection and full primitive reconciliation without pretending to implement producers. Exact snapshot reconstruction, real material/signer validation, MAC-before-reference use, outer/inner request equality, mandatory fields and whole-set bounds are coherent. The source-only intermediate restriction prevents callers from confusing an authenticated selection plan with final verified output.

The new direct cause is distinguishable from action-backed memory: null action ID is permitted only for direct, with real actor and no claim/receipt/enrollment references. Signed request target and source actor remain checked. A purged deciding action can be optional for an already complete signed event, but a present mismatched deciding action cannot be treated as purged. Current direct admission strengthening and same-UoW writing remain explicitly later tasks.

Enrollment addition is now source-feasible rather than inferred: repository `identity_repositories.py:1030–1069` generates/inserts/returns session.id with the creation grant. `identity/enrollment.py:116–158` exposes exact caller-scope request/cancel methods. `IdentityActionDraft` in contracts/actions.py:425–450 correctly forbids a generated ID in the create request. Current executor.py:352–379 receives only ActionReceipt, so the new result carrier/provider remains genuinely necessary later. Pure enrollment fixtures cannot prove that bridge exists; the brief correctly disclaims it.

Signed result ID plus all matching create-grant rows closes the earlier detached-grant selection gap. Require zero or one matching retained result, reject both wrong signed-ID linkage and extra grant-associated enrollment; cancel uses exact request resource and retains its unrelated original creation grant. Workflow states must not create or erase human decisions.

## Time and source-status matrix details

Grant consumption, review and completion remain distinct. Direct consumption may precede request creation and has no invented freshness policy; review belongs within the source request interval. External claim creation may follow accepted review, and sent/finished/completion may exceed the request deadline but never observation. Signed approval is not postponed to fulfillment. Original event commitments/time survive missing optional support and retry grants.

Two actual-source details deserve explicit positive/negative fixtures when implementing the brief's general rules:

- **External accepted source can later be expired by profile deletion.** `adapters/sqlcipher/data_lifecycle.py:1971–1983` expires pending actions for the profile (excluding its deletion proposal), then terminalizes results; it does not exclude already accepted external pending claims in that first update. Therefore the statement that external approval survives invalidation must include `action.status='expired'` with the applicable valid closure/terminal support, not restrict approved external source to pending/executed. In contrast, consent revocation's narrower SQL (`services/identity/revocation_handlers.py:86–100`) excludes existing claims/receipts. Do not conflate these transitions. Approved/rejected memory sources are not rewritten by the inspected pending-only memory expiry SQL (`data_lifecycle.py:1999–2003`).
- **Prepared execution has its own strict interval.** `_require_execution_order` in owner_auth_repositories.py:1061–1072 requires prepared.created_at<=executed_at<prepared.expires_at and executed_at<=now. The brief's allowance for external receipt completion after request expiry is not permission for a retained prepared executed row to violate this exact source invariant. A later durable receipt with prepared still external_pending is a different shape and must not be force-mapped to executed. Prepared creation can precede request creation, as already stated.

These are applications of the adopted preservation/source-local rules, not new policy or requested production changes. Include them in finite fixtures to avoid an implementation silently narrowing legitimate retained states or accepting impossible prepared metadata.

## Completeness, cardinality and scope

All candidate/request/event identities are checked before output; unrelated supports are rejected rather than silently dropped. Proposal-associated union plus exact signed/reached IDs retains conflicts. Capacity accounting counts unique physical support rows including envelopes; the updated unseen-row capacity+1 rule resolves overlapping-query truncation. Missing independently retained support remains absence, never invented fulfillment/provenance. Wholly detached rows outside every authenticated/reached association are not promised detected.

Source-local equality plus later full support verification is an achievable finite split: stage1 must not demand missing support rows merely to derive selectors, while final verification checks every present row. Enrollment and direct fixtures use the real signer but are synthetic pure proofs only. The promised production enrollment bridge, real consumed-grant direct admission, rollback/cancellation writers and SQL union coverage remain explicit later gates; nothing here establishes a complete supported production cohort by itself.

No further speculative interface, public DTO, key, retention, body access or authority changes are needed for this pure slice. Root metadata acceptance and exact beforecopies still precede source release; this review does not alter that sequence.
