# Revocation preflight refinement — source-only bounded task

Read first: concrete internal interface proposal, not implementation or policy
approval. Only the workflow-start writer runs Python/SQL. Work in the existing
live-cloud-production-composition worktree; preserve all user work.

Read search-status-route-lifecycle-preparation-report.md completely, focusing
on section 4. Inspect actual services/auth/local.py, identity/consent.py,
identity/subject_revocation.py, privacy/route_receipts.py and the real production
outer callers. Identify the smallest source-backed nonconsuming preflight seam
that authorizes route fencing/draining before opening the mutation original,
while retaining grant consumption, consent replacement, finance/source/index/
current/outbox/audit in the same existing mutation original.

Compare bounded alternatives and propose exact private result/types and method
signatures. Specify all actual grant/subject/recovery/command/consent-version
checks, primitive versus capability retention, same-owner identity and post-read
exit checks; show exact revalidation and first-write/claim order. Preserve the
existing consent/access policy. Existing consumed AuthContext checks cannot be
substituted for fresh unconsumed grant validation. Never consume/commit auth in
a preliminary transaction. Direct IDs/copied DTOs must not grant cancellation.

Inventory authentic standalone/preconsumed/entered-UoW callers and how each
obtains real outer preparation or fails before mutation. Privacy and subject
revocation may have different actual owners: state the concrete differences,
do not impose an invented shared grant. Profile deletion and restart remain
distinct required work. Identify genuine policy decisions needing root/user
approval rather than silently expanding authority.

Write only .superpowers/sdd/search-status-revocation-preflight-refinement-report.md
using apply_patch. No implementation, tests, imports/collection/runtime/statics,
Git writes, network/installed/Keychain/credentials/robot/VPN/process discovery/
cleanup. No child agents. Include actual call sites, exact proposed interfaces,
source-grounded rejection/race test cases, unresolved questions and proof limits.
