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
