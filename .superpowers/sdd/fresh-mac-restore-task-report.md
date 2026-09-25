# Fresh-Mac restore producer continuity — implementation handback

Status: implemented on the exact eight owned paths; uncommitted; ready for ROOT's independent spec/quality review and acceptance rerun. All runtime custody is returned with this handback. No live child, gate, worker executor, test recovery lease, or tool session remains.

## Delivered behavior

- Required service-neutral `FreshMacRestoreBoundaryPort` injection into both CLI and startup switchers. No unfenced default or adapter import in the service.
- Exact staged-restore/UUID validation before publication. The adapter owns its local engine/factory, delegates to accepted asynchronous `run_fenced_restore`, marks publication complete only after the original body deletes its journal and returns its receipt, and retires local resources while installation admission is held.
- The file/secret publication body and authenticated replay mechanics are preserved. Public replay fences pathname presence (including symlinks) under installation locking before calling authenticated rollback. Already-locked publication errors use private rollback and avoid recursive lock acquisition.
- Typed completed/quarantined failures and valid-receipt state failures become pending without re-entering data rollback. Exact primary/cancellation survives malformed diagnostic notes and secondary state/inventory/recovery-release failures. Inventory cleanup and final recovery-lock release are independent attempts; successful publication followed by a cleanup-only failure yields pending/error, not a receipt.
- Accepted projection/original/quarantine/store/legacy-classifier semantics were not edited. Quarantine retains installation admission and the exact native original/factory; it suppresses local scope disposal without retaining the distinct recovery lock.

## Source-audited fixture/runtime boundary

The new real pipeline uses absolute tmp paths, current migrations, then existing proof/recovery tables, actual BackupWriter/archive reader/stager/integrity/factor verification, deterministic X25519 material and fixed verifier clocks, in-memory secrets, injected Darwin/SSH-empty/console/FileVault/auth observations, temporary FileRecoveryLock/inventory, and installed-context/signing sentinels. Eligible source state comes solely from the synthetic fixture_intent + fixture-owned UnitOfWork seed_genesis/commit; that scope is closed/disposed before backup. Source state is checked before archiving. Both source states produce closed_restore matching the durable marker and deny positive admission.

Success observations select the exact locally created real factory by identity. They check its actual original's committed/terminal outcome, factory close and engine dispose before holder retirement, restored proof/key material, prohibited-secret absence, journal/inventory deletion and recovery-lock release.

Quarantine failure injects after journal deletion on the real projector/native original; snapshots start immediately before its first failed native close. Assertions cover exact primary/original/terminal/factory, creator thread, unchanged target/sidecars, intact imported keys, no rollback/dispose, synchronous admission denial and fail-fast factory calls. Finally restores injection, closes that same original through its creator-owned path, disposes on its executor, exits only its saved fixture lease and shuts down its executor. Accepted quarantine flags/records are never reset or erased.

Replay tests use the real signed crashed journal and actual imported state. Fence failure prevents callback and preserves snapshots. Forged and owner-only identity-mismatched state cannot authorize deletion; valid then repeated replay preserve permanent marker bytes. Existing child phase tests retain their join10/kill+join5 bounds and require nonzero exit.

The new container test only constructs the existing synthetic container helper, inspects switcher/boundary/path, confirms no captured/closed shared factory and closes its factory/core-process lease. No start/provider/robot/presence operation is invoked. The CLI test uses the existing capturing bootstrap/FakeSecrets plus a forbidden restore-engine constructor sentinel.

No external network, installed DB/credentials, real Keychain/presence/signing, listeners/browser/SSH/VPN/robot/provider actions, clocks/settings changes, install/download/uv, or Git writes occurred. No broad fresh-Mac/CLI/container suite was run.

## RED, corrections, and final evidence

All test commands used the prescribed process-group bounded180 runner and `pytest -p no:cacheprovider`. Actual commands and complete returned runtime response objects are in `fresh-mac-restore-task-terminal.json`; source reads are excluded there for retrieval clarity.

- Behavioral RED before production edits: real unavailable/eligible pipelines fail at first publication's missing fence, `ownership_closure_unconfirmed`. Session91672, output316622, terminal cbbc9d exit1.
- Same first node GREEN after boundary: session50073, terminal6ff5f2 exit0; 2 passed.
- Caller RED before activation changes: session56703, terminal5dc969 exit1; 6 failing +2 passing. Ordinary/state errors re-entered rollback; cleanup replaced primary/skipped release.
- Cancellation fixture correction: a worker-thrown CancelledError crosses the accepted executor/shield seam with distinct identity. Per ROOT direction the final acceptance uses actual task.cancel after real projection, captures/rethrows cancellation at the caller boundary, and compares that exact error with the single awaited task result. Both entered/release waits are bounded10 and released in finally. Accepted UoW unchanged.
- Minor approved source adaptation: ensure_private_directory(database.parent) after adapter argument validation and before installation locking. OwnershipStore requires the parent already exist; real fresh targets/crash fixtures start without it. No SQL open precedes fencing.
- Foreign-target fixture correction: initial replacement permissions0644 exercised restore_file_invalid. The final replacement is chmod0600, testing identity mismatch with foreign bytes/secrets preserved before valid replay.
- Static correction: explicit Callable tuple annotation for independently attempted cleanup operations; exact-eight import sort/format approved by ROOT. Initial Ruff errors and one mypy inference failure remain recorded.

Final passing selections (50 distinct selected cases total, not a whole-project claim):

| Selection | Cases | Terminal evidence |
|---|---:|---|
| Complete new continuity suite, frozen source | 16 | session62876, db74ee +380919, exit0,12.69s |
| Existing production success +9 crash phases +2 crash seams | 12 | session36852,a798d2,exit0,6.78s |
| Existing caller/factor/lock/stage regression nodes | 8 | session80373,67262d,exit0,0.32s |
| Existing forged/tampered/substituted-secret/replay nodes | 5 | session42173,7c085f,exit0,0.72s |
| CLI/container compositions +dependency direction | 4 | session62138,0483fc,exit0,1.87s |
| Accepted managed/direct/quarantine regression nodes | 5 | session80889,c58fe7,exit0,2.66s |

Every pytest selection reports the inherited LangChainPendingDeprecationWarning only. No timeout occurred.

Frozen statics: exact-eight Ruff check a19379 exit0; exact-eight format-check50ce68 exit0; strict no-incremental/no-cache mypy production4 session84971,c749b0 exit0. Final test-only assertion strengthening followed mypy; production hashes were unchanged.

## Exact delta and custody

The six ROOT-provided beforeimages were not overwritten and reverified against their manifest:24d967 exit0, all six OK. Two new files were absent at dispatch. `fresh-mac-restore-task.delta.patch` is the exact eight-file delta against those beforeimages or /dev/null, not against dirty HEAD. Frozen eight hashes are in `fresh-mac-restore-task-final.sha256` (18507a).

6b9f1ab13a0fe36d37dec4bc973952eed65e251638a8a3eed80c4d7cdff38369  apps/core/src/tuntun_core/services/data_lifecycle/recovery.py
901a39cd0115b66a9680a9959529a9c8efb2fcb00d3c65b966389e17ca15f849  apps/core/src/tuntun_core/adapters/sqlcipher/fresh_mac_restore.py
55992b767a2b7167eaa289396b9692e0fc5c6b54ef2c5e626d0e90639c4f1d01  apps/core/src/tuntun_core/cli/commands/recovery.py
9ffd291ea5fd12d8e080a1da25f8af332dcd5b947ee0e593132f50fd8031b936  apps/core/src/tuntun_core/bootstrap/container.py
1d576021a6fd606405c86889a40d314bca5a2a1a03f18e71309e48b51a18ee21  tests/integration/data_lifecycle/test_fresh_mac_restore.py
55098255887f70e30610f11f3e9f6960173a7f901312070c35d153667c0cfe7f  tests/integration/data_lifecycle/test_fresh_mac_restore_continuity.py
7ac40a12612557bc628a11b6f08fe2c8c753847c4ebbdb83a8b43054181c690d  tests/unit/test_cli.py
3e8636a84daaadc9a68b6b553f2bafdecb85d659e32867d6093ca3fdb64fb817  tests/integration/identity/test_production_container_wiring.py

All runtime/tool sessions are terminal and all approved production/test edits are frozen. ROOT now owns runtime and the eight paths for independent review/acceptance. Please obtain independent spec and quality reviews. No unresolved implementation finding is known; this handback does not claim full startup ownership reconciliation, installed readiness, previous-release behavior, or whole-continuity completion.

## Review correction I1 — shared abort/activation final cleanup

I1 is corrected on exactly recovery.py and the continuity test file. The other six producer paths and all accepted closure/native/UoW/store policy files remain frozen. Original producer beforeimages, delta, manifest and RED/GREEN history remain preserved. Fix-specific beforeimages matched v1 hashes in f5c222; the fix delta is `fresh-mac-restore-review-fix.delta.patch`, against `fresh-mac-restore-review-fix-before/`.

A narrow async `StagedRestore._finish_cleanup(primary, completed_import=...)` now independently attempts inventory deletion and recovery release. Activation uses its existing completed-import flag, retaining pending-record-before-release ordering. Abort passes False, preserving an existing body primary or the first cleanup primary with the existing guarded diagnostic helper. The existing _closed/single-release logic is unchanged. No retry, pending-import, quarantine, installation-admission, or startup policy was added.

The three-case real-pipeline regression injects inventory failure before deletion succeeds. It checks exact primary identity with hostile notes, release attempted despite inventory failure, lock reacquisition while the staged object remains strongly referenced, unchanged un-published target/journal state, actual staged-secret rollback and rolled_back status, and no second release on a subsequent closed abort. The combined-error cases delegate physical release before raising a distinct secondary and cover preservation of an earlier body error. A finally block physically releases the original fixture lease and deletes its inventory even on the defective baseline. The fixture reuses the already audited temporary/synthetic pipeline and adds no external/native-auth calls.

Behavioral RED preceded production edits: session58572 terminal0b310f exit1, three failures. Inventory-only/both-cleanup cases skipped release; the body-error case lost the original primary. Focused GREEN after the final shared-helper refactor: session16316 terminal4dcf7a exit0,3 passed (1.33s). An initial orchestration command mistakenly used an absent in-memory wrapper value (`undefinedbounded`, f24a4c exit127); no Python or test runtime launched. This command and all intermediate evidence remain in the appended raw history.

Final frozen verification:
- Full continuity19: session21679,3f483d +433457,exit0,14.69s.
- Original caller8 including abort success: session93783,0c13f3,exit0,0.30s.
- Dependency-direction2: session70188,bb6e3b,exit0,0.97s.
- Exact-two Ruff check be8e75 exit0; format-check5aacd4 exit0.
- Strict recovery.py mypy with original MYPYPATH and no incremental/cache: session70381,5af2f6,exit0.

That is 29 distinct selected cases, with the focused3 also run separately. All gates used bounded180 and pytest cache suppression. No timeout occurred. M1 remains the inherited LangChainPendingDeprecationWarning; it was retained, not suppressed or expanded into this fix.

Exact commands and complete returned runtime responses are appended under `review_fix_i1` in `fresh-mac-restore-task-terminal.json`; its original52 events are preserved unchanged. Frozen fix hashes are in `fresh-mac-restore-review-fix-final.sha256` (a8fa02):

c9877dfb33cdd4a7ff19e64a1afca26a911df133d11f1cc9db3bc2e7a3259afe  apps/core/src/tuntun_core/services/data_lifecycle/recovery.py
63b417f4ce541e33f19cde5285c4cbeac01e9d1d6355a68e9e1896c87fe4f284  tests/integration/data_lifecycle/test_fresh_mac_restore_continuity.py

All tool/runtime sessions, test children, executors and fixture leases are terminal/released. Two-path edit/runtime custody is returned to ROOT for independent re-review and acceptance. No Git writes or standing-hold violation occurred.
