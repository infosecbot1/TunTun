# Closed observation final review correction

Read .superpowers/sdd/closed-operation-observation-final-review-v1.md completely.
Resolve I1 and M1 in tests/unit/privacy/test_closed_operation_observation.py only.
Root main-read all sites and reproduced I1, so no design ambiguity remains.
No production source, SQL witness, unrelated tests or formal docs changes.

I1: unconditional explicit task cancel/join on every exceptional test exit at
body, retirement, mixed capacity, timeout/cancel, ordinary close and threaded
transition cases. Resolve retained HookedFuture on error too. Keep parent lease
operations correct and retain genuine normal-path assertions. Keep existing
late-child finally. Avoid introducing a broad test fixture/helper framework.
Preserve primary failures; do not increase deadlines or change production code.

Root RED: PYTHONPATH=. .venv/bin/python .superpowers/sdd/closed_observation_cleanup_probe.py
terminal chunk0bedf4 exit1: owned=2,still_live_after_test=2, then diagnostic joins
both before raising its assertion. Run SAME probe after fix; expected zero live
waiters and exit0. This is test-harness RED/GREEN, not production RED/GREEN.
Add a comparable focused early-exit probe only if needed for your cleanup choice.

M1: add a real retained child Task which waits on an explicit Event, is retained
by the lease before lexical finish, then after native close invokes both
drain.require_not_joining(asyncio.current_task()) and drain.wait; both must reject
operation_self_join with no waiter slot used. After child terminal and tracker
callback processing, actual proof must succeed. Finally join every started task.
This is first-green coverage of existing source; report it honestly.

Run focused file and same task1 covering set once after all edits:
.venv/bin/pytest -q tests/unit/privacy/test_closed_operation_observation.py
.venv/bin/pytest -q tests/unit/privacy/test_closed_operation_observation.py tests/unit/privacy/test_operation_lifetime.py tests/unit/privacy/test_authority_store.py tests/integration/test_provider_operation_drain.py tests/integration/test_ptt_execution_lifetime.py tests/integration/search/test_search_operation_handoff.py --junitxml=.superpowers/sdd/closed-operation-observation-final-fix-covering.xml
.venv/bin/ruff check tests/unit/privacy/test_closed_operation_observation.py
.venv/bin/ruff format --check tests/unit/privacy/test_closed_operation_observation.py
git diff --check

Full report .superpowers/sdd/closed-operation-observation-final-fix-report.md:
edits, actual RED/GREEN/first-green evidence, commands/results/warnings, final hash,
all live handles or terminal status. Source must stay d3c51a0cccee85416a479aab6256eb7bfbaf7f021aec91a85abb1ac3a221de9d.

Unrelated natural root-v3 search join failure remains unresolved; don't claim this
fix explains it. No Git/index/HEAD writes, installs/dependencies, network/listener/
browser/SSH/VPN/Reachy/provider/recording/installedDB/Keychain/credentials. Only
existing offline synthetic/native fixtures and apply_patch edits allowed. Other
agents write separate next-design docs; leave them unchanged. Return concise status.
