# Receipt completion native/witness staged test source review

2026-09-24. Independent review of the actual staged test modules, not the repository patch authored by this reviewer. Only this Markdown artifact is written. No imports, Python execution, tests, collection, lint/format, Git, native operations or installed-state access were performed.

## Disposition

Two bounded P2 test-oracle corrections are required below. Neither is a finding of a production defect. The actual staged modules implement the reviewed plan logic, including the prior native-plan oracle corrections, but plan correspondence alone does not make the tests correct. **Native test source acceptance remains held until these corrections are independently reread and ROOT supplies the required qualification.** No broad receipt/reuse/product acceptance is given.

## Source identities and plan correspondence

```text
085296ff36fbebdd498741aff73d72ceed842fc3bae71998aa5adb42ba0c04d7  .superpowers/sdd/search-receipt-completion-native-fault-plan.md
2c172d30e21fe032e4bc380d0c4b04a507288826abc55b34850c490ce7c9d463  .superpowers/sdd/search-receipt-completion-native-fault-plan-review.md
ca5c518f84b99d758121c2af7cf1a58f5ea5e0c94436e514cb0575294f512885  .superpowers/sdd/search-receipt-completion-witness-plan.md
233f1466180ce40f5318fca1d0c4e6f9d80d990ca4c878440a691d744f0359e7  tests/integration/search/test_search_status_completion_native.py
f910b5ddfe4a308ed31f19fd4cf67e9d1fcbb51d49406fb984a62a1cbc99076e  tests/integration/search/test_search_status_receipt_witness.py
```

Both actual modules were read completely and compared with their plan code blocks. The native plan supplies four concatenated blocks; the witness plan supplies its complete module block. Statement/control-flow structure, identifiers, literals, operators, decorators and fixture arguments correspond; observed changes are formatting, optional grouping and trailing commas. As an additional read-only text check, token sequences excluding whitespace/comments/parentheses/commas matched exactly: 5,190 native tokens and 2,199 witness tokens. That check is supplementary to source inspection, not a claimed Python AST execution or parser result.

Finite cases are exactly 15 witness cases (2 origin, 2 receipt rollback, 2 pending child, 6 integrity, 1 foreign task, 2 completion retry) and 58 native cases (22 faults × 2 paths plus 3 concurrent-cause fault children, 8 cause orderings, 1 explicit retry, 1 wrong owner, 1 dead owner). Both child launchers use fixed `_MODULE` names, a bounded wait, required zero normal exit and exactly one expected JSON record. Timeout/kill is a failure.

## P2-1: assert no premature predecessor promotion on held native outcomes

In the original staged native file, `_fault_child` around lines 665–702 proves live cursor/witness equality and nonretirement for `ack_before`, `unknown`, `rollback_unknown`, `incomplete` and `secondary_ack`, but never checks `slot.completed_predecessor is None`. `_assert_real_b_denied` rejects B at the existing nonretired-A guard, so it cannot distinguish correct behavior from a prematurely promoted completed predecessor while A remains nonretired. The hard contract requires no predecessor promotion before actual committed/full-exit acknowledgment, independently of whether the separate begin guard blocks B.

Required bounded correction: assert `completed_predecessor is None` on every nonretired native fault path before teardown, and preserve the assertion through held finalization. Keep all existing original/candidate/task/cursor/SQL/custody assertions. No production behavior change or new authority is needed. ROOT acknowledged this correction and will apply it. The witness UNKNOWN/missing-hook child already checks absence of the completed predecessor at line 270.

## P2-2: cause success equality must account for exact genuine outbox insertions

The cause test's final `_sources(await _snapshot(database)) == _sources(before)` (original staged line 859) excludes only current/index. It therefore incorrectly requires the complete runtime-settings table to remain unchanged across actual owned route cleanup. ROOT reports all eight cause cases reached and failed this final equality with runtime-settings differences; this reviewer did not run or reproduce those tests. Independent production-source tracing explains a legitimate expected delta:

- `SearchRouteTurnLifecycle.close_owned_turn`, `route_authorization.py:662–680`, calls actual `schedule_after_commit` for every sealed preserved/sent route scope, before its real commit.
- `_SearchStatusBridge._route_effect`, current `status_writes.py:2626–2630`, returns `("sent", actual_subject, ())` for the preserved receipt-bearing route. Empty revoked-route IDs do not suppress the effect.
- `SearchRouteRevocationEffects.schedule_after_commit`, `route_authorization.py:460–483`, calls the real outbox enqueue and schedules the existing commit signal.
- `SearchRouteRevocationOutbox.enqueue_in_uow`, `route_authorization.py:203–238`, inserts `runtime_settings(key,value_json,version,updated_at)` with key `search.route.revocation.<event_id>`, canonical `SearchRouteRevocationEventV1`, version 1 and `utc_storage(event.occurred_at)`. The event has schema `tuntun.search-route-revocation.v1`, actual event UUID, actual route subject UUID, purpose `web_search`, empty revoked IDs and the selected clock time.
- Citation close, `workflow.py:636–644`, changes in-memory registry state only.

The narrow expected source delta for the selected fixture is therefore exactly one genuine outbox insertion for each actual route scope: one for each of the six non-wide cases, two for `route_wide` and `citation_wide`. The dynamic event IDs must be observed from real forwarding calls or otherwise verified from their genuine produced events; the test must not manufacture successful event results.

Required bounded correction: retain every preexisting runtime-settings row exactly, reject deletions and updates, and require the exact newly inserted rows to equal the passively observed real outbox event rows, including key, canonical bytes, version and timestamp. Compare all other source tables exactly and preserve current/index exact revision and completion assertions. Do not globally exclude runtime settings, accept an arbitrary revocation-prefix set, weaken equality to counts only, or add a new tombstone/marker policy. If ROOT's actual row diagnostic reveals an additional delta, explain it from its producer before permitting it.

The `_fault_child` snapshot equality is separate: its selected close faults arise in the initial close-status persistence before later route resource work. Do not broadly loosen those fault assertions as part of this cause-only correction.

## Native and witness boundary findings retained

Actual producer setup is genuine. `_genuine` calls the real receipt store with the permit from the captured `_case` graph; it installs the actual `SearchRouteTurnLifecycle`, not a successful cleanup double. The witness module similarly obtains real route/accounting sources, prepares the genuine permit, and uses real receipt production. Neither module assigns transaction outcomes, candidate objects, witness authority, status cursors or a fake successful finish.

The corrected native boundary table and oracle are present in actual code. `_assert_native_boundary` checks exactly one selected factory, each wrapper invocation, separate forwarding counts, bind attempts, actual driver commit count, the selected original's transaction ID/task, successful or incomplete native release, and the immutable native outcome captured at acknowledgment time. Connect explicitly requires `not_started` and full release. Secondary-site lists compare exact exception identity; primary identity and opaque notes are retained. CAS cases forward real modified SQL, retain the actual result and rowcount, demand current0/no index or current1/index0, and require the exact `write_predicate_mismatch` error.

The native child checks that oracle before `_rows`, snapshot reads, new-session B admission, fixture teardown or patch restoration. Fully released partitions separately assert actual current/index rows: durable revision 7 for committed delivery, ack-before and commit-UNKNOWN, with cleanup true only for completion; baseline revision 6 and complete snapshot equality for affirmative rollback and rollback-UNKNOWN. Incomplete skips all new database reads while its original owns the factory. The original/candidate identity remains held and the close fault remains armed through finalization.

The native fixture does have a teardown `aclose` loop (`test_search_status_answer_shells.py:149–175`). Its existence is not used as the shell's recovery oracle: all terminal assertions happen first, and incomplete injection still blocks recovery. Captured subject teardown rejects unresolved native or bound status ownership before body/session release. The database finalizer checks retained cleanup errors before any shutdown/disposal/deletion. `_ROOTS` and `_database_roots` keep graph/factory/engine/pool/process lease references and checks through normal child exit. Dead-owner setup has no bound original; its normal capture finalization is not evidence of recovering a native completion original.

UNKNOWN is induced by forwarding real driver commit/rollback and losing its delivery, consistent with `UnitOfWork` marking the terminal attempt unknown before driver forwarding. Missing-hook removes the genuine staging hook and requires the real acknowledgment to reject; it creates no substitute evidence. The witness child checks no witness promotion, unchanged cursor, denied retry/resume/finish, exact retained original, the original capture-finalizer error reused by the database finalizer, and held roots. Its pending-original state is asserted before finalization and again afterward.

The eight cause injections use actual `_request` and captured original methods. The worker barrier marshals onto the existing event loop without creating an owning task. Prebind/bound-preclaim cases assert affirmative rollback then a new-generation committed close; postclaim and resource-boundary cases preserve their own generation/revision accounting; duplicate cause and resource call counts remain exact. Wrong/dead finishing tasks reject before a new original; explicit retry uses the original living finishing task only after real affirmative rollback acknowledgment.

## Handoff

Witness source has no new identified P1/P2 defect in this review. Native source requires the two bounded oracle corrections above. Production runtime qualification remains ROOT-owned; reported GREEN results are not substituted for this source review and no runtime result is claimed by this reviewer. Historical UNKNOWN73, restart/adoption policy, installed state and wider audit policy remain outside this review.

## Correction rereview: both P2 findings closed on actual source

Independently reread ROOT's actual source correction at SHA-256
`7b062d68741fdabc4235aee6e9bf2ce9605c10f8407c75fc6f78c6c8bea1389b`
for `tests/integration/search/test_search_status_completion_native.py`.
The witness source remains `f910b5ddfe4a308ed31f19fd4cf67e9d1fcbb51d49406fb984a62a1cbc99076e`.
No reviewer runtime or production mutation occurred.

**P2-1 is closed.** The new nonretired branch checks `completed_predecessor is None` before any SQL inspection, B admission or teardown. `_assert_real_b_denied` checks the same before and after actual B refusal. Held finalizers are followed by mandatory nonretirement and no completed predecessor. All prior pending-original/candidate and incomplete native-release checks remain; the fix does not weaken the separate B ownership guard or permit an early promotion.

**P2-2 is closed.** The cause-only test wraps the actual `SearchRouteRevocationOutbox.enqueue_in_uow`, forwards it once, records only its real returned event/original/kwargs/task for the actual selected outbox and returns that unchanged event. It does not supply event IDs, outcomes, cleanup or transaction results. After real close/completion, it requires exactly one event for each non-wide case and two distinct event UUIDs for the two wide cases. Exact schema, original route subject, web_search purpose, empty revoked IDs, fixed occurrence time and exact actual enqueue kwargs are checked. Each observed original must occur once in both passive capture inventories, belong to the actual cleanup task, and have real committed/full-exit/terminal-release state.

The replacement equality computes additions and removals for all existing non-status source tables and requires exactly one changed table: `runtime_settings`, with its additions equal to the sorted complete tuples derived from those real events and no removals. The tuple includes the exact revocation key, canonical serialized event, version 1 and original clock timestamp. A changed existing row produces a removal and fails; an extra runtime row or a change to another original source table fails. Current/index remain independently asserted by `_terminal`. The fault-child SQL equality and all finite selector/counter/task/custody assertions remain strict. This is precise qualification of an existing lifecycle effect, not a prefix exclusion or new audit/tombstone policy.

The actual source corrections supersede the two initial holds above. **No remaining P1/P2 test-source issue was identified in these two modules at these hashes; this bounded source review is closed.** ROOT reports the corrected eight cause and three ownership/retry cases passing while other native child groups are still running. That reported partial result is not a reviewer-executed check or whole-58 acceptance. Full runtime/integration acceptance still requires ROOT's exact remaining native and coordinated receipt/reuse evidence.
