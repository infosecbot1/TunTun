# Budget tests — sealed-input preparation delta

Prepare source-only tests for the upcoming owned budget writer. Read the full
`search-status-budget-retry-root-amendment.md` (70521809), current
`search-status-budget-writer-implementation-brief.md` (eb3a3702), and existing
`search-status-budget-tests-preparation-report.md` (acedb412) beside this file.
Actual implementation is not released yet; this task must not collect/import
the future tests or execute any Python/SQL/static runtime.

Own ONLY `tests/integration/search/test_search_status_budget_writes.py`, currently
fec7ca9923d55966ee7993636f3a5fcfc80c4a2a3c8f7f8043c51445024e7a0b (40 source-counted
cases, unexecuted), and new artifacts with prefix
`.superpowers/sdd/search-status-budget-tests-amendment-`. Preserve the original
test as an exact before-image using apply_patch before editing. Do not edit this
root brief or the earlier preparation report. Preserve all existing meaningful
assertions and actual original-UoW/owner/financial fixtures.

Adapt its issuance to the mandatory status_reservation and pure guard encoder
API. Add focused genuine same-owner `_resume_reservation` tests for rollback and
committed read-only recovery, changed creation/expiry and independently valid
changed signed quote/commitment inputs, generic unsealed issuance rejection,
and rejection once superseded/closing or outside the actual body owner. Keep
all original changed request/attempt/UUID/copied-token negatives. Pure decoder
continuation must not prepare a new ID/time/quote/signature. Use actual guard
preparation to obtain alternate valid payloads rather than constructing unknown
private prepared-class fields; no signature-verifier mocks or injected positive
candidates. Follow the current real test helper structure. If a missing required
interface makes a case ambiguous, report the exact gap; do not invent another
production API or weaken a required assertion. Cancellation/incomplete/unknown
transaction shell tests remain mandatory implementation work and may be left
explicitly enumerated here rather than guessed.

Work only in the existing live-cloud-production-composition worktree. All edits
via apply_patch. SOURCE ONLY: no Python/pytest/import/collection/static runtime,
Node/SQL, installs, external/installed/credential/robot activity, Git writes,
cleanup, process discovery/kill, or children. No production edits. Repository
implementer owns runtime and separate files. Do not claim RED/GREEN evidence.

Report exact changes, source-counted cases, unexecuted status and any remaining
required tests to `.superpowers/sdd/search-status-budget-tests-amendment-report.md`.
Supply a full-context before/final patch and exact SHA-256s. Return under 15 lines.
