# Independent saved-execution audit: adjacent three-case migration

ACCEPT the saved bounded execution and preservation evidence. No discrepancy found. This audit read saved results and independently hashed current source; it did not rerun tests, imports, AST checks, lint, formatting or native operations.

## Exact selector accounting

`approval-adjacent-direct3.json` has exactly three distinct selectors, each appearing exactly once in its saved command:

1. Direct-memory `test_production_composition_shares_real_authentication_and_history_graph` — the one newly migrated direct case.
2. Producer `test_production_composition_shares_exact_signer_repository_and_factory` — existing composition regression.
3. Identity `test_task1_identity_services_container_composes_without_provider_workers` — existing services-only regression.

`approval-adjacent-final5.json` has exactly five distinct selectors. Its first three exactly equal direct3, and its only additions are snapshot `test_empty_household_two_stage_snapshot_is_exact_and_rollback_only` and `test_called_action_and_memory_stage_transfer_exact_typed_scalars`. Every selector appears exactly once in that command. Current decorators give one indirect fixture parameter per selected definition: guest services-only inputs for direct, producer and both snapshots; identity services-only inputs for the identity regression. Thus the final accounting is one direct + two snapshot + two regression cases = five, with three newly migrated cases. Direct3 is a strict subset; its three passes must not be added to final5 as eight unique cases.

## Saved terminal evidence and warnings

The direct3 launch records session 2183, then terminal chunk `297ec6`, exit 0, `3 passed, 2 warnings in 2.64s`. Final5 records session 11683, then terminal chunk `b82086`, exit 0, `5 passed, 2 warnings in 6.12s`. Both saved commands use the 180-second child supervisor, 512 MiB scratch-space launch floor, isolated process session with kill-and-reap on supervisor failure, no bytecode/cache, and separate `/private/tmp/tuntun-direct-composition.SPfLAR/direct3` and `/private/tmp/tuntun-direct-composition.SPfLAR/adjacent5` base directories. The terminal records show completed success, not just launch or interim dots.

Both runs report the same two warnings: LangChainPendingDeprecationWarning concerning future `allowed_objects` defaults, and PytestAssertRewriteWarning that already-imported `tests.owner_lockout_support` cannot be rewritten. These are warnings, not failures, and the saved summaries retain them. They do not justify a warning-free claim. These records do not independently establish absence of unrelated concurrent processes; the bounded execution claim is based on the saved commands and terminal results.

## Saved static checks

Direct static evidence records AST exit 0 with eight original assertions, original body exact and 41 unchanged nonimport nodes, pinned to current direct source `52abd2e225d7ae8d5ab86244735f5726c987819384eb828f24e6fcd1fce098a5`. Ruff and format checks both exit 0.

Snapshot evidence correctly retains its initial format failure: AST and Ruff passed at `951be8ee...`, but initial format check exited 1 for spacing near `_accepted_snapshot_read`. The final checks supersede that formatting state: AST exit 0 reports assertion counts [5, 15], normalized original bodies exact, reader callbacks/finally exact and 38 unchanged nonimport nodes; Ruff and format both exit 0. The final AST pin is current snapshot source `c6bd6da06cd46ba55f0b34bf0be2ceabb3224419bf1b742e28400fb0c022a493`. The evidence supports final static success, not a claim that every initial check passed.

This audit inspected the saved static output and its matching current hashes; it did not independently execute or review the verifier programs. Semantic applied-source reviews remain separate artifacts.

## Fresh 88-file preservation check

Independently parsed `approval-adjacent-final88-pins.json` with read-only JavaScript, recomputed SHA-256 for every listed current file, and compared maps. Both maps have exactly 88 identical path keys. All 88 fresh hashes match the saved after map. Exactly two before/after differences exist, matching its declared deltas:

- Direct-memory history tests: `5cd8d2ef51c9e6a7fe23b11570806dc1ac3466c3086d91280ee74d27f38c20ab` to `52abd2e225d7ae8d5ab86244735f5726c987819384eb828f24e6fcd1fce098a5`.
- Approval snapshots tests: `5a6fbbcb6c8b976d710376b1c416b910908063896c7d6b6a7b50a239ea2dc356` to `c6bd6da06cd46ba55f0b34bf0be2ceabb3224419bf1b742e28400fb0c022a493`.

The other 86 entries are unchanged. In particular producer remains `7b3bc4fa...`, support `17f33038...`, custody `329785fb...`, shared legacy child `ae043d51...`, and listed production files remain at their saved baseline values. This is preservation of the specified 88-file set, not a workspace-wide assertion that only two files changed.

## Audited artifact pins and claim boundary

- direct3: `3b823475959f3b9be4495e42a7b87bcd5d97fe9590f9188e8a0c19f51ccdf1b7`
- direct-static: `a16826ef519548ea836ce410cf504c6215670075b3103d0eb8d4803d6e63671a`
- snapshot-static: `66c8a866605b331b2dc576a5d2def77bf589b5eea2f78720a8c1157eb6fefe77`
- final5: `7b83d5f500e77b70b5c6952dc7de3109efb2379f8686cdf853e8d72f09820d90`
- final88-pins: `0fcfe570380008224772341506ece420a70cd4b7782704528af063f4ea8b16fb`

Reviewer performed shell reads/hashes, read-only JavaScript JSON/selector/hash comparison, and this Markdown edit only. No rerun, Python/import/static/native execution, Git write or source edit occurred. Acceptance is limited to saved completed execution for these five unique selected cases and fresh preservation consistency. It does not establish the rest of either test module, future ordinary snapshot migrations, provider execution, installed authorization, full HTTP runtime, home deployment or hardware readiness.
