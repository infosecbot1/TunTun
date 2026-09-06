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

---

# CW02 Complete-Range Final-Review Repair Report

Reviewed head preserved: `3944abe`
Branch: `feat/cw02-secure-two-pass-search`

This section supersedes the earlier workflow-composition report note that “no real production controlled-search runtime was enabled.” The repair adds a production composition façade on `ProductionContainer.compose_controlled_search(...)` and wires the simulated guest app as a truthful production-composition test seam. It does not auto-enable live controlled search by default; `controlled_search` still defaults to `None` unless the production runtime is explicitly composed and installed.

## Scope Completed

- Re-read `.superpowers/sdd/cw02-complete-final-review-3944abe.md` and the full CW02 binding design before repair work.
- Fixed blocker 1: production composition now builds the controlled-search runtime from production ports: authority provider, first-pass intent builder, web-mode policy, route adapter authorizer, OpenAI search adapter registry, two-pass orchestrator factory, exact-body second-pass redaction receipt seam, citation registry, route lifecycle cleanup, and citation inspection routing. The simulated guest app threads the runtime and installs `/citations/{citation_id}/inspect`.
- Fixed blocker 2: cleanup closes citation registries and search route lifecycle. Proven pre-send authority is released/deleted with never-sent proof; usage-present/in-flight authority is retained and reconciled through the durable search route revocation outbox. Repeated cancellation during blocked close still preserves the original `CancelledError` and closes exactly once.
- Fixed blocker 3: `ControlledSearchAnswerBranch`, `TurnOutcome`, LangGraph adapter output, contract workflow output, and `TurnOutput` now preserve local citation IDs and render only local marker paths; raw URLs/content remain inside citation inspection.
- Fixed blocker 4: missing or invalid second-pass citations are converted to the explicit no-web limitation response, with citation registry dismissal and search receipt recording, instead of re-raising.
- Preserved forbidden files untouched:
  - `apps/core/src/tuntun_core/services/search/receipts.py`
  - `tests/integration/search/test_search_receipts.py`

## TDD Evidence

### RED: production composition and commitment seam

```bash
UV_CACHE_DIR=/private/tmp/cw02-uv-cache TMPDIR=/private/tmp uv run pytest tests/integration/api/test_guest_bootstrap.py::test_production_container_composes_controlled_search_runtime_and_installs_routes tests/integration/search/test_search_reasoning_execution.py::test_attempt_backed_reasoner_commits_second_pass_body_before_attempt_preparation tests/integration/search/test_controlled_search_workflow_composition.py::test_first_pass_commitment_is_exact_before_web_mode_policy_decides -q
```

Result: exit 1, expected RED, `3 failed, 1 warning in 17.44s`. Failures covered missing `compose_controlled_search(...)`, the missing `redaction_receipts` second-pass commitment seam, and an authority-provider signature mismatch before the first-pass commitment test could reach the intended route.

### GREEN: production composition and commitment seam

```bash
UV_CACHE_DIR=/private/tmp/cw02-uv-cache TMPDIR=/private/tmp uv run pytest tests/integration/api/test_guest_bootstrap.py::test_production_container_composes_controlled_search_runtime_and_installs_routes tests/integration/search/test_search_reasoning_execution.py::test_attempt_backed_reasoner_commits_second_pass_body_before_attempt_preparation tests/integration/search/test_controlled_search_workflow_composition.py::test_first_pass_commitment_is_exact_before_web_mode_policy_decides -q
```

Result: exit 0, `3 passed, 1 warning in 0.79s`.

### RED/GREEN: route lifecycle in-flight cleanup regression

Initial regression command:

```bash
UV_CACHE_DIR=/private/tmp/cw02-uv-cache TMPDIR=/private/tmp uv run pytest tests/integration/search/test_search_route_persistence.py::test_turn_lifecycle_reconciles_consumed_route_without_unsent_release -q
```

Result: exit 1, expected RED for the draft regression. The failure showed that a consumed route with no provider usage is treated as pre-send/cancelable and is released/deleted. The test was tightened to model the actual usage-present in-flight boundary.

Final regression command:

```bash
UV_CACHE_DIR=/private/tmp/cw02-uv-cache TMPDIR=/private/tmp uv run pytest tests/integration/search/test_search_route_persistence.py::test_turn_lifecycle_reconciles_in_flight_route_without_unsent_release -q
```

Result: exit 0, `1 passed, 1 warning in 0.38s`.

## Final Verification Evidence

Focused CW02 workflow/search/API set after final source changes:

```bash
UV_CACHE_DIR=/private/tmp/cw02-uv-cache TMPDIR=/private/tmp uv run pytest tests/integration/search/test_controlled_search_workflow_composition.py tests/integration/search/test_search_workflow_branching.py tests/contract/test_conversation_workflow_adapter.py tests/integration/search/test_two_pass_search.py tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_reasoning_execution.py tests/integration/api/test_guest_bootstrap.py -q
```

Result: exit 0, `104 passed, 1 warning in 5.37s`.

Broad relevant search/workflow/security regression sweep after final source changes:

```bash
UV_CACHE_DIR=/private/tmp/cw02-uv-cache TMPDIR=/private/tmp uv run pytest tests/contract/openai/test_search_request.py tests/contract/search tests/unit/search tests/integration/search tests/unit/workflows tests/security/test_langgraph_non_ownership.py tests/contract/test_conversation_workflow_adapter.py tests/integration/api/test_guest_bootstrap.py -q
```

Result: exit 0, `365 passed, 2 warnings in 23.50s`.

Scoped Ruff format:

```bash
UV_CACHE_DIR=/private/tmp/cw02-uv-cache TMPDIR=/private/tmp uv run ruff format --check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/search/mode_policy.py apps/core/src/tuntun_core/services/search/route_authorization.py apps/core/src/tuntun_core/services/search/two_pass.py apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/workflows/contract_workflow.py apps/core/src/tuntun_core/workflows/conversation.py apps/core/src/tuntun_core/workflows/langgraph_adapter.py apps/core/src/tuntun_core/workflows/nodes.py packages/contracts/src/tuntun_contracts/ports.py tests/contract/test_conversation_workflow_adapter.py tests/integration/api/test_guest_bootstrap.py tests/integration/search/test_controlled_search_workflow_composition.py tests/integration/search/test_search_reasoning_execution.py tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_workflow_branching.py tests/integration/search/test_two_pass_search.py tests/security/test_langgraph_non_ownership.py
```

Result: exit 0, `18 files already formatted`.

Scoped Ruff check:

```bash
UV_CACHE_DIR=/private/tmp/cw02-uv-cache TMPDIR=/private/tmp uv run ruff check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/search/mode_policy.py apps/core/src/tuntun_core/services/search/route_authorization.py apps/core/src/tuntun_core/services/search/two_pass.py apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/workflows/contract_workflow.py apps/core/src/tuntun_core/workflows/conversation.py apps/core/src/tuntun_core/workflows/langgraph_adapter.py apps/core/src/tuntun_core/workflows/nodes.py packages/contracts/src/tuntun_contracts/ports.py tests/contract/test_conversation_workflow_adapter.py tests/integration/api/test_guest_bootstrap.py tests/integration/search/test_controlled_search_workflow_composition.py tests/integration/search/test_search_reasoning_execution.py tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_workflow_branching.py tests/integration/search/test_two_pass_search.py tests/security/test_langgraph_non_ownership.py
```

Result: exit 0, `All checks passed!`.

Strict mypy for touched workflow/search/container sources:

```bash
UV_CACHE_DIR=/private/tmp/cw02-uv-cache TMPDIR=/private/tmp uv run mypy --strict apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/search/mode_policy.py apps/core/src/tuntun_core/services/search/route_authorization.py apps/core/src/tuntun_core/services/search/two_pass.py apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/workflows/contract_workflow.py apps/core/src/tuntun_core/workflows/conversation.py apps/core/src/tuntun_core/workflows/langgraph_adapter.py apps/core/src/tuntun_core/workflows/nodes.py packages/contracts/src/tuntun_contracts/ports.py
```

Result: exit 0, `Success: no issues found in 10 source files`.

Lock/drift check:

```bash
UV_CACHE_DIR=/private/tmp/cw02-uv-cache TMPDIR=/private/tmp uv lock --check
```

Result: exit 0, `Resolved 100 packages in 128ms`.

Whitespace diff check:

```bash
git diff --check
```

Result: exit 0, no output.

Exact temp-copy private-data scan over the 18 source/test changed paths before this report append:

```bash
scan_root="$(mktemp -d /private/tmp/cw02-private-scan.XXXXXX)"
git diff --name-only | while IFS= read -r scan_path; do
  mkdir -p "$scan_root/$(dirname "$scan_path")"
  cp "$scan_path" "$scan_root/$scan_path"
done
find "$scan_root" -type f | sort | xargs shasum -a 256
.venv/bin/python scripts/verify_private_data.py "$scan_root"
```

Result: exit 0. The command printed SHA-256s for all 18 copied files and ended with `private-data scan: PASS`.

Report-inclusive exact temp-copy private-data scan over the committed 19-file repair set:

```bash
scan_root="$(mktemp -d /private/tmp/cw02-private-scan.XXXXXX)"
git show --name-only --pretty=format: HEAD | while IFS= read -r scan_path; do
  if [ -n "$scan_path" ]; then
    mkdir -p "$scan_root/$(dirname "$scan_path")"
    cp "$scan_path" "$scan_root/$scan_path"
  fi
done
find "$scan_root" -type f | sort | xargs shasum -a 256
.venv/bin/python scripts/verify_private_data.py "$scan_root"
```

Result before report correction/amend: exit 0. The command printed SHA-256s for all 19 copied files, including this report, and ended with `private-data scan: PASS`.

Generator/drift checks: no schema generator or migration generator was touched; `uv lock --check` was run and passed.

## Self-Review

- Reviewed the complete scoped diff and confirmed it is limited to CW02 workflow/search/container/contracts tests plus this report.
- Confirmed the previous `conversation.py __all__` concern is resolved: `apps/core/src/tuntun_core/workflows/conversation.py` has no `__all__`.
- Confirmed `ControlledSearchWorkflow` now composes authority → minimized intent → exact first-pass OpenAI body commitment → `WebModePolicy.decide(...)` route persistence → adapter authorization → two-pass orchestrator.
- Confirmed the first-pass provider request consumed by the adapter is minimized and does not contain route IDs, consumption claims, private content, household IDs, subject IDs, or raw source content beyond the controlled query fragment.
- Confirmed `AttemptBackedSearchReasoner` records an exact body-bound second-pass redaction receipt before building `SearchReasoningAttemptContext` and before `AttemptRunner` route preparation.
- Confirmed `ProductionContainer.compose_controlled_search(...)` uses production SQL/provider/budget/privacy/identity authorities, while live adapter reachability remains gated by existing capability probe, provider review, citation-compliance, route, and dispatch checks.
- Confirmed citation IDs flow through controlled search answer → `TurnOutcome` → `TurnOutput` marker paths only; marker paths are local inspection URLs and raw source URLs/content are not exposed in the product output.
- Confirmed invalid or missing second-pass citations dismiss the in-memory citation registry and return the explicit no-web limitation answer with a receipt, rather than escaping as `CitationRejected`.
- Confirmed cleanup closes route lifecycle before citation registries and preserves the primary cancellation/error semantics.
- Confirmed LangGraph checkpoints still do not persist controlled-search branch objects, route IDs, provider request objects, query text, answer text, citation IDs, citation text, household IDs, or subject IDs.
- Confirmed `apps/core/src/tuntun_core/services/search/receipts.py` and `tests/integration/search/test_search_receipts.py` were not edited.

## Concerns

- The verification commands still emit the existing LangGraph serializer pending-deprecation warning; the broad sweep also emits the existing pytest assert-rewrite warning for `tests.fixtures.provider_routes`.
- The report-inclusive temp-copy private-data scan passed for the full 19-file repair set. The verification commands still print a harmless `pyenv` rehash warning because the sandbox cannot write to the user's pyenv shim directory.

---

# CW02 Review 59410c1 Repair Report

Reviewed head preserved: `59410c1`
Branch: `feat/cw02-secure-two-pass-search`
Review: `.superpowers/sdd/cw02-review-59410c1.md`

## Scope Completed

- Fixed Critical generated contract drift: regenerated `packages/contracts/schema/v1/contracts.schema.json`, `packages/contracts/openapi/admin-v1.yaml`, and the generated admin OpenAPI TypeScript client so `TurnOutput` exposes `citation_ids` and `citation_marker_paths`.
- Fixed Important privacy/offline authority boundary: `PermissionError` during controlled-search authority preparation now fails closed as an `OfflineOnlyBranch` with `cloud_state="OFFLINE_ONLY"` and `reasoning_route_allowed=False`, instead of becoming `ONLINE_ALLOWED` no-web baseline provider egress.
- Fixed Important active first-pass cancellation gap: production controlled-search composition now wraps `OpenAISearch` with active-task tracking, installs a `controlled-openai-search` canceller in `SearchActiveTaskRegistry`, resolves the route subject/purpose from the persisted route by authorization id, and removes task ownership in `finally` on success, exception, or cancellation.
- Added worker-level regression coverage proving post-commit search-route revocation cancels an in-flight controlled first-pass local task and still runs provider-route reconciliation.
- Preserved forbidden files untouched:
  - `apps/core/src/tuntun_core/services/search/receipts.py`
  - `tests/integration/search/test_search_receipts.py`

## TDD Evidence

### RED: generated public contract artifacts stale

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run pytest tests/contract/test_contract_generators.py -q
```

Result: exit 1, expected RED. Exact summary: `2 failed, 107 passed, 3 skipped, 1 warning in 191.10s`. The two failures were `scripts/generate_schemas.py --check` and `scripts/generate_openapi.py --check`.

### GREEN: generated public contract artifacts current

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run python scripts/generate_schemas.py --write
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run python scripts/generate_openapi.py --write
```

Result: both exit 0.

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run pytest tests/contract/test_contract_generators.py -q
```

Result: exit 0, exact summary: `109 passed, 3 skipped, 1 warning in 207.64s`.

Additional generated admin client repair:

```bash
pnpm --filter @tuntun/admin generate:openapi
```

Initial result before dependency install: exit 1, `sh: openapi-typescript: command not found`.

```bash
pnpm install --frozen-lockfile
```

Initial sandbox result: interrupted after repeated `ENOTFOUND registry.npmjs.org` retry warnings. Escalated rerun result: exit 0, `Done in 1m 9.9s using pnpm v10.15.0`, with pnpm's existing ignored-build-script warning for `esbuild`.

```bash
pnpm --filter @tuntun/admin generate:openapi
```

Final result: exit 0, `openapi-typescript 7.9.1` regenerated `apps/admin/src/api/generated/admin-v1.ts`.

### RED/GREEN: privacy/offline authority failure stays fail-closed at decision point

RED:

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run pytest tests/integration/search/test_controlled_search_workflow_composition.py::test_privacy_closed_authority_fails_decision_closed_offline_before_any_egress -q
```

Result: exit 1, expected RED. Exact failing assertion showed `type(branch)` was `BaselineNoWebBranch` carrying `WebModeDecision(cloud_state='ONLINE_ALLOWED', web_mode='no_web', reason_code='search_authority_unavailable', reasoning_route_allowed=True, search_authorization=None)`.

GREEN:

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run pytest tests/integration/search/test_controlled_search_workflow_composition.py::test_privacy_closed_authority_fails_decision_closed_offline_before_any_egress -q
```

Result: exit 0, exact summary: `1 passed, 1 warning in 0.40s`.

### RED/GREEN: production active first-pass search cancellation

RED, missing active-task seam:

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run pytest tests/integration/search/test_search_active_tasks.py::test_revocation_cancels_in_flight_controlled_first_pass_and_cleans_registry -q
```

Result: exit 4, expected RED. Collection failed with `ModuleNotFoundError: No module named 'tuntun_core.services.search.active_tasks'`.

GREEN, standalone cancellation/exception/worker coverage:

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run pytest tests/integration/search/test_search_active_tasks.py -q
```

Result: exit 0, exact summary: `3 passed, 1 warning in 0.56s`.

RED, production composition did not install the canceller:

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run pytest tests/integration/api/test_guest_bootstrap.py::test_production_container_composes_controlled_search_runtime_and_installs_routes -q
```

Result: exit 1, expected RED. Failure was `KeyError: 'controlled-openai-search'` when asserting the production composition installed an active first-pass search canceller.

GREEN, production composition installs the tracked adapter/canceller:

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run pytest tests/integration/api/test_guest_bootstrap.py::test_production_container_composes_controlled_search_runtime_and_installs_routes -q
```

Result: exit 0, exact summary: `1 passed, 1 warning in 0.82s`.

## Final Verification Evidence

Focused workflow/search/API set:

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run pytest tests/integration/search/test_controlled_search_workflow_composition.py tests/integration/search/test_search_active_tasks.py tests/integration/search/test_search_workflow_branching.py tests/integration/api/test_guest_bootstrap.py::test_production_container_composes_controlled_search_runtime_and_installs_routes tests/integration/api/test_guest_bootstrap.py::test_production_container_installs_owned_controlled_search_and_citation_routes -q
```

Result: exit 0, exact summary: `25 passed, 1 warning in 2.62s`.

Broad affected search/workflow/contract/API/identity/security sweep:

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run pytest tests/integration/search tests/integration/api/test_guest_bootstrap.py tests/integration/identity/test_production_container_wiring.py tests/integration/identity/test_subject_revocation_handlers.py tests/security/test_langgraph_non_ownership.py tests/contract/search tests/contract/openai tests/contract/test_v1_types_and_ports.py tests/contract/test_contract_generators.py -q
```

Result: exit 0, exact summary: `664 passed, 3 skipped, 2 warnings in 455.73s`.

Scoped Ruff format:

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run ruff format --check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/services/search/active_tasks.py tests/integration/api/test_guest_bootstrap.py tests/integration/search/test_controlled_search_workflow_composition.py tests/integration/search/test_search_active_tasks.py
```

Result: exit 0, `6 files already formatted`.

Scoped Ruff check:

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run ruff check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/services/search/active_tasks.py tests/integration/api/test_guest_bootstrap.py tests/integration/search/test_controlled_search_workflow_composition.py tests/integration/search/test_search_active_tasks.py
```

Result: exit 0, `All checks passed!`.

Strict mypy for touched production sources:

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run mypy --strict apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/services/search/active_tasks.py
```

Result: exit 0, `Success: no issues found in 3 source files`.

Generated admin TypeScript checks:

```bash
pnpm --filter @tuntun/admin typecheck
pnpm --filter @tuntun/admin lint
```

Result: both exit 0. Typecheck printed `tsc --noEmit`; lint completed with no findings.

Post-stage OpenAPI client drift script:

```bash
sh scripts/generate_openapi_client.sh
```

Result: exit 0. The script regenerated `apps/admin/src/api/generated/admin-v1.ts` from `packages/contracts/openapi/admin-v1.yaml` and left no additional unstaged generated diff.

Lock check:

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv lock --check
```

Result: exit 0, `Resolved 100 packages in 522ms`.

Whitespace diff check:

```bash
git diff --check
```

Result: exit 0, no output.

Report-inclusive exact temp-copy private-data scan over this 10-file repair set:

```bash
scan_root="$(mktemp -d /private/tmp/cw02-review-private-scan.XXXXXX)"
for scan_path in \
  apps/admin/src/api/generated/admin-v1.ts \
  apps/core/src/tuntun_core/bootstrap/container.py \
  apps/core/src/tuntun_core/services/search/active_tasks.py \
  apps/core/src/tuntun_core/services/search/workflow.py \
  packages/contracts/openapi/admin-v1.yaml \
  packages/contracts/schema/v1/contracts.schema.json \
  tests/integration/api/test_guest_bootstrap.py \
  tests/integration/search/test_controlled_search_workflow_composition.py \
  tests/integration/search/test_search_active_tasks.py \
  .superpowers/sdd/cw02-workflow-composition-report.md
do
  mkdir -p "$scan_root/$(dirname "$scan_path")"
  cp "$scan_path" "$scan_root/$scan_path"
done
find "$scan_root" -type f | sort | xargs shasum -a 256
.venv/bin/python scripts/verify_private_data.py "$scan_root"
```

Result after this report append: exit 0; SHA-256s printed for the copied files and `private-data scan: PASS`.

## Self-Review

- Reviewed the full review file `.superpowers/sdd/cw02-review-59410c1.md` and re-read the CW02 workflow binding design before repair work.
- Reviewed the exact diff and confirmed it is scoped to controlled-search contract generation, workflow fail-closed behavior, active first-pass search cancellation, production composition tests, generated admin client surface, and this report.
- Confirmed the generated JSON schema, OpenAPI YAML, and admin TypeScript `TurnOutput` shape now include `citation_ids` and `citation_marker_paths`.
- Confirmed authority-provider `PermissionError` no longer becomes `ONLINE_ALLOWED` baseline no-web; it becomes an offline no-web branch before mode policy, adapter authorization, provider egress, search, generation, TTS, or playback can run.
- Confirmed ordinary policy no-web behavior is preserved: `SearchDenied` and intent/provider review no-web fallbacks still return the existing baseline branch path.
- Confirmed production controlled-search composition registers `controlled-openai-search` with `SearchActiveTaskRegistry` and registers the tracked adapter in `SearchAdapterRegistry` when the existing capability probe gate is accepted.
- Confirmed the active-task wrapper resolves subject/purpose from the existing persisted `SearchRouteAuthorization`, not by adding private fields to `SanitizedSearchRequest`.
- Confirmed active first-pass task ownership is removed in `finally` on cancellation and ordinary exceptions; cancellation is not swallowed.
- Confirmed the revocation worker still calls provider-route reconciliation after cancelling live local search tasks.
- Confirmed `node_modules/` created for canonical admin generation is ignored and not included in the commit.
- Confirmed `apps/core/src/tuntun_core/services/search/receipts.py` and `tests/integration/search/test_search_receipts.py` were not edited.

## Concerns

- Verification still prints the existing `pyenv` rehash warning because the sandbox cannot write to the user’s pyenv shim directory.
- Python test runs still emit the existing LangGraph serializer pending-deprecation warning; the broad sweep also emits the existing pytest assert-rewrite warning for `tests.fixtures.provider_routes`.
- `pnpm install --frozen-lockfile` required escalated network access after sandbox DNS failures. The lockfile remained unchanged.

# CW02 Repair Follow-up for Review 0e121d4

Date: 2026-09-07

## Review Inputs

- Read `.superpowers/sdd/cw02-repair-review-0e121d4.md` completely.
- Rechecked the actual subject-revocation composition: `ProviderRouteSubjectAuthorityRevocationHandler` performs the transactional route invalidation; `SubjectRevocationProcessor` then invokes `ProviderRouteRevocationHandler` for the post-commit `provider_routes` family.
- Preserved the prior commit `0e121d4` and added only scoped repair changes.

## Repair Summary

- `ProviderRouteRevocationHandler` now accepts a `SearchActiveTaskRegistry`-shaped port and cancels matching `web_search` tasks for the revoked subject before provider-call/budget reconciliation.
- `build_task1_identity_container()` wires the production `search_active_tasks` registry into the existing `ProviderRouteRevocationHandler` instead of relying on the separate direct search-route worker path.
- `ProductionContainer.compose_controlled_search()` now unregisters the `controlled-openai-search` active canceller if any later composition step fails, so a same-process retry is not poisoned by partial registration state.

## RED/GREEN Evidence

### RED: subject revocation did not cancel live controlled first-pass search

Initial test setup attempt failed before the behavior under test because `search_feature_state="present"` requires the separate experimental-search authority facade. I corrected the test setup before production edits and re-ran the behavior RED below.

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run pytest tests/integration/identity/test_subject_revocation_handlers.py::test_subject_revocation_cancels_matching_live_controlled_search_after_commit -q
```

Result before production fix: exit 1. Expected RED: the target controlled first-pass task timed out waiting for `CancelledError` after subject-revocation drain, proving the live task was not cancelled by the production subject-revocation path.

### GREEN: subject revocation cancels exact live search scope after commit

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run pytest tests/integration/identity/test_subject_revocation_handlers.py::test_subject_revocation_cancels_matching_live_controlled_search_after_commit -q
```

Result after production fix: exit 0, exact summary: `1 passed, 1 warning in 3.85s`.

The regression proves:

- no active search cancellation occurs before transactional subject-revocation commit;
- post-commit subject revocation cancels the matching subject’s live `web_search` task;
- another live subject task is not cancelled by the target subject revocation;
- the consumed search provider call/budget reservation are reconciled after cancellation;
- replaying the drain is idempotent and does not create a second cancellation;
- the target active-task entry is cleaned after cancellation.

### RED: failed controlled-search composition left the active canceller registered

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run pytest tests/integration/api/test_guest_bootstrap.py::test_controlled_search_composition_rolls_back_active_canceller_on_adapter_failure -q
```

Result before production fix: exit 1. Expected RED: assertion failed because `controlled-openai-search` remained in `task1_identity.search_active_tasks._cancellers` after a synthetic `SearchAdapterRegistry.register_openai()` failure.

### GREEN: failed composition unregisters the partial canceller and retry succeeds

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run pytest tests/integration/api/test_guest_bootstrap.py::test_controlled_search_composition_rolls_back_active_canceller_on_adapter_failure -q
```

Result after production fix: exit 0, exact summary: `1 passed, 1 warning in 0.88s`.

## Verification Evidence

Focused affected smoke:

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run pytest tests/integration/identity/test_subject_revocation_handlers.py::test_subject_revocation_cancels_matching_live_controlled_search_after_commit tests/integration/api/test_guest_bootstrap.py::test_controlled_search_composition_rolls_back_active_canceller_on_adapter_failure tests/integration/api/test_guest_bootstrap.py::test_production_container_composes_controlled_search_runtime_and_installs_routes tests/integration/identity/test_production_container_wiring.py::test_production_container_wires_search_revocation_outbox_registry_and_worker tests/integration/search/test_search_active_tasks.py -q
```

Result: exit 0, exact summary: `7 passed, 1 warning in 10.26s`.

Broader affected identity/revocation/search/container slice:

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run pytest tests/integration/identity/test_subject_revocation_handlers.py tests/integration/identity/test_production_container_wiring.py tests/integration/search/test_search_active_tasks.py tests/integration/search/test_search_revocation.py tests/integration/api/test_guest_bootstrap.py::test_controlled_search_composition_rolls_back_active_canceller_on_adapter_failure tests/integration/api/test_guest_bootstrap.py::test_production_container_composes_controlled_search_runtime_and_installs_routes tests/integration/api/test_guest_bootstrap.py::test_production_container_installs_owned_controlled_search_and_citation_routes -q
```

Result after Ruff mechanical formatting: exit 0, exact summary: `79 passed, 1 warning in 128.19s (0:02:08)`.

Nearby unit revocation coverage:

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run pytest tests/unit/identity/test_subject_revocation.py -q
```

Result: exit 0, exact summary: `15 passed, 1 warning in 2.77s`.

Scoped Ruff format:

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run ruff format --check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/identity/subject_revocation_handlers.py tests/integration/identity/test_subject_revocation_handlers.py tests/integration/api/test_guest_bootstrap.py
```

Result after mechanical formatting: exit 0, `4 files already formatted`.

Scoped Ruff check:

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run ruff check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/identity/subject_revocation_handlers.py tests/integration/identity/test_subject_revocation_handlers.py tests/integration/api/test_guest_bootstrap.py
```

Result after import fix: exit 0, `All checks passed!`.

Strict mypy for touched production sources:

```bash
UV_CACHE_DIR=/private/tmp/cw02-review-uv-cache TMPDIR=/private/tmp uv run mypy --strict apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/identity/subject_revocation_handlers.py
```

Result: exit 0, `Success: no issues found in 2 source files`.

Whitespace diff check:

```bash
git diff --check
```

Result before this final evidence note: exit 0, no output.

Report-inclusive exact temp-copy private-data scan over this five-file repair set:

```bash
scan_root="$(mktemp -d /private/tmp/cw02-repair-0e121d4-private-scan.XXXXXX)"
for scan_path in \
  apps/core/src/tuntun_core/bootstrap/container.py \
  apps/core/src/tuntun_core/services/identity/subject_revocation_handlers.py \
  tests/integration/api/test_guest_bootstrap.py \
  tests/integration/identity/test_subject_revocation_handlers.py \
  .superpowers/sdd/cw02-workflow-composition-report.md
do
  mkdir -p "$scan_root/$(dirname "$scan_path")"
  cp "$scan_path" "$scan_root/$scan_path"
done
find "$scan_root" -type f -print | sort
.venv/bin/python scripts/verify_private_data.py "$scan_root"
```

Result before this final evidence note: exit 0, copied the five changed files and printed `private-data scan: PASS`.

## Self-Review Notes

- Confirmed the repair changes are scoped to four intended files before this report append: production container wiring, provider-route revocation handler, and two focused test files.
- Confirmed `apps/core/src/tuntun_core/services/search/receipts.py` and `tests/integration/search/test_search_receipts.py` were not edited.
- Confirmed the subject-revocation fix lives in the actual post-commit `ProviderRouteRevocationHandler` path used by `SubjectRevocationProcessor`, not in an uncalled helper.
- Confirmed active search cancellation is still local/in-process only; durable provider-call and budget reconciliation remains owned by the existing provider revocation ports.
- Confirmed rollback cleanup only unregisters the newly registered active canceller after later composition failures; duplicate pre-existing registration failures still propagate without deleting existing registry ownership.
