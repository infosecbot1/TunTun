# Profile-search cleanup independent source review

2026-09-23. Source-only review of the frozen complete package. No implementation edits, Python/import/test/static/SQL execution, network, Git writes, installed-state access, or device access. Runtime acceptance remains with root after the implementation owner returns its lane.

## Verdicts

- **Spec Compliance: NEEDS CHANGES.** One Important error-contract defect; the required atomicity and composition are otherwise supported by the reviewed source.
- **Code Quality: NEEDS CHANGES.** The same Important integration defect needs a narrow correction and regression coverage. No separate Critical or Minor finding.
- **Counts: Critical 0 / Important 1 / Minor 0.** These are unique findings, not double-counted across verdicts.

## Reviewed evidence

Read the released implementation brief (9d38ad11), Task 2, Task 3, and the explicit interface gap of the blueprint (45b0257b), and the complete composition preflight (e47cb19e). Read all 3,786 lines / 20 sections of the complete diff, including the four complete new test modules and the archive delta from the true pre-preparation dirty baseline. The narrower implementation-only diff was not the review object. The first combined tool response truncated; unread portions were recovered with bounded reads before conclusions.

Authenticated these exact supplied artifacts with SHA-256:

- Complete package: `cf161b748ee1f9e1ab65996ae52921ca6c9c61120636f5e34bff407da27b4cfd`.
- Immutable implementation report: `83d2648e65c06af4acbc4e90dda7cd12b0bf3103347f990425f8b0c82e2f96e4`.
- Current 20-file manifest: `a72f491f5a0dc5aa14f601de8be3ac2833099c8d1c85533fb40063214e9d900c`.

The supplied root record reports the 20/20 file verification and unchanged HEAD `f779ee8`; I did not independently reconstruct Git baselines or repeat that file-hash gate.

One focused outside-diff dependency check addressed the named error-contract risk: the frozen finalizer at `apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py:2318-2550`, together with the existing canonical receipt/parser and exact marker/call/release helpers used by the added graph code. This was source inspection only; it confirmed the failure sequence below and the helper field bindings. No broad dependency crawl followed.

## Important finding

### [P2] Classify malformed search ownership before the finalizer's generic error escapes

**Location:** `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py:2859` (coordinator integration); frozen dependency raises at `apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py:2374` and `:2390`.

The coordinator calls the authentic provider finalizer first, as required, but does not translate a search-source corruption failure. For a persisted search route with a bound provider call, replacing its `value_json` with schema-invalid but SQL-valid `{}` makes the finalizer's route parser fail. The finalizer converts that to `RuntimeError("provider_route_authority_metadata_corrupt")` at line 2374. A route/call request, attempt, reservation, provider, model, or category mismatch instead raises that same generic error at line 2390. Both exits occur before `destroy_profile_search_evidence_in_transaction` reaches `_profile_search_graph`, which would classify these malformed search sources as `ManagedBackupReconciliationPending("profile_search_receipt_integrity")`. An unrelated malformed call-bound search route can trigger the same discrepancy because finalizer validation precedes its subject filter.

The brief explicitly requires missing, malformed, mixed, or unassignable search sources to fail closed using the four approved pending reasons. The pending adapter honors that contract, while active deletion can expose a different exception/reason for the same source graph. Rollback alone does not satisfy this error contract. I found no false-completion or partial-destruction consequence here: the failure remains within the destruction transaction, and the separate earlier session-revocation commit is an accepted boundary.

Correct the profile integration's classification for demonstrable search-source corruption while preserving authentic finalization first and keeping accounting/evidence quarantine failures distinct. Do not broadly convert unrelated provider/accounting errors into search errors. Add full-service corruption cases for malformed call-bound route metadata and route/call mismatch, asserting the exact pending exception/reason, open job, unchanged destruction-UoW state, and the accepted session precommit. Include an unrelated malformed search route to exercise the global ownership rule. The current active corruption test at `tests/integration/data_lifecycle/test_export_delete.py:7716` covers malformed/missing receipts and orphan markers, which do not encounter this earlier finalizer rejection.

## Strengths and requirement disposition

- Required `budget_guard` composition uses the existing exact guard. The destroyer rejects mismatched factory/clock; the named scenario handoffs and bare-factory tombstone test follow the preflight. Production wiring asserts exact identity with `core.budget_guard`.
- Every active/revoked and cascade/non-cascade branch adds one coordinator before authority-removing cascade/inventory work. Its sequence is finalization, exact destruction, shared graph validation in one UoW. The asynchronous integrity adapter is not nested inside it.
- `SqlProfileDeletionSourceIntegrity` at `data_lifecycle.py:2788` opens a separate UoW and explicitly rolls back in `finally`. Service reconciliation calls it first at `services/data_lifecycle/deletion.py:281`, before session/action-result replay and backup/WAL/archive/completion effects.
- The graph validates canonical route/receipt keys, turn and ownership coherence, marker route/attempt identity, marker state/expiry, and exact bound calls. Receipts are discovered independently of markers; orphan markers are scanned globally regardless of expiry. Retained target routes block independently of receipts. Exact DELETE row-count fences and sorted returned route IDs are present; no historical ownership inference or purge was introduced.
- The source tests use real reserve/consume/usage/settlement chains, answered and rejected receipts, both in-flight transport phases, worker drain, ledger insertion/terminal verification failures, exact DELETE misses, audit receipt/segment preservation, unrelated graph preservation, and authenticated replay. Full-service failure assertions explicitly exclude only the separately committed sessions from rollback equality rather than claiming that commit rolls back.
- Upgrade-pending tests combine real SQL jobs and the actual integrity adapter with downstream sentinels. The positive case preserves unrelated sources and completes the SQL job. Archive tests inspect verified fresh/adopted archive contents by exact source keys and compare full preserved accounting rows (`test_delete_backup_no_resurrection.py:750`), beyond the active-profile catalog check.
- No production backup/index, migration, accounting prerequisite, or ordinary cleanup change appears in this package.

## Cannot verify and warning disposition

This review establishes source behavior and test intent only. I did not execute the reported focused GREEN gates, the combined session49386, Ruff, mypy, crash recovery, cancellation, or SQL rollback behavior. The immutable report still labels the combined gate pending. Root must obtain its terminal outcome, final source hashes, and independent runtime acceptance; none is implied by these verdicts.

The SQL trace tests reject unclassified statements and compare stored source rows, but allow transaction-control verbs; they are not themselves a direct assertion that an explicit rollback event occurred. The production adapter's `finally` provides source evidence for that requirement. The suspended service-port test proves ordering until release, not cancellation of the actual SQL adapter; runtime cancellation acceptance cannot be inferred from it.

The report's LangChain pending-deprecation warning is dependency maintenance debt, not a cleanup behavioral failure. The already-imported `provider_routes` assertion-rewrite warning limits pytest diagnostic rewriting and should remain visible in final results; it does not by itself disable ordinary Python assertions. The reported fork-from-multithreaded-process warning is a real reliability caveat for the deliberate process-kill archive tests: their terminal outcomes still need inspection, and a green run must not be described as eliminating that caveat. The package does not change process-start behavior, so this review does not attribute that pre-existing warning to the cleanup implementation. The separately recorded 19 script-inclusive mypy errors remain outside the claimed six-production-file gate; no script-wide green result is accepted here.

No full Phase 1, home readiness, installed state, commissioning, or future Search Status acceptance is claimed.
