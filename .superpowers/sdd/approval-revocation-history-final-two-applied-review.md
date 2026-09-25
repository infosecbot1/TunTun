# Approval revocation-history final-two applied review

## Verdict

- **SPEC: PASS.** The applied source implements accepted proposal `9567d516f8e4fa550e9064f21fc3c447030a0896dff9428fb37dbeab87178b4a` for the final two one-case definitions.
- **QUALITY: PASS.** No blocking or advisory source-quality findings.

## Independent findings

The complete diff from frozen before-image `96ddd9480bf881911c4a7e557dae7d659f6d020cdd46858fae2bc8fd3a47c5b8` to applied source `da338bc547bed233bfc98508988b6540e3a821dc1e2975c6694869afe9a55423` is limited to one local transaction-level foreign-owner helper, the two complete definition replacements with singleton indirect cases, and removal of the now-unused `_seed_owner_authority` import. The other five tests, all existing helpers, plugin/fixture re-exports, classes, and remaining imports are unchanged. The module remains seven definitions/19 cases: 11 native cases and eight pre-SQL validation cases.

`_accepted_seed_foreign_owner_in_tx` preserves the original seed exactly at the transaction boundary: four fresh UUIDs; five INSERTs in household, device, session, subject, current-owner order; fixed `2026-09-04 21:30 UTC` through `utc_storage`; generation seven at both authority sites; and the original household/subject/session return order. Only detached UUIDs return, while the device UUID remains persisted. No result, row, cursor, connection, transaction, engine, UoW, factory, or authority object escapes. The shared seed definition is untouched; only this target's obsolete import is removed.

The scope/generation/status case retains original staging order and generations, actorless selection, peer and foreign-household setup, excluded tuple, and baseline timing. The peer subject insert and foreign five-row seed each run in their own owned original and commit before dependent staging. The main configure, receipt storage/transition, snapshots, closure write, and current-authority admission check remain one owned transaction with unconditional rollback. All original source/request byte equality, exact closure membership, cause/actor/time/commitment, excluded membership, pending status, narrow `PermissionError` match, and complete post-rollback baseline oracles remain in lexical execution order.

The production-builder case retains the exact credential INSERT columns and values, real commit, evidence/authentication baselines, production handler lookup, revoke arguments, mutation/readback interval, closure key/commitment/time assertions, credential revocation assertion, rollback, and separate full evidence/authentication restoration checks. Its credential callback returns `None`; each `.one()` row is converted to a tuple inside `run_sync`. The actual production handler, signer, repository, factory, and authority are not substituted.

Both cases create one accepted full production, use one canonical exercise, allocate every direct original on that worker, and finish with custody observation. The seven explicit originals preserve the intended commit or rollback boundaries. No new worker, factory, engine access, facade, authority, lifecycle primitive, timeout, retry, cleanup rule, or production capability is introduced.

Saved static chunk `fd0bc1` exited `0` and reports exact three proposal AST blocks, the two original main transaction bodies, 14 assertions, one raises scope, all seven SQL calls, exact foreign UUID/INSERT/fixed-time/generation/return semantics, five other tests/all helpers unchanged, and only the unused seed import removed. Ruff and format checks pass.

The recorded initial verifier failure at chunk `6f3249` is not an implementation defect: it compared assertions in breadth-first `ast.walk` order, which changed when owned read contexts added nesting. The corrected verifier compares lexical source order and passes without an implementation change; direct source inspection confirms the original assertion sequence is preserved.

This review used frozen/current source, complete diff, proposal/review, hashes, and saved static evidence only. It makes no collection or runtime claim; ROOT retains the native focus5 and full171 execution gates.
