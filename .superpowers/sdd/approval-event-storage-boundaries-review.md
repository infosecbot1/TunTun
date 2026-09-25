# Event-storage boundary batch: independent source review

## Verdict

**ACCEPT.** The proposal is an exact, bounded migration of five existing definitions / 22 existing parameterized cases onto the already accepted event-storage helpers. I found no SPEC or QUALITY issue in the proposed replacements. Application and native verification remain ROOT responsibilities; this is a source-only verdict and makes no runtime claim.

## Reviewed source pins

- Proposal: `.superpowers/sdd/approval-event-storage-boundaries-design.md` — `99c60b56ac98096e060d00d16017c6823e88a91f85773b16a7ed89e9e35396e1`
- Exact pre-opening source oracle: `/private/tmp/tuntun-event-storage-opening.4EtHjf/before.py` — `6a464e96f93cdd7d8acc11503a003f0e184f9120d835884398c207e25bac08e7`
- Current source containing the accepted opening helpers: `tests/integration/storage/test_owner_approval_event_storage.py` — `9bf6f928226f236a32bf0200b9e2d296c275367e18f738b68d381f948ed6fd40`
- Custody implementation: `tests/fixtures/owner_lockout_custody.py` — `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`
- Sync UoW: `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py` — `b00ee41d8c2a8ba6f8cdd7fde7a3d1e400a38e84b6ba75f1de139c940821dec0`
- Async UoW: `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py` — `6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963`
- Approval-event repository: `apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py` — `6717ada64e6dd5f66886085158e9a856f2333909cec30b4cc7cbcbff9fb70cd4`
- Accepted opening design: `.superpowers/sdd/approval-event-storage-opening-design.md` — `d86cde078a6ad176cb4cfc31462d4438d5bf3a5313d61a3b7ac3d42346e06872`

The proposal's event-test source pin intentionally identifies the exact pre-opening oracle. The separately pinned current file is the correct source for reviewing the already applied helper implementations.

## Exact migration inventory

The proposed decorators preserve every original matrix and add only the one-value indirect accepted-case fixture axis:

| Definition | Preserved matrix | Cases |
| --- | --- | ---: |
| `test_conflicting_first_decision_cannot_rewrite_bytes` | six `change` values | 6 |
| `test_decision_survives_closure_but_new_decision_after_closure_is_denied` | two namespaces | 2 |
| `test_decision_request_time_boundaries` | two namespaces x five boundaries | 10 |
| `test_direct_original_grant_can_precede_request_and_closure_can_follow_expiry` | singleton | 1 |
| `test_closure_creation_boundary` | offsets `-1, 0, 1` | 3 |
| **Total** |  | **22** |

Across the five definitions, the proposal retains exactly nine test `assert` statements and five syntactic `pytest.raises(INVALID)` scopes. Per definition, the assert / raises counts remain `1/1`, `3/2`, `2/1`, `1/0`, and `2/1`. The assertion expressions are unchanged apart from binding the accepted helper's returned rows to the local `_stored`/`before` value where applicable.

The original semantic details are preserved: eager construction of every UUID-bearing entry in the six-way change dictionary; the three-invalid-closure loop; the separate positive closure for the other request; decision and closure signing/construction; exact byte-row comparisons; the `created` and `last` accepted boundaries versus `before`, `expires`, and `after` rejection boundaries; the direct grant's pre-request consumption time; and the closure's post-expiry time. Put/read ordering is unchanged. There is no SQL rewrite in this slice.

Each case performs one canonical exercise and one final custody observation. Models and sealed evidence remain local to that exercise. The read helper returns detached tuple rows after its owned UoW has rolled back and released; no repository, transaction, connection, or other native handle crosses the callback boundary.

## Rejected-write and cleanup proof

The rejection scopes are preserved correctly. The proposal calls `_accepted_event_put` with its default `commit=True`. If the repository rejects the put, the exception occurs before commit, the helper's `finally` does not add an explicit rollback, and control exits `owner_original` while the original repository exception is still active.

That exit is the real transaction cleanup path:

1. `owner_original` forwards the same exception object, type, and traceback to the actual async UoW `__aexit__`.
2. The async UoW delegates exit to the sync UoW and then releases terminal ownership.
3. The sync UoW `_terminate` sees a begun, unfinished transaction and calls the actual rollback before closing its native terminal.
4. The custody context performs the same-owner close/release proof and re-raises the original primary exception with its traceback.

Therefore each unchanged outer `pytest.raises(INVALID)` encloses both the repository rejection and actual UoW exit. The rejection is neither synthesized nor widened, and the failed write is rolled back before the subsequent independent read. Cleanup failures remain secondary diagnostics on an existing primary error; they do not convert a rejection into success or replace its identity. Conversely, a cleanup failure without an existing primary remains an error.

The success-only assertions after `_accepted_event_put`'s context do not execute for rejected writes. The proposal states this accurately and does not rely on them as rejected-path evidence. Rejection coverage instead consists of the exact `pytest.raises` scope, actual exit cleanup, the following detached read, and the original unchanged storage oracle.

## Scope and quality conclusion

Every put and read retains its own original UoW; the proposal does not merge positive commits, retries, rejected attempts, or observation reads. It reuses `_accepted_event_stage`, `_accepted_event_put`, and `_accepted_event_stored` without modification and introduces no import, helper, owner, registry, factory, authority, timeout, lifecycle, retry, failed-write adapter, or production change. The proposed replacement boundary is limited to the five named definitions; neighboring definitions remain outside the change.

Review method was ordinary source text, hashes, and JavaScript-assisted counting only. I did not run Python, import modules, run static checks or native tests, modify source, or use Git.

## Applied-source review

**ACCEPT.** I independently compared the applied source at `d2a20f544575cba011159a508661182fd05164bc164cc9ecfbed37f5113cdfbc` with both the exact pre-application image `/private/tmp/tuntun-event-storage-opening.4EtHjf/boundaries-before.py` at `9bf6f928226f236a32bf0200b9e2d296c275367e18f738b68d381f948ed6fd40` and the accepted proposal at `99c60b56ac98096e060d00d16017c6823e88a91f85773b16a7ed89e9e35396e1`.

The complete ordinary diff is confined to the five approved definitions. The prefix before the first definition and suffix beginning with `test_incoming_event_revalidates_exact_owner_and_frozen_fields` are byte-for-byte identical to the pinned before-image. No import, helper, fixture, neighboring definition, production source, or lifecycle code changed.

The applied five-definition span is proposal-exact after disregarding formatting whitespace and the formatter-added trailing comma in the wrapped long singleton-test signature. The other formatter-only layout delta wraps the long set-comprehension assertion. Neither changes an expression, argument, decorator, branch, await, or scope.

The applied inventory remains exactly five accepted fixture axes, five canonical awaits, five final custody observations, nine test assertions, and five `pytest.raises(INVALID)` scopes. All 22 original matrix cases, payload construction, time boundaries, UUID expressions, put/read order, default `commit=True` rejected-write behavior, detached-row observations, and exception scopes therefore match the approved source review.

This applied verdict is source-only. I did not run Python, imports, static checks, native tests, or Git, and I make no execution claim here.

## Saved execution and static-evidence audit

**ACCEPT.** I audited the already saved artifacts without rerunning checks:

- `.superpowers/sdd/approval-event-storage-boundaries-final38.json` — `8ddb45d89bb6344ad5a56e0d39cdac60f42c9ee9c26a6e1ae83a297d4e234bd9`
- `.superpowers/sdd/approval-event-storage-boundaries-static.json` — `14cd9f67685e97f089d63e0157e071c80d470d8e0cc317d2594268dc73b91539`
- Frozen tested source `/private/tmp/tuntun-event-storage-opening.4EtHjf/validation-before.py` — `d2a20f544575cba011159a508661182fd05164bc164cc9ecfbed37f5113cdfbc`

The native artifact records 11 unique named selectors: the eight migrated event definitions (35 expanded cases) plus the three composition regressions, for 38 executed cases total. Opening16 is explicitly recorded as contained rather than additive. Terminal chunk `d328a6`, session `49469`, exited `0` with `38 passed, 2 warnings in 36.23s`. The two warnings are the known LangChain pending-deprecation warning and pytest's already-imported plugin rewrite warning; neither is a test failure or teardown error. The artifact's `source_hash` exactly equals the frozen tested source hash above.

The final corrected AST record exited `0` and reports five exact normalized original bodies/matrices, nine assertions, five raises, 21 other tests and 36 existing helpers/tests unchanged, and no new helpers/imports. The recorded Ruff/format sequence also exited `0` and ends with the same `d2a20f...` source hash. The saved initial AST attempt exited `1`, but the artifact identifies the verifier defect precisely: it normalized a helper AST in place before comparing unchanged neighbors. The corrected verifier used a deep copy and passed; no implementation source change was needed for that verifier-only failure.

This section audits saved evidence only. It does not treat the later working source as the tested image, and I did not rerun static or native checks.
