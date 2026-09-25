# ROOT neutral recovery-record verification

2026-09-24. Implemented the full planned neutral record module (all five explicit source blocks), preserving the already accepted finish-proof source and tests. This is a verified pure record layer, not connected recovery or home-delivery completion.

## Current source and independent review

- New `apps/core/src/tuntun_core/services/auth/owner_lockout_records.py`: `ceb067e35ddc56a023995a3be467f77a59b6864f8c7d9bb8b788c7971954595a` (1173 lines).
- Frozen main `a7e728f0`; exact blocks:1057–1589 strict payloads/authenticator/capacity;1688–1947 aggregate/row loader;1967–2008 admitted provenance projection;2537–2630 snapshot/receipt links;2649–2708 historical qualification/login reader.
- ROOT full targeted reads include all five blocks. Assembly audit `acc63c33` fully read; independent actual-source review `0e45595a6acc5da77be2652e2521caa1eef46667a80866ef9ef1fe695760eb1a` fully read, no open P1/P2.
- Packets: `owner-lockout-records-assembly-source.json` has exact five blocks and consolidated assembly; `-typing-source.json` has whole before/planned after and exact17 changes; `-current-source.json` has current bytes.
- Current tests remain `68a660c7` and `bca2943e`; accepted proof production47e689/testad486 rehashed unchanged, no rerun or duplicate obsolete proof tests.

## Execution and static evidence

1. Before implementation dc4d0d/session86868 ->5b5bc3 exit2: two expected missing-module collection errors, one known upstream warning,0.87s. Saved `owner-lockout-records-prerequisite-red.json`. This is prerequisite evidence, **not behavioral security RED**. Selected modules are pure; no native fixture/SQLCipher/UoW was selected.
2. Assembled all five blocks/imports. Initial formatted ASTc9c939 exit0 equals plan assembly exactly after import consolidation. Initial sourcec150cbe8. First40 tests3c8cf5/session10152 ->82e099 exit0:40passed,1known warning,4.23s. That command omitted explicit basetemp; no selected test requests a temporary/native fixture. Its actual command is saved, not retroactively represented as using the separately allocated unused scratch directory.
3. First strict mypy2361b5/session26709 ->d20e5f exit1:27 typing errors in draft signatures/raw mapped fields. Ruff2e9159 found2 style errors. No runtime defect was inferred from those typing/style errors.
4. Made17 bounded changes: Self/Iterable annotations, PEP695 generic annotations, raw parse parameter object (unchanged exact-bytes rejection), equivalent literal28-column tuple, and explicit `OwnerLockoutRun.model_validate(..., strict=True)` for the same raw/parsed field expressions. No cast, permissive fallback, ignored error or parser weakening. An initial out-of-order patch failed atomically; c150 source verified unchanged before applying ordered hunks.
5. AST740979 exit0: typed/current equals exact authored delta plan;28 column values/order and every model field expression preserved. Strict Pydantic config, scalar checks and MAC/linkage bodies unchanged.
6. Current GREEN82e8be/session19785 ->1da4a7 exit0: **40passed**,1known LangChain warning,5.34s. Raw `owner-lockout-records-green.json`; unique scratch `/private/tmp/tuntun-lockout-records-green.xdf9Jx`.
7. Current strict mypyd5aec7/session48652 ->c4d39a exit0, one production file. Existing unused LocalAuthentication/Quartz/Security config notes. Raw `owner-lockout-records-types-green.json`; isolated cache `/private/tmp/tuntun-lockout-records-types.CTAHsR`.
8. Current adapter-dependency contractsdf595e/session9467 ->19c86a exit0: **2passed**,1known warning,2.19s; raw `owner-lockout-records-contract.json`. Includes actual whole domain/services/workflows scan with the new module, plus detector control. No native operations.
9. Ruff487a5a exit0; format4c5ae3 exit0; diff whitespace d6b824 exit0. All ROOT process sessions terminal. Runtime retained existing180-second process-group bound and512MiB guard, no bytecode/cache (mypy has isolated cache). No installs/Git writes/network/native credentials/installed DB/hardware/VPN operations.

Forty pure cases are distinct; first/current repeats do not add to80. Two dependency contracts are separate. Do not claim these cover actual authenticated installation, SQL-backed membership/capacity, original custody, final committer, or genuine login qualification. All those existing finite integration gates remain required.

## Next composition and concrete audit finding

ROOT fully read live-guard assembly audit `bea5968b`: exact Task1 marker/readers and Task2 guard placements still match current APIs. Its one concrete no-claim completed-receipt issue is actionable: current accepted-history helper returns None for both valid evidence and legacy absent evidence, so its success alone cannot identify the original grant. Do not unconditionally bypass live consumption or catch broad PermissionError.

The bounded amendment4f8ce7de has now been implemented and independently reviewed137f9c50: return actual validated original grant UUID only after existing history checks; preserve None for genuine legacy absence. Exact original uses actual durable acceptance; absent/different retains live consumption; corrupt history always denies. Genuine RED3fail9pass became focused12GREEN and affected161GREEN (overlapping), strict type checking clean. See owner-lockout-no-claim-root-verification.md. The local-grant strict reader/guard unit also passed5realconsumer+4compat checks; see owner-lockout-local-grant-root-verification.md. Other Task1 reader/Task2 guard/repository/scope/committer/support work remains; accepted records are not a reason to shrink the goal.

Previous retention7/schema23 and19 staged terminal/scope tests remain intact. Use shared custody830098bf, preserve partial local-grant fixture, and keep explicit pre-effect version-overflow check in the committer (not in records). All original finite test bodies already exist. GoalACTIVE; this turn is concrete verified progress.
