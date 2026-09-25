# Closed operation observation — root verification

## Current — final test correction approved; global Task 1 authorized

2026-09-21. The preceding ETA turn was status-only/no progress. This goal
continuation revalidated the existing linked worktree, unchanged HEAD
f779ee813929fdcf142d4adc681d2704c83f3a09 and empty index, then made new progress.

Final correction review-v2 was fully read: Spec compliant / Quality approved,
I1 and M1 resolved with no actionable findings. Source d3c51a0cccee85416a479aab6256eb7bfbaf7f021aec91a85abb1ac3a221de9d
is unchanged; final unit hash e5a0bca8ff96245487fc6810a1f0fa0c940f4e15d53d33a6cbbea37b56a270d2.
Root repeated the unchanged cleanup probe: terminal chunk1a9f05 exit0,
owned=2/still_live_after_test=0. This is test-harness evidence, not production RED.

Root93258 terminal exit0 chunk184299:375 passed,0 failures/errors/skips,
1 inherited LangChainPendingDeprecationWarning,13.55s. Same16 modules as prior
gate, with forwarding diagnostic plugin enabled and NO --cancel-hold-sql flag.
Unique root-final-v4.xml SHA256
221220d712f0ec8f6a9664f32f6e58e37b8af291b6f22a27d433259cb80c2370.
XML parse f61828 retains all172baseline and374v3 case IDs; M1 adds one.
Root38350 terminal chunk0e1cf2:3-file Ruff/format, strict tracker mypy and
full git diff --check passed; inherited unused mypy sections note remains.

This does NOT resolve historical natural final-v3 failure. Its XML and all
checkboxes/acceptance holds are preserved. Read search-cancel-diagnostic-v4-analysis.md:
new natural join was485.296ms, not the1.221s whole case; two required closes
occupy471.794ms. Observed worker and coroutine/queue delays demonstrate timing
margin risk but cannot establish unrecorded original cause. No blind repeated
suite or deadline change follows. Independent engineering continues separately.

426-baseline comparison:425paths unchanged, only assigned tracker overlap;
six new paths yield432pre-global paths (including the two final next-design docs).
Fresh global-privacy-baseline.sha256 captures exactly432 expanded dirty paths;
hash867a4c173ba3f4eae42e477d085bfbc4828ccb70c6d122b221f339469e7d9c52.
Old426manifest unchanged. Fifteen next-task overlap before-copies under
global-privacy-before/ independently match their actual current source hashes.
The scratch-only E2E copy was corrected after an empty read; all15 now match.

Next spec/plan fully main-read and frozen (118a7ae0...e7263 /2051127c...86cac).
Root authorized global_privacy_boundary_implementation for Task1's three NEW
files only, with brief/report global-privacy-task-1-*. Tasks2–6 briefs prepared,
not authorized; Tasks2–4 wait for Task1 review. Global checkpoint is authoritative
for next-increment status. No Git/live/approval scope change. Full Phase1 active.


2026-09-21. Acceptance OPEN pending task reviews; not global/privacy/home completion.

## Investigation and final review (current)

Read search-cancel-diagnostic-report.md for exact natural/traced/controlled-delay
evidence. Root28404 traced16-module gate terminal374pass8.71s, all172baseline,
195Task1/3Task2 and374v3 identities independentlyretained. This is not resolution.
Controlled SQL worker delay72379 terminal1expectedfailure, same1s trackedTaskbranch;
newdrainwaithelpernotcalled. All diagnosticowners joined; no productionchanges.
425/426baselinehashes unchanged (trackerassignedoverlap); all5v3hashes matched.

Final independent review-v1 MAINREAD: productioncompliant; I1 unitfinally/join and
M1actualretainedTask coverage. Rootactualearlyassertionprobe0bedf4 terminalRED:
2Tasks stilllive ontestexception; diagnosticfinally cancels/joinsboth beforeassert.
Final-test-fix agent implementing exactlythese2items, oneunitfile only. Naturalv3
rootacceptance remainsheld; do not closeTask3 or declarehistoricalfailurefixed.

## Authoritative final-v3 failure (supersedes passing v1/v2 acceptance implications)

Root49406 terminal exit1, chunk809725:373passed,1failed,0errors/skips, one inherited
warning,40.54s. XML root-final-v3 retained unchanged. The failing unchanged case is
test_real_session_cancel_joins_search_at_each_handoff[receipt-langgraph], with
SafetyBlockedError:turn_safety_blocked:tracked_task_restart_required at coordinator
line766. Its tracked task remained pending after the default1.0s join; operation
drain was not reached on this path. Full XML failure main-read. Cause not yet proven;
no timeout extension or rerun-only resolution. v3 membership comparison aborted
at failure assertion and is not claimed successful. v3 source manifest is not
acceptance evidence. Root22307 statics terminal chunk191ca5:3Ruff/format,1strict and
fullDiff passed. Task2 review-v2 main-read Compliant/Approved/priorP2 resolved.
All root commands terminal; a new causal diagnostic follows status-only ETA turn.

LATEST v2: Task1P2 test-only fix main-read and independentreviewv2 Approved; source
unchanged d3c51a0, unit54a840742d85f1cfea84a8e47076bd922c08edc8f892e53f14c07e5532716d91.
Root37285 polled terminal exit0 chunk956909:374passed0fail/errors/skips1warning9.57s.
Task2v1review main-read oneP2: finally can skip session cleanup when explicit task
join times out, and a bounded shieldedmanager cancel can leave its owner detached.
Root verified source/managerownership, requested sameagenttest-onlyfix withallowners
joined and primaryfailurepreserved. No sourcechange requested. Acceptanceheld;
Task2covering/rereview + newrootv3/freshfinalreview follows. Allrootcommands terminal.

## Fresh root gate v1 (terminal)

Root session32142, polled terminal exit0 chunkacf776:374passed,0failures/errors/
skips,1inherited LangChainPendingDeprecationWarning,17.63seconds. Command:

```sh
.venv/bin/pytest -q tests/unit/privacy/test_closed_operation_observation.py tests/unit/privacy/test_operation_lifetime.py tests/unit/privacy/test_authority_store.py tests/unit/privacy/test_native_atomic.py tests/unit/privacy/test_post_response_worker_supervisor.py tests/integration/test_native_session_admission.py tests/integration/test_native_session_admission_queue.py tests/integration/test_turn_cancellation.py tests/integration/test_provider_operation_drain.py tests/integration/test_ptt_execution_lifetime.py tests/integration/search/test_search_operation_handoff.py tests/integration/search/test_search_operation_engine_handoff.py tests/integration/search/test_search_operation_budget_drain.py tests/integration/budget/test_closed_operation_sql_drain.py tests/integration/budget/test_provider_operation_budget_drain.py tests/integration/budget/test_turn_cancellation_drain.py --junitxml=.superpowers/sdd/closed-operation-observation-root-final-v1.xml
```

Independent XML parse chunkdac7ce: all172 exact baseline test IDs, all195Task1 and
all3Task2 IDs retained. Final-v1 XML SHA256:
0ae2d309bc4145cc8f22b4b50553e4a40eddb397771c16ac5d76b34cbd8274df.

Root2841 polled terminal exit0 chunk969c08: three-path Ruff check/format pass;
strict mypy on operation_lifetime passes with inherited unused-section note;
full git diff --check passes. No current-source warning-free claim.

426baseline audit:425 priorpaths byte-identical; only assigned operation_lifetime
changed. Four new dirty paths: unit test, SQL integration test, spec and plan.
Current430paths, HEAD f779ee813929fdcf142d4adc681d2704c83f3a09 unchanged/indexempty.
Root independently matched both task source hashes:

```text
d3c51a0cccee85416a479aab6256eb7bfbaf7f021aec91a85abb1ac3a221de9d  apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
59945ec376ed3fecd8a8220c12c40b01f9f6021cb1ebeb20c4dc2ad6f0730f61  tests/unit/privacy/test_closed_operation_observation.py
d62a97eee0859adc3a954ba660149305aa861087fcf5a54c4d5ebca40fdf4a7a  tests/integration/budget/test_closed_operation_sql_drain.py
7a81737520e7c71a416252d71a69f428b9d2b14ba7c761329c2cc8142c1c999c  docs/superpowers/specs/2026-09-21-closed-operation-observation-design.md
17b496dbbb2515d1348990a1867ddec03297f796cafdf0ab8ea2db9cb38d0d02  docs/superpowers/plans/2026-09-21-closed-operation-observation.md
```

## Review status

Task1 v1 main-read: source sound, one P2 causal test gap. Root independently read
the synchronous parent-complete/ticket-process/late-child-complete block and agreed
the intervening pending assertion was scheduling-vacuous. Same implementer owns
test-only fix, deterministic stage observations and finally cleanup; source should
remain unchanged. Fresh covering/hash/rereview and root-v2 gate required.
Task2 independent review is active. No acceptance boxes closed yet.

## Separate next-integration evidence

Database producer coverage audit147lines main-read: native-enabled production
has one exact tracker covering all found reservation/provider-call producers in
the shared UoW; terminal writers are serialized separately, not tracked producers.
Root actual-worker/native diagnostic75864 terminal proves reopen and reopen/reclose
during effect await still credits stale global success;0remainingTasks in both
probes. See privacy-global-worker-scope-diagnostic.md and boundary-next-design.md.
No full global worker/transport/all-open-budget implementation yet.

All root test/static/diagnostic processes terminal. No Git writes, dependency/live/
installed DB/robot/VPN/credential operations. Full Phase1 goal remains active.
