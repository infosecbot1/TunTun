# Private bridge / actual handoff — root verification

2026-09-23. Fresh bounded verification, NOT implementation acceptance yet.
Independent source review is in progress. Full Task3/Phase1 and real production
source/workflow composition remain incomplete; no installed/home/release claim.

## Frozen inputs and provenance

Author explicitly handed runtime back after all retained handles terminated.
Final report3021af7a0f26a6dbca99fd81a0688e3751a34567d3a2540456efb70ce9bce02d
was root-read (original full body a0ae5a, final summary/tail eb5394).
Frozen manifest4a3f2c219266d582be24bbd23e9ad75e8992e6b23b007b51fe48e761cd5cba65
matched five files before root tests (eb5394) and afterward (c9f846).
Exact final-scoped.patch0788a93b5590500e566494b50205d0ab6964203026877767d1e1cb3fe51b58b6
was verified582f7f. This uses actual dirty-before handoff e6907c69, not an
invented HEAD diff; the unchanged existing handoff test is ea06d4f9.
Root read frozen actual operation_handoff.py completely (619fa5/ae3876).
Independent reviewer owns full patch/spec/quality evaluation under brief
0a22ab99a98af5547c41370e8d999417cb551fd58f4e12f106226ada22bf88e0.

## Fresh root runtime

Explicit authoritative cwd for all commands:
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

```sh
.venv/bin/pytest -q tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/storage/test_transaction_outcomes.py --tb=short --maxfail=1
```

41447 launched7c10f8, TERMINAL0cf90a exit0: **108 passed,1 warning in10.11s**.
No exclusions/deselections/skips; 71 new bridge/ownership plus37 original-UoW
outcome cases. This matches author final46747/93dffe 108pass11.48s, but is a
separate fresh root run of the frozen files. LangChainPendingDeprecationWarning
from langgraph checkpoint allowed_objects remains visible, not suppressed.

Only after root pytest terminated:

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/services/search/status_writes.py apps/core/src/tuntun_core/services/search/operation_handoff.py tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/search/test_search_operation_handoff.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/search/status_writes.py apps/core/src/tuntun_core/services/search/operation_handoff.py tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/search/test_search_operation_handoff.py
MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/services/search/status_writes.py apps/core/src/tuntun_core/services/search/operation_handoff.py
```

Ruff check f1ef81 TERMINALexit0, all checks passed. Format64417 started9253b4,
TERMINALeed1f8 exit0, five files formatted. Mypy83830 started59052c,
TERMINALe7cfe4 exit0, two sources clean; inherited unused LocalAuthentication,
Quartz and Security config notes remain disclosed.

Controller orchestration deviation: format64417 yielded, but root launched
mypy83830 before explicitly observing the format process terminal. Both exact
handles were then polled to exit0; no new process was started during that
observation. The two read-only static checks briefly overlapped; no Python/SQL
test or database gate overlapped. Do not describe this as fully serial static
execution. Future sequences must inspect each returned session before launch.

All root runtime handles41447/64417/83830 are now TERMINAL. Root retains sole
runtime authority; all workers are source-only. Git index freshly emptyc9f846.
No source edits, installations, external/installed credentials, robot, network,
process discovery/PID kill, or Git writes occurred in root verification.

## Explicit failing integration gate

Author ran unchanged full `test_search_operation_handoff.py` without bypasses:
4973 TERMINAL6a6ac5 exit1: **39 failed,4 passed,1 warning**. Baseline50710 was
43pass. Every current failure is missing required `status` at workflow.py795;
the exact output is implementation-facade-regression.txt (author SHAe8bf0072).
Root did not rerun this known unchanged-constructor failure. This is a real
nondeployable intermediate state and mandatory next composition work, not a
passing workflow, permitted skip or source-backed producer acceptance.

## Review and integration obligations

Synthetic probe/candidates establish mechanism only. Actual repository CAS,
financial source producers, successful terminal source/cleanup orchestration,
mandatory workflow/bootstrap same-epoch composition, genuine lifecycle/restart
owners and GateB remain required. Start replay must be separate genuine read-only
owner/repository verification, never a committed-token bind/claim replay.

Root raised a concrete late-close integration case: after finish releases lease,
close340–359 enters invocation-local _direct even when completion is pending.
Actual SearchRouteTurnLifecycle.close_turn553–559 opens a UoW. Async UoW268–292
can release writer lock before result-source release and exit_complete; SQL
serialization alone cannot prove drain. Root read both exact dependenciesc9f846.
Reviewer preliminary assessment places this in accepted contract§5/§6/§7's
mandatory genuine lifecycle preflight integration, not an implemented production
guarantee. Preserve a regression for late close during bound/incomplete finish
completion and ensure authorized outer preflight drains the original attempt
before ANY competing resource/source mutation UoW. Final review still pending.

Do not mark this package or full goal complete from these checks. Adjudicate the
independent report and any covering fixes/re-review before bounded acceptance;
then continue actual mutator/source/writer/owner/API/UI integration and all
installed/home/release obligations. Existing global holds remain unchanged.
