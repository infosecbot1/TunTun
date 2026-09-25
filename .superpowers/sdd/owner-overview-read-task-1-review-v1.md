# Owner Overview Task 1 independent review v1

## Verdict

- **Spec: changes requested for acceptance coverage (I1/I2).** The production implementation inspected in this packet conforms to the stated bounded metadata design; no production defect was identified.
- **Quality: changes requested for source-selection and real-transition witnesses.** No Critical findings. Two Important test-evidence gaps below; no separate Minor findings.
- Component review only: not connected Overview, installed home/assembly, or Phase 1 acceptance.

## I1 — detached-row tests do not prove SQL scope preservation

`tests/integration/storage/test_owner_overview_snapshots.py:748–766` obtains one fully linked target-household row, changes its detached dictionary, and calls `_operation_expiry` directly. This proves parser rejection but bypasses the critical SQL LEFT JOIN/WHERE behavior. Consequently these tests still pass if a future query changes to an INNER JOIN or otherwise filters malformed/dangling rows away and falsely returns zero. The packet has no selector-level missing-proposal/session or fully linked foreign-operation exclusion witness. Its foreign test at `:203` concerns subjects only. The required zero-subject SQL case is also absent (`:242–253` tests totals one and sixteen, not zero).

Add bounded private-SQL selector tests for missing proposal, missing session, target/foreign joined-household disagreement, and fully linked foreign operations excluded. Include the specified zero-subject source result. Use isolated synthetic corruption with constraint settings restored in finally where needed; do not weaken production schema. These are explicit Task 1 brief cases and protect the important distinction between unavailable source and a successful zero aggregate. Existing pure parser cases remain useful and should be preserved.

## I2 — completed external interval lacks the required actual dispatch witness

`tests/integration/storage/test_owner_overview_snapshots.py:461–556`, especially `:538–544`, directly calls claim `mark_succeeded` and proposal `mark_executed`, then reads before any prepared finalization. This is a valid repository-backed graph test, but not the brief's requested fixture paused between **actual external completion and `_finalize_external`**. It does not prove that actual dispatch produces the assumed joined metadata or that the separate finalization boundary is exercised.

Keep the existing five terminal-graph tests and exact foreign-receipt corruption assertion. Add the one narrowly scoped real execution/coordinator witness requested by the brief, using synthetic provider ports and deterministic barriers, reading while completed dispatch awaits prepared finalization. Assert the count remains one with no preparation-expiry boundary, then release and join every owned task. No production changes or live provider calls are requested.

## Reviewed source and positive evidence

Read the complete brief, author report, formal design, and exact two-new-file packet (1,126 lines), not a HEAD diff. No unchanged-source inspection was needed: the two findings follow directly from the packet and explicit acceptance requirements.

Production source `owner_overview_snapshots.py:16–49` uses explicit metadata columns, target subject predicate, deterministic bounds, LEFT JOINs, dangling candidate inclusion and exact receipt ID/proposal membership. `:119–270` validates canonical identifiers/times, subject lifecycle, prepared/session/proposal scope and binding, independent creation/expiry intervals, open metadata absence, scalar claim coherence and exact cross-row linkage. It permits pending/expired revoked terminal claims and succeeded/executed intermediate graphs without mistaking claim settlement for preparation completion. `:273–329` rejects overflow, separates elapsed-open inspection from public pending count, returns primitive tuples, and strictly reconstructs frozen records outside the worker. No decryption, writes, current authority expansion, worker allowlist changes, or new public contract was found.

The actual `MutationCoordinator.prepare`/delegating real staging test at test `:592–689` establishes later proposal creation and longer proposal expiry with a deterministic advancing clock. Actual claim disposal and inventory-closure helpers cover revoked terminal variants. Public count and inspection ceilings, expired-open exclusion, canonical zero UUID, strict reconstruction, retained revoked-session provenance, subject corruption and foreign receipt membership have useful witnesses. I1/I2 do not invalidate those successes.

## Evidence and limits

Author report distinguishes harness failure from behavioral NotImplementedError RED, worker-transfer correction, revoked-terminal-claim RED/GREEN, and exact receipt-membership RED/GREEN. Final reported snapshot/prepared-expiry command: **45 passed**, one existing LangGraph pending-deprecation warning, terminal `eec278` (session `84631`). Reported Ruff, format and strict mypy pass at `e07339`; unused platform-specific mypy configuration note is informational. These are author evidence, not independently rerun results.

Reviewed packet frozen hashes: source `639b0469097b49fd340d56de279fc8c0b7da9cf46685dae023a3dc31c64d1a4f`; test `e6f9019af278eecb20b7fd30039f19730afee43413ac7fed8a7cf774b67fc31d`. Root independently checks bytes and the shared four-module gate. No suite was duplicated and no changing source/test file was reread. Only this report was written; no source/test/Git/live/dependency actions occurred.

Cross-task reader authorization/consent behavior, connected builder/HTTP integration and whole-increment gates are not re-adjudicated here. Root's in-flight shared gate cannot substitute for the absent I1/I2 witnesses, but remains useful integration evidence. No additional product-policy decision is needed to close these component findings.

## Corrective v2 review — I2 closed; I1 witness present, cleanup correction required

Read the complete exact v2 diff (`1c34009a`) and appended author report. I2 is closed: the new wrapper delegates real execution and `complete_post_commit`, pauses only after durable external dispatch, and the actual owner coordinator cannot finalize until its release. The selector observes external_pending/executed/succeeded, matching receipts, one provider invocation, count one and no expiry boundary. Release/join and nested factory cleanup are present. No production code changed.

I1's requested selector behavior is now covered: zero subjects, both dangling joins, linked foreign exclusion and household disagreement. However **Important I3 — synthetic corruption is not actually rolled back** prevents final quality/spec approval. At test `:276,290` and `:338–348`, `connection.begin()` creates a SQLAlchemy transaction but the actual SQLCipher connection is in autocommit mode. Thus the DELETEs/UPDATE and especially DROP TRIGGER are not protected by a database transaction. Calling that transaction's rollback does not restore them. The report's claim that the protective trigger is dropped only inside an always-rolled-back transaction is false under this fixture's configuration.

Named unchanged-source check for this concrete risk: `adapters/sqlcipher/engine.py:13–29` uses `open_sqlcipher` without a begin-event override; `connection.py:473–509` opens with `isolation_level=None`; `tests/integration/storage/conftest.py:24–42` uses that engine. A tiny in-memory SQLCipher/SQLAlchemy probe (not a suite or repository database) reproduced the exact transaction behavior: after `c.begin()`, DBAPI `in_transaction` was False; after DROP TRIGGER and rollback, trigger count remained 0. Command used `.venv/bin/python -c` with an in-memory engine, matching module/creator/autocommit configuration, a synthetic table/trigger, `tx=c.begin(); DROP TRIGGER; tx.rollback()` and metadata checks. Terminal `666ae4`, exit 0, exact output:

```text
dbapi_in_transaction_after_begin False
trigger_count_after_rollback 0
```

Fix both corruption scopes with an actual SQL BEGIN before destructive fixture SQL (or explicit reliable restoration), retain finally cleanup, and assert the removed rows/trigger or original household binding are restored afterward. A physical explicit transaction also keeps the trigger restoration transactional; do not change production connection behavior. The per-test temporary database limits blast radius, but does not satisfy the brief's guaranteed restoration requirement.

Current verdict: production remains Spec compliant/Quality approved; component acceptance still **changes requested for I3 only**. Author's final five focused passes/37 deselected (terminal `1f7c37`) and scoped statics (`c34842`) are acknowledged but do not test restoration. Source remains `639b0469097b49fd340d56de279fc8c0b7da9cf46685dae023a3dc31c64d1a4f`; reviewed test is `8624f9e7b3ca6b33633c5b3ecb0d49b495bc99a47c12b57d94fb9a770c71b409`. No suites rerun, no source/test/Git edits; only this report changed. Root owns corrected focused and later whole-increment gates.

## Final v3 closure — all Task 1 findings closed

Read the appended restoration report and cumulative exact v1-to-final v3 packet, focusing on the delta since reviewed v2. Both synthetic corruption scopes now use physical `BEGIN IMMEDIATE` and SQL `ROLLBACK`, followed by SQLAlchemy bookkeeping rollback. Foreign-key restoration is attempted in a nested finally for dangling-parent cases. Post-cleanup assertions prove both removed parent rows exist, the proposal's original foreign household is restored, the exact protective trigger SQL is restored, and foreign_keys remains enabled. This directly resolves I3 rather than relying on passing selector assertions alone.

Author first added those restoration assertions against the old fixture and recorded **3 failed, 39 deselected** (`b4b5b2`), then recorded **3 passed, 39 deselected**, scoped Ruff and format success after physical transaction correction (`2163d3`). Existing warning unchanged. No additional independent probe or suite was needed for this bounded closure.

Final Task 1 verdict: **Spec Compliant / Quality Approved**, I1/I2/I3 closed, no remaining findings. Source unchanged `639b0469097b49fd340d56de279fc8c0b7da9cf46685dae023a3dc31c64d1a4f`; final test `8c4339a6a922c9988e955019c3bc30bedd94b45b31bf4b2c4154ad8b1b4a3676` (root verification `b9d6da`). Root's final eleven-module gate `83894` and whole-increment acceptance remain separate; no installed/home claim follows. Only this review report was appended for Task 1.
