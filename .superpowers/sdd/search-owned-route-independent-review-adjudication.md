# Owned-route independent review adjudication

2026-09-23. Task accepted SOURCE/OFFLINE after the correction below; full Phase 1 is active.
Sources reviewed: twenty-path manifest96020694, full before-relative diff632c931d.
Base=HEAD f779ee813929fdcf142d4adc681d2704c83f3a09; no commits or Git writes.

## Lane A — owned_route_review_bridge

Spec compliant and task quality Approved for lane A. Separate exact token/owner/
admission/cursor attempt, no coexistence with ordinary attempt, pending finish
barrier before flags/lease release, original retention and both owned cleanup
call sites were source-reviewed. Relevant anchors: status_writes.py1705;
operation_handoff.py574,583,754,774,783,814; workflow.py907;
test_search_operation_handoff.py119; test_guest_bootstrap.py1420.
Candidate-gap and native delivery tests exercise real transactions and actual
owner settlement. Changed-file reread limited to cut-off handoff function bodies.
Cross-partition SQL/native/preservation and runtime/baseline remain root duties.

## Lane B — owned_route_review_sql

Spec issue found; task quality Needs fixes. No Critical finding. One Important:
search_status_repository.py2090, no-cursor/no-route branch checks current/index
absence but not canonical search.receipt.<admitted-turn> absence. It can report
checked_empty with an orphan receipt row. status_writes.py667 immediately returns
for no-cursor empty, so bridge does not compensate. Require any canonical receipt
row to be absent; test negative stray row through genuine rolled-back-start and
actual cleanup/native rollback/full release. No positive forged proof is needed.

Lane B positively reviewed repository facet-before-SQL capture, exact reobservation/
claim-before-write, checked SQL predicates/candidate after consistency, same-original
shell, whole-set guard, real SQL rollback and terminal preservation tests. Anchors:
repository2269,2300; route_authorization607,1140; entry_faults585;
capture_authority580; preservation322. Source-only; no runtime/edits by reviewers.

## Root evaluation and bounded correction

Root directly read repository2065-2205 and bridge662-725,1948-2065. Important receipt
absence gap is confirmed. The earlier suspected cursor-present session gap is NOT
a defect: bridge682 binds current session to admitted session (terminal=null),
before accepting empty; both store and seal enforce it. No session fix required.
Root also checked actual bootstrap shared bridge/repository construction2579-2588,
workflow handoff construction923-940 and lifecycle construction3232-3248; one graph
supplies the owned handoff factory/repository/bridge, no second constructor graph.

Correction choice: reject any existing canonical receipt key in no-cursor branch.
Do not parse/authenticate it (would unnecessarily depend on major held receipt
metadata design), and do not delete/quarantine it (would mutate data without proof).
This enforces the adopted complete empty proof with no schema/policy/API change.
User delegated small internal decisions, so no new approval needed. New tests must
prove behavioral RED then GREEN before re-review. Source-only fix packet preparation
dispatched while root650-case run7448 remains live; no source edits until terminal.

Both lanes report Minor inherited LangChainPendingDeprecationWarning and unused
LocalAuthentication mypy config note. Retain for later whole-branch triage; no
suppression or dependency change is authorized by this fix.

## Final correction review and root closure

Complete fix deltaa3a0a6af: repository2112 now rejects any row at the canonical
admitted-turn receipt key, using existing coverage_mismatch without parsing or
mutation. Test192 exercises both genuine no-cursor histories, exact native owner/
rollback/release/acknowledgement and unchanged SQL/cursor/causes. Unsupported JSON
object{} satisfies database CHECK while remaining negative corrupt evidence.
Writer2behavioralRED then2GREEN/sevenmodule78GREEN; complete fixreport6aa43980.

Independent laneB re-review spec COMPLIANT, quality APPROVED. Important resolved;
no Critical/Important remain. No new source findings; inherited warnings carried.
Root full fixdiff/report readfe4a12; final20hash match7b4c26; fresh78pass43.43s
eab829 and20-file Ruff/format plus5-production mypy pass. Source/runtime caveats
resolved by root evidence in search-owned-route-root-verification.md. Broader
pre-fix65015fails remain project obligations, not waived by this task acceptance.
