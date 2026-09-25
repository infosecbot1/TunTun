# B1 repository transition independent review

PREPARED ONLY. Root will explicitly name final freeze, report, manifest and full
dirty-before delta before review starts. This is a source-only spec/quality review
of the two-file B1 task, not full workflow or branch acceptance.

Read search-status-firstpass-validation-repository-implementation-brief.md and
runtime-release.md (all under .superpowers/sdd), the complete final author report,
manifest and full-context before-to-final patch named by root. The implementation
brief supplies exact adopted requirements and relevant controlling sections.
Also read the original preparation report/root handback to distinguish the
49-case held draft from executable proof. HEAD/base f779ee813929fdcf142d4adc681d2704c83f3a09
is not this dirty task's baseline; use supplied before-images, not HEAD diff.

Read the supplied full-context patch once in complete chunks, not repeated
changed-file reads. Inspect unchanged sources only for named task-specific risks
and document each check. If a hunk cuts off necessary context, say so before
reading that function. No broad crawl or new Git inspection. Author report is
claims to verify, not source authority. All runtime remains with its sole owner.

Binding requirements copied from the implementation brief:

"Exact same-task admitted body, retained key/revision and genuine worker claim
are mandatory. Claim precedes writes. Complete coverage, exact current pointer,
key, original admission, current/index copies, cleanup=false, real source proof
and trusted time are prerequisites, not caller declarations. One original UoW,
no nested transaction, commit, publication, provider call or observer repair."

"first_pass_entered: reserved -> first_pass; v=false. Exact already-bound
reservation/route, allowed reservation, no receipt. It accepts actual authorizer
consumption/claim_begun before dispatch; do not incorrectly demand no call row."

"validation_entered: first_pass -> validating; v becomes true. Reopen genuine
canonical route and finished, succeeded, settled accounting with actual call,
ledger and settlement time; exact receipt absence. All four reservation, route,
call and ledger IDs equal retained permit sources. Receipt/audit IDs are absent."

"active_phase_refresh: same starting/deciding/reserved/first_pass/validating
phase only, preserving exact validation bit and phase-appropriate source tuple."

"CAS current once using captured household/operation/sequence/revision and advance
r->r+1. Mirror exact phase/v/revision to the bound new-route index in this same
original, with old key/revision/source predicates and actual rowcount1. Any zero
row/index/source failure rolls back both. Preserve all admission/source fields
and monotonic validation bit. Record the candidate only after valid mutation,
with exact resulting phase/v/full sources"

"Real full-exit acknowledgment alone advances the loop cursor; repository does
not do so. Real rollback retry keeps same token/tuple/key/revision, revalidates
all sources, and is never automatic."

"Do not change accounting/receipt/source-verifier policy, bridge ownership,
installer, schema, source allocation, lifecycle, terminal/cleanup or API behavior."

"No seeded positive current/index/terminal/receipt/call/ledger or fabricated
outcome/cleanup proof. SQL corruption and actual SQLite fault triggers remain
explicit negatives only. No skip, xfail or success inferred from lifetime-only
fixture teardown."

Judge actual production and test fidelity, including observed pre-implementation
RED, any fixture correction, and full final required tests/statics. The 49 tests
exercise real owned source chains, not full authorizer/provider dispatch or B2
lexical shells. Existing route lifecycle failures remain real open D obligations,
not expected passes. Source changes and warnings outside scope require attention.

Write ONLY search-status-firstpass-validation-repository-review.md. Return both
spec-compliance and task-quality verdicts, evidence-backed strengths and C/I/M
findings, cannot-verify items and named risk checks. Use file:line evidence; no
pre-grading of accepted design claims. No runtime/import/collection/Python/SQL/
statics/tests, source edits, children, Git writes, installs/network/device/VPN/
real credentials/installed data/process discovery/cleanup. Recommend focused
checks if needed; root owns follow-up and final acceptance. Return report hash.
