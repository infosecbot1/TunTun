# Profile lifecycle browser — final integrated review

Review the complete initial browser profile export/delete increment for plan
alignment, correctness, maintainability and cross-component integration. This is
the broad final review after all three component tasks and the backend historical
fixture correction have independent Spec/Quality approval. Judge the code and
requirements, not the reports' claims.

## Inputs

- Normative requirements: docs/superpowers/specs/2026-09-20-profile-lifecycle-browser-design.md
- Complete plan: docs/superpowers/plans/2026-09-20-profile-lifecycle-browser.md
- Baseline-aware full increment: .superpowers/sdd/profile-lifecycle-browser-final-v1-diff.md
- Frozen manifest: .superpowers/sdd/profile-lifecycle-browser-final-v1-hashes.json
- Root evidence: .superpowers/sdd/profile-lifecycle-browser-root-verification.md (latest blocks first)
- Component verdicts: profile-lifecycle-browser-task-1-review-v2.md,
  profile-lifecycle-browser-task-2-review-v2.md,
  profile-lifecycle-browser-task-3-review-v2.md,
  profile-lifecycle-browser-backend-fixture-review-v1.md, all under .superpowers/sdd.

Base/HEAD both f779ee813929fdcf142d4adc681d2704c83f3a09, no commits. This dirty
worktree contains previously accepted independent work; the supplied package
compares the complete increment against the captured pre-edit baseline, clean
HEAD where applicable, and empty files for new paths. Review this complete20-file
package (18source/test plus normative design/plan), not unrelated old dirty work.
Read outside it when needed to resolve a named integration risk, reporting what
you checked. Frozen code and reports are available in the authoritative worktree.

## Binding constraints (verbatim plan requirements)

- No Git writes, installs/downloads, listeners/browser sessions, SSH/VPN, robot, provider, recordings, real DB/Keychain/credentials or release operations. Offline synthetic DOM/transport/SQL tests are allowed.
- Preserve all dirty work and accepted owner-memory/child/async sources. Capture a new baseline before code; never overwrite an existing baseline.
- No same-session Resume/cross-login recovery, new recipient authority, server capability/SSE enablement, wire/schema change, or weaker auth/nonce/deadline/retention behavior.
- Profile artifact is exactly 1..2,097,152 bytes, `profile-export.ttbk`, `application/octet-stream`. A browser handoff is not proof of saving to disk.
- Exact labels are never trimmed, case-folded or normalized. Require the operation's own passkey challenge/grant-release boundary before treating a result as usable.
- Cancellation after a grant is released does not prove rollback. Downloads are consumed once and never retried automatically.
- No commits/merge/cleanup. Freeze and report owned files; root creates baseline-aware diff/hash packages for independent reviews.

## Integration focus

Assess the entire actual App → facade → low-level client → synthetic transport
flow, not only validators/mocked mutate success. Follow ownership/currentness
across prepared challenge, factor, retry, result, download, Blob and click;
queue-tail and accepted-nonce cancellation semantics; session replacement/login/
logout interactions; current capabilities/freshness/privacy; shared mutation gate;
source independence and stale-reader/cache invalidation; paging and keyboard/focus;
exact EN/HI feedback and scope/privacy preservation. Check inherited interfaces
where the changes actually consume them. This is offline initial-flow acceptance;
real rendered/browser, installed capability, physical passkey/robot and complete
Phase1 acceptance remain explicitly outside the evidence obtained here.

The latest correction deliberately reopened the Task1 facade pair for Task3's
bounded login-installation ownership repair. Task3-v2 reviewed that delta and
the one-line AdminRoot pending reset, including both old-logout/new-login orders.
The server compatibility delta is only eight historical child-row fixture calls;
all production backend sources remain unchanged in this increment.

## Evidence and retained findings

Root full admin Vitest:326/326 tests in12files, no failures/skips/warnings. Whole
TypeScript and fullESLint exit0. Vite production build exit0 to private temporary
directory /private/tmp/tuntun-profile-lifecycle-build.viS2WW; no deployment.
Backend compatibility120pass3warnings, scopedfixtureformat/lintclean; selected
runs overlap and are not summed. Exact commands are in root evidence and reports.

Carry these observations into your triage; do not silently discard them:

1. Task1 retained Minor at tests/unit/admin/client.test.ts:226: fixed50microtask
   readiness drains are less stable than explicit deferred milestones.
2. Backend inherited LangGraph allowed_objects pending deprecation plus two
   Python3.12 multiprocessing-fork warnings in intentional crash-boundary tests.
3. Vite prints its outside-project outDir/not-emptied notice. The directory was
   created empty/private; no destructive emptyOutDir override was used.

Do not repeat entire suites merely to confirm supplied results. If source review
raises a concrete unanswered doubt, one focused offline diagnostic is permitted;
report the doubt, command and actual result. Recommend broader validation to root.

## Output and authority

Use the requesting-code-review final reviewer template: Strengths, Issues grouped
Critical/Important/Minor with exact file:line, Recommendations, and clear overall
assessment against the offline increment's requirements. Include any unverified
cross-task obligations and whether each inherited Minor remains relevant. Give no
merge/deployment/home-readiness authorization. Source/Git are read-only; sole
allowed write is .superpowers/sdd/profile-lifecycle-browser-final-review-v1.md via
apply_patch. Return a short verdict plus report path. Do not create a new task or
subagent, and do not broaden into unrelated prior increments.
