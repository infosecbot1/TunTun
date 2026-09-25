# Fresh final connected review — PTT lifetime plus bridge settlement

Review the whole connected increment, not the whole unrelated dirty workspace.
Use final-v2-diff.md and final-v2-hashes.json with this prefix when root dispatches
you. Base/HEAD f779ee813929fdcf142d4adc681d2704c83f3a09; no commits. Immutable405
baseline comparison accounts for pre-existing user changes; do not diff all417
dirty paths as this task. Exact spec/plan: docs/superpowers/{specs,plans}/
2026-09-21-ptt-operation-lifetime{-design,}.md.

Binding global constraints:
- No Git writes, installs, dependencies, network/listener/browser/SSH/VPN/Reachy/provider calls, installed DB/Keychain/credentials, recording or commissioning.
- Existing offline tools and private synthetic boundaries only; apply_patch for source/docs.
- Preserve all405 captured dirty paths except assigned overlaps; prefix ptt-operation-lifetime.
- Registry is passive: no work creation/cancellation, result consumption, transport/DB ownership, reset or privacy reopen.
- Capacities: existing1live turn/16operations/4waiters; new128live retained records per entry and8pending tickets per record, downward configurable exact integers only.
- No timeout, protocol, physical safety, consent or provider authority relaxation.
- Actual production shares the same exact attachments in both guards even with native authority None; explicit legacy untracked composition stays distinct.
- No entire caller/finalizer Task retention; close execution before session finish/cancel and preserve original requester self-join checks.
- Connected production acceptance required; search handoff/router/global privacy/fullPhase1/home qualification remain open.

Prior component gates/review history are in reviews.md and root-verification.md
under this prefix. Tasks1/2 original independent approval was conversational;
Tasks3/4/5 review-v2 reports are files. Final-review-v1 found two Important defects.
Final-fix-report plus final-fix-review-v2 resolve both and scalar precedence
rereview with real RED/GREEN and frozen five hashes. Other component source hashes
are unchanged unless final-v2 manifest explicitly records Task6 bridge/root test.
Review accepted unchanged work in its cross-component context without recreating
completed implementation or treating a prior verdict as proof of a changed path.

New Task6 inputs: bridge-close-brief/report, bridge-installed-report and
installed-failure-diagnostic, plus source-only ptt-bridge-close-design-input.md.
Task6's deliberate small design choices: one cached captured cleanup owner, strict
terminal joins by every waiter (transitive retained-parent coverage), failure
replay on repeated close, internal scalar mapped to content-free public bridge
error, original primary/cancellation preserved. No new attachment/admission API.
Bridge setup fallback is explicitly failed/unproved if interrupted, never healthy
by wrapper completion. Distinguish waiter cancellation from internal close failure.

Evaluate both Spec compliance and Quality for Task6 plus final integrated lifetime
contract. Specific cross-component risks: shared bridge owner cannot outlive every
retained parent on a healthy path; actual supervisor source-close callback observes
failed replay; actual safety authority cannot receive raw scalar Task failure;
factory/phase/guard original Future coverage and disposal remain correct; cleanup
failure never becomes healthy drain/release; finalizer remains outside ownership.
Check root installed regression genuinely drives EOF/reader/teardown order and
verifies real SQL/session/Edge release, with no fixture/deadline weakening.

Read-only source/test review. Write only uniquely named
.superpowers/sdd/ptt-operation-lifetime-final-review-v2.md. Run a bounded diagnostic
only for a concrete unanswered doubt; do not duplicate covering/full gates or loop
tests at high counts. Root owns fullgate/livehandle/ID and preservation audits.
Return precise Critical/Important/Minor findings with evidence/lines, independently
checked hashes, Spec and Quality verdicts. No source/test edits or home/whole-goal
completion claims. Original combined failure's exact initiating interleaving is
unproved; deterministic causal RED/GREEN fixes a demonstrated matching defect.
