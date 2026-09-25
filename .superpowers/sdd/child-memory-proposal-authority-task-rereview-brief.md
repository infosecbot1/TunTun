# Task 1 rereview — pending child proposal authority

Review spec compliance and quality of this bounded increment, including the full
fix wave. This is not whole-project or physical-release approval. Source is frozen.

Read the original task requirements in child-memory-proposal-authority-task-1-brief.md,
the updated child-memory-proposal-authority-task-fix-brief.md, the bounded spec
docs/superpowers/specs/2026-09-20-child-memory-proposal-authority-design.md, and the
appended child-memory-proposal-authority-task-1-report.md. Compare the earlier
task-1-review.md findings against the frozen task-1-v3-diff.md; all artifact names
with a child-memory-proposal-authority prefix are under .superpowers/sdd.

Base and HEAD are f779ee813929fdcf142d4adc681d2704c83f3a09; no commits were made.
The supplied 23-file diff compares prior dirty files to the captured pre-task
baseline, clean files to HEAD, and added files to empty. It is the change package.
Read it in bounded chunks so none is truncated. Do not regenerate a HEAD diff or
read changed files wholesale; use a narrow source read only for a named risk or
cut-off function. Evaluate the code, not the implementer's self-assessment.

## Binding global constraints (from the plan)

- No new consent, audience, retention, passkey, or disclosure policy.
- No Git writes, dependencies, installs, live listeners, installed databases/credentials, provider, SSH, robot, recording, or VPN actions.
- Use existing isolated worktree and preserve its 206-path dirty baseline.
- Use apply_patch for authored local edits; no replacement of unrelated dirty work.
- Reuse PrivateCommitmentService(keys.action_parameters), purpose memory.child.proposal.authority.v1; introduce no key slot or dependency.
- Revision 0019_child_memory_proposal_auth follows 0018_owner_backup_page_index.
- Add only memory_proposal_child_authorities; no unused record-authority table.
- Full draft, context and current child/guardian/receipt snapshot are authenticated.
- Keep the real AssistantProposalStager -> stage_in_uow call and one caller-owned UoW.
- No snapshot backfill or idempotent rebinding to a newer guardian/receipt.
- Child working, subject_private, household_adults, and child-origin delete staging are denied.
- Staging household_all is not child-safe approval.
- Preserve existing adult behavior and accepted episodic/replace expiry behavior.
- Pending capture is not completed child approval, recall, export, reapproval, or browser support.

The amended fix brief documents the worker-boundary adjudication and an additional
current-adult retry bypass. Judge its implementation and adequacy: raw internal
BaseModel was not a production worker result; the real staging result is the
registered MemoryProposal. Actual envelope parsing/HMAC remains inside the worker,
with immutable serialization and strict reconstruction in the boundary test. No
adapter allowlisting or new production reader was added. The credential-boundary
AuthContext fixture is limited to real ConsentService.grant setup and does not
prove WebAuthn/grant consumption or memory approval.

## Evidence and limits

The fix report contains exact RED and covering GREEN commands/results, including
176 passing cases. Root verification is in child-memory-proposal-authority-root-verification.md;
the final combined matrix will be appended when its running process completes.
Known output noise is an inherited LangChain pending-deprecation warning and an
unused mypy override note. Packaging has its own packaging-review.md and unit
coverage has unit-report.md. Do not add overlapping run counts.

Do not rerun covered suites. A focused diagnostic is allowed only for a named
unanswered doubt, within private synthetic in-process boundaries. Do not modify
source/tests or Git. The only permitted authored file is the new report:
.superpowers/sdd/child-memory-proposal-authority-task-1-rereview.md.

Return Spec Compliance, Strengths, Critical/Important/Minor findings with precise
file:line evidence, unverifiable cross-task requirements, and Task quality
Approved/Needs fixes. Every open prior finding must have a disposition. Final
response should give the two verdicts and report path, without duplicating the
entire report. The controller will arrange the final integrated gate separately.
