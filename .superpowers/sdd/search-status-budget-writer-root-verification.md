# Owned budget writer v2 — root verification

2026-09-23. Bounded source/offline proof only, not full Task3/Phase1 readiness.
Writer explicitly returned sole Python/SQL runtime with every handle terminal.
Root then ran the following fresh command on frozen v2:

```text
.venv/bin/pytest -q tests/integration/search/test_search_status_budget_writes.py tests/integration/search/test_search_status_budget_shell.py tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/storage/test_transaction_outcomes.py tests/integration/search/test_search_status_mutations.py --tb=short
```

40775, launch ea756b, terminal7783fa exit0:297 passed,1 inherited LangChain warning
in199.34s. Includes all79 owned budget writes,34 original-shell cases (both new
partial-entry cases),112 accepted status unit/bridge/outcome cases and72 repository
mutations. No future route draft was imported/collected. No skips or xfails.

Fresh root statics after40775 terminal:

```text
awk '{print $2}' .superpowers/sdd/search-status-budget-writer-implementation-v2-final.sha256 | xargs .venv/bin/ruff check
awk '{print $2}' .superpowers/sdd/search-status-budget-writer-implementation-v2-final.sha256 | xargs .venv/bin/ruff format --check
MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/services/budget/guard.py apps/core/src/tuntun_core/services/search/consent_budget.py apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py apps/core/src/tuntun_core/services/search/status_writes.py apps/core/src/tuntun_core/services/search/operation_handoff.py apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py
```

Ruff e75738 exit0 all18 clean; format a32fb6 exit0 all18 already formatted;
mypy768799 exit0 no issues7, inherited unused LocalAuthentication/Quartz/Security
config notes. One attempted orchestration script had a JavaScript parse error
before executing any command; the separate commands above are the actual checks.
Final f7d8d8 verified18/18 v2 manifest files and exact author/review/draft identities.
All root and writer runtime handles are now terminal; no process was restarted.

Root source evidence: full changed production/test contexts reviewed across
eb46fb/a34e27/159331/54a3d5/a03838/75c2ff/eca4a8, with I1 native proof e59a41,
full minimal correction36a1d6 and complete new test491a6e. Full author report
50e7fb, correctionb15407 and final updates/deferred failures857de1 were read.
Independent original review66929cd5 was fully read27c5a2; I1 rereview227abe10
C0/I0/M0 fully read aa34fd. No unaddressed important finding remains in this scope.

Author evidence complements—not replaces—fresh root proof: v1 combined603
(88228/df4132), full persistence62 including both257 paging cases34516/045cae,
native/storage+shell25018449/3a683e, genuine I1 RED97196/786dc5, fixture-only
expectation correction41336/5d202f and focused GREEN87757/5b28cf. V2 additional
run73236/e22582 was exit1:410passed39failed. All39 failures are observed deferred
workflow construction missing mandatory status, not accepted or concealed.
The exact command/common traceback/all39 IDs and output truncation disclosure
are preserved in search-status-budget-writer-implementation-v2-deferred-handoff-failures.md.
Root confirmed actual constructor mismatch b24d86. Combined73236 is NOT green.

V2 only changes guard recovery placement and two shell cases from v1; native
helpers and fixture/source kernel remain identical. Expensive persistence gate
is retained under the bounded no-repeat allowance, not claimed rerun. Full native
storage was included in v2's410 passes. Remaining direct caller inventory is
explicitly unrun except the39 handoff failures; no whole-search success inferred.

Frozen manifest71c13ec043abc2fb3ab677e6f4b80274ea26837e9ce055f50402ffa8eb66e90f;
full delta b600936bdd075262b1dc4ea22a8467c0d930ae407a487f49d443448756e5a008;
I1 delta6d3b58e2951d33b0e4399877fcfe8ed024e129003f65b90d74f6103a2dab471c;
author5e9b396a1555fa0ccf471bcb53b84530d82480b5a0d9feed53ea7f8fda66ea70;
I1 rereview227abe10313213d18e034cf2d2ab9bdc6de8463c3a13cb8708b636f2f96c870d.

No Git write, install, external access, installed DB, credentials, robot/VPN,
listener, process discovery/kill or cleanup occurred. Full objective remains active.
