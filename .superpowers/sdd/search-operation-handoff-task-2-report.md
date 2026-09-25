# Task 2: production wiring and actual engine handoff

2026-09-21. Implementation complete in the four assigned Python files; independent
review and connected acceptance remain root-owned. No commits, Git writes,
installs, network/listeners, hardware, providers, credentials, installed database
or home commissioning were used. SQLCipher tests use the existing private
temporary database fixture and synthetic keys. No Task1 file was edited by this
agent. Existing unrelated dirty work was preserved; whole-baseline hash audit
remains root-owned.

## Changes and actual evidence

- The sole production `ControlledSearchWorkflow` constructor receives the exact
  `self.core.operations` tracker, with a typing cast because CoreContainer still
  declares that field optional for other construction paths. The actual facade
  constructor enforces the exact required tracker type. There is no optional
  search mode. A synchronous resolver captures the existing SessionManager once,
  returning its actual active admission or rejecting missing/wrong-turn access.
- The actual `compose_controlled_search` production composition witness now uses
  a real tracker shared with its real coordinator, checks tracker identity and
  same-admission object identity, and calls actual decide with missing/wrong-turn
  admission. Forbidden SQL/identity/provider/HEAD leaves and empty secret reads
  remain intact. Existing first-pass breaker controls were preserved.
- LangGraph ownership changed only to published controlled plan OR started
  decision with branch still None. Completed no-web/offline controls run actual
  facade, graph and wrapper, hold after actual graph completion, then invoke
  explicit cancel: started remains True but no search close occurs.
- The new suite uses actual build_workflow, both engines, ContractConversationWorkflow,
  SessionManager, TurnCoordinator, PrivacyOperationTracker, actual facade,
  TwoPassSearchOrchestrator, SourceGate/normalizer, and actual citation registry.
  Completed audio uses BoundedCompletedTurnAudio and PersistentTurnAudioClaims
  on private temporary SQLCipher. Ports.finish only observes media cleanup;
  actual wrapper finalization owns manager.finish.
- Both success cases prove actual lease.finish_body precedes manager.finish;
  completed outcome, zero cleanup reason codes, inactive session, IDLE coordinator,
  zero tracked attempts, closed audio, no baseline route events, real issued
  citation ID/marker path and a real synthetic pinned HEAD inspection all hold.
  Later actual facade close with no active admission dismisses that same citation
  without another lease finish.
- Eight session-cancellation cases cover prepare, actual pending-plan consumption
  gap, first-pass search, and receipt recording for both engines. All return the
  actual public wrapper's cancelled outcome. Producer-finally events are terminal
  before completion. Receipt cases inspect the issued citation before cancellation
  and reject it after real orchestrator/facade cleanup.
- Two repeated wrapper-cancellation cases hold an independent forwarding gate
  before the actual route lifecycle cleanup. Producer finally has ended; repeated
  cancellation cannot finish wrapper/session while actual cleanup is held. Gates
  are released independently, actual route terminal is observed, owners are joined,
  and original public output is cancelled.
- The explicit LangGraph cancel case independently holds real prepare before a
  plan exists. Real close begins but cancel and public run stay pending until the
  test releases prepare naturally. No close sets that gate. The terminal wrapper
  outcome is failed (private closed-operation rejection), with no search request.

All gated tests release gates and gather owned Tasks before fixture/database
teardown. There are 15 new engine cases. No branching-test change was needed.

## Genuine RED, corrections, GREEN

Commands run from the assigned worktree using its existing `.venv`:

```sh
.venv/bin/python -m pytest -q tests/integration/api/test_guest_bootstrap.py::test_production_container_composes_controlled_search_runtime_and_installs_routes
```

Before production injection: exit 1, **1 failed** at the real constructor:
`TypeError: ControlledSearchWorkflow.__init__() missing 2 required keyword-only arguments: 'operations' and 'resolve_admission'`.
After injection and correcting the new synthetic ProviderTurnContext's required
two-message shape/hash: exit 0, **1 passed, 1 warning in 0.65s**.

```sh
.venv/bin/python -m pytest -q tests/integration/search/test_search_operation_engine_handoff.py::test_langgraph_explicit_cancel_joins_real_prepare_before_plan
```

Before predicate edit: exit 1, **1 failed, 1 warning in 0.81s** at
`assert close_entered.is_set(), "in-progress decision must request real facade close"`.
Explicit cancel returned without requesting close while real prepare was still
independently held. Finally released the gate and joined the real owners.

Intermediate full-harness diagnostics were not counted as production RED:
the imported composition fake-authorizer claim expires after 20 s while its route
expires after 30 s. The actual orchestrator correctly rejected that mismatched
fixture. A local test authorizer forwarder aligns the synthetic claim to the
issued route's 30 s expiry. No orchestrator validation was weakened. An added
citation count assertion initially called its property as a method; corrected
locally. Both success cases then execute actual search and reasoning.

Task1's in-progress lifecycle fence initially raised PermissionError, which the
real wrapper classified as denied. This was reported to its owner, who changed
the content-free private closed-operation rejection to RuntimeError. Task2 never
replaced the facade or edited the dependency. Frozen dependency hashes below
include that fix. The expected explicit-cancel failed outcome is now verified.

## Covering verification

```sh
.venv/bin/python -m pytest -q tests/integration/search/test_search_operation_engine_handoff.py tests/integration/search/test_search_workflow_branching.py tests/integration/search/test_controlled_search_workflow_composition.py tests/integration/api/test_guest_bootstrap.py tests/integration/test_personalized_conversation_workflow.py tests/contract/test_conversation_workflow_adapter.py tests/unit/workflows
```

Initial combined run: exit 0, **138 passed, 1 warning in 7.35s**. The warning is
the existing LangChainPendingDeprecationWarning about the future `allowed_objects`
default. Final post-Task1-freeze covering run of the same command: exit 0,
**138 passed, 1 warning in 4.57s**, including all 15 new engine cases.

```sh
.venv/bin/python -m ruff format apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/workflows/langgraph_adapter.py tests/integration/api/test_guest_bootstrap.py tests/integration/search/test_search_operation_engine_handoff.py
.venv/bin/python -m ruff check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/workflows/langgraph_adapter.py tests/integration/api/test_guest_bootstrap.py tests/integration/search/test_search_operation_engine_handoff.py
.venv/bin/python -m ruff format --check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/workflows/langgraph_adapter.py tests/integration/api/test_guest_bootstrap.py tests/integration/search/test_search_operation_engine_handoff.py
.venv/bin/python -m mypy --strict --follow-imports=silent apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/workflows/langgraph_adapter.py
git diff --check -- apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/workflows/langgraph_adapter.py tests/integration/api/test_guest_bootstrap.py
```

Ruff: exit 0, `All checks passed!`; format check exit 0, `4 files already formatted`.
Strict mypy: exit 0, `Success: no issues found in 2 source files`, with existing
unused LocalAuthentication config note. Scoped diffcheck: exit 0, empty output.
Initial mypy correctly rejected CoreContainer's optional annotation; the typing
cast described above preserves the actual constructor's exact runtime check.

## Frozen SHA256

```text
a41f66841aeeaf7797e0b4f1d7df3ccd0f797a2cb6b12eda6c4d013239ff253c  apps/core/src/tuntun_core/bootstrap/container.py
3a2a3ecd01cd2d9db878c4062301f24707fcfd0cb2a5daa9917c13f7dd74676e  apps/core/src/tuntun_core/workflows/langgraph_adapter.py
57548274efc254863dc10bdddaa5294dd56427d9635cb78ca432f9da4f31772d  tests/integration/api/test_guest_bootstrap.py
e59a652cb2b58d1379882b983739489eee32c8537f2109fe3d857d9c7079c05d  tests/integration/search/test_search_operation_engine_handoff.py
805083a59856bc32f66a6cd3365541b6e53b43a483d1af40b2a0d0e51c72ee8f  apps/core/src/tuntun_core/services/search/workflow.py
e6907c696612d41dc72df0ee2b5b4b28f0f37fc9bb47998af89f260e9af9f0d3  apps/core/src/tuntun_core/services/search/operation_handoff.py
```

Last two hashes are frozen Task1 dependencies, read only by Task2.

## Limits and review handoff

Synthetic policy/authorizer/provider/reasoner/receipt/HEAD leaves isolate this
ownership witness; route lifecycle is real on an empty temporary route database.
The real BudgetGuard handles actual coordinator reconciliation, but this suite
does not claim SQL reservation/consent/provider transport success. Task3 owns the
actual late SQL reservation witness. No outbox-worker drain is inferred from route
close. Tracker(None) supplies no native reopening, enrollment, global privacy or
home-readiness qualification. Engine deadlines and public DTO/graph schema are
unchanged. Independent review requested from root; no new product authority.
