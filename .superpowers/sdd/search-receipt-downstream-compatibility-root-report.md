# Receipt plumbing downstream compatibility checkpoint

ROOT verification, 2026-09-24. This extends the frozen 398-case / 15-module checkpoint without any additional Python change.

## Results

- Default-argument smoke: 21 passed in seven independent jobs. Full durable subject routes (3) and projections (12); five targeted functions contributed six cases across four other modules. No deselections within selected functions.
- Complete receipt integrity and financial drift modules: 12 + 8 = 20 passed.
- Complete receipt codec module, partitioned by all nine top-level functions with every parameter: 2 + 10 + 14 + 15 + 21 + 5 + 2 + 3 + 7 = 79 passed. All nine subprocesses exit 0, no unlaunched selectors or deselections. Terminal exec cell3121. Prehash0b84e7 and posthashbabc39 match.

These are 120 additional disjoint cases. Together with the accepted 398, the current scoped verification is **518 cases: 512 across 20 complete modules plus six cases from five selected functions in four partial modules**. This is not a full-project test result.

All jobs use the existing interpreter, isolated synthetic SQLCipher fixtures, a 180-second process-group bound, 512 MiB free-space guard, no bytecode/pytest cache, and unique /private/tmp scratch. One existing LangChain pending-deprecation warning occurs per run; some default smoke selections also report the existing provider_routes pytest assert-rewrite warning. No failure is hidden by deselection or warning suppression.

## Evidence

- search-receipt-default-smoke-terminal.json / search-receipt-default-smoke-source.sha256
- search-receipt-integrity-financial-terminal.json / search-receipt-integrity-financial-source.sha256
- search-receipt-codec-terminal.json / search-receipt-codec-source.sha256
- search-receipt-current-checkpoint-source.sha256 (the unchanged 23-path integration checkpoint)
- search-receipt-plumbing-remaining-coverage.md (remaining obligations)

Follow-up: complete receipt shells passed 13 cases (6993a3/session58743, 8.56s), and complete profile-search integrity passed 20 (f9ce5a/session50334, 16.72s). Both exit0; posthash9dce81 matches both sources and the unchanged 23-path checkpoint. Evidence: search-receipt-shell-profile-terminal.json and search-receipt-shell-profile-source.sha256. This adds 33 disjoint cases: the updated scoped total is **551: 545 across 22 complete modules plus six cases from five selected functions in four partial modules**. All these runtime sessions are terminal. Profile integrity reports the existing assert-rewrite warning in addition to the existing dependency warning.

## Still open

The complete ordinary receipts module subsequently ran in two jobs: the isolated positive ordinary-turn-close function failed both parameters (c10a83, 2.12s); all eight remaining top-level functions produced seven failures and one static-check pass (3941fb, 5.03s). All nine failures occur before test bodies in answer-shell _case while starting status: search_subject_binding_required, with the original additional cleanup-failure note. Full raw and pre/post-matched source evidence are search-receipts-downstream-baseline-terminal.json and its source manifest. No positive-cleanup oracle was changed and no implementation fix is yet claimed. This remains separate from the 551 accepted scoped cases.

Remaining direct-consumer modules/partial functions, broader transitive consumers, the five original positive native cleanup failures, borrowed-session qualification and authenticated terminal completion remain distinct. The borrowed plan R1 revision e8a47028 is source-only and under independent review; no Python release. Full Phase1, installed/hardware/home play, major audit/receipt/active-face decisions and release remain unfinished. No Git/dependency/installed/network/native-auth/robot/VPN changes or delivery ETA.
