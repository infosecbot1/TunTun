# Spec compliance: Issues found

- **Needs fixes:** the full proof is not rechecked after awaiting UoW entry and before submitting the SQL callback (`apps/core/src/tuntun_core/services/budget/reconciler.py:214`). This misses the brief's explicit check-after-every-await requirement. See I1.
- The remaining task-local implementation examined matches the brief: shared evidence dispatch, canonical selected identities and mappings, whole-database selection, finite keyset work, rollback-before-quarantine, checked actual commits/final absence, legacy adapter compatibility, and scoped receipt identity. Evidence follows.
- Review scope: the complete 1,474-line v1 packet, compared with preserved pre-task copies or `/dev/null`; supplied unchanged base/HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`. No Git commands or changed-source rereads were used. Hunk counters supplied exact final-file line references.

## Strengths

- `apps/core/src/tuntun_core/services/budget/reconciler.py:63` extracts the old dispatch without changing its unsent predicates, provider-call evidence selection, settlement arguments, authenticated-evidence exception conversion, or overflow reason. The old expiry/restart selector still chooses its original timestamp boundary at line 123 and retains its external quarantine catch at line 144. The new mixed regression checks releases without ledger rows and conservative settlements with one ledger (`tests/integration/budget/test_expiry_reconciliation.py:392`).
- `apps/core/src/tuntun_core/services/budget/reconciler.py:159` requires exact canonical UUID text; line 167 validates the selected id/attempt before constructing the quarantine request, then checks the bounded canonical mapping against the selected request/attempt. Invalid selected lookup identities fail without normalization. All page mappings are validated before the shared dispatch at line 298. The mapping and selected-identity tests cover the specified rejection categories (`tests/integration/budget/test_privacy_all_open_reconciliation.py:248`, `:308`, `:337`).
- `apps/core/src/tuntun_core/services/budget/reconciler.py:250`, `:284`, and `:341` implement separate snapshot/page/final callbacks with native checks before reservation selection and after callback work. Selection has no expiry, household, turn, or mapping join filter; final absence is an unfiltered whole-database count, including the zero-snapshot case. Exact batch/deadline validation starts at line 232; snapshot-derived page bounds at line 276 and progress/selected-count checks at line 320 bound the orchestration.
- `apps/core/src/tuntun_core/services/budget/reconciler.py:208` checks the proof after `run_sync`, before/after actual commit, and after successful UoW exit. Its quarantine exception escapes that UoW before the outer catch invokes the existing Guard freeze at line 332. The checked UoW implementation confirms real `BEGIN IMMEDIATE` ownership and rollback on unfinished exit (`apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py:71`, `:138`); cancellation-safe worker completion still raises deferred cancellation (`apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:147`, `:186`, `:390`). Consequently cleanup taking longer does not itself grant completion.
- `apps/core/src/tuntun_core/services/budget/privacy_reconciliation.py:30` preserves the positional legacy constructor while requiring both exact concrete dependencies when configured; line 62 preserves the old claim helper. Scoped entrypoints validate exact target/key/generation before draining at lines 118 and 155; line 97 shares the all-open path and checks exact completion type, proof identity, and zero remaining rows. Lines 152 and 195 derive the required stable downstream UUIDs, with the original job generation retained. The old-generation/null-turn and global receipt test verifies these identities (`tests/integration/budget/test_privacy_all_open_reconciliation.py:468`).
- The integration tests exercise real reservation/evidence/ledger behavior: three one-row pages and repeat/zero results at `tests/integration/budget/test_privacy_all_open_reconciliation.py:140`, authenticated overrun at line 191, quarantine at line 219, final unexpected rows at line 367, native invalidation and rollback at line 399, and concurrent expiry at line 442. The fixture creates distinct turn/household IDs and calls actual Guard reserve (`tests/fixtures/provider_egress.py:983`, `:989`).

## Issues

### Critical

- None found in this task-scoped review.

### Important

- **I1 — Revalidate the full proof immediately after UoW acquisition.** `apps/core/src/tuntun_core/services/budget/reconciler.py:214` awaits `__aenter__`, then line 215 submits the SQL callback before any `quiescence.require_current(reconciler=self)` call. UoW entry really suspends while acquiring the writer lock and entering the worker transaction (`apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:316`, `:327`). During that suspension the full scope/composition binding can cease to be current. The callback's `require_native_current()` only checks the native closed observation; it does not revalidate the scope, operation proof, or reconciler/Guard/factory identity (`apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py:365`, `:379`). The existing check after `run_sync` prevents a normal stale callback from committing or returning completion, but SQL selection/dispatch has already run; exceptional dispatch can instead enter the separate quarantine path. Add the full check as the first statement inside the `async with`, before `run_sync`. Add one focused regression that invalidates the full proof during entry while retaining the native closure, and asserts no callback dispatch or quarantine write occurs. This is an explicit task requirement, not a claim that the present happy path returns a stale completion.

### Minor

- **M1 — Reported test output still contains inherited warning noise.** `.superpowers/sdd/global-privacy-task-3-report.md:109` reports `57 passed, 1 warning`, identified at line 133 as the existing LangGraph/LangChain pending deprecation warning. This does not invalidate the reported behavioral coverage or justify dependency changes in this task, but output is not pristine. Track the inherited warning with its owner; no broad suppression is suggested.

## Cannot verify from this packet

- Task 1 issuance/provenance, all native-unbound production behavior, full production composition, and connected SQL-race qualification remain root-owned. This review checked only the consumed proof-method distinction needed for I1 (`apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py:365`, `:379`), not Task 1 acceptance.
- Exact inherited Guard HMAC authentication, month selection, unique-ledger constraints, and complete unchanged restart tests are not re-reviewed here. Task 3 preserves the dispatch and existing freeze call (`apps/core/src/tuntun_core/services/budget/reconciler.py:63`, `:332`), and the supplied selected-row-identity preflight cites the existing Guard's actual-month lookup (`.superpowers/sdd/global-privacy-row-identity-preflight.md`, Exact source basis). The covering result at `.superpowers/sdd/global-privacy-task-3-report.md:109` is implementer-reported evidence, not a suite rerun by this reviewer.
- The five disjoint baseline mismatches reported at `.superpowers/sdd/global-privacy-task-3-report.md:158` require root integration accounting. No baseline or unrelated dirty paths were audited or modified here.
- Historical search cancellation timing remains open as stated at `.superpowers/sdd/global-privacy-task-3-report.md:190`; this review grants no connected/global acceptance.

## Focused checks and handle status

- Reviewed the brief, report, complete v1 packet, required selected-row-identity preflight, and supplied task-reviewer prompt. No packet hunk required a changed-source reread.
- Outside-packet risk check 1: whether transaction entry/commit/rollback and cancellation semantics support Task 3's ordering. Inspected the relevant SQLCipher async/sync UoW implementation cited above; no SQL-race suite was run.
- Outside-packet risk check 2: whether a native-only callback check substitutes for the missing full proof check after UoW entry. Inspected only `ClosedGlobalQuiescenceProof`'s relevant methods, cited in I1.
- Outside-packet risk check 3: whether the multi-page fixture actually creates multiple turns and real Guard reservations. Followed `production_provider_gateway_case` to its context constructor (`tests/fixtures/provider_egress.py:1873`, `:949`, `:983`, `:989`).
- No test, diagnostic workload, source/test mutation, Git write, install, dependency/network/browser/listener/hardware/credential/installed-database operation, or OS process discovery occurred. Every read command returned terminal exit status 0. No process/session handle remains. Sole write: this report via `apply_patch`; report frozen after creation.

## Task quality: Needs fixes

The implementation is cohesive and preserves the established accounting owner and evidence behavior, with useful real-SQL tests. Fix I1's omitted proof check at the actual asynchronous entry boundary, then obtain a focused re-review; the remaining connected and historical gates stay with root.
