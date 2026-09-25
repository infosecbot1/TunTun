# Completed no-claim replay — independent implementation review

## Disposition and scope

Accept the bounded no-claim amendment implementation. No actionable P1/P2 finding was found. The actual production delta supplies only the already validated original-grant discriminator and its completed no-claim durable replay branch. It does not change the adjacent claim-bound/pending Task 2 work, create new authority or establish full owner-lockout acceptance.

Read ROOT's release, the complete accepted amendment `4f8ce7deef2511a31f03cbbd02639b59149c8f35588f3169146cf1255f72c718`, its independent review `07b79e39d20901f15d44ad09e95ac75bc2184eb71c81ef804c9d39a878a7e29f`, complete actual production/test diffs, relevant genuine history/durable-check methods, decision model and SQL evidence-read contracts. Source-only: no Python, imports, runtime, tests, Git, network, production or test edits by this reviewer. Only this report was written.

## Exact source correspondence

| Actual file | SHA-256 |
| --- | --- |
| `services/actions/approval_history.py` | `d5cfde7849a778e54c6d380cacbb1debf236e88a19e53536825d660821971ca6` |
| `services/actions/executor.py` | `e76b2d2d07990b633fe91a1c2f4f288b87be2e15f821138dd8862d0fab774806` |
| `tests/unit/actions/test_approval_history.py` | `c286c1bfc5a51a67841ad98827c8c1dba7b52e44e69cedbd779885b7a4c4be7f` |
| `tests/unit/actions/test_approval_history_coordinator.py` | `231801f1134fa30b780daf3e2b5f30d6516d788c3601f0cb1f0cdb4134952728` |

Source packet `owner-lockout-no-claim-source.json` hashes to `39b251319a1cfdb7b80d842ba9f19a13f4dd4731a5b5709377fc37687aa5c93c`. Independently rehashed its four complete beforeimages: history `1e131023…`, executor `5bab7a72…`, history tests `b2c69cbc…`, coordinator tests `0a0a43fb…`, exactly matching the accepted amendment. Both actual production files byte-match their `plannedProduction` afterimages. The actual history test file byte-matches `plannedTests`; the complete coordinator planned/current delta is formatting only. No other test body/helper default or unrelated production byte is changed by this packet's full-file deltas.

The history production diff is exactly the protocol/concrete `UUID | None` annotations, explicit `None` on the existing no-pair path, and `return decision.grant_id` after the last existing check. Executor changes only the completed-receipt/no-claim block at current lines 960–984. There is no whole-method replacement, removed guard, new SQL, nested UoW or altered pending/claim-bound branch.

## Authentication and historical replay boundaries

The returned UUID occurs only after existing exact staged/request validation, exact decision type, `ApprovalDecisionEvidence.__post_init__`, key/household/cause/approved/action/actor relationships, optional exact supplied-grant validation, claim/receipt locators, request time window, request commitment and final workflow checks. The decision model independently requires an exact UUID grant and accepted-action shape. No unchecked row/receipt-only grant value is introduced.

The real SQL evidence port remains unchanged: `_checked` permits absent evidence only for checked format-zero legacy state; format-one request evidence is required and authenticated. `_checked_events` authenticates sealed decision records and validates their request linkage; `_existing_decision` rejects a required missing decision. Consequently, this return value does not turn corruption or unverified missing data into a historical exception. The new code catches no history failure.

Executor entry already requires exact UUID proposal/grant inputs. Its first no-claim history call intentionally omits the optional grant filter, obtains the authenticated original grant, and compares it with the requested grant. Exact original equality invokes the existing, unmodified `require_durable_acceptance_in_uow`; different UUID and legacy `None` retain the previous live `consume_in_uow` plus `_require_exact_auth_context`. `None` cannot select the positive UUID branch. There is no corruption-to-live fallback and no authentication bypass for a different grant.

The actual durable verifier rereads the exact proposal and required receipt, validates the receipt and executed metadata, proves no claim exists, then calls history again with the requested grant filter in the same supplied UoW. Its own return stays `None`. The amendment therefore does not substitute the new discriminator for durable acceptance or authorize retrieval merely because some receipt exists. The other seven history call sites continue ignoring the compatible return value; the scripted `None`-returning history doubles remain unchanged and cannot supply positive original-grant authority.

## Test meaning and preservation

The history tests add only an explicit legacy-`None` result assertion and exact UUID/original-grant return assertions for both local/external parameters. Existing original object identity, no writes, wrong requested grant, forbidden retry-auth argument and semantic/storage rejection checks remain.

The coordinator's four branches instantiate the real semantic history producer/checker and real commitment service. The producer creates the original decision; the original-grant case requires two actual proposal/receipt/no-claim read sequences and two real history pair reads, zero live consumption and exact receipt identity. The additional `_Receipts.get_by_proposal` is a required-read port implementation; the actual durable verifier is not stubbed or overridden. Different/legacy cases consume exactly once; corrupt shape-valid wrong-receipt history propagates the exact mismatch before consumption. Remaining claim queues, retained decision identity/writes, executor preparation, audits, receipt/proposal writes and commits are all asserted, so the historical branch cannot silently perform a new action.

The tests use scripted storage/authentication/proposal/receipt-check/UoW ports. They prove semantic composition, branch selection and real durable-verifier orchestration, not native SQL authentication, genuinely issued grants, retired-grant storage behavior, native custody or completed recovery. The approved existing SQL integration boundary remains separately required. No new native fixture or matrix is introduced.

## Separate ROOT execution evidence

Read ROOT's saved focused RED: the two exact UUID-return assertions and original-grant coordinator branch fail for the expected behavior, with three failed/nine passed/one known warning in 1.43 seconds. Read focused GREEN `owner-lockout-no-claim-green.json`: terminal `c1bdac`, exit 0, twelve passed/one known warning in 0.45 seconds. Read `owner-lockout-no-claim-regression.json`: terminal `74012c`, exit 0, 161 passed/one known warning in 5.62 seconds across the affected unit group. These are ROOT-owned results; focused cases overlap the broader group and are not additional distinct acceptance cases. This source review independently accepts the four current files above, without inferring native SQL, remaining Task 2 changes, full Tasks 1–3 or overall goal completion.
