# Real owned route writer — independent implementation review

2026-09-23. Review bounded route source implementation, spec compliance and code
quality against exact task requirements. This is neither merge review nor full
workflow/Phase1 acceptance. Source is frozen while author runs serial covering
and persistence gates; you have NO runtime or edit authority except your report.

Read first search-status-route-writer-implementation-brief.md (86fc641b), explicit
release search-status-route-writer-runtime-handoff.md (a93139ac), and source-only
scope/gate clarification search-status-route-workflow-gate-order.md (cef7b81e).
Read full author search-status-route-writer-implementation-report.md, initially
10f4c03e4b6cab770ec533a852f871d0601649040bbdaf7f538a0a78c449b77c; author may append
gate evidence while source remains frozen. Read caller inventory
search-status-route-writer-caller-inventory.txt (46f82214).

## Exact dirty-before delta

Base and current HEAD both f779ee813929fdcf142d4adc681d2704c83f3a09, dirty worktree.
A Git HEAD diff is NOT this task delta. Read full-context before→final package:
search-status-route-writer-implementation-full-context.patch
a74f396d1bde63f7a89b1486c688b5a93065d1c33255080b6fde81477104b4a7.
15-file manifest search-status-route-writer-implementation-manifest.json
ec0e4dc5bf41aca513c05ef55f755c49af2963e92d5fa40f1d986cd57f451b28.
Root has independently checked every before-image and final source hash.
The patch includes seven production and eight captured/transferred test files.
Read it fully, chunking if necessary. Read outside unchanged code only to resolve
a specific named correctness risk; identify each risk/source in your report.

## Binding global requirements

"Same deciding body and same authentic token, not a new public decide invocation."
"No automatic/public retry, second owner, generic transaction broker, durable
replay archive, schema or policy expansion."
"claim the actual permit before ANY source/index mutation"
"source insert requires rowcount1 and rejects ANY existing source, even byte-identical."
"Only known committed AND complete exit can deliver success/cursor."
"Recovery must not be nested under the successful-entry flag. Acknowledge only
an actually bound original; partial entry/bind failure grants no rollback/retry
authority."
"Only actual _status_route_attempt proving this exact permit's completed rollback
and active deciding owner may select existing genuine proven-unsent budget release
as ABANDONMENT."
"Malformed/substituted budget results fail closed; do not release an arbitrary ID
from an invalid result."

The complete brief controls all exact source/index/current relation, sealed bytes,
time/admission, same-original shell/recovery, read-only replay, policy forwarding,
denial and post-reservation issue time, and test/fixture/caller requirements.
Status_route now must parse canonical full input and match IDs/admission BEFORE
mint outside bridge locks, independently of adapter/callback checks. Root upheld
that existing issuance requirement after author raised its interpretation.

Original core fixture corrections (root741448/b13dc2): after real rollback new
issuance is intentionally fenced; test now asserts rejected supersession then
actual close, with committed supersession retained. Post-plan assertions occur
while genuinely suspended, then exact plan resumes solely for lifetime teardown.
Budget/finance/source ownership assertions are not waived. Pure policy decision
subclass is explicitly isolated decision coverage, never outcome authority.
Policy20 source prep/handoff af597a0c was expanded with actual release-task
cancellation RED23012; first-error preservation now covers secondary BaseException
while direct route cancellation still propagates. Judge actual code/tests.

## Actual gate evidence and open integration

Author focused10769/259b02 exit1:92passed2failed; core66/policy21 and five migrated
route cases pass, two unsent lifecycle variants fail because source deletion
leaves an index. Source-aware mypy is FAILED with five missing real composition
arguments. These are actual failures, neither skipped nor waived. Report their
implications candidly. Gate-order cef7b81e allows source review before actual A
wiring and future lifecycle integration, while full acceptance stays open.
Covering33679 remains author-owned live; full62 persistence including both257
and final diagnostics follow serially. Historical counts do not prove those gates.
You must not rerun any test/static/SQL/import/collection, including held future
start-replay and graph drafts. Author/runtime handback is NOT implied by freeze.

Use task-reviewer spec compliance and task quality verdicts, strengths, actionable
Critical/Important/Minor findings with exact lines, named cross-file checks and
verification limits. Do not accept self-review rationales as evidence. Do not
pre-rate findings based on planned scope; distinguish source defects, current
integration gaps and unexecuted prerequisites using evidence. No user approval or
source release follows from your report.

Write ONLY .superpowers/sdd/search-status-route-writer-implementation-review.md
using apply_patch. Return concise verdict/counts/exact hash. No children; no
production/test/shared artifacts edits. No Git writes/newworktree/install/download/
sync/network/browser/listener/SSH/VPN/Reachy/installed DB/Keychain/credentials/
process discovery/kill/cleanup. Root and you source-only; author sole Python/SQL.

