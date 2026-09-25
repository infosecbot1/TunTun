# ROOT witness test-only baseline

2026-09-24. Core review cfbf93e9 (full08cd3a) approved only witness test staging/RED; production remains unchanged and coherent native/reuse review is pending.

New source: tests/integration/search/test_search_status_receipt_witness.py f910b5ddfe4a308ed31f19fd4cf67e9d1fcbb51d49406fb984a62a1cbc99076e. AST equals current plan ca5c518f plus formatting (c75670). Ruff b8d04a and format8dd2b7 passed. Only this Python source was created this turn; no existing production/test Python source changed.

## Actual runtime chronology

- Initial source9d15241d, mechanical format0a6b87/session94171/1a741f exit0 ->c499223b. Ruffc6d382 then2f5059 pass. Formatting was observed terminal before full diagnostic repeated baseline. First15 launch e62f67/session23615 terminal5aaeb4 exit1,15fail2warnings17.31s; poll output truncated. Partial raw57b7936c retained, no full diagnostic claim.
- Full frozen c499 diagnostic c8e40e/session93519/c000c8 exit1,15fail2warnings16.06s; rawa36c4fba. Thirteen ordinary target failures: absent slot/attempt witness. Two child launch setup failures: pytest imports the test under short __name__, so python -m cannot find it. These two were NOT target RED.
- ROOT corrected explicit child module constant and moved fixture-function imports local to child; plan synchronized. No production edit, no fabricated outcome or skipped test. Sourcef910b5dd/planca5c518f.
- Corrected15 launch63d09a/session28586/eb8b63 exit1,15fail1knownLangChainwarning22.01s; raw16a9dd17b1e41115a4ff9bd4c61be588d59f4419f00c3d359cfbeff6c762302a. All15 are missing-feature RED:13 ordinary absentwitnessfields; unknownchild now reaches actual driverUNKNOWN then absentattemptwitness; missinghookchild raisesbecause actual producer hookisabsent. Bothchildren exit1 and emit async-generator shutdown error noise after early missing-feature failures. This is NOT passing custody/normal-child-exit evidence. GREEN must eliminate those errors and prove intended terminal/custody assertions.

No counts are additive across repeats. No skipped/xfail/collectionerror/timeout/kill, no UNKNOWN recovery claim. The new tests cannot pass until the actual integrated witness/close/completion implementation exists; this baseline does not independently exercise every future close/replacement failure assertion.

## Protected state and next gates

Eight exact beforeimages saved with apply_patch under .superpowers/sdd/receipt-completion-before, hashes832fb3 match current named baselines. Production five unchangedb0d745; indexempty6d9925. Latest disk23202328KiB. All ROOT runtime terminal and three RED session stores null; format sessionterminal as above. No Git/install/network/native/installedDB/auth/robot/VPN/deletion.

Native fault plan029965fe (805lines) ROOTfullyread6b6b10/b087d0/663f14/391dda, source reviewer owner_lockout_persistence_design running (former pendinginit now assigned ONLY nativeplan review). Reuse testplan in progress under receipt_completion_answer_migration_plan, brief13004cdc. Need review exact fault per-boundary call counts/full native outcomes and current/index SQL truth for committed/UNKNOWN faultcases; reviewer has concrete P2 under review. No native/reuse Python files or production released yet.

Existing UNKNOWN73 finalacceptedb815be80 and ordinary-close2 REDfc14636d remain separate historical/current baselines; not rerun for status. Goal active and incomplete. No home/Phase1/release completion or ETA.
