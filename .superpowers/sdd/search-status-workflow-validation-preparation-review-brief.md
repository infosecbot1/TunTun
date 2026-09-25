# Workflow/validation dependency map — independent SOURCE-ONLY review

Read the complete preparation brief
search-status-workflow-validation-preparation-brief.md, report
search-status-workflow-validation-preparation-report.md (SHA256
5a0c1be8e7e0aa514a90e190a3116f3f23f6c98c2c0866b4d905bab247e2d780), and whole-new-file
delta search-status-workflow-validation-preparation-v1-review.patch.
Review the proposed concrete dependency map for consistency with its controlling
source-writer interface/adjudication, repository blueprint §§4/6/10, private
bridge contract and receipt contract/signing amendment. It is preparation for
actual workflow integration, not a claim that production integration is built.

Global requirements copied from the preparation brief:
"No callback broker, public cursor/authority DTO, optional/null status, per-test
bridge, replacement owner, SQL-derived latest revision, second replay archive,
automatic retry or caller-supplied settlement. Preserve real cancellation, native
partial-entry recovery, unknown/incomplete fencing and escaped-failure close."
"Map gaps to existing acceptance requirements rather than broad redesign."
"Use already-adopted signatures verbatim where specified. For missing internal
shell names/dependency keywords propose only the minimum explicit typed private
seams consistent with existing design, identify them as proposals for root review."

Root independently read all653 lines and actual authority state_snapshot,
policy/budget/handoff, factory/workflow/two_pass and adopted interface sources.
The three minor internal proposals at report §8 remain for adjudication. Verify
especially: actual process graph lifetime/reuse and epoch source; original-start
read proof after later phases; consumed route/first-pass ordering; settled-success
read/receipt absence, retained original fence and both limitation branches.
Check named concrete risks against actual sources as needed. Route-owned sources
are concurrently changing; distinguish proposed missing dependencies from facts
claimed present. Do not mutate or import any production/test code or run runtime.

Use task-reviewer spec-compliance + task-quality verdicts, evidence/line references,
Critical/Important/Minor findings and any bounded verification limits. Do not
self-grade by report claims. Write ONLY
search-status-workflow-validation-preparation-review.md using apply_patch,
then return concise verdict and SHA256. No children. All commands source-only;
route writer is sole Python/SQL owner, root/you are source-only. No Git writes,
new worktree, installs/downloads, external/network/listener/browser/SSH/VPN/Reachy,
installed DB/Keychain/real credentials, process discovery/kill/cleanup. No acceptance,
implementation release or user approval is implied by this review.

