# Spec Compliance

- ❌ **Issues found in v1:** the local conversion preserves the text of the retained-index negative but no longer reaches its intended watermark/owner oracle. See Important I1 below. The prescribed fixture conversion itself, 14 shared paths, local owner custody changes, 12 projection cases, and three route writer cases otherwise match the explicitly scoped checkpoint.
- ⚠️ This is a source review of `.superpowers/sdd/search-capture-integration-review-v1.patch`, SHA-256 `4e27069794c53b852ac94424f878566b2353d9b926c1a21606dbece2a012e936`. A later repair is not accepted by this report without its source and evidence being reviewed.
- ⚠️ No full-slice/Phase 1 acceptance: the fourth route test for surviving-current binding retention remains explicitly unimplemented; shell, receipt, answer, native lifetime and known failed-cleanup containment work remains outside this checkpoint. These are disclosed unfinished requirements, not silently waived defects or proof of completion.

# Strengths

- `tests/fixtures/search_status_owned.py:137` enters the real capture helper inline in the calling task, removes manual tracker admission, uses the configured process root, resolves the actual active session, and passes the captured context into `handoff.begin` at line 200. `owner.subject` is the captured snapshot; no copied positive subject or fabricated sidecar is introduced.
- `tests/fixtures/search_status_owned.py:106` retains `_NoResources` unchanged. The diff leaves `_commit_status`, `start_deciding`, database finalizers and existing financial, cancellation, source and immutable-input assertions intact. Setup originals remain separate from the budget/route observation list.
- `tests/integration/search/test_search_status_route_writes.py:211`, `test_search_status_route_policy.py:105`, and `test_search_accounting_verification.py:208` use the actual subject and generation. `test_search_owned_route_entry_faults.py:801` requires two genuinely different subjects/households and selects both by purpose, preserving the owner-required, zero-write, whole-database, cursor and signal assertions.
- `tests/integration/search/test_search_status_mutations.py:115` uses the real capture and retains owner-bound originals through `_owned_original` at line 174. Its authenticated binding observer at line 415 returns no custom value from the worker and verifies exact subject, generation, key, turn, profile class, process epoch, admission time and one-row cardinality. The positive test at line 468 permits only the newly required binding write alongside the pre-existing current/household writes.
- `tests/integration/search/test_search_durable_subject_projections.py:42`, line 59 and line 103 retain each added original before entry, check terminal outcomes, compare every logical table and use passive SQL observation. Positive controls precede deliberate missing/MAC corruption. Exact denial and post-denial assertions prevent unrelated teardown failures or worker result conversion from satisfying the negative oracle.
- `tests/integration/search/test_search_durable_subject_projections.py:194` directly exercises `_validate_index_owner` using the parser inside the worker without first authenticating through `_index`. The reverse inventory case at line 246 removes only canonical scratch source data and proves authentication precedes source fallback. The cleanup SQL-reader cases at line 298 acquire no cleanup owner and assert no cleanup/fault mutation.
- `tests/integration/search/test_search_durable_subject_routes.py:27` has a genuine successful writer control and independently revalidated subject/generation changes. The denial cases demand the exact subject error, unchanged database/cursor and a rolled-back actual writer original. Its positive selection/binding objects stay inside `verify` at line 48; only `None` crosses the worker boundary.

# Issues

## Critical

- None found in the scoped source.

## Important

### I1 — Restore the retained-index ownership oracle after mandatory linkage authentication

- **File:** `tests/integration/search/test_search_status_mutations.py:1176` (v1; expectation at lines 1202–1210).
- **Problem:** all three watermark variants insert an admission-sequence route index with fresh random operation/turn IDs and no authentic subject binding. `_validate_index_owner` now calls `_require_subject_binding` first (`apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py:1565`). Consequently, the test receives `PermissionError("search_operation_subject_unavailable")` before it can reach the absent/behind/active-unowned coverage checks at lines 1566–1579. Its expected `SearchStatusSourceUnavailable`/`coverage_mismatch` is unreachable.
- **Impact:** the local compatibility gate fails, and accepting only a changed expected exception would lose the original three owner/watermark regression oracles. This is a test compatibility defect, not evidence that production should weaken authentication.
- **Required fix:** construct the retained operation through genuine admission and retain its authenticated sidecar, then corrupt only the owner/watermark relationship needed for each negative case. Preserve the exact coverage-mismatch and whole-table/cursor no-write checks. Keep a separately named missing-linkage priority test if that earlier rejection is also desired; do not manufacture a positive sidecar or MAC.
- **Evidence:** source ordering above independently explains ROOT's reported combined terminal `67514c`: 91 passed, then `test_start_rejects_retained_new_index_without_valid_owner[absent]` failed, 42.23 seconds with `-x`, no cleanup failure. ROOT reported investigation underway; no repair has been assumed.

## Minor

- The supplied RED artifacts `.superpowers/sdd/search-shared-capture-root-terminal.json:16` and `.superpowers/sdd/search-local-capture-root-terminal.json:16` include the existing `LangChainPendingDeprecationWarning` about `allowed_objects`. ROOT's later terminal `6aeb7f` additionally reports a combined-run pytest plugin rewrite-order warning. Test output therefore is not pristine; these warnings do not justify dependency/configuration mutation or suppression in this checkpoint.

# Checks and limits

- Read the two implementation briefs and reports, the complete shared compatibility plan, durable-plan Step 6 route scope and complete Step 6b, requesting-code-review skill and task-reviewer template. Read the entire 2,480-line supplied patch once; no Git commands were run.
- Confirmed the patch hash with `shasum -a 256`. Confirmed unchanged standalone helper hash `9d7893e0021d07e3e3c4c2398810fe92876d230e50ff32fdd7e423045ce00329`. Helper qualification remains separate and was not repeated here.
- Named external-source checks: checked unchanged capture-helper setup/close custody because the owner API now delegates lifetime handling; checked `_real_route`/`_adapter` original retention and finalization because the new modules depend on them; checked the complete retained-index negative because its diff hunk ends mid-function; checked repository `_index`, `_household`, `_validate_index_owner`, `_route_current_snapshot` and `_route_index_inventory` to establish which exact denial boundary the new and preserved negatives reach. No broad production audit was performed.
- ROOT reports scoped static checks passed for all 17 paths (`f12a6f`/`21b6af`). ROOT's first combined run stopped at I1. Its subsequent independent terminal `6aeb7f` reports 37 passed / 2 warnings in 19.86 seconds: the exact eight shared representative selectors (22 cases), 12 new projection controls and three route writer controls, with no cleanup failure. These are attributed controller results, not independently executed checks; they do not resolve I1.
- No tests, project imports, lint, formatting, dependencies, network, installed/native/robot actions or Git writes were executed by this reviewer. The only written file is this report.

# Assessment

**Task quality: Needs fixes (v1).**

The real capture/provenance integration and new projection/route controls are sound within the inspected scope. I1 blocks checkpoint acceptance because an existing ownership regression no longer reaches its intended assertion; repair and finite ROOT verification are required, while the explicitly unfinished lifetime and cleanup work remains outstanding.

# V2 follow-up — Spec Compliance

- ✅ **Spec compliant for this finite checkpoint. I1 resolved.** The repair distinguishes mandatory missing-linkage rejection from authenticated owner/watermark rejection; it does not merely change the old expected exception and discard the old reachable ownership controls.
- `tests/integration/search/test_search_status_mutations.py:1167` keeps the original three raw-index inputs, renames their purpose accurately, and requires the exact `PermissionError` type and `search_operation_subject_unavailable` message at lines 1205–1207.
- `tests/integration/search/test_search_status_mutations.py:1213` adds separate behind/active-unowned cases. A real first start allocates sequence 1 and supplies an authenticated sidecar, verified before corruption at line 1223. The negative index retains that exact operation, household, turn and admission time; only current/pointer/watermark metadata is damaged. Lines 1268–1271 establish unchanged sidecar bytes and successful authentication after damage. A distinct genuinely captured second owner then receives the exact `SearchStatusSourceUnavailable` type and `coverage_mismatch` reason at lines 1279–1281.
- The existing `_reject` helper at `tests/integration/search/test_search_status_mutations.py:307` still checks every table inside the worker immediately after denial and again after rollback, preserves the second owner's cursor, binds the actual original and checks its rolled-back acknowledgment. No custom evidence crosses the worker boundary and no fabricated positive sidecar/MAC is introduced.

## Absent-household coverage assessment

- The absent-household raw-index case remains covered by exact missing-linkage denial at `test_search_status_mutations.py:1167`. There is no new test of a valid authenticated sidecar whose `search_status_household` parent is absent.
- This is adequate for this checkpoint, rather than an unresolved I1 defect: the actual schema declares the sidecar's foreign key specifically to `search_status_household(household_id) ON DELETE RESTRICT` in `apps/core/migrations/versions/0025_search_operation_subject_binding.py:22`. Ordinary genuine admission plus permitted row mutations cannot retain that valid sidecar while deleting its household parent. Exercising that separate corruption state would require bypassing an additional enforced schema invariant. The two newly authenticated cases independently reach the remaining watermark and active-owner checks; the original absent-parent input still fails closed at the now-prior mandatory linkage boundary.

## V2 strengths and findings

- The repair authenticates the actual first writer's binding both before and after explicitly labeled corruption; its exact later coverage error rules out an earlier linkage refusal or missing-route fallback satisfying the new test.
- **Critical:** none found.
- **Important:** none remaining in the reviewed checkpoint; historical I1 is resolved by the v2 delta.
- **Minor:** the two previously reported warning categories remain visible. No new actionable source finding was identified.

## V2 checks and evidence

- Read the updated local implementation report, `.superpowers/sdd/search-capture-integration-root-report.md`, and only the repair delta. Did not re-review unchanged files or run tests/imports/lint/formatting.
- Verified repair patch SHA-256 `2d6f3692d2f4ca7b2ee86f4e502139b44b0f0c53a4fb304bbed24851d3534eb6`, full v2 package hash `e0afb346354421eaae3dbf3a1344c920d574ce886e06150a7cd8442c7b932e0a`, final local source hash `cd01e46bd77cb1b41bcd1ecd74c2922f39287295ce187fdc84eda5c442bdaf27`, and manifest hash `cce332debaf994aaf0a22c9b6598f6f6ff39ae31bb28300e1ebcc02fdfc6c03a`.
- Focused unchanged-source checks: inspected `_reject` to verify that the repair retains immediate and post-rollback no-write/cursor oracles; inspected migration 0025 to verify the exact foreign-key target behind the disclosed absent-household omission. Line-numbered inspection of the repaired function supplied report references; no broader code crawl was performed.
- ROOT's final covering evidence is **464 passed / 2 warnings in 87.42 seconds**, terminal `fa6c82`, exit 0: production selection 351 + shared/new-reader/route controls 37 + complete corrected local module 76. ROOT reports all 17 Ruff checks (`ff57af`) and formatting checks (`117d90`) pass, all 25 manifest sources match (`98731f`), and the separately qualified capture helper sources are unchanged. These runtime results are attributed to ROOT; this reviewer performed source reading and hashing only.

## V2 assessment

**Task quality: Approved for the finite source/fixture checkpoint.**

The repair restores the reachable ownership regression checks while separately preserving exact missing-linkage priority. This approval does not certify the unfinished retained-current cleanup test, every shared caller module, shell/receipt/answer/native lifetimes, known failed-cleanup paths, full durable slice or Phase 1 readiness; the v1 historical review above remains intact.
