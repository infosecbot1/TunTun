# CW02 Workflow Composition Checkpoint Report

Branch: `feat/cw02-workflow-composition`
Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/cw02-workflow-composition`

## Scope Completed

- Inspected the existing intentional diff, including the untracked `tests/integration/search/test_search_workflow_branching.py` file.
- Removed the newly added restrictive `apps/core/src/tuntun_core/workflows/conversation.py` `__all__`; other workflow modules have allowlists, but this module did not previously have one and adding one would unnecessarily narrow existing import surface.
- Preserved the existing CW02-WF1 branch composition behavior:
  - `decide_web_mode` is before ordinary `authorize_provider_egress`.
  - baseline/no-web still runs the existing provider egress and generation path.
  - controlled search skips the baseline reasoning route and sends only the controlled answer to synthesis/play.
  - `OFFLINE_ONLY` returns an offline outcome before cloud generation, TTS, or playback.
  - branch state remains in ephemeral context only, not `GraphState`.
- Added a strict TDD regression for `LinearConversationEngine` proving controlled-search `close_turn` completes exactly once even if the engine task is cancelled again while cleanup is blocked.
- Implemented the smallest linear cleanup hardening: `close_turn` now runs as an owned shielded task and the engine keeps awaiting it through repeated cancellation while preserving the original `CancelledError`.

## TDD Evidence

### RED

Initial sandboxed command:

```bash
uv run pytest tests/integration/search/test_search_workflow_branching.py::test_linear_controlled_search_close_turn_survives_repeated_task_cancellation -q
```

Result: exit 2 before test execution because the sandbox denied uv cache access under `/Users/smishra9/.cache/uv`.

Escalated same command:

```bash
uv run pytest tests/integration/search/test_search_workflow_branching.py::test_linear_controlled_search_close_turn_survives_repeated_task_cancellation -q
```

Result: expected RED, exit 1. Failure was the intended behavior gap:

```text
assert search.close_cancelled_count == 0
E       assert 1 == 0
```

The failure proved the test caught `close_turn` being cancelled by a second cancellation during blocked cleanup.

### GREEN

After production change, focused single-test command:

```bash
uv run pytest tests/integration/search/test_search_workflow_branching.py::test_linear_controlled_search_close_turn_survives_repeated_task_cancellation -q
```

Result: exit 0, `1 passed, 1 warning in 0.15s`.

Focused workflow-composition file command:

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run pytest tests/integration/search/test_search_workflow_branching.py -q
```

Result: exit 0, `14 passed, 1 warning in 0.39s`.

The warning is the existing LangGraph serializer deprecation warning from `.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py`.

## Verification Evidence

Broad relevant workflow regression suite:

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run pytest tests/ci/test_workflow_policy.py tests/contract/test_conversation_workflow_adapter.py tests/security/test_langgraph_non_ownership.py tests/unit/conversation/test_state_machine.py tests/integration/test_personalized_conversation_workflow.py tests/integration/test_langgraph_turn.py tests/integration/search/test_search_workflow_branching.py tests/unit/workflows/test_graph_state.py tests/unit/workflows/test_graph_topology.py -q
```

Result: exit 0, `395 passed, 1 warning in 4.55s`.

Scoped Ruff format:

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run ruff format --check apps/core/src/tuntun_core/workflows/conversation.py apps/core/src/tuntun_core/workflows/langgraph_adapter.py apps/core/src/tuntun_core/workflows/nodes.py apps/core/src/tuntun_core/workflows/state.py tests/security/test_langgraph_non_ownership.py tests/unit/workflows/test_graph_topology.py tests/integration/search/test_search_workflow_branching.py
```

Result: exit 0, `7 files already formatted`.

Scoped Ruff check:

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run ruff check apps/core/src/tuntun_core/workflows/conversation.py apps/core/src/tuntun_core/workflows/langgraph_adapter.py apps/core/src/tuntun_core/workflows/nodes.py apps/core/src/tuntun_core/workflows/state.py tests/security/test_langgraph_non_ownership.py tests/unit/workflows/test_graph_topology.py tests/integration/search/test_search_workflow_branching.py
```

Result: exit 0, `All checks passed!`.

Strict mypy for touched workflow sources:

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run mypy apps/core/src/tuntun_core/workflows/conversation.py apps/core/src/tuntun_core/workflows/langgraph_adapter.py apps/core/src/tuntun_core/workflows/nodes.py apps/core/src/tuntun_core/workflows/state.py
```

Result: exit 0, `Success: no issues found in 4 source files`.

Whitespace diff check:

```bash
git diff --check
```

Result: exit 0, no output.

Canonical private-data scan over exact touched paths:

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run python scripts/scan_private_data.py --paths apps/core/src/tuntun_core/workflows/conversation.py apps/core/src/tuntun_core/workflows/langgraph_adapter.py apps/core/src/tuntun_core/workflows/nodes.py apps/core/src/tuntun_core/workflows/state.py tests/security/test_langgraph_non_ownership.py tests/unit/workflows/test_graph_topology.py tests/integration/search/test_search_workflow_branching.py
```

Result: exit 0, `private-data: PASS`.

## Self-Review

- Reviewed tracked diff for:
  - `apps/core/src/tuntun_core/workflows/conversation.py`
  - `apps/core/src/tuntun_core/workflows/langgraph_adapter.py`
  - `apps/core/src/tuntun_core/workflows/nodes.py`
  - `apps/core/src/tuntun_core/workflows/state.py`
  - `tests/security/test_langgraph_non_ownership.py`
  - `tests/unit/workflows/test_graph_topology.py`
- Reviewed untracked patch for `tests/integration/search/test_search_workflow_branching.py`.
- Confirmed `conversation.py` no longer adds the restrictive `__all__`.
- Confirmed the new linear cleanup helper uses `asyncio.shield(task)` and records observed cancellation without replacing a primary `CancelledError`.
- Confirmed `close_turn` is still only called for a decision failure before branch materialization or a controlled branch that did not present successfully. Baseline no-web and `OFFLINE_ONLY` do not close nonexistent search resources.
- Confirmed no query text, answer text, excerpts, citations, route IDs, household/profile IDs, or serialized search request objects were added to `GraphState`.
- Confirmed no changes were made to deferred receipt/accounting areas called out as active edit zones.

## Concerns

- No blocking concerns.
- The uv home cache is not writable from the sandbox. Final verification used `UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache`; the initial RED/GREEN single-test runs required one approved escalated retry before switching to the task-local cache.
- The workflow tests emit one pre-existing LangGraph serializer deprecation warning.

---

# CW02 Workflow Composition Repair Report

Reviewed commit preserved: `66b59f3d9b34f6fd3b797fca7d8bbf2565938395`
Branch: `feat/cw02-workflow-composition`
Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/cw02-workflow-composition`

## Scope Completed

- Re-read the fresh review in `.superpowers/sdd/cw02-workflow-composition-final-review.md`.
- Re-read the full CW02 binding design in `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/cw02-secure-two-pass-search/.superpowers/sdd/cw02-next-workflow-checkpoint-design.md`.
- Fixed review blocker 1:
  - Added a LangGraph explicit-cancel regression proving a baseline/no-web branch does not call search `close_turn`.
  - Changed explicit cancellation cleanup to close only when the engine owns an actual `ControlledSearchPlannedBranch`, not merely when search decision started.
- Fixed review blocker 2:
  - Added shared pure `OpenAISearchWireIntent` and `build_openai_search_wire_body_for_intent(...)`.
  - Refactored `build_openai_search_wire_request(...)` to use the same exact first-pass body builder by construction.
  - Added explicit branch-result contracts carrying `WebModeDecision`, `SearchRouteAuthorization`, `SearchRequestIntent`, and final controlled-search answer metadata.
  - Added `apps/core/src/tuntun_core/services/search/workflow.py` with `SearchRequestIntent`, `SearchTurnAuthorityContext`, `SearchReasoningAuthorityMaterial`, façade ports, `ControlledSearchWorkflow`, and `AttemptBackedSearchReasoner`.
  - Ensured `ControlledSearchWorkflow` composes authority → intent → exact first-pass commitment → `WebModePolicy.decide(...)` → adapter authorization → citation registry/orchestrator.
  - Ensured the adapter receives only the minimized `SanitizedSearchRequest` fields needed for provider search.
  - Ensured `AttemptBackedSearchReasoner` computes the exact `provider.request.cloud_reasoning` body commitment before constructing `SearchReasoningAttemptContext` and before `AttemptRunner` preparation.
  - Threaded optional `controlled_search` through `build_workflow(...)` and `ProductionContainer.install_simulated_guest_app(...)` with deployment-safe default `None`; real `ProductionContainer` build remains disabled/no production enablement was added.
- Confirmed no edits were made to forbidden files:
  - `apps/core/src/tuntun_core/services/search/receipts.py`
  - `tests/integration/search/test_search_receipts.py`

## TDD Evidence

### RED: explicit LangGraph cancel after baseline/no-web branch

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run pytest tests/integration/search/test_search_workflow_branching.py::test_langgraph_explicit_cancel_after_baseline_branch_does_not_close_search -q
```

Result: exit 1, expected RED. Failure showed `search.close_calls` contained one `(turn_id, "cancel")` call even though the branch was `BaselineNoWebBranch`.

### GREEN: explicit LangGraph cancel after baseline/no-web branch

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run pytest tests/integration/search/test_search_workflow_branching.py::test_langgraph_explicit_cancel_after_baseline_branch_does_not_close_search -q
```

Result: exit 0, `1 passed, 1 warning in 0.98s`.

### RED: shared first-pass OpenAI wire intent/body builder

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run pytest tests/contract/openai/test_search_request.py::test_first_pass_intent_body_matches_consumed_request_body_without_route_fields -q
```

Result: exit 1, expected RED. Failure: `hasattr(openai_search, "OpenAISearchWireIntent")` was false.

### GREEN: shared first-pass OpenAI wire intent/body builder

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run pytest tests/contract/openai/test_search_request.py::test_first_pass_intent_body_matches_consumed_request_body_without_route_fields -q
```

Result: exit 0, `1 passed, 1 warning in 1.68s`.

### RED: controlled-search façade result contract/composition

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run pytest tests/integration/search/test_controlled_search_workflow_composition.py::test_first_pass_commitment_is_exact_before_web_mode_policy_decides -q
```

Result: exit 4, expected RED during collection. Failure: `ImportError: cannot import name 'ControlledSearchAnswerBranch' from 'tuntun_core.workflows.conversation'`.

### GREEN: controlled-search façade composition

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run pytest tests/integration/search/test_controlled_search_workflow_composition.py::test_first_pass_commitment_is_exact_before_web_mode_policy_decides tests/integration/search/test_controlled_search_workflow_composition.py::test_answer_consumes_only_minimized_request_and_turn_private_citations tests/integration/search/test_controlled_search_workflow_composition.py::test_controlled_workflow_close_owns_citation_turn_lifecycle -q
```

Result: exit 0, `3 passed, 1 warning in 2.07s`.

### RED: second-pass attempt-backed reasoner ordering

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run pytest tests/integration/search/test_search_reasoning_execution.py::test_attempt_backed_reasoner_commits_second_pass_body_before_attempt_preparation -q
```

Result: exit 1, expected RED. Failure: `ModuleNotFoundError: No module named 'tuntun_core.services.search.workflow'`.

### GREEN: second-pass attempt-backed reasoner ordering

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run pytest tests/integration/search/test_search_reasoning_execution.py::test_attempt_backed_reasoner_commits_second_pass_body_before_attempt_preparation -q
```

Result: exit 0, `1 passed, 1 warning in 7.34s`.

### RED: optional container/build_workflow controlled-search pass-through

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run pytest tests/unit/workflows/test_graph_topology.py::test_workflow_builders_thread_controlled_search_as_safe_default -q
```

Result: exit 1, expected RED. Failure: `KeyError: 'controlled_search'` on `inspect.signature(build_workflow).parameters`.

### GREEN: optional container/build_workflow controlled-search pass-through

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run pytest tests/unit/workflows/test_graph_topology.py::test_workflow_builders_thread_controlled_search_as_safe_default -q
```

Result: exit 0, `1 passed, 1 warning in 1.73s`.

## Verification Evidence

Focused repaired behavior set after final formatting:

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run pytest tests/contract/openai/test_search_request.py::test_first_pass_intent_body_matches_consumed_request_body_without_route_fields tests/integration/search/test_controlled_search_workflow_composition.py tests/integration/search/test_search_reasoning_execution.py::test_attempt_backed_reasoner_commits_second_pass_body_before_attempt_preparation tests/integration/search/test_search_workflow_branching.py tests/unit/workflows/test_graph_topology.py::test_workflow_builders_thread_controlled_search_as_safe_default tests/security/test_langgraph_non_ownership.py -q
```

Result: exit 0, `38 passed, 1 warning in 1.74s`.

Broad relevant search + workflow regression sweep:

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run pytest tests/contract/openai/test_search_request.py tests/contract/search tests/unit/search tests/integration/search tests/unit/workflows tests/security/test_langgraph_non_ownership.py -q
```

Result: exit 0, `306 passed, 2 warnings in 52.16s`.

Scoped Ruff format:

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run ruff format apps/core/src/tuntun_core/adapters/openai/search.py apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/workflows/conversation.py apps/core/src/tuntun_core/workflows/nodes.py apps/core/src/tuntun_core/workflows/langgraph_adapter.py apps/core/src/tuntun_core/bootstrap/container.py tests/contract/openai/test_search_request.py tests/integration/search/test_controlled_search_workflow_composition.py tests/integration/search/test_search_reasoning_execution.py tests/integration/search/test_search_workflow_branching.py tests/unit/workflows/test_graph_topology.py tests/security/test_langgraph_non_ownership.py
```

Result: exit 0, `12 files left unchanged`.

Scoped Ruff check:

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run ruff check apps/core/src/tuntun_core/adapters/openai/search.py apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/workflows/conversation.py apps/core/src/tuntun_core/workflows/nodes.py apps/core/src/tuntun_core/workflows/langgraph_adapter.py apps/core/src/tuntun_core/bootstrap/container.py tests/contract/openai/test_search_request.py tests/integration/search/test_controlled_search_workflow_composition.py tests/integration/search/test_search_reasoning_execution.py tests/integration/search/test_search_workflow_branching.py tests/unit/workflows/test_graph_topology.py tests/security/test_langgraph_non_ownership.py
```

Result: exit 0, `All checks passed!`.

Strict mypy for touched production sources:

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run mypy --strict apps/core/src/tuntun_core/adapters/openai/search.py apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/workflows/conversation.py apps/core/src/tuntun_core/workflows/nodes.py apps/core/src/tuntun_core/workflows/langgraph_adapter.py apps/core/src/tuntun_core/bootstrap/container.py
```

Result: exit 0, `Success: no issues found in 6 source files`.

Whitespace diff check:

```bash
git diff --check
```

Result: exit 0, no output.

Canonical private-data scan over exact touched paths:

```bash
UV_CACHE_DIR=/private/tmp/cw02-workflow-uv-cache uv run python scripts/scan_private_data.py --paths apps/core/src/tuntun_core/adapters/openai/search.py apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/workflows/conversation.py apps/core/src/tuntun_core/workflows/langgraph_adapter.py apps/core/src/tuntun_core/workflows/nodes.py apps/core/src/tuntun_core/bootstrap/container.py tests/contract/openai/test_search_request.py tests/integration/search/test_controlled_search_workflow_composition.py tests/integration/search/test_search_reasoning_execution.py tests/integration/search/test_search_workflow_branching.py tests/unit/workflows/test_graph_topology.py tests/security/test_langgraph_non_ownership.py
```

Result after three attempts, including one with login-shell startup disabled: exit 2, `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/cw02-workflow-composition: git-inventory-timeout`, `private-data: INCOMPLETE`.

Generator/drift checks: not run; this repair did not touch generated contracts, schemas, migrations, or generated admin clients.

## Self-Review

- Reviewed tracked and untracked diff for:
  - `apps/core/src/tuntun_core/adapters/openai/search.py`
  - `apps/core/src/tuntun_core/services/search/workflow.py`
  - `apps/core/src/tuntun_core/workflows/conversation.py`
  - `apps/core/src/tuntun_core/workflows/langgraph_adapter.py`
  - `apps/core/src/tuntun_core/workflows/nodes.py`
  - `apps/core/src/tuntun_core/bootstrap/container.py`
  - `tests/contract/openai/test_search_request.py`
  - `tests/integration/search/test_controlled_search_workflow_composition.py`
  - `tests/integration/search/test_search_reasoning_execution.py`
  - `tests/integration/search/test_search_workflow_branching.py`
  - `tests/unit/workflows/test_graph_topology.py`
  - `tests/security/test_langgraph_non_ownership.py`
- Confirmed `conversation.py` still has no restrictive `__all__`.
- Confirmed LangGraph explicit `cancel(...)` only calls controlled-search close cleanup when an actual `ControlledSearchPlannedBranch` is in ephemeral ownership.
- Confirmed linear and LangGraph controlled branches now consume a `ControlledSearchAnswerBranch` and pass only its `answer_text` into synthesis.
- Confirmed the first-pass commitment is computed from `SearchRequestIntent` before `WebModePolicy.decide(...)`, and the adapter request body later uses the same OpenAI wire builder without route IDs or consumption claims.
- Confirmed `ControlledSearchWorkflow.answer(...)` asks the adapter authorizer for only the minimized provider request fields and keeps route/authority material out of the provider request.
- Confirmed `AttemptBackedSearchReasoner` creates the exact second-pass body commitment before building `SearchReasoningAttemptContext`, which feeds `AttemptRunner` route preparation.
- Confirmed `build_workflow(...)` and `install_simulated_guest_app(...)` default `controlled_search=None`; no real production controlled-search runtime was enabled.
- Confirmed no branch objects, route IDs, provider request objects, query text, answer text, citation text, household IDs, or subject IDs are added to `GraphState`.

## Concerns

- `scripts/scan_private_data.py` could not complete in this worktree because its hardened git inventory phase repeatedly hit `git-inventory-timeout`; all other focused, broad, lint, type, and diff verifications passed.
- The verification commands continue to emit the existing LangGraph serializer deprecation warning; the broad sweep also emits the existing pytest assert-rewrite warning for `tests.fixtures.provider_routes`.
