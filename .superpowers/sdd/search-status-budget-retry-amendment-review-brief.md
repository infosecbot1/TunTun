# Reservation retry amendment — bounded source-contract review

Review the proposed internal contract before its implementation. This is NOT a
whole-branch audit or production approval. Work only in the existing
live-cloud-production-composition worktree. Read the full root amendment
`search-status-budget-retry-root-amendment.md` (70521809) and budget implementation
brief `search-status-budget-writer-implementation-brief.md` (eb3a3702), both beside
this file. The diagnosis `search-status-budget-retry-contract-diagnosis.md`+(6f3a1a38) provides the specific observed missing retained-input problem.

Question: are mandatory sealed-input issuance, genuine same-task continuation,
and committed read-only recovery internally consistent and implementable with
the actual existing bridge/handoff/original-UoW and finance interfaces, without
creating a second owner or weakening original outcome/retirement semantics?

Inspect only the relevant source in status_writes.py, operation_handoff.py,
consent_budget.py and guard.py, plus exact original outcome methods if necessary
for a named risk. Check especially phase/cursor differences after allowed versus
denied commits, lifetime of the authentic permit/ack, original-task failure
recovery, canonical-input losslessness and pure source-verifier selection. Batch
all material conflicts or missing requirements in one report with file:line
evidence and minimal suggested resolutions. Do not speculate a retry policy.

SOURCE ONLY: no Python, pytest, imports, collection, Node, SQL, installs, network,
browser, listeners, SSH/VPN/robot/provider/native capture, installed DB/Keychain,
credentials, Git writes/stage/commit/merge/push/PR/new worktree or cleanup. No
process discovery/kill. No children. All production/test/other artifact files
are read-only. Runtime remains owned by the repository mutation implementer.
Write only `.superpowers/sdd/search-status-budget-retry-amendment-review.md`
using apply_patch. Give two verdicts (contract consistency and implementation
readiness), C/I/M findings, bounded evidence and any unverified requirement.
Return under 15 lines with report path/hash and verdicts; never claim runtime
validation or full Task3/Phase1 readiness.
