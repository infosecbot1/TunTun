# Turn cancellation drain root verification

## Acceptance

Accepted2026-09-21 SOURCE/OFFLINE/uncommitted. Both task reviews and fresh final
integrated review Approved; no Critical/Important/new actionableMinor. All named
unchanged-owner obligations checked by root and finalreview. Root337test terminal
gate and three-file statics below cover exact reviewed source/test bytes. All373
prior dirty paths unchanged,5newdirty=378,HEADsame,indexempty. No source changes
after test/review; final-v2 only12checkboxes closes5spec and7plan acceptance items.
FullPhase1/home/globalprivacy goal remains active; ownerreads13/19unchanged.
Final-v2 verification terminal:all5currenthashesmatch;3source/testhashes equal
reviewed/testedv1. Reverting exactly12checkboxes in2doc strings reproduces their
v1SHA256 hashes, proving no other doc drift. Freshpreservationaudit unchanged.

## Root final gate — terminal

Root69742 terminal exit0:337passed,1 inherited LangGraph warning,21.99s.
JUnit independently parsed337tests/0failures/errors/skips. Root29296 statics
terminal: Ruff check/format3files, strict mypy1source pass; inherited unused
platform-override note. Diffcheck clean. Preservation:all373prior dirty paths
byte-unchanged,5newly dirty,total378; HEADunchanged,indexempty.
All5 current final-v1 hashes independently verified. Allroot processes terminal;
do not restart69742. IndependentTask2Approved; Task1/final reviews still pending.

Command:
```text
.venv/bin/pytest tests/integration/test_turn_cancellation.py tests/integration/budget/test_turn_cancellation_drain.py tests/integration/budget/test_expiry_reconciliation.py tests/integration/test_session_exclusivity.py tests/integration/test_turn_lifecycle.py tests/integration/test_live_voice_sql_sessions.py tests/integration/providers/test_attempt_runner.py tests/unit/budget/test_privacy_reconciliation.py tests/unit/reachy/test_stop_loop.py tests/unit/poc/test_openai_poc_voice.py tests/e2e/test_privacy_interrupt.py tests/integration/api/test_guest_bootstrap.py tests/integration/test_installed_guest_context_lifecycle.py -q --tb=short --junitxml=.superpowers/sdd/privacy-turn-drain-root-final-v1.xml
```

These13suites cover actual coordinator callers/session/stop/voice/privacy and
durable budget/restart/attempt paths. They do not prove real transport/global
quiescence or resolve the separate earlier unexplained installed Guest PTT timeout.
No production timeout relaxed. Task1's baseline formatter defect was mechanically
corrected with AST equality evidence in its report; root gates cover formatted bytes.

2026-09-21. In progress, no acceptance yet. Root verified linked worktree,
f779ee813929fdcf142d4adc681d2704c83f3a09 HEAD and empty index. Previous turn was
actual audit implementation/review/test progress. No Git or live operations.

Baseline373 captured before edits. Root2924 terminal47passed1 inherited LangGraph
pending-deprecation warning0.32s on tests/integration/test_turn_cancellation.py.

## Real SQL RED

Root50202 terminal1failed1warning0.57s. Test uses actual BudgetGuard reserve and
reconcile, migrated private SQLCipher plus actual async UoW. No manual rows or
invented coordinator attempt proofs; physical Reachy port synthetic only.
The test commits a real reservation during admitted tracked cleanup, after the
old early reconciliation already finished. The intermediate reserved/not_claimed
row and exact canonical durable turn binding were observed, with zero calls and
zero charges. Final scan observed nonterminal work and left the reservation open.

Source/API self-review corrected a latent test assertion: tracked_attempts returns
frozenset, not tuple. Before implementation, source check also corrected plan's
terminal transport_phase: real release changes not_claimed to finished. Neither
correction changes the required behavior or production code.

Root57774 reran unchanged source after these test-only corrections:
`.venv/bin/pytest tests/integration/budget/test_turn_cancellation_drain.py -vv --tb=short`
terminal1failed1warning0.64s. Full assertion output:
`([False], ('reserved', 'not_claimed')) != ([True], ('released', 'finished'))`.
This is behavioral durable RED, not missing API/fixture error. Event gates are
released in finally and both task/cancellation awaited with bounded protection.
Ruff and format new file passed. Root authorized Task1 production only after this
RED; worker independently observed ordering, empty-join and stubborn-scan RED.

## Verification scope

Registered coordinator tasks only, not global/PTT/search/detached quiescence.
No physical safety, installed runtime, provider network or home-readiness claim.
No production timeout setting is changed; SQL regression has a fixture-local
5-second tracked join allowance to accommodate database reads while gates held.

Task1 source now available after reported50-test GREEN; root Task2 GREEN, independent
reviews, combined gates, preservation and acceptance still pending.
