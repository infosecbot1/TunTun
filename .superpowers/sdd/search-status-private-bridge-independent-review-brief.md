# Private bridge / actual handoff — independent source review

Review one scoped implementation for spec compliance and code quality. This is
not full Phase1, production activation, or a whole-branch merge review.

Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

## Required inputs

1. Task requirements: `.superpowers/sdd/search-status-private-bridge-implementation-brief.md`
   SHA882e6424b771dbc58c20c791945a34d632382f78557c4910c9a51c45172f7349.
2. Full accepted contract: `.superpowers/sdd/search-status-private-bridge-execution-contract.md`
   SHAae4caf2b74c78d1baea2657fee4daedba2202651b0f0905ace6ebac91677952f.
3. Claims/test evidence: `.superpowers/sdd/search-status-private-bridge-implementation-report.md`.
   Initial freeze report87199b1d6675cef1ba9c1db19823e1637b64c40b72b19dc79b638dd75cfeadcb;
   author may append final runtime outcomes without changing frozen code.
4. Scoped dirty-before/final patch: `.superpowers/sdd/search-status-private-bridge-implementation-final-scoped.patch`
   SHA0788a93b5590500e566494b50205d0ab6964203026877767d1e1cb3fe51b58b6.
5. Frozen five-file manifest: `.superpowers/sdd/search-status-private-bridge-implementation-frozen.sha256`
   SHA4a3f2c219266d582be24bbd23e9ad75e8992e6b23b007b51fe48e761cd5cba65.

Root checked all five hashes against frozen files (a0ae5a) and actual final patch
SHA (582f7f). HEAD unchanged f779ee813929fdcf142d4adc681d2704c83f3a09;
base is the explicitly preserved dirty-before handoff e6907c69, not HEAD~1.
Existing handoff integration test ea06d4f9 remains unchanged. New status_writes,
unit and bridge transaction test files plus the actual handoff delta constitute
this package. Read patch once in manageable complete chunks; if a required
function is cut off, read that exact source function and note why. Do not crawl
unrelated code or rerun broad Git commands. Source-only hash/diff checks allowed.

## Controlling constraints (from implementation brief)

- No optional status=None/enabled bypass, no-op production repository, boolean completion proof, caller-supplied outcome acknowledgment, public permit issuer, lease/task/scheduler/history registry, or whole-conversation task join.
- Bind the actual entered outer UoW before dispatch. Retain its source by identity and captured transaction ID; require active/exact original outcome. Worker must locally verify its active matching ID before first source mutation. A second claim rejects; require_claim is the sole same-attempt continuation.
- Capture candidate before callback return. Ack directly reopens the retained original accessor; commit AND exit_complete installs cursor once, rollback leaves cursor unchanged, unknown/incomplete/missing committed candidate blocks. No copiedDTO/callbacksuccess/exceptions/closed asproof; absence is not rollback.
- Lock short; no SQL/await/accessor callback under lock. No worker loop/lease/current_task calls. Only original actual owner may close/recover its entered UoW.
- Actual record/current task and active lease on begin/resume. Suspend clears body task; close immediately revokes unclaimed, claimed keeps admission; cleanup actual owner/fallback; finish only actual terminal proof plus all scopes plus no unresolved attempt.
- Six closed causes cancel/privacy_shield/restart/session_end/stop/error retained; two resource buckets; generation changes only for new cause/scope. Before-claim cause drift revokes terminal work; after-claim commit preserves terminal result then requires new-generation close acknowledgement and all scopes before finish.
- Actual successful finish seals one completion permit. Weak exact finishing-task witness, not body authority; completion bind/ack/retry require that live exact task. Wrong/dead task cannot take over. Replacement fenced until acknowledgment/removal; retirement clears references.
- Lifecycle/restart minting remains closed until genuine owner plumbing. No authorization-free pre_cancel, target IDs as authority, or GateB audit fabrication.

## Review method and concrete cross-boundary risks

Treat implementation report as claims, not proof. Compare full code/test delta
with accepted contract sections2–5 and test matrix7. Give independent severity;
the controller has not predetermined findings. Specifically trace:

- Actual handoff methods through bridge claim/candidate/ack and original outcome
  semantics; cancellation, rollback-only retry, unclaimed-bound cleanup, unknown
  result, incomplete exit, stale publication and replacement fencing.
- Task identity at suspend/resume, closing-body acknowledgment, actual cleanup
  owner/fallback, successful/failed finish, weak completion witness and turnover.
- Lock discipline, candidate/source primitive validation, bounded retained refs,
  exactly-once generation/cursor advancement and pre-/post-claim close races.
- Unmodified actual `_clean` transaction-before-resource sequencing versus
  `_ScriptedCleanup` mechanics fixtures; match tests to the claims they can prove.

Only inspect unchanged dependencies to resolve a named concrete risk (e.g.
actual lease/task binding or original-UoW cancellation semantics). Name the risk
and checked path/range in report. Private probe/synthetic approved_audit candidates
are mechanics tests, not financial/source/GateB proof. The next actual repository
and mandatory source/workflow/lifecycle/recovery composition remain unimplemented;
report cross-task gaps explicitly as cannot-verify/integration obligations.
Existing facade lacks mandatory dependency; its full gate is being run without
excludes/skips/faked wiring and results will be appended. Judge scoped mechanics
against its actual requirements; never infer production readiness from them.

## Runtime and write authority

This reviewer is SOURCE-ONLY. The implementer exclusively owns Python/SQL runtime
and is running final serial gates. No tests/imports/collection/compile/Ruff/mypy,
process discovery/kill, dependencies, Git mutations, external/installed access or
children. No source/test edits or new worktree. If a concrete doubt needs a test,
name the exact proposed case for root rather than executing it.

The sole allowed write is the review report, via apply_patch:
`.superpowers/sdd/search-status-private-bridge-independent-review.md`.
Do not edit this brief or any author/root artifact.

## Output

Write spec-compliance verdict, concrete strengths, Critical/Important/Minor
findings (file:line, problem, impact, required correction), cannot-verify items,
and scoped quality verdict. Include which full patch ranges and focused unchanged
dependencies were read, exact freeze verification, limitations and warnings.
Return concise verdict/counts/report path. No merge/commit/whole-goal completion
claim. If code changes during review, stop at exact hash drift and notify root.
