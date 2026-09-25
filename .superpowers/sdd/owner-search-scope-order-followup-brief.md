# Owner Search returned-row scope/order coverage follow-up — RELEASED

Workdir: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

## Purpose and accepted baseline

Close M1 from owner-search-final-independent-review.md (503a8e3e5628f66fafad8fd8102f413d0fae355c4b8a5e4dcad34156db06a19a), fully read by root2a9e18. Root verified design:380 explicitly requires whole-search scope/order rejection; current production has guards, but tests do not directly inject wrong-scope/out-of-order returned cursors. This is test-proof work, not a production defect claim.
All previous consumers TERMINAL: final21modules539passed237643; final212Node/statics/OpenAPI pass; all41 hashes2d9ade unchanged. Root explicitly hands sole Python/SQL lane to assigned fixer; all other agents/root SOURCE-ONLY. Node idle.

## Exact write scope

Only tests/integration/storage/test_owner_search_views.py plus .superpowers/sdd/owner-search-scope-order-followup-report.md, owner-search-scope-order-before.py and optional named follow-up patch/evidence artifacts. Use apply_patch for all edits/copies. No production, other tests, design, manifest, generated contracts, frontend, existing ledger or final review changes. Root owns those artifacts. Existing test file SHA1cb8a616e17ad9bc67749f421265045003b903f046ae0f2e7cb1435d7f53ac12 must match first; preserve exact beforecopy with that SHA before adding tests. All prior assertions remain unchanged.

## Required regression

Add a parameterized real reader test covering profile and backup returned-row faults independently: otherwise-valid wrong household scope and duplicate/reversed ordering. Run each with unknown no-match and normalized-empty queries to prove wholecorpus validation precedes filtering/empty return (at least8cases; if both duplicate and reversed are separate use12). Preserve genuine reader, real sole-owner auth, actual UoW/worker/rollback/exit. Inject only the cursor response at the exact new enumeration SQL seam, with otherwise-valid rows originating from the real scratch database. Do not replace the enumerator/reader with a lambda that raises, and do not intercept auth queries. The wrapper must close actual underlying cursor and record closure, including error paths. Use two distinct valid ordered rows for order faults; change only household_id for scope fault, with real schema-shaped UUID string. Prove the intended guard is the cause, not fixture/crypto/time/other validation: assert PermissionError owner_search_unavailable and its ValueError cause's exact appropriate scope/order message. Assert no result/partial success, cursor closed, actual UoW ownership released, and a subsequent unmodified read succeeds after undoing only injection. Maintain bounded monkeypatch lifecycle and fixture cleanup; no detached task.
Root wording correction after source check: owner_search_unavailable is this concrete reader's existing exception; the initial brief accidentally named the unavailable-slot error. No production/error-contract change is requested or authorized.
Relevant production guards: owner_metadata_snapshots.py select_owner_search_profiles (profile parser also checks scope), owner_backup_snapshots.py list_owner_search_backups; reader converts expected failures only after owned cleanup. Existing real test runtime/helpers are in this same module and test_owner_metadata_views.py/test_owner_backup_views.py. Inspect exact interfaces, do not assume helper signatures.

This is post-implementation regression coverage over already implemented guards. Report that honestly; do not claim a new production TDD RED or alter/remove production guards to create one. If a genuine defect is exposed, preserve failing evidence and report for a bounded scope expansion before production edits.

## Gates and handoff

Use installed .venv only. Run the new focused node then the full updated test_owner_search_views.py module. Run Ruff check and format --check on this changed test. After final formatting and source freeze, run exact full21-module command from owner-search-task6-final-gate-brief.md including appended tests/contract/test_dependency_direction.py, no deselections. Prior Node/production typing/OpenAPI outputs remain on unchanged inputs; do not rerun them. Verify every nonowned path in owner-search-final-inputs.sha256 remains identical and record only this expected test delta, plus final test/beforecopy hashes. Do not edit any consumed file during a gate.
No installs/sync/downloads/Git/network/listener/browser/Playwright/live/provider/nativecapture/device/VPN/credential/realDB. Synthetic private SQL fixtures only. Poll only exact live handles, do not restart on silence/observation timeout.
Report literal commands, counts, output/warnings and terminal handles, newtest oracles, exact before/final hashes and unchanged production proof. Return sole runtime only after all handles terminal. Independent follow-up review/root checks still required; fullSearch/browser/home/Phase1 remains unaccepted. Do not commit.
