# Ordinary settled-search cleanup — independent bounded review

## Spec Compliance

**Verdict: Spec compliant for the released ordinary-cleanup slice.**

Reviewed the complete implementation brief, author report, and supplied dirty-baseline diff. The four preserved baseline hashes and four frozen source/test hashes match the report. A fresh streamed concatenation of the four labeled baseline-to-working-file diffs has SHA-256 `5cab023b4071c879dd5b899cd78ed5a076beba8aa3422e17e0f57f3bd894e4fe`, matching the supplied patch. The report has SHA-256 `3ec1592a1e9fc875456a145e5c17050cc6cfc5b76b5880e2532a02872ad1426b`. No HEAD-based diff was used.

- Settled reservations cannot enter either the already-released success branch or the reserved/unsent branch. The unchanged public helper catches only the exact non-mutating not-proven-unsent sentinel, preserving settled routes (`apps/core/src/tuntun_core/services/search/route_authorization.py:918`, `:934`, `:1011`).
- Unconsumed removal requires no matching provider call and no marker in the route scope. Consumed removal requires the canonical marker and one fully bound provider call; released replay requires a cancelled, finished, usage-free retained call rather than merely a terminal reservation (`route_authorization.py:745`, `:757`, `:777`, `:798`, `:848`).
- The canonical route key is checked before mutation, and consumed cleanup deletes the exact operation/scope/attempt marker before the exact route, with row-count fences (`route_authorization.py:997`, `:1015`). No receipt-prefix deletion, expiry purge, retention interface, migration, audit/accounting deletion, or status-index placeholder was introduced.
- Post-proof call-close and budget-release CAS losses use `search_route_cleanup_integrity`, which the outer iterator propagates. They cannot be normalized into a skipped route after mutation (`route_authorization.py:947`, `:969`, `:1011`).

## Strengths and evidence

- The SQLCipher regression consumes the route through the real repository, commits consent revocation, verifies exact marker removal and unrelated-marker retention, checks cancelled/released terminal states, and rejects both the old request and authorization re-persistence (`tests/integration/search/test_search_revocation.py:614`). Its execution dependencies deliberately fail if replay proceeds beyond the missing-route boundary; the persisted route/claim checks themselves are real.
- Missing/stray markers, an extra attempt marker, and a crossed provider authorization fail closed; already-released replay has positive and anomalous controls (`test_search_revocation.py:739`, `:1013`). The provider-call query uses authorization OR reservation OR attempt identity, so a crossed binding is exposed rather than filtered out before proof.
- Real SQLite triggers inject route-deletion failure after marker deletion and both post-proof update losses. Assertions after rollback recover the marker, loadable route, started call, and reserved budget; the deletion-failure case also retries successfully (`test_search_revocation.py:832`, `:925`).
- Consent and privacy retention tests compare complete budget rows and retain the target route. Consent still emits its outbox/signal and preserves the other subject's route; privacy revokes the active receipt binding (`test_search_revocation.py:542`; `tests/unit/privacy/test_route_receipts.py:394`). These deliberately seed settled reservation state for the narrow boundary. They are not presented as full settlement-chain tests.
- The separate frozen answered/rejected ordinary-close regression does supply the full chain: real BudgetGuard reserve/mark-sent/settle, real route consumption and provider-call usage evidence, and a real cost-ledger row (`tests/integration/search/test_search_receipts.py:107`, `:160`, `:170`, `:193`). After close it reloads the receipt, compares complete provider-call/reservation/ledger rows, reloads the route, and calls `store.record(draft)` again (`:402`, `:418`, `:427`). That final call re-enters source and terminal-settlement verification before idempotent receipt persistence (`apps/core/src/tuntun_core/services/search/receipts.py:171`). This is stronger than merely proving stored JSON survives.
- The fake-backed lifecycle test is supplemental (`tests/integration/search/test_search_route_persistence.py:532`). Its SQL adapter updates preserve the existing claim/outcome semantics and add the fields needed for stricter proof; the real SQLCipher tests above carry the atomicity and integrity evidence.

## Issues

### Critical

None found in this increment.

### Important

None found in this increment.

### Minor

- **Existing verification noise, not an introduced cleanup defect:** the author reports two known pytest warnings, the mypy unused-platform-override note, and an exploratory non-gate test-module mypy failure (`.superpowers/sdd/search-settled-cleanup-ordinary-report.md:119`, `:143`, `:145`). The configured source gate is reported clean. Keep these visible; separately correct the deprecated LangChain usage/import-order warning and unused override at their owning configuration/import sites rather than suppressing them or expanding this frozen repair. They do not require a source change in this slice.

## Focused source checks and limits

The patch cuts the budget-release and outer-cleanup functions across hunks, so their complete source was read to assess proof-before-mutation and exact exception handling. Numbered source was also used for citations. The named cross-cutting risks checked outside the patch were: compatibility of the stronger call/marker proof with the real consumption writer (`route_authorization.py:1397`, `:1435`); replay re-persistence after removal (`:1289`); lifecycle/privacy transaction boundaries (`:559`; `services/privacy/route_receipts.py:460`); canonical timestamp rejection (`services/storage_time.py:12`); and whether the frozen receipt regression actually re-verifies source evidence (`services/search/receipts.py:171`). No unrelated codebase review was performed.

This reviewer ran only source reads, hashes, streamed text diffs, and the designated Markdown write. No imports, Python, pytest, SQL runtime, Ruff, mypy, Node, Git writes, external actions, or child agents were used.

Runtime evidence is attributed, not independently executed by this reviewer: the author records 44 passed / 2 existing warnings / 0 skips and clean configured static gates. Root separately communicated its frozen-source gate: session `54048`, terminal chunk `7a8ee1`, exit 0, 44 passed / 2 known warnings / 0 skips in 73.61s; Ruff `b9f43b`, format `291ae4`, and mypy `4dbe8b` passed. This source-only review does not itself certify runtime or production readiness.

## Assessment

**Code Quality: Approved for this bounded task.** The proof and mutation stages are explicit, integrity failures escape to the transaction owner, and the principal failure cases have persisted-state assertions. No corrective source change is required by this review.

**Separate required integration obligations remain open:** exact profile-owned receipt/route/marker destruction, upgrade-pending source integrity, backup no-resurrection evidence, and the confirmed provider-revocation ledger defect. Root communicated a separate reproduction of the accounting failure (`32625` / `a05c8b`, two failures at empty ledger). Those are outside this ordinary slice and prevent treating this review as full cleanup, Phase 1, merge, or project readiness acceptance.
