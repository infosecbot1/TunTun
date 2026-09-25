# One final-review fix wave: pending writer body admission

Read child-memory-approved-path-final-review.md in full, then the exact Task1/spec
requirements. This is the complete final review findings list: one Important writer
pending-body-order issue; retained Minor scan cost/helper typing remain separate.

Own apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py and
tests/integration/memory/test_child_memory_decisions.py plus
tests/integration/storage/test_owner_memory_mutations.py. You may add a narrowly
shared metadata loader to local_memory.py and reuse it in memory_approval_locators.py
if needed to avoid duplicating the existing admission selection; tell root before
expanding to those two paths. All source workers are done; preserve existing edits.
Do not change schema, contracts, generations, crypto purposes, lifetime/privacy
rules, prepared binding, grant consumption or body-projection policy.

Root read the actual writer and confirms _proposal_row loads content_json before
current child/guardian/receipt checks. The global no-body-before-authorization rule
includes these pending child claim reads. The current locator is the working
metadata-first pattern. Implement one minimal coherent correction: metadata and
captured authority admission, exact expected household/child/proposal/version/expiry,
current child/guardian/original receipt and consumed actor/evidence before body read;
load full row in the same UoW, compare admitted metadata then preserve full proposal
HMAC, canonical parameters, required current owner/target checks and atomic writes.
Never trust a supplied evidence DTO as authority or relax a worker facade.

TDD with real private SQL and existing actual coordinator/provider. Add SQL observation
to execution negatives (not just preparation): child generation, guardian relation/
generation and consent changes deny with zero pending memory_proposals content_json
SELECT. Include actual prepared/P256 ceremony cases, preserving real grant issuance
and rollback/no-write assertions; no seeded approval grant for that path. A real
consent replacement can cancel the action before the writer, so explicitly prove
at least one RED case reaches the affected writer rather than claiming every earlier
denial demonstrates its ordering. Keep all current positive six-kind/create/replace/
edit/reject/deadline/history flows and lower-helper proof restrictions.

Use systematic-debugging, test-driven-development and existing .venv tools. No Git
writes/install/network/listeners/provider/robot/installed DB/credentials. apply_patch
edits; formatters allowed. Write behavioral RED before production change. Run focused
cases while iterating, then one covering run of all tests/integration/memory plus
test_owner_memory_mutations.py and test_owner_profile_mutations.py. Include Ruff/
format for owned files, scoped strict production mypy and diff check. No full repo
suite or broad graph scanner; root owns final combined verification.

Append exact RED/GREEN/covering commands and outputs, changed files, self-review and
SHA-256 source/test freeze to child-memory-final-fix-report.md. Return concise
DONE/DONE_WITH_CONCERNS with any open issue. Signal freeze once code/tests stop
changing so root can prepare review and verification concurrently. Prior root
final-v1 evidence is1183 distinct passing selected cases, not coverage of this new
test or acceptance of the known gap. All prior changes must remain intact.

## Residual same-boundary clarification from rereview

The first correction closes child/guardian/receipt admission but still reads pending
policy content before the actual current-owner check. The production owner session
entry is not a substitute for the independently callable consumed guardian path.
The existing global no-body-before-authorization and owner-only policy-body rules
include pending policy claim content, including rejection. Reject does not grant a
non-owner permission to read policy content. Preserve means retain the current
owner rule, not its former position after content access.

Within the same owned files, admit the claim kind from metadata and require actual
current owner before SELECT content_json for policy claims on approve/edit/reject.
For procedural/relational approvals also retain the existing owner-only write rule;
moving that known metadata-checkable rejection earlier is appropriate. No new
non-owner route, policy representation, lifetime or grant rule. Retain post-body
strict kind/claim/parameter validation so altered metadata cannot lead to a write.

Add SQL-observed behavioral RED at the direct real consuming writer boundary for
non-owner guardian policy approval and rejection, plus existing owner-only write
cases; they must deny before pending body SELECT and roll back consumption/writes.
Keep actual current-owner approve/edit/reject policy positives and actual P256 flow.
Run the focused new cases, then the same all-memory+owner-memory+owner-profile395
selection (with any new cases), scoped static checks, and append exact outputs and
new freeze hashes to the same report. All other source workers are terminal.
